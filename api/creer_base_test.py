"""
Script de creation de la base de donnees fictive pour le terminal cerealier.
Genere une base SQLite avec des donnees realistes adaptees au vocabulaire Synertek :
navires, escales, cellules de stockage, camions/wagons, tonnages.

Usage : python creer_base_test.py
Resultat : un fichier terminal_cerealier.db pret a etre utilise par l'API FastAPI.
"""

import sqlite3
import random
from datetime import datetime, timedelta

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
DB_NAME = "terminal_cerealier.db"
NB_NAVIRES = 25
NB_CELLULES = 12
NB_CAMIONS_WAGONS = 40

# ─── DONNEES DE BASE POUR LA GENERATION ──────────────────────────────────────
NOMS_NAVIRES = [
    "Atlas Grain", "Neptune Cargo", "Ocean Wheat", "Maritime Star", "Cerea Express",
    "Golden Harvest", "Blue Horizon", "Sea Tonnage", "Grain Voyager", "Pacific Cereal",
    "Atlantic Wheat", "Mediterraneo", "Silo Carrier", "Wheat Pioneer", "Ocean Drift",
    "Cargo Master", "Grain King", "Sea Harvest", "Nordic Wheat", "Saharan Star",
    "Continental Grain", "Imperial Cereal", "Royal Harvest", "Free Trader", "Cereal Link"
]

TYPES_CEREALES = ["Ble tendre", "Ble dur", "Mais", "Orge", "Soja"]
PORTS_ORIGINE = ["Rouen (France)", "Odessa (Ukraine)", "New Orleans (USA)", "Hambourg (Allemagne)", "Constanta (Roumanie)"]
CLIENTS = ["Moulin Atlas", "Cereal Maroc SA", "Agro Industries", "Grand Moulin Casablanca", "Nutrimax", "Silo Express"]
STATUTS_ESCALE = ["En attente", "En cours dechargement", "Termine", "Programme"]

