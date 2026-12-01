"""Crée les tables, un compte administrateur, un compte analyste et une clé d'API.

Usage (depuis le dossier sentipool) :
    python -m api.initialiser --email admin@sentipool.local --mot-de-passe "MotDePasse123"
Options :
    --analyste-email / --analyste-mot-de-passe   crée aussi un compte analyste
    --cle "Système source de test"               libellé de la clé d'API créée
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

from . import parametres
from .base import Base, creer_fabrique_sessions
from .modeles_bd import CleApi, Utilisateur
from .securite import generer_cle, hacher_cle, hacher_mot_de_passe


def creer_compte(session, nom: str, email: str, mdp: str, role: str) -> None:
    email = email.lower()
    if session.scalar(select(Utilisateur).where(Utilisateur.email == email)):
        print(f"  compte {email} déjà présent")
        return
    session.add(Utilisateur(nom=nom, email=email, role=role, mot_de_passe_hache=hacher_mot_de_passe(mdp)))
    print(f"  compte {role.lower()} créé : {email}")


def main() -> None:
    p = argparse.ArgumentParser(description="Initialisation de la base SentiPool")
    p.add_argument("--email", required=True)
    p.add_argument("--mot-de-passe", required=True)
    p.add_argument("--nom", default="Administrateur")
    p.add_argument("--analyste-email")
    p.add_argument("--analyste-mot-de-passe")
    p.add_argument("--cle", default="Système source de test")
    a = p.parse_args()

    fabrique = creer_fabrique_sessions(parametres.URL_BD)
    Base.metadata.create_all(fabrique.kw["bind"])
    print(f"Base : {parametres.URL_BD}")
    with fabrique() as s:
        creer_compte(s, a.nom, a.email, a.mot_de_passe, "ADMINISTRATEUR")
        if a.analyste_email and a.analyste_mot_de_passe:
            creer_compte(s, "Analyste", a.analyste_email, a.analyste_mot_de_passe, "ANALYSTE")
        cle = generer_cle()
        s.add(CleApi(libelle=a.cle, cle_hachee=hacher_cle(cle)))
        s.commit()
    print(f"\nClé d'API (à conserver, elle ne sera plus affichée) :\n  {cle}")


if __name__ == "__main__":
    main()
