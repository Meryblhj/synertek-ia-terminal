"""Cadence Analyzer — vessel discharge KPI computation and reporting.

This module is the analytical backbone of the Cereal Terminal Management
System.  It consumes :class:`VesselData` domain objects and produces
:class:`KPIResult` objects encapsulating the key performance indicators
that drive operational decisions.

Typical workflow::

    analyzer = CadenceAnalyzer()
    vessels  = analyzer.create_mock_data()       # or load_from_csv(...)
    kpis     = analyzer.analyze_fleet(vessels)
    df       = analyzer.to_dataframe(kpis)
    report   = analyzer.generate_summary_report(kpis)
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from domain.models.kpi_result import KPIResult
from domain.models.vessel_data import VesselData

logger = logging.getLogger(__name__)


class CadenceAnalyzer:
    """Computes discharge KPIs for individual vessels and entire fleets.

    The analyser is stateless — all data flows through method parameters
    and return values, making it safe to reuse a single instance across
    multiple analysis runs.
    """

    def __init__(self) -> None:
        logger.info("CadenceAnalyzer initialised.")

    # ------------------------------------------------------------------
    # Core KPI computation
    # ------------------------------------------------------------------

    def calculate_kpis(self, vessel: VesselData) -> KPIResult:
        """Derive all operational KPIs from a single vessel's data.

        Parameters
        ----------
        vessel:
            A :class:`VesselData` instance containing daily discharge
            records, truck rollout figures, and date boundaries.

        Returns
        -------
        KPIResult
            A fully populated KPI result for the vessel.
        """
        daily_rates = vessel.daily_discharge_rates
        truck_counts = vessel.truck_rollouts

        total_days = (vessel.discharge_end - vessel.discharge_start).days
        if total_days <= 0:
            total_days = 1
            logger.warning(
                "Vessel '%s' has non-positive discharge duration — clamped to 1 day.",
                vessel.vessel_name,
            )

        avg_tonnage = sum(daily_rates) / len(daily_rates) if daily_rates else 0.0
        max_tonnage = max(daily_rates) if daily_rates else 0.0
        min_tonnage = min(daily_rates) if daily_rates else 0.0

        discharge_cadence = vessel.total_tonnage / total_days
        efficiency_ratio = (avg_tonnage / max_tonnage) if max_tonnage > 0 else 0.0

        avg_trucks = (
            sum(truck_counts) / len(truck_counts) if truck_counts else 0.0
        )

        kpi = KPIResult(
            vessel_name=vessel.vessel_name,
            cargo_type=vessel.cargo_type,
            total_tonnage=vessel.total_tonnage,
            total_discharge_days=total_days,
            avg_tonnage_per_day=avg_tonnage,
            max_tonnage_per_day=max_tonnage,
            min_tonnage_per_day=min_tonnage,
            discharge_cadence=discharge_cadence,
            efficiency_ratio=efficiency_ratio,
            avg_truck_rollout=avg_trucks,
        )

        logger.info(
            "KPIs calculated for '%s': cadence=%.1f t/day, efficiency=%.1f%%",
            vessel.vessel_name,
            discharge_cadence,
            efficiency_ratio * 100,
        )
        return kpi

    # ------------------------------------------------------------------
    # Fleet-level analysis
    # ------------------------------------------------------------------

    def analyze_fleet(self, vessels: list[VesselData]) -> list[KPIResult]:
        """Compute KPIs for every vessel in the fleet.

        Parameters
        ----------
        vessels:
            A list of :class:`VesselData` domain objects.

        Returns
        -------
        list[KPIResult]
            One :class:`KPIResult` per vessel, in the same order.
        """
        logger.info("Analysing fleet of %d vessel(s)…", len(vessels))
        return [self.calculate_kpis(v) for v in vessels]

    # ------------------------------------------------------------------
    # Conversion & reporting
    # ------------------------------------------------------------------

    def to_dataframe(self, kpis: list[KPIResult]) -> pd.DataFrame:
        """Convert a list of KPI results into a pandas DataFrame.

        Parameters
        ----------
        kpis:
            KPI results to tabulate.

        Returns
        -------
        pd.DataFrame
            A tidy DataFrame with one row per vessel and columns
            matching the :class:`KPIResult` fields.
        """
        records = [
            {
                "vessel_name": k.vessel_name,
                "cargo_type": k.cargo_type,
                "total_tonnage": k.total_tonnage,
                "total_discharge_days": k.total_discharge_days,
                "avg_tonnage_per_day": round(k.avg_tonnage_per_day, 1),
                "max_tonnage_per_day": round(k.max_tonnage_per_day, 1),
                "min_tonnage_per_day": round(k.min_tonnage_per_day, 1),
                "discharge_cadence": round(k.discharge_cadence, 1),
                "efficiency_ratio": round(k.efficiency_ratio, 4),
                "avg_truck_rollout": round(k.avg_truck_rollout, 1),
            }
            for k in kpis
        ]
        df = pd.DataFrame(records)
        logger.debug("KPI DataFrame created — shape=%s", df.shape)
        return df

    def generate_summary_report(self, kpis: list[KPIResult]) -> str:
        """Produce a plain-text summary report of fleet KPIs.

        Parameters
        ----------
        kpis:
            KPI results to summarise.

        Returns
        -------
        str
            A formatted multi-line report string suitable for console
            output or inclusion in a dossier.
        """
        separator = "=" * 60
        lines: list[str] = [
            separator,
            "  CEREAL TERMINAL — FLEET DISCHARGE PERFORMANCE REPORT",
            separator,
            "",
        ]

        for kpi in kpis:
            lines.extend([
                f"  Vessel           : {kpi.vessel_name}",
                f"  Cargo            : {kpi.cargo_type}",
                f"  Total tonnage    : {kpi.total_tonnage:>10,.0f} t",
                f"  Discharge period : {kpi.total_discharge_days:>10} days",
                f"  Avg tonnage/day  : {kpi.avg_tonnage_per_day:>10,.1f} t",
                f"  Max tonnage/day  : {kpi.max_tonnage_per_day:>10,.1f} t",
                f"  Min tonnage/day  : {kpi.min_tonnage_per_day:>10,.1f} t",
                f"  Cadence          : {kpi.discharge_cadence:>10,.1f} t/day",
                f"  Efficiency ratio : {kpi.efficiency_ratio:>10.1%}",
                f"  Avg truck rollout: {kpi.avg_truck_rollout:>10.0f} trucks/day",
                "-" * 60,
                "",
            ])

        # Fleet-wide aggregates
        if kpis:
            fleet_cadence = sum(k.discharge_cadence for k in kpis) / len(kpis)
            fleet_efficiency = sum(k.efficiency_ratio for k in kpis) / len(kpis)
            lines.extend([
                "  FLEET AVERAGES",
                f"  Mean cadence     : {fleet_cadence:>10,.1f} t/day",
                f"  Mean efficiency  : {fleet_efficiency:>10.1%}",
                separator,
            ])

        report = "\n".join(lines)
        logger.info("Summary report generated — %d vessel(s).", len(kpis))
        return report

    # ------------------------------------------------------------------
    # Data loading
    # ------------------------------------------------------------------

    def load_from_csv(self, filepath: Path) -> list[VesselData]:
        """Load vessel data from a CSV file.

        Expected columns:
            ``vessel_name``, ``cargo_type``, ``total_tonnage``,
            ``arrival_date`` (YYYY-MM-DD), ``discharge_start`` (YYYY-MM-DD),
            ``discharge_end`` (YYYY-MM-DD), ``daily_tonnage_rates``
            (semicolon-separated floats), ``daily_truck_counts``
            (semicolon-separated ints).

        Parameters
        ----------
        filepath:
            Path to the CSV file.

        Returns
        -------
        list[VesselData]
            Parsed vessel domain objects.

        Raises
        ------
        FileNotFoundError
            If ``filepath`` does not exist.
        """
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"CSV file not found: {filepath}")

        df = pd.read_csv(filepath)
        vessels: list[VesselData] = []

        for _, row in df.iterrows():
            vessel = VesselData(
                vessel_name=str(row["vessel_name"]),
                cargo_type=str(row["cargo_type"]),
                total_tonnage=float(row["total_tonnage"]),
                arrival_date=date.fromisoformat(str(row["arrival_date"])),
                discharge_start=date.fromisoformat(str(row["discharge_start"])),
                discharge_end=date.fromisoformat(str(row["discharge_end"])),
                daily_discharge_rates=[
                    float(x) for x in str(row["daily_tonnage_rates"]).split(";")
                ],
                truck_rollouts=[
                    int(float(x)) for x in str(row["daily_truck_counts"]).split(";")
                ],
            )
            vessels.append(vessel)

        logger.info("Loaded %d vessel(s) from %s.", len(vessels), filepath)
        return vessels

    # ------------------------------------------------------------------
    # Mock data
    # ------------------------------------------------------------------

    def create_mock_data(self) -> list[VesselData]:
        """Create three realistic mock vessels for testing and demos.

        Returns
        -------
        list[VesselData]
            Three vessels with varied cargo types, tonnages, and daily
            discharge profiles including realistic day-to-day variation.
        """
        vessels = [
            VesselData(
                vessel_name="MV Grain Carrier",
                cargo_type="wheat",
                total_tonnage=45_000.0,
                arrival_date=date(2026, 5, 1),
                discharge_start=date(2026, 5, 2),
                discharge_end=date(2026, 5, 17),
                daily_discharge_rates=[
                    2800.0, 3100.0, 3250.0, 3050.0, 2900.0,
                    3200.0, 3400.0, 2750.0, 3000.0, 3150.0,
                    2950.0, 3300.0, 2850.0, 3100.0, 3200.0,
                ],
                truck_rollouts=[
                    78, 85, 92, 80, 76, 88, 95, 72, 82, 87,
                    79, 91, 75, 86, 90,
                ],
            ),
            VesselData(
                vessel_name="MV Harvest Moon",
                cargo_type="corn",
                total_tonnage=38_000.0,
                arrival_date=date(2026, 5, 5),
                discharge_start=date(2026, 5, 6),
                discharge_end=date(2026, 5, 18),
                daily_discharge_rates=[
                    3100.0, 3250.0, 3300.0, 3000.0, 3200.0,
                    3350.0, 3150.0, 2950.0, 3100.0, 3200.0,
                    3050.0, 3350.0,
                ],
                truck_rollouts=[
                    88, 93, 96, 84, 90, 97, 89, 82, 87, 92,
                    85, 95,
                ],
            ),
            VesselData(
                vessel_name="MV Golden Fields",
                cargo_type="barley",
                total_tonnage=52_000.0,
                arrival_date=date(2026, 5, 10),
                discharge_start=date(2026, 5, 11),
                discharge_end=date(2026, 5, 29),
                daily_discharge_rates=[
                    2700.0, 2850.0, 3000.0, 2900.0, 2800.0,
                    3100.0, 2750.0, 2950.0, 3050.0, 2650.0,
                    2900.0, 3000.0, 2800.0, 2950.0, 3100.0,
                    2700.0, 2850.0, 3050.0,
                ],
                truck_rollouts=[
                    72, 76, 82, 78, 74, 85, 73, 79, 83, 68,
                    77, 81, 75, 80, 84, 71, 76, 83,
                ],
            ),
        ]

        logger.info("Created %d mock vessel(s).", len(vessels))
        return vessels
