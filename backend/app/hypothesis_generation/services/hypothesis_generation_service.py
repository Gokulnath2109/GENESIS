import asyncio
import hashlib
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.hypothesis_generation.config import get_hypothesis_config
from app.hypothesis_generation.generators import (
    BaseHypothesisGenerator,
    BoundaryConditionHypothesisGenerator,
    CausalHypothesisGenerator,
    ComparativeHypothesisGenerator,
    ContradictionBasedHypothesisGenerator,
    CorrelationalHypothesisGenerator,
    MechanisticHypothesisGenerator,
    MethodologicalHypothesisGenerator,
    PredictiveHypothesisGenerator,
    RawHypothesisCandidate,
    evaluate_gap_suitability,
)
from app.hypothesis_generation.repositories.hypothesis_repository import (
    HypothesisRepository,
)
from app.hypothesis_generation.schemas import (
    GapSuitabilityStatus,
    GapTransformationOutcome,
    GenerateHypothesesRequest,
    GenerateHypothesesResponse,
    HypothesisContext,
    HypothesisRecord,
    HypothesisReviewStatus,
    HypothesisVersionEntry,
)
from app.hypothesis_generation.services.hypothesis_deduplication_service import (
    HypothesisDeduplicationService,
)
from app.hypothesis_generation.services.hypothesis_evaluation_service import (
    HypothesisEvaluationService,
)
from app.hypothesis_generation.services.hypothesis_scoring_service import (
    HypothesisScoringService,
    deduplicate_hypothesis_evidence,
)
from app.knowledge_graph.storage import get_graph_store
from app.knowledge_graph.storage.base import GraphStore
from app.research_gaps.repositories.gap_repository import GapRepository

logger = get_logger("hypothesis_generation.service")


