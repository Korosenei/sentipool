"""Authentification : mots de passe hachés, jetons JWT (utilisateurs) et clés d'API (système source)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import parametres
from .base import obtenir_session
from .modeles_bd import CleApi, Utilisateur

_ITERATIONS = 240_000


# --- Mots de passe (PBKDF2-SHA256, bibliothèque standard) --------------------
def hacher_mot_de_passe(mot_de_passe: str) -> str:
    sel = secrets.token_hex(16)
    empreinte = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), bytes.fromhex(sel), _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${sel}${empreinte.hex()}"


def verifier_mot_de_passe(mot_de_passe: str, stocke: str) -> bool:
    try:
        _, iterations, sel, attendu = stocke.split("$")
    except ValueError:
        return False
    calcule = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), bytes.fromhex(sel), int(iterations))
    return hmac.compare_digest(calcule.hex(), attendu)


# --- Jetons JWT -------------------------------------------------------------
def creer_jeton(utilisateur: Utilisateur) -> str:
    charge = {"sub": utilisateur.id, "role": utilisateur.role,
              "exp": datetime.now(timezone.utc) + timedelta(minutes=parametres.DUREE_JETON_MINUTES)}
    return jwt.encode(charge, parametres.CLE_SECRETE_JWT, algorithm="HS256")


_bearer = HTTPBearer(auto_error=False)


def utilisateur_courant(identifiants: HTTPAuthorizationCredentials | None = Depends(_bearer),
                        db: Session = Depends(obtenir_session)) -> Utilisateur:
    refus = HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton absent, invalide ou expiré",
                          headers={"WWW-Authenticate": "Bearer"})
    if identifiants is None:
        raise refus
    try:
        charge = jwt.decode(identifiants.credentials, parametres.CLE_SECRETE_JWT, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise refus
    utilisateur = db.get(Utilisateur, charge.get("sub"))
    if utilisateur is None or not utilisateur.actif:
        raise refus
    return utilisateur


def exiger_role(*roles: str):
    def verifier(utilisateur: Utilisateur = Depends(utilisateur_courant)) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Rôle insuffisant")
        return utilisateur
    return verifier


# --- Clés d'API (système source) --------------------------------------------
def hacher_cle(cle: str) -> str:
    return hashlib.sha256(cle.encode()).hexdigest()


def generer_cle() -> str:
    return "sp_" + secrets.token_urlsafe(32)


def cle_api_valide(x_api_key: str | None = Header(default=None),
                   db: Session = Depends(obtenir_session)) -> CleApi:
    cle = None
    if x_api_key:
        cle = db.scalar(select(CleApi).where(CleApi.cle_hachee == hacher_cle(x_api_key)))
    if cle is None or not cle.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Clé d'API absente ou invalide")
    return cle
