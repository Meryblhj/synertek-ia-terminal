"""
Pont entre l'API REST (FastAPI + SQLite) et le CadenceAnalyzer.

Ce module remplace `create_mock_data()` : au lieu d'utiliser des donnees
ecrites en dur en Python, il va chercher les vraies donnees via l'API REST
(votre base SQLite, exposee via /navires et /escales), et les transforme
en objets VesselData compatibles avec le CadenceAnalyzer existant.

ATTENTION SUR LES DONNEES JOURNALIERES :
Votre base SQLite (api/) stocke seulement un tonnage TOTAL par escale,
pas un detail jour par jour. Or VesselData a besoin de
daily_discharge_rates et truck_rollouts (une valeur par jour).

Pour combler ce manque sans fausser le calcul des KPIs, ce module REPARTIT
le tonnage total de facon realiste sur la duree de l'escale (avec une
legere variation aleatoire, comme en vrai). C'est une simulation
temporaire en attendant que la vraie base Synertek fournisse un detail
journalier reel.

Usage :
    from api_bridge import charger_navires_depuis_api
    vessels = charger_navires_depuis_api()
    kpis = analyzer.analyze_fleet(vessels)
"""

from __future__ import annotations

import logging
import random
from datetime import date, datetime

import requests

from domain.models.vessel_data import VesselData

logger = logging.getLogger(__name__)

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
API_BASE_URL = "http://127.0.0.1:8000"
API_USERNAME = "operateur1"
API_PASSWORD = "synertek2026"

# Mapping entre les types de cereales en francais (votre BD) et en anglais
# (attendu par le code existant de cargo_type, ex: 'wheat', 'corn', 'barley')
TRADUCTION_CEREALES = {
    "Ble tendre": "wheat",
    "Ble dur": "durum wheat",
    "Mais": "corn",
    "Orge": "barley",
    "Soja": "soybean",
}


def _obtenir_token() -> str:
    """Se connecte a l'API REST et recupere un token JWT valide."""
    reponse = requests.post(
        f"{API_BASE_URL}/token",
        data={"username": API_USERNAME, "password": API_PASSWORD},
        timeout=10,
    )
    reponse.raise_for_status()
    token = reponse.json()["access_token"]
    logger.info("Token JWT obtenu avec succes.")
    return token


def _repartir_tonnage_par_jour(
    tonnage_total: float, nb_jours: int
) -> tuple[list[float], list[int]]:
    """
    Simule une repartition journaliere realiste du tonnage total sur la
    duree de l'escale, avec une legere variation aleatoire (+/- 10%) pour
    que les KPIs (max/min/moyenne) aient un sens.

    Simule egalement le nombre de camions par jour, en estimant qu'un
    camion transporte en moyenne 35 tonnes.
    """
    if nb_jours <= 0:
        nb_jours = 1

    moyenne_par_jour = tonnage_total / nb_jours
    tonnages_jour: list[float] = []
    camions_jour: list[int] = []

    for _ in range(nb_jours):
        variation = random.uniform(0.9, 1.1)
        tonnage_du_jour = round(moyenne_par_jour * variation, 1)
        tonnages_jour.append(tonnage_du_jour)
        camions_jour.append(round(tonnage_du_jour / 35))

    # Ajustement final pour que la somme corresponde exactement au tonnage_total
    ecart = tonnage_total - sum(tonnages_jour)
    tonnages_jour[-1] = round(tonnages_jour[-1] + ecart, 1)

    return tonnages_jour, camions_jour


def charger_navires_depuis_api() -> list[VesselData]:
    """
    Recupere les navires et leurs escales depuis l'API REST, et les
    transforme en une liste d'objets VesselData prets a etre analyses
    par le CadenceAnalyzer.

    Returns
    -------
    list[VesselData]
        Les navires reels de votre base de test, au format attendu par
        l'analyseur de cadences.
    """
    token = _obtenir_token()
    headers = {"Authorization": f"Bearer {token}"}

    reponse_navires = requests.get(f"{API_BASE_URL}/navires", headers=headers, timeout=10)
    reponse_navires.raise_for_status()
    navires_brut = reponse_navires.json()["navires"]

    reponse_escales = requests.get(f"{API_BASE_URL}/escales", headers=headers, timeout=10)
    reponse_escales.raise_for_status()
    escales_brut = reponse_escales.json()["escales"]

    # Indexer les escales par nom de navire pour les retrouver facilement
    escales_par_navire = {e["nom_navire"]: e for e in escales_brut}

    vessels: list[VesselData] = []

    for navire in navires_brut:
        nom = navire["nom_navire"]
        escale = escales_par_navire.get(nom)

        if escale is None:
            logger.warning("Aucune escale trouvee pour le navire '%s' — ignore.", nom)
            continue

        date_debut = date.fromisoformat(escale["date_debut"])
        date_fin = date.fromisoformat(escale["date_fin"])
        nb_jours = max((date_fin - date_debut).days, 1)

        tonnage_decharge = escale["tonnage_decharge"]
        tonnages_jour, camions_jour = _repartir_tonnage_par_jour(tonnage_decharge, nb_jours)

        cargo_type = TRADUCTION_CEREALES.get(navire["type_cereale"], navire["type_cereale"])

        vessel = VesselData(
            vessel_name=nom,
            cargo_type=cargo_type,
            total_tonnage=tonnage_decharge,
            arrival_date=date.fromisoformat(navire["date_arrivee_prevue"]),
            discharge_start=date_debut,
            discharge_end=date_fin,
            daily_discharge_rates=tonnages_jour,
            truck_rollouts=camions_jour,
        )
        vessels.append(vessel)

    logger.info("Charge %d navire(s) reel(s) depuis l'API.", len(vessels))
    return vessels


if __name__ == "__main__":
    # Test rapide en lancement direct du script
    logging.basicConfig(level=logging.INFO)
    navires = charger_navires_depuis_api()
    print(f"\n{len(navires)} navires charges depuis l'API :\n")
    for v in navires[:3]:
        print(f"  - {v.vessel_name} ({v.cargo_type}) : {v.total_tonnage} t sur {v.discharge_day_count} jours")
        print(f"    Tonnage/jour : {v.daily_discharge_rates}")
        print(f"    Camions/jour : {v.truck_rollouts}\n")
