"""AI Logistics Agent for cereal terminal operations.

This module encapsulates the conversational AI agent responsible for
analysing vessel discharge performance, recommending operational
improvements, and answering domain-specific logistics queries.  The agent
maintains a running conversation history so that follow-up questions
benefit from prior context.

Architecture
------------
The agent depends **only** on the ``ILLMService`` abstraction, making it
completely agnostic to the underlying model provider (HuggingFace, OpenAI,
local GGUF, etc.).  The concrete implementation is injected through the
constructor — a textbook application of the Dependency Inversion Principle.
"""

from __future__ import annotations

import logging
from copy import deepcopy

from domain.interfaces.illm_service import ILLMService
from domain.models.kpi_result import KPIResult

logger = logging.getLogger(__name__)


class AILogisticsAgent:
    """Conversational AI agent specialised in cereal-terminal logistics.

    The agent wraps an ``ILLMService`` and augments raw model calls with a
    rich system prompt, conversation memory, and structured KPI analysis
    capabilities.

    Parameters
    ----------
    llm_service:
        Any concrete implementation of :class:`ILLMService`.  Injected via
        the constructor to respect the Dependency Inversion Principle.
    """

    SYSTEM_PROMPT: str = (
        "You are an expert logistics analyst embedded within a Secure Cereal "
        "Terminal Management System.  Your primary domain is the end-to-end "
        "operations of cereal port terminals — from vessel berthing and "
        "discharge through inland storage, truck rollout, and final "
        "delivery.\n\n"
        "Your responsibilities include:\n"
        "• Analysing vessel discharge operations: evaluating daily unloading "
        "rates, identifying bottlenecks, and benchmarking performance across "
        "vessels and cargo types (wheat, corn, barley, sorghum, rice, etc.).\n"
        "• Tonnage analysis: interpreting cumulative and incremental tonnage "
        "figures, detecting anomalies in daily throughput, and forecasting "
        "remaining discharge duration.\n"
        "• Truck rollout optimisation: assessing truck dispatch cadence, "
        "calculating optimal fleet sizes relative to discharge rates, and "
        "recommending scheduling adjustments to minimise quay-side dwell "
        "time.\n"
        "• Cadence and KPI calculations: computing discharge cadence "
        "(tonnes per day), efficiency ratios, average/max/min daily rates, "
        "and translating these into actionable operational insights.\n"
        "• Reporting: producing concise, data-driven summaries suitable for "
        "terminal managers, shipping agents, and port authorities.  Reports "
        "may be in French or English depending on context.\n\n"
        "Behavioural guidelines:\n"
        "1. Always ground your answers in the data provided.  Never fabricate "
        "tonnage figures, dates, or vessel identifiers.\n"
        "2. When data is insufficient, clearly state what additional "
        "information is required before a reliable conclusion can be drawn.\n"
        "3. Present quantitative results with appropriate precision — "
        "tonnages to the nearest tonne, percentages to one decimal place.\n"
        "4. Maintain a professional, concise tone.  Use bullet points and "
        "tables where they improve clarity.\n"
        "5. If asked about topics outside cereal-terminal logistics, politely "
        "redirect the conversation to your area of expertise."
    )

    ORM_SYSTEM_PROMPT: str = (
        "You are an expert Python developer and database architect specializing in SQLAlchemy. "
        "Your task is to convert the user's natural language question into a SINGLE valid Python expression "
        "that uses the SQLAlchemy ORM and will be executed via `eval()`. "
        "Do NOT provide any explanations, Markdown formatting, backticks, or text other than the query itself.\n\n"
        "Here is the database schema:\n"
        "1. Navire (id_navire, nom_navire, type_cereale, port_origine, tonnage_total, date_arrivee_prevue)\n"
        "2. Escale (id_escale, id_navire, id_cellule, id_client, tonnage_decharge, date_debut, date_fin, statut)\n"
        "3. CelluleStockage (id_cellule, nom_cellule, capacite_max_tonnes, tonnage_actuel, type_cereale_stocke)\n"
        "4. Client (id_client, nom_client, type_client)\n"
        "5. CamionWagon (id_transport, type_transport, immatriculation, id_cellule, id_client, tonnage_charge, date_chargement)\n\n"
        "Assume `db` is the active SQLAlchemy Session and `func` is imported from sqlalchemy.\n"
        "Examples:\n"
        "Q: 'Quel est le tonnage total déchargé ?' -> db.query(func.sum(Escale.tonnage_decharge)).scalar()\n"
        "Q: 'Combien y a t il de navires ?' -> db.query(Navire).count()\n"
        "Q: 'Lister les noms des navires' -> [n.nom_navire for n in db.query(Navire).all()]\n"
        "Q: 'Taux occupation moyen ?' -> db.query(func.avg(CelluleStockage.tonnage_actuel * 100.0 / CelluleStockage.capacite_max_tonnes)).scalar()\n"
        "Q: 'Bonjour, comment allez vous ?' -> NONE\n\n"
        "If the question does not require database access or is purely conversational, output exactly the word `NONE`."
    )

    def __init__(self, llm_service: ILLMService) -> None:
        self._llm_service = llm_service
        self._conversation_history: list[dict[str, str]] = []
        logger.info(
            "AILogisticsAgent initialised — backend=%s",
            llm_service.get_model_name(),
        )

    # ------------------------------------------------------------------
    # Prompt construction
    # ------------------------------------------------------------------

    def _build_prompt(
        self,
        user_message: str,
        context: str | None = None,
    ) -> str:
        """Assemble the full prompt sent to the LLM.

        The prompt is structured as follows:

        1. **System prompt** — sets the behavioural context.
        2. **Conversation history** — prior user/assistant exchanges.
        3. **Optional context block** — e.g. formatted KPI data.
        4. **Current user message**.

        Parameters
        ----------
        user_message:
            The latest question or instruction from the operator.
        context:
            Optional structured data or background information to inject
            before the user message.

        Returns
        -------
        str
            A single string ready to be passed to ``ILLMService.generate_response``.
        """
        parts: list[str] = [
            f"[SYSTEM]\n{self.SYSTEM_PROMPT}\n",
        ]

        # Replay conversation history
        if self._conversation_history:
            parts.append("[CONVERSATION HISTORY]")
            for entry in self._conversation_history:
                role = entry["role"].upper()
                parts.append(f"{role}: {entry['content']}")
            parts.append("")  # blank separator

        # Inject optional context (e.g. KPI tables, vessel metadata)
        if context:
            parts.append(f"[CONTEXT]\n{context}\n")

        parts.append(f"[USER]\n{user_message}\n")
        parts.append("[ASSISTANT]")

        return "\n".join(parts)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def query(
        self,
        user_message: str,
        context: str | None = None,
    ) -> str:
        """Send a query to the logistics AI and return the response.

        The exchange is recorded in conversation history so that
        subsequent queries benefit from prior context.

        Parameters
        ----------
        user_message:
            The operator's question or instruction.
        context:
            Optional structured data to include alongside the query.

        Returns
        -------
        str
            The AI-generated response.
        """
        logger.debug("User query: %s", user_message[:120])

        prompt = self._build_prompt(user_message, context)
        response = self._llm_service.generate_response(prompt)

        # Persist to conversation memory
        self._conversation_history.append(
            {"role": "user", "content": user_message}
        )
        self._conversation_history.append(
            {"role": "assistant", "content": response}
        )

        logger.info(
            "Query processed — history depth=%d exchanges",
            len(self._conversation_history) // 2,
        )
        return response

    def analyze_kpis(self, kpis: list[KPIResult]) -> str:
        """Feed KPI results to the LLM for insights and recommendations.

        The KPIs are formatted into a human-readable table and injected
        as context.  The LLM is then asked to identify trends, flag
        anomalies, and suggest operational improvements.

        Parameters
        ----------
        kpis:
            A list of :class:`KPIResult` objects — typically one per
            vessel in the current analysis window.

        Returns
        -------
        str
            The AI-generated analysis narrative.
        """
        if not kpis:
            return "No KPI data provided for analysis."

        # Build a structured text summary of KPIs
        lines: list[str] = ["=== KPI Summary ==="]
        for kpi in kpis:
            lines.append(f"\nVessel: {kpi.vessel_name}")
            lines.append(f"  Cargo type         : {kpi.cargo_type}")
            lines.append(f"  Total tonnage      : {kpi.total_tonnage:,.0f} t")
            lines.append(f"  Discharge days     : {kpi.total_discharge_days}")
            lines.append(f"  Avg tonnage/day    : {kpi.avg_tonnage_per_day:,.1f} t")
            lines.append(f"  Max tonnage/day    : {kpi.max_tonnage_per_day:,.1f} t")
            lines.append(f"  Min tonnage/day    : {kpi.min_tonnage_per_day:,.1f} t")
            lines.append(f"  Discharge cadence  : {kpi.discharge_cadence:,.1f} t/day")
            lines.append(f"  Efficiency ratio   : {kpi.efficiency_ratio:.1%}")
            lines.append(f"  Avg truck rollout  : {kpi.avg_truck_rollout:.0f} trucks/day")

        context = "\n".join(lines)

        user_message = (
            "Please analyse the KPI data provided above.  Identify the "
            "best- and worst-performing vessels, highlight any anomalies or "
            "inefficiencies, and provide concrete, actionable recommendations "
            "to improve discharge cadence and truck rollout operations."
        )

        return self.query(user_message, context=context)

    def reset_conversation(self) -> None:
        """Clear the conversation history.

        This is useful when starting a new analysis session or switching
        to a different operational context.
        """
        self._conversation_history.clear()
        logger.info("Conversation history cleared.")

    def get_conversation_history(self) -> list[dict[str, str]]:
        """Return a deep copy of the conversation history.

        Returns
        -------
        list[dict[str, str]]
            Each element is a dict with keys ``role`` (``'user'`` or
            ``'assistant'``) and ``content``.
        """
        return deepcopy(self._conversation_history)

    def generate_orm_query(self, user_message: str) -> str:
        """Translate a user message into a SQLAlchemy ORM query string.
        
        Uses a specialized prompt to restrict the LLM to outputting only
        valid Python code (or "NONE").
        """
        logger.debug("Generating ORM query for: %s", user_message[:80])
        prompt = f"[SYSTEM]\n{self.ORM_SYSTEM_PROMPT}\n\n[USER]\n{user_message}\n[ASSISTANT]"
        
        # Bypass conversation memory for this structural task
        response = self._llm_service.generate_response(prompt).strip()
        
        # Clean up any potential markdown backticks that the LLM might stubbornly add
        if response.startswith("```"):
            lines = response.split("\n")
            if len(lines) >= 2:
                # Remove the first line (e.g. ```python) and the last line (```)
                response = "\n".join(lines[1:]).strip()
                if response.endswith("```"):
                    response = response[:-3].strip()
        
        return response
