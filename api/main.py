"""
API REST du Terminal Cerealier - Synertek
Point d'entree principal de l'application FastAPI, avec authentification JWT
et integration de l'agent IA logistique.

Lance le serveur avec : uvicorn main:app --reload
Documentation interactive : http://127.0.0.1:8000/docs

Pour utiliser les endpoints proteges depuis /docs :
1. Clique sur le bouton "Authorize" en haut a droite
2. Entre : username = operateur1 / password = synertek2026
3. Clique "Authorize" puis "Close"
4. Tous les endpoints sont maintenant accessibles depuis l'interface
"""

import logging
import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import date
from pathlib import Path

# ── Project root setup ──────────────────────────────────────────────────────
# The AI modules (domain/, infrastructure/, application/) live in the project
# root, one level above this api/ directory.  Add it to sys.path so that
# standard imports like `from domain.models.vessel_data import VesselData`
# resolve correctly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker, Session

from .auth import (
    authentifier_utilisateur,
    creer_token_acces,
    obtenir_utilisateur_courant,
)
from .models import Base, Navire, Escale, CelluleStockage, Client, CamionWagon

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── Database ─────────────────────────────────────────────────────────────────
DATABASE_URL = "sqlite:///./terminal_cerealier.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

# ── FastAPI app ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="API Terminal Cerealier - Synertek",
    description="API REST securisee pour la gestion du terminal cerealier portuaire",
    version="0.4.0",
)

# ── CORS middleware ──────────────────────────────────────────────────────────
# Required for the frontend (served on a different port) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── AI Agent singleton (LangChain orchestration) ───────────────────────
# Wrapped in try/except so the API starts even if AI dependencies are missing.
# If initialization fails, ai_agent stays None and /api/ia/* returns 503.
ai_agent = None
try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=True)

    from infrastructure.llm.langchain_llm_adapter import create_chat_model
    from application.agents.ai_logistics_agent import AILogisticsAgent

    logger.info("Initialisation de l'agent IA (LangChain + Groq)...")
    _chat_model = create_chat_model()
    ai_agent = AILogisticsAgent(chat_model=_chat_model, verbose=True)
    logger.info("Agent IA LangChain pret — Tool Calling actif")
except Exception as exc:
    logger.warning("Agent IA non disponible : %s", exc)

# ── Dossier Generator singleton ─────────────────────────────────────────────
dossier_generator = None
try:
    from application.automation.dossier_generator import DossierGenerator
    from domain.models.vessel_data import VesselData
    from domain.models.kpi_result import KPIResult

    dossier_generator = DossierGenerator(output_dir=PROJECT_ROOT / "output" / "dossiers")
    logger.info("DossierGenerator pret.")
except Exception as exc:
    logger.warning("DossierGenerator non disponible : %s", exc)


# ── Pydantic models ─────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    """Body for the IA chat endpoint."""
    message: str
    session_id: str = "default"


# ─────────────────────────────────────────────────────────────────────────────
# Database dependency
# ─────────────────────────────────────────────────────────────────────────────

def get_db():
    """Yield a SQLAlchemy session and ensure it is closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Le RAG texte brut a ete supprime au profit du pipeline Text-to-ORM ---


# ─────────────────────────────────────────────────────────────────────────────
# Data endpoints — 100% ORM, zero raw SQL
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/")
def accueil():
    return {
        "message": "API Terminal Cerealier Synertek - operationnelle",
        "documentation": "/docs",
        "authentification": "Utilisez POST /token pour obtenir un acces",
    }


@app.post("/token")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Endpoint d'authentification. Envoie username + password, recoit un token JWT."""
    utilisateur = authentifier_utilisateur(form_data.username, form_data.password)
    if not utilisateur:
        raise HTTPException(status_code=401, detail="Identifiants incorrects")

    token = creer_token_acces(
        data={"sub": utilisateur["username"], "role": utilisateur["role"]}
    )
    return {"access_token": token, "token_type": "bearer"}


@app.get("/navires")
def lister_navires(
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
    db: Session = Depends(get_db),
):
    """Retourne la liste de tous les navires. Necessite un token JWT valide."""
    navires = db.query(Navire).all()
    return {
        "nombre_navires": len(navires),
        "navires": [n.to_dict() for n in navires],
    }


