#!/usr/bin/env python3
"""
Secure Cereal Terminal Management System — AI & Analytics Engine
================================================================

Main entry point demonstrating the Dependency Injection container pattern
and full system orchestration across all architectural layers.

Architecture:
    Domain Layer       → Interfaces & models (ILLMService, VesselData, KPIResult)
    Infrastructure     → External services (HuggingFaceLLMService, OpenAILLMService)
    Application        → Business logic (AILogisticsAgent, CadenceAnalyzer, DossierGenerator)
    Presentation       → Visualization (DashboardVisualizer)

Switching LLM providers requires ZERO changes above the infrastructure layer.
Simply swap the injected ILLMService implementation below.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# ── Domain Layer ─────────────────────────────────────────────────────────────
from domain.interfaces.illm_service import ILLMService
from domain.models.vessel_data import VesselData
from domain.models.kpi_result import KPIResult

# ── Infrastructure Layer ─────────────────────────────────────────────────────
from infrastructure.llm.huggingface_llm_service import HuggingFaceLLMService
from infrastructure.llm.openai_llm_service import OpenAILLMService

# ── Application Layer ────────────────────────────────────────────────────────
from application.agents.ai_logistics_agent import AILogisticsAgent
from application.analytics.cadence_analyzer import CadenceAnalyzer
from application.analytics.api_bridge import charger_navires_depuis_api
from application.automation.dossier_generator import DossierGenerator

# ── Presentation Layer ───────────────────────────────────────────────────────
from presentation.dashboard_visualizer import DashboardVisualizer


# ─────────────────────────────────────────────────────────────────────────────
# Dependency Injection Container
# ─────────────────────────────────────────────────────────────────────────────

class DIContainer:
    """
    Lightweight Dependency Injection container.

    Centralizes object creation and wiring so that upper layers
    never instantiate their own dependencies.  Switching from
    HuggingFace to OpenAI is a single-line change here — no other
    file in the project needs to be touched.
    """

    def __init__(self, llm_provider: str = "huggingface") -> None:
        self._llm_provider = llm_provider
        self._logger = logging.getLogger(self.__class__.__name__)

    # ── Factory: LLM Service ─────────────────────────────────────────────
    def create_llm_service(self) -> ILLMService:
        """
        Factory method — returns the configured LLM service implementation.

        Change ``llm_provider`` to ``"openai"`` to switch providers
        without modifying any consumer code.
        """
        if self._llm_provider == "huggingface":
            self._logger.info("Initializing HuggingFace LLM service.")
            return HuggingFaceLLMService()
        elif self._llm_provider == "openai":
            self._logger.info("Initializing OpenAI LLM service.")
            return OpenAILLMService()
        else:
            raise ValueError(
                f"Unknown LLM provider: '{self._llm_provider}'. "
                f"Supported: 'huggingface', 'openai'."
            )

    # ── Factory: Agent ───────────────────────────────────────────────────
    def create_agent(self, llm_service: ILLMService) -> AILogisticsAgent:
        """Create the logistics agent with its LLM dependency injected."""
        return AILogisticsAgent(llm_service=llm_service)

    # ── Factory: Analytics ───────────────────────────────────────────────
    def create_analyzer(self) -> CadenceAnalyzer:
        """Create the cadence analyzer (stateless — no dependencies)."""
        return CadenceAnalyzer()

    # ── Factory: Dossier Generator ───────────────────────────────────────
    def create_dossier_generator(
        self, output_dir: Path = Path("output/dossiers"),
    ) -> DossierGenerator:
        """Create the Word-document dossier generator."""
        return DossierGenerator(output_dir=output_dir)

    # ── Factory: Dashboard Visualizer ────────────────────────────────────
    def create_visualizer(
        self, output_dir: Path = Path("output/charts"),
    ) -> DashboardVisualizer:
        """Create the matplotlib/seaborn dashboard visualizer."""
        return DashboardVisualizer(output_dir=output_dir)


# ─────────────────────────────────────────────────────────────────────────────
# Application Orchestration
# ─────────────────────────────────────────────────────────────────────────────

def configure_logging() -> None:
    """Set up structured logging for all modules."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s │ %(levelname)-8s │ %(name)-30s │ %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def run_analytics_pipeline(
    analyzer: CadenceAnalyzer,
    visualizer: DashboardVisualizer,
) -> tuple[list[VesselData], list[KPIResult], list[Path]]:
    """
    Execute the full analytics pipeline:
      1. Generate / load mock vessel data.
      2. Calculate KPIs for every vessel.
      3. Produce dashboard charts.

    Returns:
        Tuple of (vessels, kpis, chart_paths).
    """
    logger = logging.getLogger("AnalyticsPipeline")

    # Step 1 — Data Ingestion (real API data)
    logger.info("Loading vessel data from API …")
    vessels: list[VesselData] = charger_navires_depuis_api()
    logger.info("Loaded %d vessel records from API.", len(vessels))

    # Step 2 — KPI Calculation
    logger.info("Computing KPIs …")
    kpis: list[KPIResult] = analyzer.analyze_fleet(vessels)
    summary: str = analyzer.generate_summary_report(kpis)
    logger.info("KPI Summary:\n%s", summary)

    # Step 3 — Visualization
    logger.info("Generating dashboard charts …")
    chart_paths: list[Path] = visualizer.generate_full_dashboard(vessels, kpis)
    logger.info("Saved %d chart(s).", len(chart_paths))

    return vessels, kpis, chart_paths


