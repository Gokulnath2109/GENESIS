from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.experiment_design.schemas.experiment import ExperimentDesignRecord
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_criticism.exceptions import ReviewTargetNotFoundError
from app.scientific_criticism.reviewers.base import ReviewContext
from app.scientific_criticism.schemas.enums import ReviewTargetType
from app.scientific_criticism.schemas.review import ScientificReviewRecord
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord
from app.scientific_simulation.exceptions import SimulationNotFoundError
from app.scientific_simulation.repositories.simulation_repository import (
    SimulationRepository,
)
from app.scientific_simulation.schemas.simulation_result import SimulationJobRecord


class ReviewContextService:
    """Assembles immutable ReviewContext from Modules 07-10 without fabricating missing records."""

    def __init__(
        self,
        hypothesis_repo: HypothesisRepository | None = None,
        analysis_repo: AnalysisRepository | None = None,
        experiment_repo: ExperimentRepository | None = None,
        simulation_repo: SimulationRepository | None = None,
    ) -> None:
        self.hypothesis_repo = hypothesis_repo or HypothesisRepository()
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.experiment_repo = experiment_repo or ExperimentRepository()
        self.simulation_repo = simulation_repo or SimulationRepository()

    async def build_context(
        self,
        db: AsyncSession,
        review: ScientificReviewRecord,
        owner_id: str | None = None,
    ) -> ReviewContext:
        hyps: list[HypothesisRecord] = []
        analyses: list[ScientificAnalysisRecord] = []
        exps: list[ExperimentDesignRecord] = []
        sims: list[SimulationJobRecord] = []
        warnings: list[str] = []

        hyp_ids = list(review.hypothesis_ids)
        if review.target_type == ReviewTargetType.HYPOTHESIS and review.target_id not in hyp_ids:
            hyp_ids.insert(0, review.target_id)

        math_ids = list(review.mathematical_analysis_ids)
        if review.target_type == ReviewTargetType.MATHEMATICAL_MODEL and review.target_id not in math_ids:
            math_ids.insert(0, review.target_id)

        exp_ids = list(review.experiment_design_ids)
        if review.target_type == ReviewTargetType.EXPERIMENT_DESIGN and review.target_id not in exp_ids:
            exp_ids.insert(0, review.target_id)

        sim_ids = list(review.simulation_ids)
        if review.target_type == ReviewTargetType.SIMULATION and review.target_id not in sim_ids:
            sim_ids.insert(0, review.target_id)

        for hid in hyp_ids:
            try:
                hyps.append(await self.hypothesis_repo.get_hypothesis(db, hid))
            except HypothesisNotFoundError as exc:
                if review.target_type == ReviewTargetType.HYPOTHESIS and hid == review.target_id:
                    raise ReviewTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Secondary hypothesis '{hid}' unavailable: {exc}")

        for aid in math_ids:
            try:
                analyses.append(await self.analysis_repo.get_analysis(db, aid))
            except AnalysisNotFoundError as exc:
                if review.target_type == ReviewTargetType.MATHEMATICAL_MODEL and aid == review.target_id:
                    raise ReviewTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Secondary analysis '{aid}' unavailable: {exc}")

        for eid in exp_ids:
            try:
                exps.append(await self.experiment_repo.get_design(db, eid))
            except ExperimentDesignNotFoundError as exc:
                if review.target_type == ReviewTargetType.EXPERIMENT_DESIGN and eid == review.target_id:
                    raise ReviewTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Secondary experiment '{eid}' unavailable: {exc}")

        for sid in sim_ids:
            try:
                sims.append(await self.simulation_repo.get_job(db, sid, owner_id=owner_id))
            except SimulationNotFoundError as exc:
                if review.target_type == ReviewTargetType.SIMULATION and sid == review.target_id:
                    raise ReviewTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Secondary simulation '{sid}' unavailable: {exc}")

        if not (hyps or analyses or exps or sims):
            raise ReviewTargetNotFoundError(
                f"No reviewable records found for target '{review.target_id}' ({review.target_type.value})."
            )

        return ReviewContext(
            target_type=review.target_type,
            target_id=review.target_id,
            domain=review.domain,
            hypotheses=tuple(hyps),
            math_analyses=tuple(analyses),
            experiments=tuple(exps),
            simulations=tuple(sims),
            context_warnings=tuple(warnings),
        )
