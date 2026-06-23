"""
Module d'authentification JWT pour l'API Terminal Cerealier.

Principe : un utilisateur (ou un service comme VlmsDockSilo) demande un token
via /token en envoyant un nom d'utilisateur et mot de passe valides.
Ce token doit ensuite etre fourni dans l'en-tete Authorization de chaque
requete vers les endpoints proteges.

ATTENTION SECURITE : la cle secrete et les utilisateurs ci-dessous sont des
valeurs de TEST uniquement. En production chez Synertek, la cle doit venir
d'une variable d'environnement (.env, jamais commit sur GitHub) et les
utilisateurs doivent venir d'une vraie base avec mots de passe hashes.
"""

from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

# ─── CONFIGURATION (a deplacer dans un .env en production) ──────────────────
SECRET_KEY = "cle_secrete_de_test_a_changer_en_production_synertek_2026"
ALGORITHM = "HS256"
DUREE_TOKEN_MINUTES = 60

# ─── UTILISATEURS DE TEST (a remplacer par une vraie table en BD) ───────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

UTILISATEURS_TEST = {
    "operateur1": {
        "username": "operateur1",
        "mot_de_passe_hash": pwd_context.hash("synertek2026"),
        "role": "operateur"
    },
    "vlmsdocksilo": {
        "username": "vlmsdocksilo",
        "mot_de_passe_hash": pwd_context.hash("vlms_secret_2026"),
        "role": "service_applicatif"
    },
}

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# ─── FONCTIONS UTILITAIRES ────────────────────────────────────────────────────
def verifier_mot_de_passe(mot_de_passe_clair: str, mot_de_passe_hash: str) -> bool:
    return pwd_context.verify(mot_de_passe_clair, mot_de_passe_hash)


def authentifier_utilisateur(username: str, mot_de_passe: str):
    """Verifie que l'utilisateur existe et que son mot de passe est correct."""
    utilisateur = UTILISATEURS_TEST.get(username)
    if not utilisateur:
        return None
    if not verifier_mot_de_passe(mot_de_passe, utilisateur["mot_de_passe_hash"]):
        return None
    return utilisateur


def creer_token_acces(data: dict) -> str:
    """Genere un token JWT signe, valide pendant DUREE_TOKEN_MINUTES."""
    a_encoder = data.copy()
    expiration = datetime.now(timezone.utc) + timedelta(minutes=DUREE_TOKEN_MINUTES)
    a_encoder.update({"exp": expiration})
    return jwt.encode(a_encoder, SECRET_KEY, algorithm=ALGORITHM)


def obtenir_utilisateur_courant(token: str = Depends(oauth2_scheme)):
    """
    Dependance FastAPI a utiliser sur chaque endpoint protege.
    Verifie le token recu et leve une erreur 401 s'il est invalide ou expire.
    """
    exception_auth = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalide ou expire",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise exception_auth
    except JWTError:
        raise exception_auth

    utilisateur = UTILISATEURS_TEST.get(username)
    if utilisateur is None:
        raise exception_auth
    return utilisateur