@app.get("/navires/{id_navire}")
def detail_navire(
    id_navire: int,
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
    db: Session = Depends(get_db),
):
    """Retourne le detail d'un navire precis. Necessite un token JWT valide."""
    navire = db.query(Navire).filter(Navire.id_navire == id_navire).first()
    if navire is None:
        raise HTTPException(status_code=404, detail="Navire non trouve")
    return navire.to_dict()


@app.get("/escales")
def lister_escales(
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
    db: Session = Depends(get_db),
):
    """Retourne la liste de toutes les escales. Necessite un token JWT valide."""
    escales = db.query(Escale).all()
    return {
        "nombre_escales": len(escales),
        "escales": [e.to_dict() for e in escales],
    }


@app.get("/tonnages")
def resume_tonnages(
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
    db: Session = Depends(get_db),
):
    """Retourne un resume des tonnages. Necessite un token JWT valide."""
    total = db.query(func.sum(Escale.tonnage_decharge)).scalar()

    cellules = db.query(CelluleStockage).order_by(
        (CelluleStockage.tonnage_actuel * 100.0 / CelluleStockage.capacite_max_tonnes).desc()
    ).all()

    occupation = []
    for c in cellules:
        taux = (
            round(c.tonnage_actuel * 100.0 / c.capacite_max_tonnes, 1)
            if c.capacite_max_tonnes
            else 0
        )
        occupation.append({
            "nom_cellule": c.nom_cellule,
            "capacite_max_tonnes": c.capacite_max_tonnes,
            "tonnage_actuel": c.tonnage_actuel,
            "taux_occupation_pct": taux,
        })

    return {
        "tonnage_total_decharge": round(total, 1) if total else 0,
        "occupation_cellules": occupation,
    }


