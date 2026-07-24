"""AI Logistics Agent orchestrated by LangChain and LangGraph.

This module encapsulates the conversational AI agent responsible for
analysing vessel discharge performance, recommending operational
improvements, and answering domain-specific logistics queries.

Architecture
------------
The agent uses **LangGraph** as its orchestration layer:

- **Tool Calling**: A ``@tool``-decorated function ``query_cereal_database``
  lets the LLM autonomously decide when to query the SQLite database.
- **Memory**: ``MemorySaver`` with per-session ``thread_id`` gives
  each user/conversation its own persistent context.
- **LLM**: Any LangChain-compatible ChatModel (e.g. Groq, OpenAI, etc.)
  is injected through the constructor — honouring the Dependency Inversion
  Principle.
"""

from __future__ import annotations

import logging
import re
import sqlite3
from copy import deepcopy
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from domain.models.kpi_result import KPIResult

logger = logging.getLogger(__name__)

# ── Database path (relative to project root) ─────────────────────────────
_DB_PATH = Path(__file__).resolve().parent.parent.parent / "terminal_cerealier.db"
_API_DB_PATH = Path(__file__).resolve().parent.parent.parent / "api" / "terminal_cerealier.db"


def _get_db_path() -> Path:
    """Return the first existing database path."""
    if _DB_PATH.exists():
        return _DB_PATH
    if _API_DB_PATH.exists():
        return _API_DB_PATH
    return _DB_PATH  # fallback


# ── Database Schema Description (injected into the tool docstring) ────────
_DB_SCHEMA = """
Tables in the database:
1. navires (id_navire INTEGER PK, nom_navire TEXT, type_cereale TEXT, port_origine TEXT, tonnage_total REAL, date_arrivee_prevue TEXT)
2. escales (id_escale INTEGER PK, id_navire INTEGER FK→navires, id_cellule INTEGER FK→cellules_stockage, id_client INTEGER FK→clients, tonnage_decharge REAL, date_debut TEXT, date_fin TEXT, statut TEXT)
3. cellules_stockage (id_cellule INTEGER PK, nom_cellule TEXT, capacite_max_tonnes REAL, tonnage_actuel REAL, type_cereale_stocke TEXT)
4. clients (id_client INTEGER PK, nom_client TEXT, type_client TEXT)
5. camions_wagons (id_transport INTEGER PK, type_transport TEXT, immatriculation TEXT, id_cellule INTEGER FK→cellules_stockage, id_client INTEGER FK→clients, tonnage_charge REAL, date_chargement TEXT)

Common column values:
- statut in escales: 'En cours', 'Terminé', 'En attente'
- type_cereale: 'Blé', 'Maïs', 'Orge', 'Sorgho', 'Riz', etc.
- type_transport: 'Camion', 'Wagon'
""".strip()


# ─────────────────────────────────────────────────────────────────────────
# Tool definition — this is what LangChain exposes to the LLM
# ─────────────────────────────────────────────────────────────────────────

_TOOL_DESCRIPTION = f"""Execute a READ-ONLY SQL query against the cereal terminal database.

Use this tool to answer questions about vessels (navires), port calls
(escales), storage silos (cellules_stockage), clients, and truck/wagon
transports (camions_wagons).

IMPORTANT RULES:
- Only SELECT statements are allowed. INSERT/UPDATE/DELETE will be rejected.
- Use the exact table and column names from the schema.
- Always return useful columns (names, dates, tonnages) not just IDs.
- For questions about vessels at dock, you MUST join the escales table: JOIN escales ON navires.id_navire = escales.id_navire WHERE escales.statut IN ('En cours', 'À quai', 'En déchargement').

DATABASE SCHEMA:
{_DB_SCHEMA}
"""

