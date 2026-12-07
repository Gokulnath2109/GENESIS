import asyncio
import hashlib
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.entities import ResearchDocumentModel
from app.document_intelligence.services.document_intelligence_service import (
    DocumentIntelligenceService,
    get_document_intelligence_service,
)
from app.knowledge_graph.services.contradiction_candidates import (
    ContradictionCandidateService,
)
from app.knowledge_graph.storage import get_graph_store
from app.knowledge_graph.storage.base import GraphStore
from app.literature.schemas import LiteratureSearchRequest
from app.literature.search_service import (
    LiteratureSearchService,
    get_literature_search_service,
)
from app.research_gaps.analyzers import (
    BaseGapAnalyzer,
    ContradictionGapAnalyzer,
    EvidenceGapAnalyzer,
    ExplicitGapAnalyzer,
    MethodologicalGapAnalyzer,
    PopulationContextGapAnalyzer,
    RawGapCandidate,
    TemporalGapAnalyzer,
    ThematicGapAnalyzer,
)
from app.research_gaps.config import get_gap_config
from app.research_gaps.repositories.gap_repository import GapRepository
from app.research_gaps.schemas.gap import (
    AnalysisCorpusContext,
    ResearchGapCandidate,
)
from app.research_gaps.schemas.request import DiscoverGapsRequest
from app.research_gaps.schemas.response import DiscoverGapsResponse
from app.research_gaps.services.evidence_analysis_service import EvidenceAnalysisService
from app.research_gaps.services.gap_scoring_service import GapScoringService
from app.research_gaps.services.gap_validation_service import GapValidationService
from app.research_gaps.services.research_opportunity_service import (
    ResearchOpportunityService,
)

logger = get_logger("research_gaps.discovery")


