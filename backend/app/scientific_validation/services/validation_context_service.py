from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.experiment_design.exceptions import ExperimentDesignNotFoundError
from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.experiment_design.schemas.experiment import ExperimentDesignRecord
from app.hypothesis_generation.exceptions import HypothesisNotFoundError
from app.hypothesis_generation.repositories.hypothesis_repository import HypothesisRepository
from app.hypothesis_generation.schemas.hypothesis import HypothesisRecord
from app.scientific_criticism.exceptions import ReviewNotFoundError
from app.scientific_criticism.repositories.review_repository import ReviewRepository
from app.scientific_criticism.schemas.review import ScientificReviewRecord
from app.scientific_reasoning.exceptions import AnalysisNotFoundError
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_reasoning.schemas.analysis import ScientificAnalysisRecord
from app.scientific_simulation.exceptions import SimulationNotFoundError
from app.scientific_simulation.repositories.simulation_repository import (
    SimulationRepository,
)
from app.scientific_simulation.schemas.simulation_result import SimulationJobRecord
from app.scientific_validation.exceptions import ValidationTargetNotFoundError
from app.scientific_validation.schemas.enums import ValidationTargetType
from app.scientific_validation.schemas.validation import ValidationRunRecord
from app.scientific_validation.validators.base import ValidationContext


class ValidationContextService:
    """Assembles immutable ValidationContext from Modules 07-11."""

    def __init__(
        self,
        hypothesis_repo: HypothesisRepository | None = None,
        analysis_repo: AnalysisRepository | None = None,
        experiment_repo: ExperimentRepository | None = None,
        simulation_repo: SimulationRepository | None = None,
        review_repo: ReviewRepository | None = None,
    ) -> None:
        self.hypothesis_repo = hypothesis_repo or HypothesisRepository()
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.experiment_repo = experiment_repo or ExperimentRepository()
        self.simulation_repo = simulation_repo or SimulationRepository()
        self.review_repo = review_repo or ReviewRepository()

    async def build_context(
        self,
        db: AsyncSession,
        run: ValidationRunRecord,
        owner_id: str | None = None,
    ) -> ValidationContext:
        hyps: list[HypothesisRecord] = []
        analyses: list[ScientificAnalysisRecord] = []
        exps: list[ExperimentDesignRecord] = []
        sims: list[SimulationJobRecord] = []
        revs: list[ScientificReviewRecord] = []
        warnings: list[str] = []

        hyp_ids = list(run.hypothesis_ids)
        if run.target_type == ValidationTargetType.HYPOTHESIS and run.target_id not in hyp_ids:
            hyp_ids.insert(0, run.target_id)

        math_ids = list(run.mathematical_analysis_ids)
        if run.target_type == ValidationTargetType.MATHEMATICAL_MODEL and run.target_id not in math_ids:
            math_ids.insert(0, run.target_id)

        exp_ids = list(run.experiment_design_ids)
        if run.target_type == ValidationTargetType.EXPERIMENT_DESIGN and run.target_id not in exp_ids:
            exp_ids.insert(0, run.target_id)

        sim_ids = list(run.simulation_ids)
        if run.target_type == ValidationTargetType.SIMULATION and run.target_id not in sim_ids:
            sim_ids.insert(0, run.target_id)

        for hid in hyp_ids:
            try:
                hyps.append(await self.hypothesis_repo.get_hypothesis(db, hid))
            except HypothesisNotFoundError as exc:
                if run.target_type == ValidationTargetType.HYPOTHESIS and hid == run.target_id:
                    raise ValidationTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Hypothesis '{hid}' unavailable: {exc}")

        for aid in math_ids:
            try:
                analyses.append(await self.analysis_repo.get_analysis(db, aid))
            except AnalysisNotFoundError as exc:
                if run.target_type == ValidationTargetType.MATHEMATICAL_MODEL and aid == run.target_id:
                    raise ValidationTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Math analysis '{aid}' unavailable: {exc}")

        for eid in exp_ids:
            try:
                exps.append(await self.experiment_repo.get_design(db, eid))
            except ExperimentDesignNotFoundError as exc:
                if run.target_type == ValidationTargetType.EXPERIMENT_DESIGN and eid == run.target_id:
                    raise ValidationTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Experiment '{eid}' unavailable: {exc}")

        for sid in sim_ids:
            try:
                sims.append(await self.simulation_repo.get_job(db, sid, owner_id=owner_id))
            except SimulationNotFoundError as exc:
                if run.target_type == ValidationTargetType.SIMULATION and sid == run.target_id:
                    raise ValidationTargetNotFoundError(str(exc)) from exc
                warnings.append(f"Simulation '{sid}' unavailable: {exc}")

        for rid in run.review_ids:
            try:
                revs.append(await self.review_repo.get_review(db, rid, owner_id=owner_id))
            except ReviewNotFoundError as exc:
                warnings.append(f"Module 11 review '{rid}' unavailable: {exc}")

        return ValidationContext(
            validation_id=run.validation_id,
            target_type=run.target_type,
            target_id=run.target_id,
            scope=run.scope,
            claims=tuple(run.claims),
            hypotheses=tuple(hyps),
            math_analyses=tuple(analyses),
            experiments=tuple(exps),
            simulations=tuple(sims),
            reviews=tuple(revs),
            statistical_inputs=tuple(run.statistical_inputs),
            experimental_observations=run.experimental_observations,
            context_warnings=tuple(warnings),
        )
