"""POST /auth/login et GET /auth/moi."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..base import obtenir_session
from ..modeles_bd import Utilisateur
from ..schemas import Connexion, Jeton, UtilisateurSortie
from ..securite import creer_jeton, utilisateur_courant, verifier_mot_de_passe

routeur = APIRouter(prefix="/auth", tags=["Authentification"])


@routeur.post("/login", response_model=Jeton)
def se_connecter(connexion: Connexion, db: Session = Depends(obtenir_session)):
    utilisateur = db.scalar(select(Utilisateur).where(Utilisateur.email == connexion.email))
    if (utilisateur is None or not utilisateur.actif
            or not verifier_mot_de_passe(connexion.mot_de_passe, utilisateur.mot_de_passe_hache)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Identifiants invalides")
    return {"jeton": creer_jeton(utilisateur), "role": utilisateur.role, "nom": utilisateur.nom}


@routeur.get("/moi", response_model=UtilisateurSortie)
def moi(utilisateur: Utilisateur = Depends(utilisateur_courant)):
    return utilisateur