class HypothesisGenerationService:
    """Orchestrates gap-to-hypothesis transformation, quality checks, scoring, and persistence."""

    def __init__(
        self,
        *,
        gap_repository: GapRepository | None = None,
        graph_store: GraphStore | None = None,
        repository: HypothesisRepository | None = None,
        generators: list[BaseHypothesisGenerator] | None = None,
    ) -> None:
        self.gap_repository = gap_repository or GapRepository()
        self.graph_store = graph_store or get_graph_store()
        self.repository = repository or HypothesisRepository()
        self.evaluator = HypothesisEvaluationService()
        self.scorer = HypothesisScoringService()
        self.deduplicator = HypothesisDeduplicationService()
        self.generators: list[BaseHypothesisGenerator] = generators or [
            CausalHypothesisGenerator(),
            CorrelationalHypothesisGenerator(),
            MechanisticHypothesisGenerator(),
            ComparativeHypothesisGenerator(),
            PredictiveHypothesisGenerator(),
            MethodologicalHypothesisGenerator(),
            BoundaryConditionHypothesisGenerator(),
            ContradictionBasedHypothesisGenerator(),
        ]

    async def build_context(
        self,
        db: AsyncSession | None,
        req: GenerateHypothesesRequest,
    ) -> HypothesisContext:
        warnings: list[str] = []
        gaps: list[dict[str, Any]] = []
        entities: list[dict[str, Any]] = []
        assertions: list[dict[str, Any]] = []

        if db is not None:
            if req.gap_ids:
                for gid in req.gap_ids:
                    try:
                        g = await self.gap_repository.get_gap(db, gid)
                        gaps.append(g.model_dump(mode="python"))
                    except Exception as exc:
                        warnings.append(f"Research gap '{gid}' unavailable: {exc}")
            elif req.research_id:
                _, found_gaps = await self.gap_repository.list_gaps(
                    db, research_id=req.research_id, page=1, page_size=20
                )
                gaps = [g.model_dump(mode="python") for g in found_gaps]

        try:
            kg_entities, kg_assertions = await self.graph_store.get_subgraph(
                research_id=req.research_id, max_hops=2, max_nodes=100
            )
            entities = [e.model_dump(mode="json") for e in kg_entities]
            assertions = [a.model_dump(mode="json") for a in kg_assertions]
        except Exception as exc:
            logger.warning("Knowledge graph unavailable during hypothesis generation: %s", exc)
            warnings.append(f"Knowledge graph unavailable ({exc}); continuing with gap/document context.")

        if not gaps:
            warnings.append("No Module 06 research gaps supplied or found for this scope.")

        return HypothesisContext(
            research_id=req.research_id,
            research_question=req.research_question,
            domain=req.domain,
            constraints=req.constraints,
            gaps=gaps,
            entities=entities,
            assertions=assertions,
            warnings=warnings,
        )

    async def generate(
        self,
        db: AsyncSession | None,
        req: GenerateHypothesesRequest,
        *,
        owner_id: str | None = None,
        persist: bool = True,
    ) -> GenerateHypothesesResponse:
        context = await self.build_context(db, req)
        return await self.generate_from_context(
            db,
            req=req,
            context=context,
            owner_id=owner_id,
            persist=persist,
        )

    async def generate_from_context(
        self,
        db: AsyncSession | None,
        *,
        req: GenerateHypothesesRequest,
        context: HypothesisContext,
        owner_id: str | None = None,
        persist: bool = True,
    ) -> GenerateHypothesesResponse:
        cfg = get_hypothesis_config()
        sem = asyncio.Semaphore(cfg.max_concurrent_generators)

        suitable_gaps: list[dict] = []
        gap_outcomes: list[GapTransformationOutcome] = []
        for gap in context.gaps:
            suitability, reason = evaluate_gap_suitability(gap)
            gap_outcomes.append(
                GapTransformationOutcome(
                    gap_id=str(gap.get("gap_id")),
                    suitability=suitability,
                    reason=reason,
                    hypotheses_generated=0,
                )
            )
            if suitability == GapSuitabilityStatus.SUITABLE:
                suitable_gaps.append(gap)

        selected_gens = [
            g
            for g in self.generators
            if not req.categories or g.category in req.categories
        ]

        async def _run_gen(gen: BaseHypothesisGenerator) -> tuple[list[RawHypothesisCandidate], str | None]:
            try:
                async with sem:
                    return await gen.generate(context, suitable_gaps), None
            except Exception as exc:
                logger.warning("Generator '%s' failed: %s", gen.generator_name, exc)
                return [], f"Generator '{gen.generator_name}' failed: {exc}"

        raw_candidates: list[RawHypothesisCandidate] = []
        warnings = list(context.warnings)
        if suitable_gaps:
            outcomes = await asyncio.gather(*(_run_gen(g) for g in selected_gens))
            for cands, err in outcomes:
                raw_candidates.extend(cands)
                if err:
                    warnings.append(err)

        deduped = self.deduplicator.deduplicate(raw_candidates)

        records: list[HypothesisRecord] = []
        gap_counts: dict[str, int] = {}

        for cand in deduped:
            passed, issues = self.evaluator.evaluate(cand)
            sup = deduplicate_hypothesis_evidence(cand.supporting_evidence)
            con = deduplicate_hypothesis_evidence(cand.contradictory_evidence)

            overall_score, breakdown, eval_expl, score_warnings = self.scorer.score(
                cand, context, quality_issues=issues
            )
            if overall_score < req.min_quality_score:
                continue

            seed = f"{req.research_id or 'global'}|{cand.category.value}|{cand.statement.lower()}"
            hyp_id = "hyp-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]

            review_status = (
                HypothesisReviewStatus.GENERATED
                if passed and sup
                else HypothesisReviewStatus.NEEDS_MORE_EVIDENCE
            )

            rec = HypothesisRecord(
                hypothesis_id=hyp_id,
                research_id=req.research_id,
                title=cand.title,
                statement=cand.statement,
                category=cand.category,
                domain=req.domain,
                version=1,
                research_question=req.research_question,
                source_gap_ids=cand.source_gap_ids,
                problem_description=cand.problem_description,
                scientific_concepts=cand.scientific_concepts,
                entity_ids=cand.entity_ids,
                paper_ids=cand.paper_ids,
                document_ids=cand.document_ids,
                proposed_relationship=cand.proposed_relationship,
                proposed_mechanism=cand.proposed_mechanism,
                mechanism_is_speculative=cand.mechanism_is_speculative,
                variables=cand.variables,
                system_scope=cand.system_scope,
                boundary_conditions=cand.boundary_conditions,
                null_alternative=cand.null_alternative,
                expected_observations=cand.expected_observations,
                expected_direction=cand.expected_direction,
                applicable_conditions=cand.applicable_conditions,
                falsification_criteria=cand.falsification_criteria,
                supporting_evidence=sup,
                contradictory_evidence=con,
                mechanistic_rationale=cand.mechanistic_rationale,
                assumptions=cand.assumptions,
                alternative_explanations=cand.alternative_explanations,
                limitations=cand.limitations,
                uncertainties=cand.uncertainties,
                score_breakdown=breakdown,
                overall_score=overall_score,
                evaluation_explanation=eval_expl,
                quality_passed=passed,
                quality_issues=issues,
                review_status=review_status,
                version_history=[
                    HypothesisVersionEntry(
                        version=1,
                        statement=cand.statement,
                        rationale="Initial generated hypothesis",
                        changed_fields=[],
                        updated_by="system",
                    )
                ],
                warnings=list(dict.fromkeys(score_warnings)),
            )
            records.append(rec)
            for gid in cand.source_gap_ids:
                gap_counts[gid] = gap_counts.get(gid, 0) + 1

        for outcome in gap_outcomes:
            outcome.hypotheses_generated = gap_counts.get(outcome.gap_id, 0)

        records.sort(key=lambda h: h.overall_score, reverse=True)
        limited = records[: min(req.max_candidates, cfg.max_candidates)]

        if persist and db is not None and limited:
            limited = await self.repository.upsert_hypotheses(db, limited, owner_id=owner_id)

        return GenerateHypothesesResponse(
            research_id=req.research_id,
            research_question=req.research_question,
            domain=req.domain,
            total_candidates=len(records),
            returned_count=len(limited),
            gap_outcomes=gap_outcomes,
            warnings=list(dict.fromkeys(warnings)),
            hypotheses=limited,
        )
