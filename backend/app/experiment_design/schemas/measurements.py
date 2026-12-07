from typing import Literal

from pydantic import Field

from app.schemas.api import CamelModel


class MeasurementSpec(CamelModel):
    measurement_id: str
    outcome_variable: str
    description: str
    unit: str | None = None
    method: str | None = None
    instrument_category: str | None = None
    sampling_schedule: str | None = None
    precision: str | None = None
    data_type: Literal["float", "int", "categorical", "boolean", "time_series", "unknown"] = "unknown"
    quality_controls: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    provenance: str = "hypothesis_variable"
