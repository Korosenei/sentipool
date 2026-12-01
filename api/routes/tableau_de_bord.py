"""Synthèse pour le tableau de bord de l'interface (analyste et administrateur)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..base import obtenir_session
from ..modeles_bd import Alerte, Lot, Qualification, ResultatScoring, Transaction, Utilisateur
from ..schemas import TableauDeBord
from ..securite import exiger_role

routeur = APIRouter(tags=["Alertes"])
utilisateur_autorise = exiger_role("ANALYSTE", "ADMINISTRATEUR")


@routeur.get("/dashboard", response_model=TableauDeBord)
def tableau_de_bord(request: Request, nb_lots: int = Query(default=30, ge=1, le=200),
                    db: Session = Depends(obtenir_session), _: Utilisateur = Depends(utilisateur_autorise)):
    """Compteurs, répartitions et historique des derniers lots (alertes et seuil appliqué)."""
    par_type = db.execute(
        select(Transaction.type, func.count(Alerte.id))
        .join(ResultatScoring, ResultatScoring.transaction_id == Transaction.id)
        .join(Alerte, Alerte.resultat_id == ResultatScoring.id)
        .group_by(Transaction.type)).all()
    lots = db.scalars(select(Lot).order_by(Lot.recu_le.desc()).limit(nb_lots)).all()
    moteur = request.app.state.moteur
    montant_ouvert = db.scalar(
        select(func.coalesce(func.sum(Transaction.montant), 0))
        .join(ResultatScoring, ResultatScoring.transaction_id == Transaction.id)
        .join(Alerte, Alerte.resultat_id == ResultatScoring.id)
        .where(Alerte.statut != "CLOTUREE"))
    unitaire = db.scalar(select(func.avg(ResultatScoring.duree_traitement_ms))
                         .join(Transaction, ResultatScoring.transaction_id == Transaction.id)
                         .where(Transaction.lot_id.is_(None)))
    recentes = db.execute(
        select(Qualification, Utilisateur.nom, Transaction)
        .join(Utilisateur, Utilisateur.id == Qualification.utilisateur_id)
        .join(Alerte, Alerte.id == Qualification.alerte_id)
        .join(ResultatScoring, ResultatScoring.id == Alerte.resultat_id)
        .join(Transaction, Transaction.id == ResultatScoring.transaction_id)
        .order_by(Qualification.qualifiee_le.desc()).limit(8)).all()
    return {
        "montant_alertes_ouvertes": float(montant_ouvert or 0),
        "duree_moyenne_unitaire_ms": unitaire,
        "duree_moyenne_lot_ms": db.scalar(select(func.avg(Lot.duree_traitement_ms))),
        "activite_recente": [{"alerte_id": q.alerte_id, "verdict": q.verdict, "auteur": nom, "quand": q.qualifiee_le,
                              "type": t.type, "montant": float(t.montant), "id_externe": t.id_externe}
                             for q, nom, t in recentes],
        "nb_transactions": db.scalar(select(func.count(Transaction.id))) or 0,
        "nb_alertes": db.scalar(select(func.count(Alerte.id))) or 0,
        "nb_lots": db.scalar(select(func.count(Lot.id))) or 0,
        "dernier_seuil": moteur.seuil_courant().seuil if moteur else None,
        "alertes_par_statut": dict(db.execute(select(Alerte.statut, func.count()).group_by(Alerte.statut)).all()),
        "alertes_par_type": dict(par_type),
        "lots": [{"id": l.id, "recu_le": l.recu_le, "nb_transactions": l.nb_transactions,
                  "nb_alertes": l.nb_alertes, "seuil": l.seuil, "methode_seuil": l.methode_seuil,
                  "duree_traitement_ms": l.duree_traitement_ms}
                 for l in reversed(lots)],
    }