# ─────────────────────────────────────────────────────────────────────────────
# IA endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/api/ia/chat")
def chat_ia(
    request: ChatRequest,
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
):
    """
    Envoie un message a l'agent IA logistique orchestre par LangChain.
    L'agent decide de maniere autonome s'il doit interroger la BDD
    (Tool Calling) et gere la memoire de session via session_id.
    """
    if ai_agent is None:
        raise HTTPException(
            status_code=503,
            detail="Agent IA non disponible. Verifiez les dependances et le token GROQ_API_KEY.",
        )

    logger.info(
        "Chat IA — user=%s, session=%s, message=%s...",
        utilisateur_courant["username"],
        request.session_id,
        request.message[:80],
    )
    try:
        # The LangChain agent handles everything autonomously:
        # - Detects if a database query is needed (Tool Calling)
        # - Executes the SQL query via the registered tool
        # - Formulates the final response with the data
        # - Maintains conversation memory per session_id
        #
        # Wrapped in a thread-pool with a 180 s timeout so the frontend
        # gets a clean 504 instead of an indefinite hang when the LLM
        # provider is slow (cold-start, queue, retries).
        AI_CHAT_TIMEOUT = 180  # seconds

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(
                ai_agent.query,
                user_message=request.message,
                session_id=request.session_id,
            )
            try:
                result = future.result(timeout=AI_CHAT_TIMEOUT)
            except FuturesTimeoutError:
                logger.error(
                    "Agent IA timeout after %ds — session=%s",
                    AI_CHAT_TIMEOUT,
                    request.session_id,
                )
                raise HTTPException(
                    status_code=504,
                    detail=(
                        f"L'agent IA n'a pas répondu dans le délai imparti "
                        f"({AI_CHAT_TIMEOUT}s).  Veuillez réessayer."
                    ),
                )

        return {
            "response": result["response"],
            "tool_calls": result.get("tool_calls", []),
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Erreur lors de l'appel a l'agent IA")
        raise HTTPException(status_code=500, detail=f"Erreur IA : {exc}")


class ResetRequest(BaseModel):
    """Body for the IA reset endpoint."""
    session_id: str = "default"


@app.post("/api/ia/reset")
def reset_chat_ia(
    request: ResetRequest = ResetRequest(),
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
):
    """Reinitialise l'historique de conversation de l'agent IA pour une session."""
    if ai_agent is None:
        raise HTTPException(status_code=503, detail="Agent IA non disponible.")

    ai_agent.reset_conversation(session_id=request.session_id)
    logger.info(
        "Chat IA reinitialise par %s (session=%s)",
        utilisateur_courant["username"],
        request.session_id,
    )
    return {"message": f"Conversation reinitialisee avec succes (session={request.session_id})."}


# ─────────────────────────────────────────────────────────────────────────────
# Report download endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/rapport/telecharger/{id_navire}")
def telecharger_rapport_navire(
    id_navire: int,
    utilisateur_courant: dict = Depends(obtenir_utilisateur_courant),
    db: Session = Depends(get_db),
):
    """
    Genere un rapport Word (.docx) pour UN navire specifique.
    Toutes les donnees sont recuperees via ORM SQLAlchemy.
    """
    if dossier_generator is None:
        raise HTTPException(
            status_code=503,
            detail="Generateur de rapports non disponible. Verifiez python-docx.",
        )

    try:
        # ── Fetch data via ORM ───────────────────────────────────────
        navire = db.query(Navire).filter(Navire.id_navire == id_navire).first()
        if not navire:
            raise HTTPException(status_code=404, detail="Navire introuvable.")
            
        escale = db.query(Escale).filter(Escale.id_navire == id_navire).first()
        if not escale:
            raise HTTPException(status_code=404, detail="Aucune escale pour ce navire.")

        tonnage = escale.tonnage_decharge or 0
        date_debut_str = escale.date_debut or navire.date_arrivee_prevue
        date_fin_str = escale.date_fin or date_debut_str

        # Parse dates
        d_debut = date.fromisoformat(date_debut_str)
        d_fin = date.fromisoformat(date_fin_str)
        d_arrivee = date.fromisoformat(navire.date_arrivee_prevue or date_debut_str)

        days = max((d_fin - d_debut).days, 1)
        cadence = tonnage / days
        avg_trucks = round(tonnage / 35 / days)

        # Build simulated daily data
        daily_rates = [round(cadence * (0.9 + 0.2 * (i % 3) / 2)) for i in range(days)]
        truck_rollouts = [round(r / 35) for r in daily_rates]

        vessel = VesselData(
            vessel_name=navire.nom_navire,
            cargo_type=navire.type_cereale or "unknown",
            total_tonnage=tonnage,
            arrival_date=d_arrivee,
            discharge_start=d_debut,
            discharge_end=d_fin,
            daily_discharge_rates=daily_rates,
            truck_rollouts=truck_rollouts,
        )

        max_rate = max(daily_rates) if daily_rates else 0
        min_rate = min(daily_rates) if daily_rates else 0
        avg_rate = sum(daily_rates) / len(daily_rates) if daily_rates else 0
        efficiency = min(1.0, avg_rate / max_rate) if max_rate > 0 else 0.0

        kpi = KPIResult(
            vessel_name=navire.nom_navire,
            cargo_type=navire.type_cereale or "unknown",
            total_tonnage=tonnage,
            avg_tonnage_per_day=avg_rate,
            max_tonnage_per_day=max_rate,
            min_tonnage_per_day=min_rate,
            total_discharge_days=days,
            avg_truck_rollout=avg_trucks,
            discharge_cadence=cadence,
            efficiency_ratio=efficiency,
        )

        # Generate AI analysis
        ai_analysis = None
        if ai_agent:
            try:
                ai_analysis = ai_agent.analyze_kpis([kpi], session_id=f"report-{id_navire}")
            except Exception as e:
                logger.warning("Erreur IA pour le rapport du navire %s: %s", id_navire, e)

        # ── Generate the Word document ───────────────────────────────
        output_path = dossier_generator.generate_vessel_dossier(
            vessel=vessel,
            kpi=kpi,
            ai_analysis=ai_analysis
        )

        safe_name = navire.nom_navire.lower().replace(" ", "_")
        filename = f"dossier_{safe_name}_{date.today().isoformat()}.docx"
        return FileResponse(
            path=str(output_path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=filename,
        )

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Erreur lors de la generation du rapport")
        raise HTTPException(status_code=500, detail=f"Erreur rapport : {exc}")