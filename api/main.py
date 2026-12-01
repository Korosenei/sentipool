"""Point d'entrée de l'API SentiPool.

Lancement (depuis le dossier sentipool) :
    uvicorn api.main:app --port 8000
Documentation interactive : http://localhost:8000/docs
"""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi_offline import FastAPIOffline
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, update

from . import parametres
from .base import Base, creer_fabrique_sessions
from .modeles_bd import Lot, VersionModele
from .moteur import ArtefactsManquants, MoteurScoring
from .routes import administration, alertes, authentification, scoring, tableau_de_bord

journal = logging.getLogger("sentipool")


def _enregistrer_version(session, moteur: MoteurScoring) -> VersionModele:
    """Enregistre la version des artefacts chargés et la rend active (une seule active)."""
    d = moteur.description()
    version = session.scalar(select(VersionModele).where(VersionModele.numero == d["numero"]))
    if version is None:
        rapport = moteur.dossier.parent / "data" / "processed" / "rapport_evaluation.json"
        metriques = None
        if rapport.exists():
            r = json.loads(rapport.read_text(encoding="utf-8"))
            metriques = {"auc_pr_validation_hybride": r.get("auc_pr_validation_hybride"),
                         "H1_test": r.get("H1"), "H2_test": r.get("H2")}
        version = VersionModele(numero=d["numero"], alpha=d["alpha"], seuil_fixe=d["seuil_fixe"],
                                parametres_if=d["parametres_if"], parametres_ae=d["parametres_ae"],
                                parametres_som=d["parametres_som"], chemin_artefacts=d["chemin_artefacts"],
                                metriques_validation=metriques)
        session.add(version)
        session.flush()
    session.execute(update(VersionModele).where(VersionModele.id != version.id).values(active=False))
    version.active = True
    session.commit()
    return version


def create_app(url_bd: str | None = None, dossier_artefacts: Path | None = None) -> FastAPI:
    url_bd = url_bd or parametres.URL_BD
    dossier = dossier_artefacts or parametres.DOSSIER_ARTEFACTS

    @asynccontextmanager
    async def cycle_de_vie(app: FastAPI):
        fabrique = creer_fabrique_sessions(url_bd)
        Base.metadata.create_all(fabrique.kw["bind"])
        app.state.fabrique_sessions = fabrique
        app.state.moteur, app.state.version = None, None
        try:
            moteur = MoteurScoring(dossier)
            with fabrique() as session:
                version = _enregistrer_version(session, moteur)
                dernier = session.scalar(select(Lot.seuil)
                                         .where(Lot.version_id == version.id, Lot.methode_seuil == "SOM")
                                         .order_by(Lot.recu_le.desc()).limit(1))
            moteur.dernier_seuil = dernier
            app.state.moteur, app.state.version = moteur, version
            journal.warning("Modèle %s chargé depuis %s", version.numero, dossier)
        except ArtefactsManquants as e:
            journal.error("%s", e)
        yield
        fabrique.kw["bind"].dispose()

    app = FastAPIOffline(title="SentiPool - API de scoring",
                  description="Détection d'anomalies transactionnelles par Isolation Forest + autoencodeur "
                              "et seuillage adaptatif (SOM).",
                  version="1.0.0", lifespan=cycle_de_vie)
    app.add_middleware(CORSMiddleware, allow_origins=parametres.ORIGINES_CORS, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    for module in (scoring, authentification, alertes, tableau_de_bord, administration):
        app.include_router(module.routeur)

    @app.get("/sante", tags=["Supervision"])
    def sante():
        v = app.state.version
        return {"statut": "ok", "modele_charge": app.state.moteur is not None,
                "version": v.numero if v else None}

    return app


app = create_app()
