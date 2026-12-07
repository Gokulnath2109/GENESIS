from __future__ import annotations

from app.scientific_simulation.exceptions import IncompatibleSimulationComparisonError
from app.scientific_simulation.schemas.simulation_result import (
    CompareSimulationsResponse,
    SimulationComparisonEntry,
    SimulationJobRecord,
)


class SimulationComparisonService:
    """Compares compatible simulation jobs while rejecting incompatible units/outputs."""

    def compare(self, jobs: list[SimulationJobRecord]) -> CompareSimulationsResponse:
        if len(jobs) < 2:
            raise IncompatibleSimulationComparisonError(
                "At least two simulations are required for comparison."
            )

        ref = jobs[0]
        ref_vars = {
            k for r in ref.runs for k in r.scalar_outputs.keys()
        }
        ref_units = ref.reproducibility.units

        entries: list[SimulationComparisonEntry] = []
        for job in jobs:
            job_vars = {k for r in job.runs for k in r.scalar_outputs.keys()}
            if ref_vars and job_vars and not (ref_vars & job_vars):
                raise IncompatibleSimulationComparisonError(
                    f"Simulation '{job.simulation_id}' has no overlapping output variables with '{ref.simulation_id}'."
                )
            for v in ref_vars & job_vars:
                if v in ref_units and v in job.reproducibility.units and ref_units[v] != job.reproducibility.units[v]:
                    raise IncompatibleSimulationComparisonError(
                        f"Incompatible units for '{v}': '{ref_units[v]}' vs '{job.reproducibility.units[v]}'."
                    )
            final_outs = job.runs[0].scalar_outputs if job.runs else {}
            entries.append(
                SimulationComparisonEntry(
                    simulation_id=job.simulation_id,
                    model_name=job.model_name,
                    solver_method=job.reproducibility.solver_method,
                    final_outputs=final_outs,
                    validation_status=job.validation_report.validation_status.value,
                )
            )

        diffs: dict[str, float] = {}
        if len(entries) >= 2:
            first = entries[0].final_outputs
            second = entries[1].final_outputs
            for k in sorted(set(first.keys()) & set(second.keys())):
                diffs[k] = second[k] - first[k]

        return CompareSimulationsResponse(
            comparable=True,
            entries=entries,
            output_differences=diffs,
            warnings=[
                "Differences reflect model predictions under their respective configurations, not experimental measurements."
            ],
        )