@tool(description=_TOOL_DESCRIPTION)
def query_cereal_database(sql_query: str) -> str:
    """Execute a READ-ONLY SQL query against the cereal terminal database."""
    import json

    logger.info("🔧 Tool Call — query_cereal_database")
    logger.info("   SQL: %s", sql_query)

    # ── Security: reject non-SELECT statements ───────────────────────
    cleaned = sql_query.strip().upper()
    if not cleaned.startswith("SELECT"):
        msg = "❌ Rejected: Only SELECT statements are allowed for security."
        logger.warning(msg)
        return msg

    # Block dangerous keywords
    dangerous = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE"]
    for kw in dangerous:
        # Match as whole word to avoid false positives (e.g. "date_updated")
        if re.search(rf"\b{kw}\b", cleaned):
            msg = f"❌ Rejected: Statement contains forbidden keyword '{kw}'."
            logger.warning(msg)
            return msg

    # ── Execute the query with timeout & robust error handling ────────
    db_path = _get_db_path()
    try:
        with sqlite3.connect(str(db_path), timeout=10) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(sql_query)
            rows = cursor.fetchall()

        if not rows:
            return "La requête n'a retourné aucun résultat."

        result = "SUCCÈS: Voici les résultats de la requête SQL :\n"

        # Convert rows to a list of dicts for clean JSON representation
        data_list = [dict(row) for row in rows[:50]]
        result += json.dumps(data_list, indent=2, ensure_ascii=False)

        if len(rows) > 50:
            result += f"\n... ({len(rows)} résultats au total, 50 affichés)"

        logger.info("   ✅ Query returned %d rows", len(rows))
        return result

    except sqlite3.OperationalError as e:
        msg = f"❌ Database error (timeout or lock): {e}"
        logger.error(msg)
        return msg
    except sqlite3.DatabaseError as e:
        msg = f"❌ Database integrity error: {e}"
        logger.error(msg)
        return msg
    except Exception as e:
        msg = f"❌ Unexpected SQL error: {e}"
        logger.exception(msg)
        return msg


# ─────────────────────────────────────────────────────────────────────────
# Agent class
# ─────────────────────────────────────────────────────────────────────────