def run_document_generation(
    generator: DossierGenerator,
    vessels: list[VesselData],
    kpis: list[KPIResult],
    chart_paths: list[Path],
    agent: AILogisticsAgent | None = None,
) -> list[Path]:
    """
    Generate operational dossiers (Word documents) for each vessel
    and a consolidated fleet report.

    Returns:
        List of generated document paths.
    """
    logger = logging.getLogger("DocumentGeneration")
    generated: list[Path] = []

    # Individual vessel dossiers
    for vessel, kpi in zip(vessels, kpis):
        logger.info("Generating dossier for %s …", vessel.vessel_name)
        
        # Get AI analysis if agent is available
        ai_analysis = None
        if agent:
            logger.info("  → Requesting AI analysis for %s...", vessel.vessel_name)
            ai_analysis = agent.analyze_kpis([kpi])

        path = generator.generate_vessel_dossier(
            vessel=vessel, kpi=kpi, chart_paths=chart_paths, ai_analysis=ai_analysis
        )
        generated.append(path)
        logger.info("  → Saved: %s", path)

    # Fleet-wide consolidated report
    logger.info("Generating fleet report …")
    fleet_ai_analysis = None
    if agent:
        logger.info("  → Requesting fleet AI analysis...")
        fleet_ai_analysis = agent.analyze_kpis(kpis)

    fleet_path = generator.generate_fleet_report(
        vessels=vessels, kpis=kpis, chart_paths=chart_paths, ai_analysis=fleet_ai_analysis
    )
    generated.append(fleet_path)
    logger.info("  → Saved: %s", fleet_path)

    return generated


def run_ai_agent_demo(
    agent: AILogisticsAgent,
    kpis: list[KPIResult],
) -> None:
    """
    Demonstrate the conversational AI agent:
      1. Ask a general logistics question.
      2. Feed KPIs for AI-driven analysis.
    """
    logger = logging.getLogger("AIAgentDemo")

    # General query
    logger.info("Querying AI agent …")
    response = agent.query(
        "What are the key factors that affect cereal discharge efficiency "
        "at a port terminal?"
    )
    logger.info("Agent response:\n%s", response)

    # KPI analysis
    logger.info("Requesting KPI analysis from agent …")
    kpi_insights = agent.analyze_kpis(kpis)
    logger.info("KPI Insights:\n%s", kpi_insights)


# ─────────────────────────────────────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    """
    Orchestrate the full Secure Cereal Terminal AI & Analytics engine.

    Execution order:
        1. Configure logging.
        2. Wire dependencies via the DI container.
        3. Run the analytics pipeline (data → KPIs → charts).
        4. Generate operational dossiers (Word documents).
        5. (Optional) Run the AI agent demo.
    """
    configure_logging()
    logger = logging.getLogger("Main")
    logger.info("=" * 72)
    logger.info("  Secure Cereal Terminal Management System — AI & Analytics Engine")
    logger.info("=" * 72)

    # ── 1. Dependency Injection Container ────────────────────────────────
    #  Change "huggingface" → "openai" to swap LLM providers.
    container = DIContainer(llm_provider="huggingface")

    llm_service: ILLMService = container.create_llm_service()
    agent: AILogisticsAgent = container.create_agent(llm_service)
    analyzer: CadenceAnalyzer = container.create_analyzer()
    dossier_gen: DossierGenerator = container.create_dossier_generator()
    visualizer: DashboardVisualizer = container.create_visualizer()

    logger.info("Active LLM provider: %s", llm_service.get_model_name())

    # ── 2. Analytics Pipeline ────────────────────────────────────────────
    vessels, kpis, chart_paths = run_analytics_pipeline(analyzer, visualizer)

    # ── 3. Document Generation ───────────────────────────────────────────
    doc_paths = run_document_generation(dossier_gen, vessels, kpis, chart_paths, agent=agent)

    # ── 4. AI Agent Demo (requires valid API token) ──────────────────────
    #  Uncomment the following line to run the conversational AI demo.
    #  Make sure HF_API_TOKEN (or OPENAI_API_KEY) is set in your environment.
    # run_ai_agent_demo(agent, kpis)

    # ── Summary ──────────────────────────────────────────────────────────
    logger.info("=" * 72)
    logger.info("  Pipeline complete.")
    logger.info("  Charts   : %d file(s) in output/charts/", len(chart_paths))
    logger.info("  Dossiers : %d file(s) in output/dossiers/", len(doc_paths))
    logger.info("=" * 72)


if __name__ == "__main__":
    main()
