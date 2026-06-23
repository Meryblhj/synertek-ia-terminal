"""Value object holding computed KPIs for a single vessel discharge.

``KPIResult`` is the output of the analytics pipeline — a deterministic,
immutable record of the key performance indicators derived from a
``VesselData`` instance.  It is consumed by both the presentation layer
(dashboards) and the AI layer (LLM prompt context).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class KPIResult:
    """Immutable set of discharge KPIs for one vessel.

    Attributes
    ----------
    vessel_name:
        Identifier matching the originating ``VesselData.vessel_name``.
    cargo_type:
        Commodity being discharged.
    total_tonnage:
        Gross metric tonnes declared on the bill of lading.
    avg_tonnage_per_day:
        Arithmetic mean of daily discharge rates (tonnes/day).
    max_tonnage_per_day:
        Peak single-day discharge volume (tonnes).
    min_tonnage_per_day:
        Lowest single-day discharge volume (tonnes).
    total_discharge_days:
        Count of calendar days from start to end of discharge.
    avg_truck_rollout:
        Mean number of trucks dispatched per discharge day.
    discharge_cadence:
        Overall throughput rate — ``total_tonnage / total_discharge_days``
        (tonnes/day).
    efficiency_ratio:
        Ratio of actual average throughput to the theoretical maximum
        daily capacity, clamped to the range ``[0.0, 1.0]``.
    """

    vessel_name: str
    cargo_type: str
    total_tonnage: float
    avg_tonnage_per_day: float
    max_tonnage_per_day: float
    min_tonnage_per_day: float
    total_discharge_days: int
    avg_truck_rollout: float
    discharge_cadence: float
    efficiency_ratio: float

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    @property
    def efficiency_percentage(self) -> float:
        """Return ``efficiency_ratio`` as a percentage (0–100)."""
        return round(self.efficiency_ratio * 100.0, 2)

    def __post_init__(self) -> None:
        """Validate value-object invariants."""
        if not 0.0 <= self.efficiency_ratio <= 1.0:
            raise ValueError(
                f"efficiency_ratio must be in [0.0, 1.0], got {self.efficiency_ratio}"
            )
        if self.total_discharge_days < 0:
            raise ValueError("total_discharge_days must be non-negative")
