from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.experiment_design.schemas.experiment import ExperimentDesignRecord
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.research_gaps.exceptions import GapNotFoundError
from app.research_gaps.repositories.gap_repository import GapRepository
from app.research_gaps.schemas.gap import ResearchGapCandidate
from app.scientific_criticism.exceptions import ReviewNotFoundError
from app.scientific_criticism.repositories.review_repository import ReviewRepository
from app.scientific_criticism.schemas.review import ScientificReviewRecord
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord
from app.scientific_reporting.schemas.request import GenerateReportRequest
from app.scientific_simulation.exceptions import SimulationNotFoundError
from app.scientific_simulation.repositories.simulation_repository import (
    SimulationRepository,
)
from app.scientific_simulation.schemas.simulation_result import SimulationJobRecord
from app.scientific_validation.exceptions import ValidationNotFoundError
from app.scientific_validation.repositories.validation_repository import (
    ValidationRepository,
)
from app.scientific_validation.schemas.validation import ValidationRunRecord


@dataclass(frozen=True)
class CollectedReportContext:
    gaps: tuple[ResearchGapCandidate, ...] = field(default_factory=tuple)
    hypotheses: tuple[HypothesisRecord, ...] = field(default_factory=tuple)
    math_analyses: tuple[ScientificAnalysisRecord, ...] = field(default_factory=tuple)
    experiments: tuple[ExperimentDesignRecord, ...] = field(default_factory=tuple)
    simulations: tuple[SimulationJobRecord, ...] = field(default_factory=tuple)
    reviews: tuple[ScientificReviewRecord, ...] = field(default_factory=tuple)
    validations: tuple[ValidationRunRecord, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    unavailable_modules: tuple[str, ...] = field(default_factory=tuple)


class ReportContextService:
    """Collects authorized source records across Modules 06-12 without fabricating missing data."""

    def __init__(
        self,
        gap_repo: GapRepository | None = None,
        hypothesis_repo: HypothesisRepository | None = None,
        analysis_repo: AnalysisRepository | None = None,
        experiment_repo: ExperimentRepository | None = None,
        simulation_repo: SimulationRepository | None = None,
        review_repo: ReviewRepository | None = None,
        validation_repo: ValidationRepository | None = None,
    ) -> None:
        self.gap_repo = gap_repo or GapRepository()
        self.hypothesis_repo = hypothesis_repo or HypothesisRepository()
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.experiment_repo = experiment_repo or ExperimentRepository()
        self.simulation_repo = simulation_repo or SimulationRepository()
        self.review_repo = review_repo or ReviewRepository()
        self.validation_repo = validation_repo or ValidationRepository()

    async def collect(
        self,
        db: AsyncSession,
        request: GenerateReportRequest,
        owner_id: str | None = None,
    ) -> CollectedReportContext:
        gaps: list[ResearchGapCandidate] = []
        hyps: list[HypothesisRecord] = []
        maths: list[ScientificAnalysisRecord] = []
        exps: list[ExperimentDesignRecord] = []
        sims: list[SimulationJobRecord] = []
        revs: list[ScientificReviewRecord] = []
        vals: list[ValidationRunRecord] = []
        warnings: list[str] = []
        unavailable: list[str] = []

        for gid in request.gap_ids:
            try:
                gaps.append(await self.gap_repo.get_gap(db, gid))
            except GapNotFoundError as exc:
                warnings.append(f"Research gap '{gid}' unavailable: {exc}")
                unavailable.append("research_gaps")

        for hid in request.hypothesis_ids:
            try:
                hyps.append(await self.hypothesis_repo.get_hypothesis(db, hid))
            except HypothesisNotFoundError as exc:
                warnings.append(f"Hypothesis '{hid}' unavailable: {exc}")
                unavailable.append("hypothesis_generation")

        for aid in request.mathematical_analysis_ids:
            try:
                maths.append(await self.analysis_repo.get_analysis(db, aid))
            except AnalysisNotFoundError as exc:
                warnings.append(f"Mathematical analysis '{aid}' unavailable: {exc}")
                unavailable.append("scientific_reasoning")

        for eid in request.experiment_design_ids:
            try:
                exps.append(await self.experiment_repo.get_design(db, eid))
            except ExperimentDesignNotFoundError as exc:
                warnings.append(f"Experiment design '{eid}' unavailable: {exc}")
                unavailable.append("experiment_design")

        for sid in request.simulation_ids:
            try:
                sims.append(await self.simulation_repo.get_job(db, sid, owner_id=owner_id))
            except SimulationNotFoundError as exc:
                warnings.append(f"Simulation '{sid}' unavailable: {exc}")
                unavailable.append("scientific_simulation")

        for rid in request.review_ids:
            try:
                revs.append(await self.review_repo.get_review(db, rid, owner_id=owner_id))
            except ReviewNotFoundError as exc:
                warnings.append(f"Scientific review '{rid}' unavailable: {exc}")
                unavailable.append("scientific_criticism")

        for vid in request.validation_ids:
            try:
                vals.append(await self.validation_repo.get_run(db, vid, owner_id=owner_id))
            except ValidationNotFoundError as exc:
                warnings.append(f"Scientific validation '{vid}' unavailable: {exc}")
                unavailable.append("scientific_validation")

        return CollectedReportContext(
            gaps=tuple(gaps),
            hypotheses=tuple(hyps),
            math_analyses=tuple(maths),
            experiments=tuple(exps),
            simulations=tuple(sims),
            reviews=tuple(revs),
            validations=tuple(vals),
            warnings=tuple(warnings),
            unavailable_modules=tuple(sorted(set(unavailable))),
        )
