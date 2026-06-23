"""Dashboard visualization engine for the Cereal Terminal AI system.

``DashboardVisualizer`` transforms domain-level ``VesselData`` and
``KPIResult`` objects into publication-quality charts stored as PNG
images.  All charts follow a unified visual identity — dark-grid
background, consistent dimensions, and a curated colour palette — so
they can be embedded directly into automated reports or web dashboards.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd
import seaborn as sns

from domain.models.kpi_result import KPIResult
from domain.models.vessel_data import VesselData

# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

_FIGURE_SIZE: tuple[int, int] = (10, 6)
_DPI: int = 150
_PALETTE_NAME: str = "deep"


class DashboardVisualizer:
    """Generate styled operational charts for cereal-terminal KPIs.

    Parameters
    ----------
    output_dir:
        Directory where chart PNGs are persisted.  Created automatically
        if it does not already exist.
    """

    def __init__(self, output_dir: Path = Path("output/charts")) -> None:
        self._output_dir = output_dir
        self._output_dir.mkdir(parents=True, exist_ok=True)

        # Global seaborn / matplotlib styling
        sns.set_style("darkgrid")
        self._palette: list[str] = sns.color_palette(
            _PALETTE_NAME, n_colors=10
        ).as_hex()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def plot_daily_discharge(self, vessel: VesselData) -> Path:
        """Create a bar chart of daily discharge rates for *vessel*.

        A horizontal dashed line marks the average discharge rate so
        operators can instantly see over/under-performing days.

        Parameters
        ----------
        vessel:
            Source data for the chart.

        Returns
        -------
        Path
            Absolute path to the saved PNG file.
        """
        days = list(range(1, vessel.discharge_day_count + 1))
        avg_rate = (
            sum(vessel.daily_discharge_rates) / len(vessel.daily_discharge_rates)
            if vessel.daily_discharge_rates
            else 0.0
        )

        fig, ax = plt.subplots(figsize=_FIGURE_SIZE, dpi=_DPI)
        ax.bar(
            days,
            vessel.daily_discharge_rates,
            color=self._palette[0],
            edgecolor="white",
            linewidth=0.6,
            label="Daily discharge",
        )
        ax.axhline(
            y=avg_rate,
            color=self._palette[3],
            linestyle="--",
            linewidth=1.5,
            label=f"Average ({avg_rate:,.0f} t/day)",
        )

        ax.set_xlabel("Day", fontsize=12)
        ax.set_ylabel("Tonnes", fontsize=12)
        ax.set_title(
            f"Daily Discharge Rate — {vessel.vessel_name}",
            fontsize=14,
            fontweight="bold",
        )
        ax.legend(loc="upper right", fontsize=10)
        ax.grid(axis="y", alpha=0.4)

        path = self._save(fig, f"discharge_daily_{self._slugify(vessel.vessel_name)}")
        return path

    def plot_truck_rollouts(self, vessel: VesselData) -> Path:
        """Create a line chart with area fill for daily truck rollouts.

        Parameters
        ----------
        vessel:
            Source data for the chart.

        Returns
        -------
        Path
            Absolute path to the saved PNG file.
        """
        days = list(range(1, vessel.discharge_day_count + 1))

        fig, ax = plt.subplots(figsize=_FIGURE_SIZE, dpi=_DPI)
        ax.plot(
            days,
            vessel.truck_rollouts,
            color=self._palette[1],
            marker="o",
            markersize=6,
            linewidth=2,
            label="Trucks / day",
        )
        ax.fill_between(
            days,
            vessel.truck_rollouts,
            alpha=0.20,
            color=self._palette[1],
        )

        ax.set_xlabel("Day", fontsize=12)
        ax.set_ylabel("Trucks dispatched", fontsize=12)
        ax.set_title(
            f"Daily Truck Rollouts — {vessel.vessel_name}",
            fontsize=14,
            fontweight="bold",
        )
        ax.legend(loc="upper right", fontsize=10)
        ax.grid(axis="both", alpha=0.4)

        path = self._save(fig, f"truck_rollouts_{self._slugify(vessel.vessel_name)}")
        return path

    def plot_kpi_comparison(self, kpis: list[KPIResult]) -> Path:
        """Create a grouped bar chart comparing vessels on key metrics.

        Compares ``avg_tonnage_per_day`` and ``discharge_cadence`` across
        all supplied ``KPIResult`` instances.

        Parameters
        ----------
        kpis:
            One or more KPI result sets to compare side-by-side.

        Returns
        -------
        Path
            Absolute path to the saved PNG file.
        """
        df = pd.DataFrame(
            {
                "Vessel": [k.vessel_name for k in kpis],
                "Avg Tonnage/Day": [k.avg_tonnage_per_day for k in kpis],
                "Discharge Cadence": [k.discharge_cadence for k in kpis],
            }
        )
        df_melted = df.melt(
            id_vars="Vessel",
            var_name="Metric",
            value_name="Value",
        )

        fig, ax = plt.subplots(figsize=_FIGURE_SIZE, dpi=_DPI)
        sns.barplot(
            data=df_melted,
            x="Vessel",
            y="Value",
            hue="Metric",
            palette=self._palette[:2],
            edgecolor="white",
            linewidth=0.6,
            ax=ax,
        )

        ax.set_xlabel("Vessel", fontsize=12)
        ax.set_ylabel("Tonnes / Day", fontsize=12)
        ax.set_title(
            "KPI Comparison Across Vessels",
            fontsize=14,
            fontweight="bold",
        )
        ax.legend(title="Metric", fontsize=10, title_fontsize=11)
        ax.grid(axis="y", alpha=0.4)

        path = self._save(fig, "kpi_comparison")
        return path

    def plot_efficiency_gauge(self, kpi: KPIResult) -> Path:
        """Create a horizontal bar showing efficiency as a 0–100 % gauge.

        The bar colour transitions from **red** (low efficiency) through
        **amber** to **green** (high efficiency) based on the value.

        Parameters
        ----------
        kpi:
            KPI result whose ``efficiency_ratio`` will be visualised.

        Returns
        -------
        Path
            Absolute path to the saved PNG file.
        """
        pct = kpi.efficiency_percentage

        # Colour gradient: red → amber → green
        cmap = mcolors.LinearSegmentedColormap.from_list(
            "efficiency", ["#e74c3c", "#f39c12", "#2ecc71"]
        )
        bar_colour = cmap(kpi.efficiency_ratio)

        fig, ax = plt.subplots(figsize=(_FIGURE_SIZE[0], 2.5), dpi=_DPI)

        # Background track (light grey)
        ax.barh(0, 100, height=0.5, color="#ecf0f1", edgecolor="none")
        # Actual efficiency bar
        ax.barh(0, pct, height=0.5, color=bar_colour, edgecolor="none")

        ax.set_xlim(0, 105)
        ax.set_yticks([])
        ax.set_xlabel("Efficiency (%)", fontsize=12)
        ax.set_title(
            f"Discharge Efficiency — {kpi.vessel_name} ({pct:.1f} %)",
            fontsize=14,
            fontweight="bold",
        )
        ax.grid(axis="x", alpha=0.4)

        # Annotate percentage on the bar
        ax.text(
            pct + 1,
            0,
            f"{pct:.1f} %",
            va="center",
            fontsize=12,
            fontweight="bold",
            color=bar_colour,
        )

        path = self._save(fig, f"efficiency_{self._slugify(kpi.vessel_name)}")
        return path

    def generate_full_dashboard(
        self,
        vessels: list[VesselData],
        kpis: list[KPIResult],
    ) -> list[Path]:
        """Generate every chart for all vessels and return their paths.

        The method produces:

        * One daily-discharge chart per vessel.
        * One truck-rollout chart per vessel.
        * One cross-vessel KPI comparison chart.
        * One efficiency gauge per vessel.

        Parameters
        ----------
        vessels:
            Raw discharge data for each vessel.
        kpis:
            Pre-computed KPI results (one per vessel, same order).

        Returns
        -------
        list[Path]
            Paths to all generated PNG files.
        """
        paths: list[Path] = []

        for vessel in vessels:
            paths.append(self.plot_daily_discharge(vessel))
            paths.append(self.plot_truck_rollouts(vessel))

        if kpis:
            paths.append(self.plot_kpi_comparison(kpis))
            for kpi in kpis:
                paths.append(self.plot_efficiency_gauge(kpi))

        return paths

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _save(self, fig: plt.Figure, stem: str) -> Path:
        """Persist *fig* as a PNG and free its memory.

        Parameters
        ----------
        fig:
            The Matplotlib figure to save.
        stem:
            Filename stem (without extension).

        Returns
        -------
        Path
            The resolved path of the saved image.
        """
        path = (self._output_dir / f"{stem}.png").resolve()
        fig.tight_layout()
        fig.savefig(path, dpi=_DPI, bbox_inches="tight")
        plt.close(fig)
        return path

    @staticmethod
    def _slugify(name: str) -> str:
        """Convert *name* to a filesystem-safe lowercase slug."""
        return name.lower().replace(" ", "_").replace("/", "_")
