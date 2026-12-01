"""POST /score et POST /score/batch (système source, authentifié par clé d'API)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .. import parametres
from ..base import obtenir_session
from ..modeles_bd import CleApi
from ..schemas import LotEntree, ReponseLot, ReponseScore, TransactionEntree
from ..securite import cle_api_valide
from ..services import traiter

routeur = APIRouter(tags=["Scoring"])


def _moteur(request: Request):
    moteur = request.app.state.moteur
    if moteur is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Aucun modèle actif : artefacts introuvables")
    return moteur, request.app.state.version


@routeur.post("/score", response_model=ReponseScore)
def scorer_transaction(transaction: TransactionEntree, request: Request,
                       cle: CleApi = Depends(cle_api_valide), db: Session = Depends(obtenir_session)):
    """Score une transaction et renvoie la décision (seuil : dernier seuil adaptatif connu)."""
    moteur, version = _moteur(request)
    r = traiter(db, moteur, version, cle, [transaction], par_lot=False)
    return {**r["resultats"][0], "seuil": r["decision"].seuil,
            "methode_seuil": r["decision"].methode, "duree_ms": r["duree_ms"]}


@routeur.post("/score/batch", response_model=ReponseLot)
def scorer_lot(lot: LotEntree, request: Request,
               cle: CleApi = Depends(cle_api_valide), db: Session = Depends(obtenir_session)):
    """Score un lot ; le seuil adaptatif est calculé sur le lot lui-même."""
    if len(lot.transactions) > parametres.TAILLE_MAX_LOT:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"Lot limité à {parametres.TAILLE_MAX_LOT} transactions")
    moteur, version = _moteur(request)
    r = traiter(db, moteur, version, cle, lot.transactions, par_lot=True)
    return {"id_lot": r["lot"].id, "nb_transactions": len(r["resultats"]),
            "nb_alertes": r["nb_alertes"], "seuil": r["decision"].seuil,
            "methode_seuil": r["decision"].methode, "poids_local": r["decision"].poids_local,
            "duree_ms": r["duree_ms"], "resultats": r["resultats"]}
