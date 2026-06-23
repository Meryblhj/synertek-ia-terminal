"""Value object representing raw operational data for a single vessel discharge.

A ``VesselData`` instance captures everything the terminal records about
one vessel visit — from identification and cargo metadata through to the
granular daily discharge and logistics figures that feed KPI calculations.
"""

from __future__ import annotations

from datetime import date
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class VesselData:
    """Immutable snapshot of a vessel's discharge operation.

    All date strings use **ISO-8601** format (``YYYY-MM-DD``).  The two
    list fields — ``daily_discharge_rates`` and ``truck_rollouts`` — are
    expected to have the same length, one entry per calendar day between
    ``discharge_start`` and ``discharge_end`` inclusive.

    Attributes
    ----------
    vessel_name:
        Unique display name or IMO identifier of the vessel.
    cargo_type:
        Commodity being discharged (e.g. ``'wheat'``, ``'corn'``,
        ``'barley'``).
    total_tonnage:
        Gross metric tonnes declared on the bill of lading.
    arrival_date:
        Date the vessel arrived at the terminal (ISO-8601).
    discharge_start:
        First calendar day of active discharge (ISO-8601).
    discharge_end:
        Last calendar day of active discharge (ISO-8601).
    daily_discharge_rates:
        Tonnes offloaded per day, ordered chronologically.
    truck_rollouts:
        Number of trucks dispatched per day, ordered chronologically.
    """

    vessel_name: str
    cargo_type: str
    total_tonnage: float
    arrival_date: date
    discharge_start: date
    discharge_end: date
    daily_discharge_rates: list[float] = field(default_factory=list)
    truck_rollouts: list[int] = field(default_factory=list)

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    @property
    def discharge_day_count(self) -> int:
        """Return the number of recorded discharge days."""
        return len(self.daily_discharge_rates)

    def __post_init__(self) -> None:
        """Validate invariants on construction."""
        if self.total_tonnage < 0:
            raise ValueError("total_tonnage must be non-negative")
        if len(self.daily_discharge_rates) != len(self.truck_rollouts):
            raise ValueError(
                "daily_discharge_rates and truck_rollouts must have equal length "
                f"(got {len(self.daily_discharge_rates)} vs {len(self.truck_rollouts)})"
            )
