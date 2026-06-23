"""Dossier Generator — automated Word document creation for vessel reports.

This module produces professionally styled ``.docx`` dossiers for
individual vessels and consolidated fleet reports.  The generated
documents are ready for distribution to terminal managers, shipping
agents, and port authority stakeholders.

Terminology is kept in French to match the conventions of Francophone
West African cereal terminals where this system is deployed.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentType
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Inches, Pt, RGBColor

from domain.models.kpi_result import KPIResult
from domain.models.vessel_data import VesselData

logger = logging.getLogger(__name__)

# Brand colours
_HEADER_BG = RGBColor(0x2E, 0x40, 0x57)  # Dark navy blue
_HEADER_FG = RGBColor(0xFF, 0xFF, 0xFF)  # White text
_FONT_NAME = "Calibri"


class DossierGenerator:
    """Generate formatted Word dossiers for cereal-terminal operations.

    Parameters
    ----------
    output_dir:
        Directory where generated ``.docx`` files are saved.  Created
        automatically if it does not already exist.
    """

    def __init__(self, output_dir: Path = Path("output/dossiers")) -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        logger.info("DossierGenerator ready — output_dir=%s", self._output_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_vessel_dossier(
        self,
        vessel: VesselData,
        kpi: KPIResult,
        chart_paths: list[Path] | None = None,
        ai_analysis: str | None = None,
    ) -> Path:
        """Create a structured Word dossier for a single vessel.

        The document includes vessel metadata, KPI tables, a placeholder
        section for AI-generated insights, and optional chart images.

        Parameters
        ----------
        vessel:
            The vessel's operational data.
        kpi:
            Pre-computed KPI results for the vessel.
        chart_paths:
            Optional list of image paths to embed in the
            *Visualisations* section.

        Returns
        -------
        Path
            Absolute path to the saved ``.docx`` file.
        """
        doc = Document()
        self._apply_default_style(doc)

        # ── Title ─────────────────────────────────────────────────────
        title = doc.add_heading(
            f"Dossier Opérationnel — {vessel.vessel_name}", level=0
        )
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph(
            f"Généré le {date.today().isoformat()}",
            style="Subtitle",
        )

        # ── Vessel information ────────────────────────────────────────
        doc.add_heading("Informations du Navire", level=1)
        self._add_styled_table(
            doc,
            headers=["Paramètre", "Valeur"],
            rows=[
                ["Nom du navire", vessel.vessel_name],
                ["Type de cargaison", vessel.cargo_type.capitalize()],
                ["Tonnage total", f"{vessel.total_tonnage:,.0f} t"],
                ["Date d'arrivée", vessel.arrival_date.isoformat()],
                [
                    "Période de déchargement",
                    f"{vessel.discharge_start.isoformat()} → "
                    f"{vessel.discharge_end.isoformat()}",
                ],
            ],
        )

        # ── KPIs ──────────────────────────────────────────────────────
        doc.add_heading("Indicateurs de Performance (KPIs)", level=1)
        self._add_styled_table(
            doc,
            headers=["Indicateur", "Valeur"],
            rows=[
                ["Tonnage moyen / jour", f"{kpi.avg_tonnage_per_day:,.1f} t"],
                ["Tonnage max / jour", f"{kpi.max_tonnage_per_day:,.1f} t"],
                ["Tonnage min / jour", f"{kpi.min_tonnage_per_day:,.1f} t"],
                ["Cadence de déchargement", f"{kpi.discharge_cadence:,.1f} t/jour"],
                ["Ratio d'efficacité", f"{kpi.efficiency_ratio:.1%}"],
                ["Camions moyens / jour", f"{kpi.avg_truck_rollout:.0f}"],
            ],
        )

        # ── AI analysis ──────────────────────────────────────────────
        doc.add_heading("Analyse Détaillée", level=1)
        if ai_analysis:
            self._add_markdown_text(doc, ai_analysis)
        else:
            doc.add_paragraph("Analyse IA non disponible pour ce rapport.")

        # ── Charts ────────────────────────────────────────────────────
        if chart_paths:
            doc.add_heading("Visualisations", level=1)
            for chart_path in chart_paths:
                if chart_path.exists():
                    doc.add_picture(str(chart_path), width=Inches(5.5))
                    doc.add_paragraph(
                        chart_path.stem.replace("_", " ").title(),
                        style="Caption",
                    )
                else:
                    logger.warning("Chart not found, skipping: %s", chart_path)

        # ── Save ──────────────────────────────────────────────────────
        safe_name = vessel.vessel_name.lower().replace(" ", "_")
        filename = f"dossier_{safe_name}_{date.today().isoformat()}.docx"
        output_path = self._output_dir / filename
        doc.save(str(output_path))

        logger.info("Vessel dossier saved → %s", output_path)
        return output_path

    def generate_fleet_report(
        self,
        vessels: list[VesselData],
        kpis: list[KPIResult],
        chart_paths: list[Path] | None = None,
        ai_analysis: str | None = None,
    ) -> Path:
        """Create a consolidated fleet performance report.

        The document contains a comparative table of all vessels followed
        by individual vessel detail sections and optional charts.

        Parameters
        ----------
        vessels:
            Operational data for every vessel in the fleet.
        kpis:
            Matching KPI results (same order as ``vessels``).
        chart_paths:
            Optional list of image paths to embed.

        Returns
        -------
        Path
            Absolute path to the saved ``.docx`` file.
        """
        doc = Document()
        self._apply_default_style(doc)

        title = doc.add_heading(
            "Rapport de Flotte — Terminal Céréalier", level=0
        )
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_paragraph(
            f"Généré le {date.today().isoformat()}", style="Subtitle"
        )

        # ── Comparative table ─────────────────────────────────────────
        doc.add_heading("Comparaison des Navires", level=1)
        headers = [
            "Navire",
            "Cargaison",
            "Tonnage (t)",
            "Jours",
            "Cadence (t/j)",
            "Efficacité",
            "Camions/j",
        ]
        rows = [
            [
                kpi.vessel_name,
                kpi.cargo_type.capitalize(),
                f"{kpi.total_tonnage:,.0f}",
                str(kpi.total_discharge_days),
                f"{kpi.discharge_cadence:,.1f}",
                f"{kpi.efficiency_ratio:.1%}",
                f"{kpi.avg_truck_rollout:.0f}",
            ]
            for kpi in kpis
        ]
        self._add_styled_table(doc, headers=headers, rows=rows)

        # ── Per-vessel detail sections ────────────────────────────────
        for vessel, kpi in zip(vessels, kpis, strict=True):
            doc.add_heading(f"Détail — {vessel.vessel_name}", level=2)
            self._add_styled_table(
                doc,
                headers=["Indicateur", "Valeur"],
                rows=[
                    ["Tonnage moyen / jour", f"{kpi.avg_tonnage_per_day:,.1f} t"],
                    ["Tonnage max / jour", f"{kpi.max_tonnage_per_day:,.1f} t"],
                    ["Tonnage min / jour", f"{kpi.min_tonnage_per_day:,.1f} t"],
                    ["Cadence de déchargement", f"{kpi.discharge_cadence:,.1f} t/jour"],
                    ["Ratio d'efficacité", f"{kpi.efficiency_ratio:.1%}"],
                    ["Camions moyens / jour", f"{kpi.avg_truck_rollout:.0f}"],
                ],
            )

        # ── Charts ────────────────────────────────────────────────────
        if chart_paths:
            doc.add_heading("Visualisations", level=1)
            for chart_path in chart_paths:
                if chart_path.exists():
                    doc.add_picture(str(chart_path), width=Inches(5.5))
                    doc.add_paragraph(
                        chart_path.stem.replace("_", " ").title(),
                        style="Caption",
                    )
                else:
                    logger.warning("Chart not found, skipping: %s", chart_path)

        # ── AI analysis ──────────────────────────────────────────────
        doc.add_heading("Analyse de la Flotte", level=1)
        if ai_analysis:
            self._add_markdown_text(doc, ai_analysis)
        else:
            doc.add_paragraph("Analyse IA non disponible pour ce rapport.")

        # ── Save ──────────────────────────────────────────────────────
        filename = f"rapport_flotte_{date.today().isoformat()}.docx"
        output_path = self._output_dir / filename
        doc.save(str(output_path))

        logger.info("Fleet report saved → %s", output_path)
        return output_path

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _add_styled_table(
        self,
        doc: DocumentType,
        headers: list[str],
        rows: list[list[str]],
    ) -> None:
        """Insert a professionally styled table into the document.

        The header row receives a dark blue background with white text.
        Data rows alternate between white and a light grey for
        readability.

        Parameters
        ----------
        doc:
            The target ``python-docx`` Document.
        headers:
            Column header labels.
        rows:
            Two-dimensional list of cell values (strings).
        """
        table = doc.add_table(rows=1 + len(rows), cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"

        # Header row
        header_row = table.rows[0]
        for idx, header_text in enumerate(headers):
            cell = header_row.cells[idx]
            cell.text = header_text
            # Style header cell
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                for run in paragraph.runs:
                    run.font.bold = True
                    run.font.size = Pt(10)
                    run.font.color.rgb = _HEADER_FG
                    run.font.name = _FONT_NAME
            shading = cell._element
            shading_elm = shading.makeelement(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}shd",
                {
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill": "2E4057",
                    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val": "clear",
                },
            )
            cell._element.get_or_add_tcPr().append(shading_elm)

        # Data rows
        for row_idx, row_data in enumerate(rows):
            row_cells = table.rows[row_idx + 1].cells
            for col_idx, value in enumerate(row_data):
                cell = row_cells[col_idx]
                cell.text = value
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(10)
                        run.font.name = _FONT_NAME

    def _replace_placeholders(
        self,
        doc: DocumentType,
        placeholders: dict[str, str],
    ) -> None:
        """Replace ``{{key}}`` placeholders throughout a document.

        Scans every paragraph and every table cell in the document body.
        Placeholder keys are expected **without** the surrounding braces
        in the dictionary keys — e.g. pass ``{"ai_analysis": "…"}`` to
        replace ``{{ai_analysis}}``.

        Parameters
        ----------
        doc:
            The ``python-docx`` Document to mutate in place.
        placeholders:
            Mapping of placeholder names to replacement text.
        """
        pattern = re.compile(
            r"\{\{(" + "|".join(re.escape(k) for k in placeholders) + r")\}\}"
        )

        def _replace_in_paragraph(paragraph) -> None:  # noqa: ANN001
            for run in paragraph.runs:
                if pattern.search(run.text):
                    run.text = pattern.sub(
                        lambda m: placeholders[m.group(1)], run.text
                    )

        # Body paragraphs
        for paragraph in doc.paragraphs:
            _replace_in_paragraph(paragraph)

        # Table cells
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        _replace_in_paragraph(paragraph)

        logger.debug(
            "Replaced %d placeholder key(s) in document.", len(placeholders)
        )

    # ------------------------------------------------------------------
    # Document styling
    # ------------------------------------------------------------------

    @staticmethod
    def _apply_default_style(doc: DocumentType) -> None:
        """Apply baseline font and spacing defaults to the document.

        Parameters
        ----------
        doc:
            The ``python-docx`` Document whose default style will be
            modified.
        """
        style = doc.styles["Normal"]
        font = style.font
        font.name = _FONT_NAME
        font.size = Pt(11)
        paragraph_format = style.paragraph_format
        paragraph_format.space_after = Pt(6)

    def _add_markdown_text(self, doc: DocumentType, text: str) -> None:
        """Parse simple markdown and add to document."""
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue

            if line.startswith("### "):
                doc.add_heading(line[4:].strip(), level=3)
            elif line.startswith("#### "):
                doc.add_heading(line[5:].strip(), level=4)
            elif line.startswith("## "):
                doc.add_heading(line[3:].strip(), level=2)
            elif line.startswith("# "):
                doc.add_heading(line[2:].strip(), level=1)
            elif line.startswith("- ") or line.startswith("* "):
                p = doc.add_paragraph(style="List Bullet")
                self._format_bold_text(p, line[2:].strip())
            else:
                p = doc.add_paragraph()
                self._format_bold_text(p, line)

    def _format_bold_text(self, paragraph, text: str) -> None:
        """Parse **bold** text and add to paragraph."""
        parts = re.split(r'(\*\*.*?\*\*)', text)
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
                run.font.name = _FONT_NAME
                run.font.size = Pt(11)
            else:
                run = paragraph.add_run(part)
                run.font.name = _FONT_NAME
                run.font.size = Pt(11)
        paragraph.paragraph_format.space_before = Pt(3)
