"""Supervision des alertes : liste filtrée, détail, qualification (analyste)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..base import obtenir_session
from ..modeles_bd import Alerte, Qualification, ResultatScoring, Transaction, Utilisateur, VersionModele, maintenant
from ..schemas import AlerteDetail, PageAlertes, QualificationEntree, StatutAlerte, TypeOperation
from ..securite import exiger_role

routeur = APIRouter(prefix="/alerts", tags=["Alertes"])
utilisateur_autorise = exiger_role("ANALYSTE", "ADMINISTRATEUR")


@routeur.get("", response_model=PageAlertes)
def lister_alertes(
    statut: StatutAlerte | None = None,
    score_min: float | None = Query(default=None, ge=0),
    type: TypeOperation | None = None,
    debut: datetime | None = Query(default=None, description="date de création minimale"),
    fin: datetime | None = Query(default=None, description="date de création maximale"),
    q: str | None = Query(default=None, max_length=100, description="identifiant externe ou numéro de compte"),
    tri: Literal["score", "recent", "montant"] = "score",
    page: int = Query(default=1, ge=1),
    taille: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(obtenir_session),
    _: Utilisateur = Depends(utilisateur_autorise),
):
    """Alertes triées par score décroissant, avec filtres facultatifs."""
    requete = (select(Alerte, ResultatScoring, Transaction)
               .join(ResultatScoring, Alerte.resultat_id == ResultatScoring.id)
               .join(Transaction, ResultatScoring.transaction_id == Transaction.id))
    if statut:
        requete = requete.where(Alerte.statut == statut)
    if score_min is not None:
        requete = requete.where(ResultatScoring.score_hybride >= score_min)
    if type:
        requete = requete.where(Transaction.type == type)
    if debut:
        requete = requete.where(Alerte.creee_le >= debut)
    if fin:
        requete = requete.where(Alerte.creee_le <= fin)
    if q and q.strip():
        motif = f"%{q.strip()}%"
        requete = requete.where(or_(Transaction.id_externe.ilike(motif), Transaction.compte_origine.ilike(motif),
                                    Transaction.compte_destination.ilike(motif)))
    ordre = {"score": ResultatScoring.score_hybride.desc(), "recent": Alerte.creee_le.desc(),
             "montant": Transaction.montant.desc()}[tri]

    total = db.scalar(select(func.count()).select_from(requete.subquery()))
    lignes = db.execute(requete.order_by(ordre, Alerte.id)
                        .offset((page - 1) * taille).limit(taille)).all()
    return {"total": total, "page": page, "taille": taille, "alertes": [{
        "id": a.id, "statut": a.statut, "creee_le": a.creee_le, "score": r.score_hybride,
        "seuil": r.seuil_applique, "type": t.type, "montant": float(t.montant), "step": t.step,
        "id_externe": t.id_externe, "compte_origine": t.compte_origine,
        "compte_destination": t.compte_destination} for a, r, t in lignes]}


def _charger(db: Session, alerte_id: str) -> Alerte:
    alerte = db.scalar(select(Alerte).where(Alerte.id == alerte_id).options(
        joinedload(Alerte.resultat).joinedload(ResultatScoring.transaction),
        joinedload(Alerte.qualifications).joinedload(Qualification.auteur)))
    if alerte is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alerte introuvable")
    return alerte


def _detail(db: Session, alerte: Alerte) -> dict:
    r, t = alerte.resultat, alerte.resultat.transaction
    version = db.get(VersionModele, r.version_id)
    return {
        "id": alerte.id, "statut": alerte.statut, "creee_le": alerte.creee_le,
        "cloturee_le": alerte.cloturee_le, "score_if": r.score_if, "score_ae": r.score_ae,
        "score_hybride": r.score_hybride, "seuil": r.seuil_applique,
        "version_modele": version.numero if version else "",
        "transaction": {
            "id": t.id, "id_externe": t.id_externe, "step": t.step, "type": t.type,
            "montant": float(t.montant), "compte_origine": t.compte_origine,
            "ancien_solde_origine": float(t.ancien_solde_origine),
            "nouveau_solde_origine": float(t.nouveau_solde_origine),
            "compte_destination": t.compte_destination,
            "ancien_solde_destination": float(t.ancien_solde_destination),
            "nouveau_solde_destination": float(t.nouveau_solde_destination),
            "recue_le": t.recue_le, "lot_id": t.lot_id},
        "qualifications": [{"id": q.id, "verdict": q.verdict, "commentaire": q.commentaire,
                            "qualifiee_le": q.qualifiee_le, "auteur": q.auteur.nom}
                           for q in alerte.qualifications],
        "historique_compte": _historique(db, t),
    }


def _historique(db: Session, t: Transaction, n: int = 8) -> list[dict]:
    """Dernières transactions du même compte d'origine (hors transaction courante)."""
    lignes = db.execute(
        select(Transaction, ResultatScoring, Alerte.id)
        .join(ResultatScoring, ResultatScoring.transaction_id == Transaction.id)
        .outerjoin(Alerte, Alerte.resultat_id == ResultatScoring.id)
        .where(Transaction.compte_origine == t.compte_origine, Transaction.id != t.id)
        .order_by(Transaction.step.desc(), Transaction.recue_le.desc()).limit(n)).all()
    return [{"id_externe": x.id_externe, "step": x.step, "type": x.type, "montant": float(x.montant),
             "compte_destination": x.compte_destination, "score": r.score_hybride, "alerte_id": a}
            for x, r, a in lignes]


@routeur.get("/{alerte_id}", response_model=AlerteDetail)
def detail_alerte(alerte_id: str, db: Session = Depends(obtenir_session),
                  _: Utilisateur = Depends(utilisateur_autorise)):
    return _detail(db, _charger(db, alerte_id))


@routeur.post("/{alerte_id}/qualification", response_model=AlerteDetail)
def qualifier_alerte(alerte_id: str, entree: QualificationEntree, db: Session = Depends(obtenir_session),
                     utilisateur: Utilisateur = Depends(utilisateur_autorise)):
    """Enregistre un verdict. « À investiguer » laisse l'alerte ouverte ; les autres la clôturent."""
    alerte = _charger(db, alerte_id)
    if alerte.statut == "CLOTUREE":
        raise HTTPException(status.HTTP_409_CONFLICT, "Alerte déjà clôturée")
    db.add(Qualification(alerte_id=alerte.id, utilisateur_id=utilisateur.id,
                         verdict=entree.verdict, commentaire=entree.commentaire))
    if entree.verdict == "A_INVESTIGUER":
        alerte.statut = "A_INVESTIGUER"
    else:
        alerte.statut, alerte.cloturee_le = "CLOTUREE", maintenant()
    db.commit()
    db.expire_all()
    return _detail(db, _charger(db, alerte_id))