# ─── CREATION DE LA BASE ──────────────────────────────────────────────────────
def creer_base():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()

    # Suppression des tables si elles existent (pour pouvoir relancer le script)
    cur.execute("DROP TABLE IF EXISTS navires")
    cur.execute("DROP TABLE IF EXISTS escales")
    cur.execute("DROP TABLE IF EXISTS cellules_stockage")
    cur.execute("DROP TABLE IF EXISTS camions_wagons")
    cur.execute("DROP TABLE IF EXISTS clients")

    # ── TABLE CLIENTS ──
    cur.execute("""
        CREATE TABLE clients (
            id_client INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_client TEXT NOT NULL,
            type_client TEXT
        )
    """)
    for client in CLIENTS:
        cur.execute("INSERT INTO clients (nom_client, type_client) VALUES (?, ?)",
                     (client, random.choice(["Moulin", "Negociant", "Industriel"])))

    # ── TABLE NAVIRES ──
    cur.execute("""
        CREATE TABLE navires (
            id_navire INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_navire TEXT NOT NULL,
            type_cereale TEXT,
            port_origine TEXT,
            tonnage_total REAL,
            date_arrivee_prevue TEXT
        )
    """)
    date_depart = datetime(2026, 1, 1)
    for nom in NOMS_NAVIRES:
        date_arrivee = date_depart + timedelta(days=random.randint(0, 170))
        cur.execute("""
            INSERT INTO navires (nom_navire, type_cereale, port_origine, tonnage_total, date_arrivee_prevue)
            VALUES (?, ?, ?, ?, ?)
        """, (
            nom,
            random.choice(TYPES_CEREALES),
            random.choice(PORTS_ORIGINE),
            round(random.uniform(8000, 45000), 1),
            date_arrivee.strftime("%Y-%m-%d")
        ))

    # ── TABLE CELLULES DE STOCKAGE ──
    cur.execute("""
        CREATE TABLE cellules_stockage (
            id_cellule INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_cellule TEXT NOT NULL,
            capacite_max_tonnes REAL,
            tonnage_actuel REAL,
            type_cereale_stocke TEXT
        )
    """)
    for i in range(1, NB_CELLULES + 1):
        capacite = round(random.uniform(3000, 8000), 1)
        cur.execute("""
            INSERT INTO cellules_stockage (nom_cellule, capacite_max_tonnes, tonnage_actuel, type_cereale_stocke)
            VALUES (?, ?, ?, ?)
        """, (
            f"Cellule {i:02d}",
            capacite,
            round(random.uniform(0, capacite), 1),
            random.choice(TYPES_CEREALES)
        ))

    # ── TABLE ESCALES (navire arrive, decharge dans une ou plusieurs cellules) ──
    cur.execute("""
        CREATE TABLE escales (
            id_escale INTEGER PRIMARY KEY AUTOINCREMENT,
            id_navire INTEGER,
            id_cellule INTEGER,
            id_client INTEGER,
            tonnage_decharge REAL,
            date_debut TEXT,
            date_fin TEXT,
            statut TEXT,
            FOREIGN KEY (id_navire) REFERENCES navires (id_navire),
            FOREIGN KEY (id_cellule) REFERENCES cellules_stockage (id_cellule),
            FOREIGN KEY (id_client) REFERENCES clients (id_client)
        )
    """)
    cur.execute("SELECT id_navire, tonnage_total, date_arrivee_prevue FROM navires")
    navires_rows = cur.fetchall()
    cur.execute("SELECT id_cellule FROM cellules_stockage")
    cellules_ids = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT id_client FROM clients")
    clients_ids = [r[0] for r in cur.fetchall()]

    for id_navire, tonnage_total, date_arrivee in navires_rows:
        date_debut = datetime.strptime(date_arrivee, "%Y-%m-%d")
        duree_jours = random.randint(1, 4)
        date_fin = date_debut + timedelta(days=duree_jours)
        cur.execute("""
            INSERT INTO escales (id_navire, id_cellule, id_client, tonnage_decharge, date_debut, date_fin, statut)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            id_navire,
            random.choice(cellules_ids),
            random.choice(clients_ids),
            round(tonnage_total * random.uniform(0.85, 1.0), 1),
            date_debut.strftime("%Y-%m-%d"),
            date_fin.strftime("%Y-%m-%d"),
            random.choice(STATUTS_ESCALE)
        ))

    # ── TABLE CAMIONS / WAGONS (evacuation depuis les cellules) ──
    cur.execute("""
        CREATE TABLE camions_wagons (
            id_transport INTEGER PRIMARY KEY AUTOINCREMENT,
            type_transport TEXT,
            immatriculation TEXT,
            id_cellule INTEGER,
            id_client INTEGER,
            tonnage_charge REAL,
            date_chargement TEXT,
            FOREIGN KEY (id_cellule) REFERENCES cellules_stockage (id_cellule),
            FOREIGN KEY (id_client) REFERENCES clients (id_client)
        )
    """)
    for i in range(NB_CAMIONS_WAGONS):
        type_t = random.choice(["Camion", "Wagon"])
        immat = f"{random.randint(10,99)}-{random.choice(['A','B','C'])}-{random.randint(100,999)}" if type_t == "Camion" else f"WG-{random.randint(1000,9999)}"
        date_charg = datetime(2026, 1, 1) + timedelta(days=random.randint(0, 170))
        cur.execute("""
            INSERT INTO camions_wagons (type_transport, immatriculation, id_cellule, id_client, tonnage_charge, date_chargement)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            type_t,
            immat,
            random.choice(cellules_ids),
            random.choice(clients_ids),
            round(random.uniform(15, 80) if type_t == "Camion" else random.uniform(40, 120), 1),
            date_charg.strftime("%Y-%m-%d")
        ))

    conn.commit()

    # ── VERIFICATION ──
    print(f"Base de donnees '{DB_NAME}' creee avec succes !\n")
    for table in ["clients", "navires", "cellules_stockage", "escales", "camions_wagons"]:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        count = cur.fetchone()[0]
        print(f"  - Table '{table}' : {count} lignes")

    conn.close()


if __name__ == "__main__":
    creer_base()