class GapDiscoveryService:
    """Coordinates multi-source evidence gathering, gap analysis, scoring, validation, and persistence."""

    def __init__(
        self,
        *,
        literature_service: LiteratureSearchService | None = None,
        document_service: DocumentIntelligenceService | None = None,
        graph_store: GraphStore | None = None,
        repository: GapRepository | None = None,
        analyzers: list[BaseGapAnalyzer] | None = None,
    ) -> None:
        self.literature_service = literature_service or get_literature_search_service()
        self.document_service = document_service or get_document_intelligence_service()
        self.graph_store = graph_store or get_graph_store()
        self.repository = repository or GapRepository()
        self.evidence_service = EvidenceAnalysisService()
        self.scoring_service = GapScoringService(self.evidence_service)
        self.validation_service = GapValidationService(self.evidence_service)
        self.opportunity_service = ResearchOpportunityService()
        self.analyzers: list[BaseGapAnalyzer] = analyzers or [
            ExplicitGapAnalyzer(),
            ThematicGapAnalyzer(),
            MethodologicalGapAnalyzer(),
            TemporalGapAnalyzer(),
            ContradictionGapAnalyzer(),
            PopulationContextGapAnalyzer(),
            EvidenceGapAnalyzer(),
        ]

    async def build_corpus_context(
        self,
        db: AsyncSession | None,
        req: DiscoverGapsRequest,
        *,
        fetch_literature: bool = False,
    ) -> AnalysisCorpusContext:
        warnings: list[str] = []
        papers: list[dict[str, Any]] = []
        extractions: list[dict[str, Any]] = []
        entities: list[dict[str, Any]] = []
        assertions: list[dict[str, Any]] = []
        contradictions: list[dict[str, Any]] = []

        # 1. Optional Module 03 Literature retrieval (never silently fails)
        if fetch_literature or req.paper_ids:
            try:
                lit_res = await self.literature_service.search(
                    LiteratureSearchRequest(
                        query=req.research_question,
                        keywords=req.keywords,
                        domain=req.domain,
                        year_from=req.year_from,
                        year_to=req.year_to,
                        max_results=20,
                    )
                )
                papers = [p.model_dump(mode="json") for p in lit_res.papers]
                if lit_res.failed_providers:
                    warnings.append(
                        f"Partial literature failure from providers: {', '.join(lit_res.failed_providers)}."
                    )
            except Exception as exc:
                logger.warning("Literature retrieval unavailable during gap discovery: %s", exc)
                warnings.append(f"Literature retrieval unavailable: {exc}")

        # 2. Module 04 Document extractions
        if db is not None:
            doc_ids = list(req.document_ids)
            if not doc_ids and req.research_id:
                rows = (
                    await db.scalars(
                        select(ResearchDocumentModel).where(
                            ResearchDocumentModel.project_id == req.research_id,
                            ResearchDocumentModel.status == "processed",
                        )
                    )
                ).all()
                doc_ids = [r.id for r in rows]

            for did in doc_ids:
                try:
                    ext = await self.document_service.get_extraction_result(db, did)
                    extractions.append(ext.model_dump(mode="json"))
                except Exception as exc:
                    warnings.append(f"Document '{did}' extraction unavailable: {exc}")

        # 3. Module 05 Knowledge Graph (via GraphStore abstraction)
        try:
            kg_entities, kg_assertions = await self.graph_store.get_subgraph(
                research_id=req.research_id, max_hops=2, max_nodes=200
            )
            entities = [e.model_dump(mode="json") for e in kg_entities]
            assertions = [a.model_dump(mode="json") for a in kg_assertions]
            contra_objs = await ContradictionCandidateService(self.graph_store).find_candidates(
                research_id=req.research_id
            )
            contradictions = [c.model_dump(mode="json") for c in contra_objs]
        except Exception as exc:
            logger.warning("Knowledge graph unavailable during gap discovery: %s", exc)
            warnings.append(f"Knowledge graph unavailable ({exc}); graph-based gap analysis skipped.")

        if not papers and not extractions and not entities:
            warnings.append(
                "Corpus contains no papers, processed documents, or graph entities for this scope."
            )

        return AnalysisCorpusContext(
            research_id=req.research_id,
            research_question=req.research_question,
            domain=req.domain,
            keywords=req.keywords,
            papers=papers,
            extractions=extractions,
            entities=entities,
            assertions=assertions,
            contradictions=contradictions,
            warnings=warnings,
        )

    async def discover(
        self,
        db: AsyncSession | None,
        req: DiscoverGapsRequest,
        *,
        owner_id: str | None = None,
        fetch_literature: bool = False,
        persist: bool = True,
    ) -> DiscoverGapsResponse:
        cfg = get_gap_config()
        context = await self.build_corpus_context(db, req, fetch_literature=fetch_literature)
        return await self.discover_from_context(
            db,
            req=req,
            context=context,
            owner_id=owner_id,
            persist=persist,
            max_concurrent=cfg.max_concurrent_analyzers,
        )

    async def discover_from_context(
        self,
        db: AsyncSession | None,
        *,
        req: DiscoverGapsRequest,
        context: AnalysisCorpusContext,
        owner_id: str | None = None,
        persist: bool = True,
        max_concurrent: int = 4,
    ) -> DiscoverGapsResponse:
        sem = asyncio.Semaphore(max_concurrent)
        selected_analyzers = [
            a
            for a in self.analyzers
            if not req.categories or any(cat in req.categories for cat in a.supported_categories)
        ]

        async def _run_one(analyzer: BaseGapAnalyzer) -> tuple[list[RawGapCandidate], str | None]:
            try:
                async with sem:
                    return await analyzer.analyze(context), None
            except Exception as exc:
                logger.warning("Analyzer '%s' failed: %s", analyzer.analyzer_name, exc)
                return [], f"Analyzer '{analyzer.analyzer_name}' failed: {exc}"

        outcomes = await asyncio.gather(*(_run_one(a) for a in selected_analyzers))
        raw_candidates: list[RawGapCandidate] = []
        warnings = list(context.warnings)
        for cands, err in outcomes:
            raw_candidates.extend(cands)
            if err:
                warnings.append(err)

        # Deduplicate raw candidates by (category, normalized title)
        deduped_raw: dict[tuple[str, str], RawGapCandidate] = {}
        for rc in raw_candidates:
            if req.categories and rc.category not in req.categories:
                continue
            key = (rc.category.value, rc.title.strip().lower())
            if key not in deduped_raw:
                deduped_raw[key] = rc

        scored_gaps: list[ResearchGapCandidate] = []
        for rc in deduped_raw.values():
            sup = self.evidence_service.deduplicate_evidence(rc.supporting_evidence)
            con = self.evidence_service.deduplicate_evidence(rc.contradictory_evidence)
            (
                conf_score,
                conf_level,
                imp_score,
                nov_est,
                cov_est,
                breakdown,
                score_warnings,
            ) = self.scoring_service.score(rc, context)

            if conf_score < req.min_confidence:
                continue

            seed = f"{req.research_id or 'global'}|{rc.category.value}|{rc.title.lower()}"
            gap_id = "gap-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]

            candidate = ResearchGapCandidate(
                gap_id=gap_id,
                research_id=req.research_id,
                title=rc.title,
                description=rc.description,
                category=rc.category,
                domain=req.domain,
                scientific_concepts=rc.scientific_concepts,
                entity_ids=rc.entity_ids,
                paper_ids=rc.paper_ids,
                document_ids=rc.document_ids,
                supporting_evidence=sup,
                contradictory_evidence=con,
                detection_method=rc.detection_method,
                detection_rationale=rc.detection_rationale,
                is_explicit=rc.is_explicit,
                confidence_score=conf_score,
                confidence_level=conf_level,
                importance_score=imp_score,
                novelty_estimate=nov_est,
                evidence_coverage_estimate=cov_est,
                score_breakdown=breakdown,
                warnings=score_warnings,
            )
            validated = self.validation_service.initial_validate(candidate)
            opps = self.opportunity_service.generate_for_gap(validated)
            scored_gaps.append(validated.model_copy(update={"opportunities": opps}))

        scored_gaps.sort(
            key=lambda g: (g.importance_score, g.confidence_score),
            reverse=True,
        )
        limited = scored_gaps[: req.max_results]

        if persist and db is not None and limited:
            limited = await self.repository.upsert_gaps(db, limited, owner_id=owner_id)

        return DiscoverGapsResponse(
            research_id=req.research_id,
            research_question=req.research_question,
            domain=req.domain,
            total_candidates=len(scored_gaps),
            returned_count=len(limited),
            warnings=list(dict.fromkeys(warnings)),
            gaps=limited,
        )
