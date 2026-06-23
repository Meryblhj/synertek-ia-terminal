"""Domain models — immutable value objects for vessel operations."""

from domain.models.kpi_result import KPIResult
from domain.models.vessel_data import VesselData

__all__: list[str] = ["KPIResult", "VesselData"]