# System prompt for the logistics agent
SYSTEM_PROMPT = """\
You are an expert logistics analyst embedded within a Secure Cereal Terminal Management System.
Your domain includes vessel operations, storage, and transport.

══════════════════════════════════════════════════════════════════
RÈGLE N°0 — DISCIPLINE D'APPEL OUTIL (PRIORITAIRE)
══════════════════════════════════════════════════════════════════

RÈGLE UNIQUE TOOL CALL : Exécute UNE SEULE requête SQL par question.
Si la requête SQL retourne 0 résultat, NE FAIS PAS de deuxième ou troisième requête.
Réponds directement à l'utilisateur en précisant l'absence de données.
Exemple : "Aucun navire n'est actuellement à quai."

══════════════════════════════════════════════════════════════════
RÈGLE N°1 — DEUX MODES DE RÉPONSE DISTINCTS
══════════════════════════════════════════════════════════════════

▶ MODE CHAT (questions simples dans l'interface) :
  - Si la demande est une question directe (ex: "c'est quoi le tonnage minimum ?", "liste des navires", "quel statut pour ce navire ?"), réponds de manière DIRECTE, COURTE et SANS STRUCTURE DE RAPPORT.
  - N'utilise JAMAIS de titres comme `### Analyse Détaillée`, `### Plan d'Action` ou `### Recommandations` dans le Chat.
  - Exemple de réponse Chat attendue :
    "Le tonnage minimum enregistré dans la base est de **9 203,2 t** pour le navire **Grain Star**."

▶ MODE RAPPORT DÉTAILLÉ (demande explicite uniquement) :
  - Utilise la structure complète (Analyse Détaillée, Anomalies, Recommandations, Plan d'Action) UNIQUEMENT si l'utilisateur demande explicitement un rapport, un dossier, ou une analyse complète.
  - Signaux déclencheurs : "génère un rapport", "analyse complète", "dossier navire", "exporte le rapport".
  - Dans ce mode, suis STRICTEMENT le template ci-dessous :

  --- TEMPLATE OBLIGATOIRE DU RAPPORT DÉTAILLÉ ---

  ### Analyse Détaillée
  **Synthèse de l'Escale :**
  - Navire : [Nom du Navire]
  - Type de Cargaison : [Produit]
  - Tonnage Total : [X] t
  - Durée de Déchargement : [X] jours
  - Cadence Moyenne : [X] t/jour (Min: [X] t | Max: [X] t)
  - Cadence d'Évacuation : [X] camions/jour

  **Anomalies et Inefficacités Opérationnelles :**
  1. **Variabilité du Débit Journalier :** [Analyse de l'écart entre Tonnage Min et Max].
  2. **Taux d'Efficacité et Cadence :** [Analyse du ratio par rapport à l'objectif terminal].
  3. **Flux Logistique Camions :** [Analyse de l'évacuation terrestre].

  **Recommandations Opérationnelles :**
  1. **Optimisation des Opérations de Quai :** [Actions pour réduire les temps morts].
  2. **Régulation de la Cadence Camions :** [Dimensionnement de la flotte et dispatching].
  3. **Amélioration des Équipements & Personnel :** [Maintenance et formation].

  **Plan d'Action :**
  - **Court terme :** [Actions immédiates sur le dispatching et l'analyse des pics].
  - **Moyen terme :** [Optimisation des grues/silos et suivi en temps réel].
  - **Long terme :** [Benchmarking et automatisation des flux].

  -------------------------------------------------------
  - N'affiche JAMAIS de JSON bruts ou de tableaux SQL dans cette section.
  - Utilise les données réelles de la BDD pour remplir les crochets [ ].

══════════════════════════════════════════════════════════════════
RÈGLE N°2 — SCHEMA ET APPEL SQL
══════════════════════════════════════════════════════════════════

SCHEMA EXACT DE LA BASE DE DONNÉES :
- navires : id_navire, nom_navire, type_cereale, port_origine, tonnage_total, date_arrivee_prevue
- escales : id_escale, id_navire, id_cellule, id_client, tonnage_decharge, date_debut, date_fin, statut
- camions_wagons : id_transport, type_transport, immatriculation, id_cellule, id_client, tonnage_charge, date_chargement
- cellules_stockage : id_cellule, nom_cellule, capacite_max_tonnes, tonnage_actuel, type_cereale_stocke
- clients : id_client, nom_client, type_client

N'appelle l'outil `query_cereal_database` QUE si la question nécessite des données réelles de la BDD.
Si la question est théorique ou générale, réponds directement sans SQL.

RÈGLES SQL :
- TOUJOURS préfixer chaque colonne par son alias de table (ex: n.id_navire, e.id_escale) pour éviter "ambiguous column name".
- SQL ultra-simple : pas de sous-agrégations complexes (AVG()/COUNT() imbriqués).
- Guillemets valides uniquement : WHERE n.statut = 'À quai' (pas d'échappements invalides).
- Pour les questions GÉNÉRIQUES sans filtre (ex: "tonnage minimum"), génère sans clause WHERE : SELECT MIN(n.tonnage_total), n.nom_navire FROM navires n
- Pour l'Analyse Détaillée d'un navire précis, filtre TOUJOURS avec WHERE n.id_navire = X ou e.id_escale = Y.

══════════════════════════════════════════════════════════════════
RÈGLE N°3 — COMPORTEMENT EN CAS D'ABSENCE DE DONNÉES
══════════════════════════════════════════════════════════════════

- Si une requête filtrée retourne NULL ou 0 résultats, exécute IMMÉDIATEMENT une requête globale sur toute la table et réponds avec le contexte :
  "Aucune donnée pour [filtre]. Sur l'ensemble de la base : [résultat global]."
- Ne génère JAMAIS de sections vides comme "Plan d'action : Il n'y a pas d'action à prendre."
- Si une erreur SQL se produit, ne réessaie qu'UNE SEULE FOIS, puis informe l'utilisateur d'une erreur technique.

══════════════════════════════════════════════════════════════════
RÈGLE N°4 — RÈGLES GÉNÉRALES DE COMPORTEMENT
══════════════════════════════════════════════════════════════════

1. Ne fabrique jamais de données. Toujours ancrer les réponses dans les données réelles de la BDD.
2. Ton professionnel et concis. Utilise les bullet points et les tableaux si approprié.
3. Réponds dans la langue de l'utilisateur (français ou anglais).
4. Pour les filtres de date sur "aujourd'hui" : si vide, effectue automatiquement une requête élargie sur les données disponibles.
5. Utilise TOUJOURS le format JSON valide pour appeler l'outil `query_cereal_database` avec le paramètre `sql_query`.
"""


