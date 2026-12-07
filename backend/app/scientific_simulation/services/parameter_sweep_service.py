from __future__ import annotations

import itertools
import math

from app.scientific_simulation.config import get_simulation_config
from app.scientific_simulation.exceptions import (
    InvalidSimulationRequestError,
    ResourceLimitExceededError,
)
from app.scientific_simulation.schemas.simulation_request import ParameterSweepAxis


class ParameterSweepService:
    """Validates and expands bounded single- and multi-parameter sweep grids."""

    def expand_axes(
        self,
        axes: list[ParameterSweepAxis],
        base_parameters: dict[str, float],
    ) -> list[tuple[str, dict[str, float]]]:
        if not axes:
            return [("baseline", dict(base_parameters))]

        cfg = get_simulation_config()
        axis_values: list[tuple[str, list[float]]] = []
        total_combinations = 1

        for ax in axes:
            vals = self._resolve_axis(ax)
            total_combinations *= len(vals)
            if total_combinations > cfg.max_sweep_combinations:
                raise ResourceLimitExceededError(
                    f"Parameter sweep requires {total_combinations} combinations, "
                    f"exceeding limit of {cfg.max_sweep_combinations}."
                )
            axis_values.append((ax.symbol, vals))

        keys = [item[0] for item in axis_values]
        value_lists = [item[1] for item in axis_values]
        scenarios: list[tuple[str, dict[str, float]]] = []

        for idx, combo in enumerate(itertools.product(*value_lists), start=1):
            params = dict(base_parameters)
            label_parts: list[str] = []
            for k, v in zip(keys, combo, strict=True):
                params[k] = v
                label_parts.append(f"{k}={v:.4g}")
            scenarios.append((f"sweep_{idx}: " + ", ".join(label_parts), params))

        return scenarios

    @staticmethod
    def _resolve_axis(ax: ParameterSweepAxis) -> list[float]:
        if ax.scale == "explicit":
            if not ax.values:
                raise InvalidSimulationRequestError(
                    f"Explicit sweep axis '{ax.symbol}' requires non-empty values."
                )
            return [float(v) for v in ax.values]

        if ax.start is None or ax.stop is None or ax.num_points is None:
            raise InvalidSimulationRequestError(
                f"Sweep axis '{ax.symbol}' requires start, stop, and num_points."
            )
        if ax.num_points < 1:
            raise InvalidSimulationRequestError("num_points must be >= 1.")
        if ax.num_points == 1:
            return [float(ax.start)]

        if ax.scale == "linear":
            step = (ax.stop - ax.start) / (ax.num_points - 1)
            return [float(ax.start + i * step) for i in range(ax.num_points)]

        # logarithmic
        if ax.start <= 0.0 or ax.stop <= 0.0:
            raise InvalidSimulationRequestError(
                f"Logarithmic sweep for '{ax.symbol}' requires strictly positive start and stop."
            )
        log_start = math.log10(ax.start)
        log_stop = math.log10(ax.stop)
        step = (log_stop - log_start) / (ax.num_points - 1)
        return [float(10.0 ** (log_start + i * step)) for i in range(ax.num_points)]
