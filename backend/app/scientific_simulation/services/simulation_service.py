from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import mpmath
import sympy as sp
from sqlalchemy.ext.asyncio import AsyncSession

from app.experiment_design.repositories.experiment_repository import ExperimentRepository
from app.scientific_reasoning.engines.sensitivity_engine import SensitivityEngine
from app.scientific_reasoning.repositories.analysis_repository import AnalysisRepository
from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    InvalidSimulationRequestError,
    SimulationModelNotFoundError,
    SimulationTimeoutError,
    UnsupportedModelCategoryError,
)
from app.scientific_simulation.schemas.model import (
    ModelCategory,
    ModelEquationSpec,
    ModelProvenance,
    SimulationModelSpec,
    SimulationParameter,
)
from app.scientific_simulation.schemas.simulation_request import (
    CreateSimulationRequest,
    ParameterSweepRequest,
)
from app.scientific_simulation.schemas.simulation_result import (
    DownstreamSimulationPayload,
    ReproducibilityMetadata,
    SimulationJobRecord,
    SimulationRunRecord,
    SimulationStatus,
)
from app.scientific_simulation.services.parameter_sweep_service import (
    ParameterSweepService,
)
from app.scientific_simulation.services.verification_and_validation_service import (
    NumericalVerificationService,
)
from app.scientific_simulation.solvers import (
    AlgebraicSolver,
    DiscreteSolver,
    ODESolver,
    StochasticSolver,
)


