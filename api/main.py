"""
API REST du Terminal Cerealier - Synertek
Point d'entree principal de l'application FastAPI, avec authentification JWT.

Lance le serveur avec : uvicorn main:app --reload
Documentation interactive : http://127.0.0.1:8000/docs

Pour utiliser les endpoints proteges depuis /docs :
1. Clique sur le bouton "Authorize" en haut a droite
2. Entre : username = operateur1 / password = synertek2026
3. Clique "Authorize" puis "Close"
4. Tous les endpoints sont maintenant accessibles depuis l'interface
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from auth import (
    authentifier_utilisateur,
    creer_token_acces,
    obtenir_utilisateur_courant,
)

DATABASE_URL = "sqlite:///./terminal_cerealier.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

app = FastAPI(
    title="API Terminal Cerealier - Synertek",
    description="API REST securisee pour la gestion du terminal cerealier portuaire",
    version="0.2.0"
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def accueil():
    return {
        "message": "API Terminal Cerealier Synertek - operationnelle",
        "documentation": "/docs",
        "authentification": "Utilisez POST /token pour obtenir un acces"
    }


@app.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Endpoint d'authentification. Envoie username + password, recoit un token JWT."""
    utilisateur = authentifier_utilisateur(form_data.username, form_data.password)
    if not utilisateur:
        raise HTTPException(status_code=401, detail="Identifiants incorrects")

    token = creer_token_acces(data={"sub": utilisateur["username"], "role": utilisateur["role"]})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/navires")
def lister_navires(utilisateur_courant: dict = Depends(obtenir_utilisateur_courant)):
    """Retourne la liste de tous les navires. Necessite un token JWT valide."""
    db = SessionLocal()
    try:
        resultat = db.execute(text("SELECT * FROM navires")).mappings().all()
        return {"nombre_navires": len(resultat), "navires": [dict(r) for r in resultat]}
    finally:
        db.close()


@app.get("/navires/{id_navire}")
def detail_navire(id_navire: int, utilisateur_courant: dict = Depends(obtenir_utilisateur_courant)):
    """Retourne le detail d'un navire precis. Necessite un token JWT valide."""
    db = SessionLocal()
    try:
        resultat = db.execute(
            text("SELECT * FROM navires WHERE id_navire = :id"),
            {"id": id_navire}
        ).mappings().first()
        if resultat is None:
            raise HTTPException(status_code=404, detail="Navire non trouve")
        return dict(resultat)
    finally:
        db.close()


@app.get("/escales")
def lister_escales(utilisateur_courant: dict = Depends(obtenir_utilisateur_courant)):
    """Retourne la liste de toutes les escales. Necessite un token JWT valide."""
    db = SessionLocal()
    try:
        requete = text("""
            SELECT e.id_escale, n.nom_navire, e.tonnage_decharge,
                   e.date_debut, e.date_fin, e.statut
            FROM escales e
            JOIN navires n ON e.id_navire = n.id_navire
        """)
        resultat = db.execute(requete).mappings().all()
        return {"nombre_escales": len(resultat), "escales": [dict(r) for r in resultat]}
    finally:
        db.close()


@app.get("/tonnages")
def resume_tonnages(utilisateur_courant: dict = Depends(obtenir_utilisateur_courant)):
    """Retourne un resume des tonnages. Necessite un token JWT valide."""
    db = SessionLocal()
    try:
        total = db.execute(text("SELECT SUM(tonnage_decharge) as total FROM escales")).scalar()

        par_cellule = db.execute(text("""
            SELECT c.nom_cellule, c.capacite_max_tonnes, c.tonnage_actuel,
                   ROUND(c.tonnage_actuel * 100.0 / c.capacite_max_tonnes, 1) as taux_occupation_pct
            FROM cellules_stockage c
            ORDER BY taux_occupation_pct DESC
        """)).mappings().all()

        return {
            "tonnage_total_decharge": round(total, 1) if total else 0,
            "occupation_cellules": [dict(r) for r in par_cellule]
        }
    finally:
        db.close()