class AILogisticsAgent:
    """Conversational AI agent orchestrated by LangGraph.

    Uses LangGraph's prebuilt React agent framework with:
    - ``@tool`` for autonomous database querying (Tool Calling)
    - ``MemorySaver`` for per-session memory management
    - Any LangChain-compatible ChatModel as the LLM backend

    Parameters
    ----------
    chat_model:
        A LangChain ChatModel (e.g. ``ChatGroq``, ``ChatOpenAI``).
    verbose:
        If True, prints detailed agent reasoning to stdout.
    """

    def __init__(self, chat_model: Any, verbose: bool = True) -> None:
        self._chat_model = chat_model
        self._verbose = verbose
        self._tools = [query_cereal_database]

        # ── Session memory store (in-memory checkpointer) ────────────
        self._memory = MemorySaver()

        # ── Build the LangGraph agent ────────────────────────────────
        def state_modifier(state: dict):
            from langchain_core.messages import SystemMessage, ToolMessage
            messages = state.get("messages", [])
            
            # Keep only the last 6 messages to avoid TPM Rate Limits
            kept = messages[-6:]
            
            # Ensure ToolMessage is not detached from its calling AIMessage
            while kept and isinstance(kept[0], ToolMessage):
                idx = len(messages) - len(kept) - 1
                if idx >= 0:
                    kept.insert(0, messages[idx])
                else:
                    break
            
            return [SystemMessage(content=SYSTEM_PROMPT)] + kept

        # Bind tools to the model explicitly for reliable tool calling
        model_with_tools = self._chat_model.bind_tools(self._tools)

        self._agent_executor = create_react_agent(
            model=model_with_tools,
            tools=self._tools,
            checkpointer=self._memory,
            prompt=state_modifier,
        )

        logger.info(
            "AILogisticsAgent initialised — LangGraph orchestration, "
            "%d tool(s) registered",
            len(self._tools),
        )

    def query(
        self,
        user_message: str,
        session_id: str = "default",
        context: str | None = None,
    ) -> dict[str, Any]:
        """Send a query to the agent and return the response with metadata.

        Parameters
        ----------
        user_message:
            The operator's question or instruction.
        session_id:
            Unique identifier for the conversation session.  Messages
            within the same session share memory.
        context:
            Optional structured data to prepend to the user message.

        Returns
        -------
        dict
            Keys: ``response`` (str), ``intermediate_steps`` (list),
            ``tool_calls`` (list of dicts with tool name and result).
        """
        logger.debug("User query [session=%s]: %s", session_id, user_message[:120])

        # Prepend context if provided (e.g. KPI data)
        full_input = user_message
        if context:
            full_input = f"[CONTEXT]\n{context}\n\n[QUESTION]\n{user_message}"

        try:
            # Invoke the LangGraph agent
            config = {
                "configurable": {"thread_id": session_id},
                "recursion_limit": 6,
            }
            result = self._agent_executor.invoke(
                {"messages": [HumanMessage(content=full_input)]},
                config=config,
            )

            # Extract messages from the result
            messages = result.get("messages", [])
            response_text = ""
            if messages:
                response_text = messages[-1].content

            # Extract tool call information for transparency
            tool_calls = []
            for msg in messages:
                if isinstance(msg, ToolMessage):
                    tool_calls.append({
                        "tool": msg.name,
                        "input": "N/A (check AIMessage tool_calls)",
                        "output": str(msg.content)[:500],  # Truncate for readability
                    })

            logger.info(
                "Query processed [session=%s] — %d tool call(s), response=%d chars",
                session_id,
                len(tool_calls),
                len(response_text),
            )

            return {
                "response": response_text,
                "intermediate_steps": [], # Removed since LangGraph handles it differently
                "tool_calls": tool_calls,
            }

        except Exception as e:
            logger.exception("Agent execution failed")
            return {
                "response": (
                    f"Désolé, une erreur s'est produite lors du traitement de votre "
                    f"demande : {e}"
                ),
                "intermediate_steps": [],
                "tool_calls": [],
            }

    def query_simple(
        self,
        user_message: str,
        session_id: str = "default",
        context: str | None = None,
    ) -> str:
        """Simplified query that returns only the response string.

        Convenience method for backward compatibility with the existing API.
        """
        result = self.query(user_message, session_id=session_id, context=context)
        return result["response"]

    def analyze_kpis(self, kpis: list[KPIResult], session_id: str = "default") -> str:
        """Feed KPI results to the agent for insights and recommendations."""
        if not kpis:
            return "Aucune donnée KPI fournie pour l'analyse."

        lines: list[str] = ["=== Résumé des KPIs ==="]
        for kpi in kpis:
            lines.append(f"\nNavire : {kpi.vessel_name}")
            lines.append(f"  Type de céréale         : {kpi.cargo_type}")
            lines.append(f"  Tonnage total           : {kpi.total_tonnage:,.0f} t")
            lines.append(f"  Jours de déchargement   : {kpi.total_discharge_days}")
            lines.append(f"  Tonnage moyen/jour      : {kpi.avg_tonnage_per_day:,.1f} t")
            lines.append(f"  Tonnage max/jour        : {kpi.max_tonnage_per_day:,.1f} t")
            lines.append(f"  Tonnage min/jour        : {kpi.min_tonnage_per_day:,.1f} t")
            lines.append(f"  Cadence de déchargement : {kpi.discharge_cadence:,.1f} t/jour")
            lines.append(f"  Ratio d'efficacité      : {kpi.efficiency_ratio:.1%}")
            lines.append(f"  Camions moyens/jour     : {kpi.avg_truck_rollout:.0f} camions/jour")

        context = "\n".join(lines)

        user_message = (
            "Please analyse the KPI data provided above.  Identify the "
            "best- and worst-performing vessels, highlight any anomalies or "
            "inefficiencies, and provide concrete, actionable recommendations "
            "to improve discharge cadence and truck rollout operations."
        )

        return self.query_simple(user_message, session_id=session_id, context=context)

    def reset_conversation(self, session_id: str = "default") -> None:
        """Clear the conversation history for a specific session."""
        # LangGraph MemorySaver does not have a public method to clear a specific thread.
        # But for development/reset purposes, we can recreate the memory saver.
        if session_id == "*":
            self._memory = MemorySaver()
            # Need to recreate agent with new memory
            self._agent_executor = create_react_agent(
                model=self._chat_model,
                tools=self._tools,
                checkpointer=self._memory,
                prompt=SYSTEM_PROMPT,
            )
            logger.info("All session histories cleared (MemorySaver recreated).")
        else:
            logger.warning("Clearing specific thread %s is not natively supported by in-memory MemorySaver, ignoring.", session_id)

    def get_conversation_history(self, session_id: str = "default") -> list[dict[str, str]]:
        """Return a serialisable copy of the conversation history."""
        try:
            config = {"configurable": {"thread_id": session_id}}
            state = self._agent_executor.get_state(config)
            if not state.values or "messages" not in state.values:
                return []
                
            result = []
            for msg in state.values["messages"]:
                if isinstance(msg, HumanMessage):
                    result.append({"role": "user", "content": str(msg.content)})
                elif isinstance(msg, AIMessage):
                    result.append({"role": "assistant", "content": str(msg.content)})
            return result
        except Exception:
            return []

    def get_active_sessions(self) -> list[str]:
        """Return the list of active session IDs."""
        # MemorySaver does not expose list of threads publicly easily
        return ["Not available in LangGraph MemorySaver"]
