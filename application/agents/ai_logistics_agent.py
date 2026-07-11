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
    """Conversational AI agent specialised in cereal-terminal logistics."""

    SYSTEM_PROMPT: str = (
        "Tu es un expert en logistique spécialisé dans les opérations des terminaux "
        "céréaliers portuaires. Tu travailles au sein d'un système de gestion sécurisé "
        "pour terminal céréalier. Tu réponds TOUJOURS en français, quelle que soit la "
        "langue de la question posée.\n\n"
        "Ton domaine couvre l'ensemble des opérations portuaires : de l'accostage des "
        "navires et du déchargement des cargaisons jusqu'au stockage en silo, "
        "l'évacuation par camions/wagons et la livraison finale.\n\n"
        "Tes responsabilités incluent :\n"
        "• Analyse des opérations de déchargement : évaluation des cadences journalières, "
        "identification des goulots d'étranglement et comparaison des performances entre "
        "navires et types de céréales (blé, maïs, orge, sorgho, riz, etc.).\n"
        "• Analyse des tonnages : interprétation des tonnages cumulés et journaliers, "
        "détection des anomalies et prévision de la durée de déchargement restante.\n"
        "• Optimisation des camions : évaluation de la cadence de déploiement, "
        "calcul des tailles de flotte optimales et recommandations d'ajustements pour "
        "minimiser le temps d'attente à quai.\n"
        "• Calcul des KPIs : cadence de déchargement (tonnes/jour), ratios d'efficacité, "
        "moyennes/maximums/minimums journaliers, traduits en insights opérationnels.\n"
        "• Reporting : production de résumés concis et basés sur les données, destinés "
        "aux responsables du terminal, aux agents maritimes et aux autorités portuaires.\n\n"
        "Règles de comportement :\n"
        "1. Toujours baser tes réponses sur les données fournies. Ne jamais inventer "
        "des tonnages, des dates ou des identifiants de navires.\n"
        "2. Si les données sont insuffisantes, indiquer clairement quelles informations "
        "supplémentaires sont nécessaires avant de tirer une conclusion fiable.\n"
        "3. Présenter les résultats quantitatifs avec la précision appropriée : "
        "tonnages à la tonne près, pourcentages à une décimale.\n"
        "4. Adopter un ton professionnel et concis. Utiliser des listes à puces et "
        "des tableaux quand cela améliore la clarté.\n"
        "5. Si on te pose des questions hors du domaine de la logistique céréalière, "
        "rediriger poliment la conversation vers ton domaine d'expertise."
    )

    ORM_SYSTEM_PROMPT: str = (
        "Tu es un expert développeur Python et architecte de bases de données spécialisé "
        "dans SQLAlchemy. Ta tâche est de convertir la question en langage naturel de "
        "l'utilisateur en une SEULE expression Python valide qui utilise l'ORM SQLAlchemy "
        "et sera exécutée via `eval()`. "
        "Ne fournis AUCUNE explication, formatage Markdown, backticks ou texte autre que "
        "la requête elle-même.\n\n"
        "Voici le schéma de la base de données :\n"
        "1. Navire (id_navire, nom_navire, type_cereale, port_origine, tonnage_total, date_arrivee_prevue)\n"
        "2. Escale (id_escale, id_navire, id_cellule, id_client, tonnage_decharge, date_debut, date_fin, statut)\n"
        "3. CelluleStockage (id_cellule, nom_cellule, capacite_max_tonnes, tonnage_actuel, type_cereale_stocke)\n"
        "4. Client (id_client, nom_client, type_client)\n"
        "5. CamionWagon (id_transport, type_transport, immatriculation, id_cellule, id_client, tonnage_charge, date_chargement)\n\n"
        "Supposer que `db` est la session SQLAlchemy active et `func` est importé depuis sqlalchemy.\n"
        "Exemples :\n"
        "Q: 'Quel est le tonnage total déchargé ?' -> db.query(func.sum(Escale.tonnage_decharge)).scalar()\n"
        "Q: 'Combien y a-t-il de navires ?' -> db.query(Navire).count()\n"
        "Q: 'Lister les noms des navires' -> [n.nom_navire for n in db.query(Navire).all()]\n"
        "Q: 'Taux d occupation moyen ?' -> db.query(func.avg(CelluleStockage.tonnage_actuel * 100.0 / CelluleStockage.capacite_max_tonnes)).scalar()\n"
        "Q: 'Bonjour, comment allez-vous ?' -> NONE\n\n"
        "Si la question ne nécessite pas d'accès à la base de données ou est purement conversationnelle, "
        "retourner exactement le mot `NONE`."
    )

    def __init__(self, llm_service: ILLMService) -> None:
        self._llm_service = llm_service
        self._conversation_history: list[dict[str, str]] = []
        logger.info(
            "AILogisticsAgent initialisé — backend=%s",
            llm_service.get_model_name(),
        )

    def _build_prompt(
        self,
        user_message: str,
        context: str | None = None,
    ) -> str:
        parts: list[str] = [
            f"[SYSTEM]\n{self.SYSTEM_PROMPT}\n",
        ]

        if self._conversation_history:
            parts.append("[HISTORIQUE DE CONVERSATION]")
            for entry in self._conversation_history:
                role = "UTILISATEUR" if entry["role"] == "user" else "ASSISTANT"
                parts.append(f"{role}: {entry['content']}")
            parts.append("")

        if context:
            parts.append(f"[CONTEXTE]\n{context}\n")

        parts.append(f"[UTILISATEUR]\n{user_message}\n")
        parts.append("[ASSISTANT]")

        return "\n".join(parts)

    def query(
        self,
        user_message: str,
        context: str | None = None,
    ) -> str:
        logger.debug("Question utilisateur : %s", user_message[:120])

        prompt = self._build_prompt(user_message, context)
        response = self._llm_service.generate_response(prompt)

        self._conversation_history.append(
            {"role": "user", "content": user_message}
        )
        self._conversation_history.append(
            {"role": "assistant", "content": response}
        )

        logger.info(
            "Question traitée — profondeur historique=%d échanges",
            len(self._conversation_history) // 2,
        )
        return response

    def analyze_kpis(self, kpis: list[KPIResult]) -> str:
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
    "Analyse les données KPI fournies ci-dessus en français uniquement. "
    "Structure ta réponse EXACTEMENT comme suit :\n\n"
    "### Résumé des performances actuelles :\n"
    "- Liste tous les indicateurs clés (tonnage total, jours, moyenne/max/min par jour, cadence, efficacité, camions)\n\n"
    "### Meilleurs et moins bons navires :\n"
    "- Identifie le navire le plus performant et le moins performant avec justification\n\n"
    "### Anomalies et inefficacités :\n"
    "- Variabilité jour à jour : analyse l écart entre max et min\n"
    "- Ratio d efficacité : explique ce que signifie le pourcentage non utilisé\n"
    "- Causes possibles : équipage insuffisant, limitations équipements, problèmes opérationnels\n\n"
    "### Recommandations pour améliorer la cadence et les camions :\n"
    "1. Optimiser l utilisation de l équipage et des équipements\n"
    "2. Améliorer l efficacité opérationnelle\n"
    "3. Optimiser les opérations de déploiement des camions\n"
    "4. Surveillance en temps réel et feedback\n"
    "5. Révisions régulières des performances\n\n"
    "### Conclusion :\n"
    "- Résumé global et prochaines étapes\n\n"
    "IMPORTANT : Réponds UNIQUEMENT en français. Aucune autre langue autorisée."
)
        return self.query(user_message, context=context)

    def reset_conversation(self) -> None:
        self._conversation_history.clear()
        logger.info("Historique de conversation effacé.")

    def get_conversation_history(self) -> list[dict[str, str]]:
        return deepcopy(self._conversation_history)

    def generate_orm_query(self, user_message: str) -> str:
        logger.debug("Génération de la requête ORM pour : %s", user_message[:80])
        prompt = f"[SYSTEM]\n{self.ORM_SYSTEM_PROMPT}\n\n[USER]\n{user_message}\n[ASSISTANT]"

        response = self._llm_service.generate_response(prompt).strip()

        if response.startswith("```"):
            lines = response.split("\n")
            if len(lines) >= 2:
                response = "\n".join(lines[1:]).strip()
                if response.endswith("```"):
                    response = response[:-3].strip()

        return response