class SimulationService:
    """Orchestrates model resolution, validation, bounded solver execution, verification, and handoff."""

    def __init__(
        self,
        analysis_repo: AnalysisRepository | None = None,
        experiment_repo: ExperimentRepository | None = None,
    ) -> None:
        self.analysis_repo = analysis_repo or AnalysisRepository()
        self.experiment_repo = experiment_repo or ExperimentRepository()
        self.sweep_service = ParameterSweepService()
        self.verification_service = NumericalVerificationService()
        self.sensitivity_engine = SensitivityEngine()

    async def resolve_model(
        self,
        request: CreateSimulationRequest,
        db: AsyncSession | None = None,
        model_loader: Any = None,
    ) -> SimulationModelSpec:
        if request.model_spec is not None:
            return request.model_spec

        if request.model_id and model_loader is not None:
            loaded = await model_loader(request.model_id)
            if loaded is None:
                raise SimulationModelNotFoundError(
                    f"Simulation model '{request.model_id}' was not found."
                )
            return loaded

        if request.mathematical_analysis_id and db is not None:
            analysis = await self.analysis_repo.get_analysis(db, request.mathematical_analysis_id)
            if not analysis.equations:
                raise InvalidSimulationRequestError(
                    "Referenced Module 08 analysis has no equations to simulate."
                )
            eq_specs: list[ModelEquationSpec] = []
            for eq in analysis.equations:
                if "=" in eq.expression:
                    lhs, rhs = eq.expression.split("=", 1)
                    eq_specs.append(
                        ModelEquationSpec(target=lhs.strip(), expression=rhs.strip(), description=eq.description)
                    )
                else:
                    eq_specs.append(
                        ModelEquationSpec(target=eq.name, expression=eq.expression, description=eq.description)
                    )
            params = [
                SimulationParameter(
                    symbol=v.symbol,
                    name=v.name,
                    value=v.value,
                    unit=v.unit,
                    uncertainty=v.uncertainty,
                    source="module_08_analysis",
                )
                for v in analysis.variables
                if v.value is not None
            ]
            return SimulationModelSpec(
                model_id=f"mod_{uuid.uuid4().hex[:10]}",
                name=f"Model from analysis {analysis.analysis_id}",
                category=ModelCategory.ALGEBRAIC_MODEL,
                equations=eq_specs,
                parameters=params,
                assumptions=[a.description for a in analysis.assumptions],
                provenance=ModelProvenance.MATHEMATICALLY_DERIVED,
                source_analysis_id=analysis.analysis_id,
                hypothesis_id=analysis.hypothesis_id,
            )

        if request.experiment_design_id and db is not None:
            exp = await self.experiment_repo.get_design(db, request.experiment_design_id)
            eq_list = exp.downstream.simulation_spec.get("solver_requirements", {}).get("equations", [])
            if not eq_list:
                raise InvalidSimulationRequestError(
                    "Referenced Module 09 experiment design does not contain executable equations."
                )
            eq_specs = []
            for idx, expr_str in enumerate(eq_list, start=1):
                if "=" in expr_str:
                    lhs, rhs = expr_str.split("=", 1)
                    eq_specs.append(ModelEquationSpec(target=lhs.strip(), expression=rhs.strip()))
                else:
                    eq_specs.append(ModelEquationSpec(target=f"y_{idx}", expression=expr_str))
            return SimulationModelSpec(
                model_id=f"mod_{uuid.uuid4().hex[:10]}",
                name=f"Model from experiment {exp.design_id}",
                category=ModelCategory.PARAMETERIZED_MODEL,
                equations=eq_specs,
                hypothesis_id=exp.hypothesis_id,
                experiment_design_id=exp.design_id,
                provenance=ModelProvenance.HYPOTHESIS_DERIVED,
            )

        raise InvalidSimulationRequestError(
            "Provide model_spec, model_id, mathematical_analysis_id, or experiment_design_id."
        )

    async def execute_simulation(
        self,
        request: CreateSimulationRequest,
        db: AsyncSession | None = None,
        model_loader: Any = None,
    ) -> SimulationJobRecord:
        model = await self.resolve_model(request, db=db, model_loader=model_loader)
        if model.category == ModelCategory.PARTIAL_DIFFERENTIAL_EQUATION:
            raise UnsupportedModelCategoryError(
                "Partial differential equation (PDE) solvers are not implemented in Module 10."
            )

        base_params: dict[str, float] = {
            p.symbol: p.value for p in model.parameters if p.value is not None
        }
        base_params.update(request.parameter_overrides)
        ics = list(request.initial_conditions or model.initial_conditions)
        if request.boundary_conditions:
            model = model.model_copy(update={"boundary_conditions": request.boundary_conditions})

        dim_notes = self.verification_service.check_dimensions(model)
        scenarios = self.sweep_service.expand_axes(request.sweep_axes, base_params)

        cfg = get_simulation_config()

        def _run_all_sync() -> list[SimulationRunRecord]:
            results: list[SimulationRunRecord] = []
            for label, params in scenarios:
                if request.solver_config.method == "monte_carlo" or request.distributions:
                    run = StochasticSolver().solve(
                        model,
                        params,
                        ics,
                        request.solver_config,
                        request.distributions,
                        scenario_label=label,
                    )
                elif model.category == ModelCategory.ORDINARY_DIFFERENTIAL_EQUATION:
                    run = ODESolver().solve(
                        model, params, ics, request.solver_config, scenario_label=label
                    )
                elif model.category == ModelCategory.DISCRETE_TIME_MODEL:
                    run = DiscreteSolver().solve(
                        model, params, ics, request.solver_config, scenario_label=label
                    )
                else:
                    run = AlgebraicSolver().solve(
                        model, params, request.solver_config, scenario_label=label
                    )
                results.append(run)
            return results

        try:
            runs = await asyncio.wait_for(
                asyncio.to_thread(_run_all_sync),
                timeout=cfg.timeout_seconds,
            )
        except TimeoutError as exc:
            raise SimulationTimeoutError(
                f"Simulation execution exceeded timeout of {cfg.timeout_seconds}s."
            ) from exc

        validation_report = self.verification_service.verify_and_validate(
            model=model,
            runs=runs,
            initial_conditions=ics,
            solver_config=request.solver_config,
            run_convergence_check=request.run_convergence_check,
            experimental_observations=request.experimental_observations,
            dim_notes=dim_notes,
        )

        sensitivity_summary: dict[str, Any] | None = None
        if (
            request.run_sensitivity_check
            and model.category in (ModelCategory.ALGEBRAIC_MODEL, ModelCategory.PARAMETERIZED_MODEL)
            and model.equations
        ):
            try:
                sens = self.sensitivity_engine.analyze(
                    model.equations[-1].expression,
                    nominal_values=base_params,
                )
                sensitivity_summary = sens.model_dump(mode="json")
            except Exception:
                sensitivity_summary = None

        completed_count = sum(1 for r in runs if r.status == SimulationStatus.COMPLETED)
        failed_count = sum(1 for r in runs if r.status == SimulationStatus.FAILED)
        if completed_count == len(runs):
            job_status = SimulationStatus.COMPLETED
        elif completed_count > 0:
            job_status = SimulationStatus.PARTIALLY_COMPLETED
        else:
            job_status = SimulationStatus.FAILED

        sim_id = f"sim_{uuid.uuid4().hex[:12]}"
        storage_ref = self._persist_large_series_if_needed(sim_id, runs, cfg.storage_dir)

        unit_map = {p.symbol: p.unit for p in model.parameters if p.unit}
        for eq in model.equations:
            if eq.unit:
                unit_map[eq.target] = eq.unit

        model_hash = hashlib.sha256(
            json.dumps([e.model_dump(mode="json") for e in model.equations], sort_keys=True).encode("utf-8")
        ).hexdigest()[:16]

        repro = ReproducibilityMetadata(
            model_id=model.model_id,
            model_hash=model_hash,
            model_version=model.version,
            solver_method=request.solver_config.method,
            solver_config=request.solver_config.model_dump(mode="json"),
            parameters=base_params,
            units=unit_map,
            initial_conditions={ic.state_variable: ic.initial_value for ic in ics},
            random_seed=request.solver_config.random_seed,
            software_versions={
                "python": sys.version.split()[0],
                "sympy": sp.__version__,
                "mpmath": mpmath.__version__,
            },
        )

        downstream = DownstreamSimulationPayload(
            critique_context={
                "simulation_id": sim_id,
                "assumptions": model.assumptions,
                "solver_method": request.solver_config.method,
                "validation_status": validation_report.validation_status.value,
                "limitations": validation_report.limitations,
            },
            validation_payload={
                "simulation_id": sim_id,
                "is_simulated": True,
                "model_hash": model_hash,
                "validation_report": validation_report.model_dump(mode="json"),
                "final_outputs": runs[0].scalar_outputs if runs else {},
            },
            reporting_summary={
                "simulation_id": sim_id,
                "model_name": model.name,
                "category": model.category.value,
                "is_simulated": True,
                "runs_completed": completed_count,
                "summaries": [s.model_dump(mode="json") for s in (runs[0].summaries if runs else [])],
            },
        )

        return SimulationJobRecord(
            simulation_id=sim_id,
            model_id=model.model_id,
            model_name=model.name,
            category=model.category,
            hypothesis_id=request.hypothesis_id or model.hypothesis_id,
            mathematical_analysis_id=request.mathematical_analysis_id or model.source_analysis_id,
            experiment_design_id=request.experiment_design_id or model.experiment_design_id,
            research_id=request.research_id,
            status=job_status,
            progress_completed_runs=completed_count,
            progress_failed_runs=failed_count,
            total_planned_runs=len(runs),
            model_snapshot=model,
            runs=runs,
            validation_report=validation_report,
            sensitivity_summary=sensitivity_summary,
            reproducibility=repro,
            downstream=downstream,
            storage_ref=storage_ref,
            completed_at=datetime.now(UTC),
        )

    async def execute_sweep(
        self,
        request: ParameterSweepRequest,
        db: AsyncSession | None = None,
        model_loader: Any = None,
    ) -> SimulationJobRecord:
        sim_req = CreateSimulationRequest(
            model_id=request.model_id,
            model_spec=request.model_spec,
            parameter_overrides=request.parameter_overrides,
            initial_conditions=request.initial_conditions,
            solver_config=request.solver_config,
            sweep_axes=request.axes,
        )
        return await self.execute_simulation(sim_req, db=db, model_loader=model_loader)

    @staticmethod
    def _persist_large_series_if_needed(
        sim_id: str,
        runs: list[SimulationRunRecord],
        storage_dir: str,
    ) -> str | None:
        total_points = sum(len(r.coordinates) for r in runs)
        if total_points <= 200:
            return None
        out_dir = Path(storage_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        # Generated identifier only; never expose or accept arbitrary user paths
        file_name = f"{sim_id}.json"
        payload = [r.model_dump(mode="json") for r in runs]
        (out_dir / file_name).write_text(json.dumps(payload), encoding="utf-8")
        return file_name
