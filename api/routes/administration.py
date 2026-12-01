"""Administration : versions de modèles, activité, utilisateurs, clés d'API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..base import obtenir_session
from ..modeles_bd import Alerte, CleApi, Lot, Qualification, ResultatScoring, Transaction, Utilisateur, VersionModele
from ..schemas import (CleApiEntree, CleApiSortie, Statistiques, UtilisateurEntree, UtilisateurModification,
                       UtilisateurSortie, VersionSortie)
from ..securite import exiger_role, generer_cle, hacher_cle, hacher_mot_de_passe

routeur = APIRouter(tags=["Administration"])
admin = exiger_role("ADMINISTRATEUR")


@routeur.get("/models", response_model=list[VersionSortie])
def versions(db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    """Versions de modèles et leurs paramètres (la version active en premier)."""
    return db.scalars(select(VersionModele).order_by(VersionModele.active.desc(),
                                                     VersionModele.cree_le.desc())).all()


@routeur.get("/stats", response_model=Statistiques)
def statistiques(request: Request, db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    """Volumétrie et temps de réponse (supervision de l'activité)."""
    unitaire = select(func.avg(ResultatScoring.duree_traitement_ms)).join(
        Transaction, ResultatScoring.transaction_id == Transaction.id).where(Transaction.lot_id.is_(None))
    moy_lot = db.scalar(select(func.avg(Lot.duree_traitement_ms)))
    moy_tx_lot = db.scalar(select(func.sum(Lot.duree_traitement_ms) / func.sum(Lot.nb_transactions)))
    moteur = request.app.state.moteur
    return {
        "nb_transactions": db.scalar(select(func.count(Transaction.id))),
        "nb_alertes": db.scalar(select(func.count(Alerte.id))),
        "nb_alertes_ouvertes": db.scalar(select(func.count(Alerte.id)).where(Alerte.statut != "CLOTUREE")),
        "nb_lots": db.scalar(select(func.count(Lot.id))),
        "duree_moyenne_unitaire_ms": db.scalar(unitaire),
        "duree_moyenne_lot_ms": moy_lot,
        "duree_moyenne_par_transaction_lot_ms": moy_tx_lot,
        "dernier_seuil": moteur.seuil_courant().seuil if moteur else None,
        "alertes_par_statut": dict(db.execute(select(Alerte.statut, func.count()).group_by(Alerte.statut)).all()),
        "qualifications_par_verdict": dict(db.execute(
            select(Qualification.verdict, func.count()).group_by(Qualification.verdict)).all()),
    }


# ----------------------------------------------------------------- utilisateurs
@routeur.get("/users", response_model=list[UtilisateurSortie])
def lister_utilisateurs(db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    return db.scalars(select(Utilisateur).order_by(Utilisateur.nom)).all()


@routeur.post("/users", response_model=UtilisateurSortie, status_code=status.HTTP_201_CREATED)
def creer_utilisateur(entree: UtilisateurEntree, db: Session = Depends(obtenir_session),
                      _: Utilisateur = Depends(admin)):
    email = entree.email.lower()
    if db.scalar(select(Utilisateur).where(Utilisateur.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Adresse déjà utilisée")
    u = Utilisateur(nom=entree.nom, email=email, role=entree.role,
                    mot_de_passe_hache=hacher_mot_de_passe(entree.mot_de_passe))
    db.add(u)
    db.commit()
    return u


@routeur.patch("/users/{utilisateur_id}", response_model=UtilisateurSortie)
def modifier_utilisateur(utilisateur_id: str, entree: UtilisateurModification,
                         db: Session = Depends(obtenir_session), moi: Utilisateur = Depends(admin)):
    u = db.get(Utilisateur, utilisateur_id)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable")
    if u.id == moi.id and (entree.actif is False or entree.role == "ANALYSTE"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Impossible de retirer ses propres droits")
    if entree.actif is not None:
        u.actif = entree.actif
    if entree.role is not None:
        u.role = entree.role
    db.commit()
    return u


# ------------------------------------------------------------------- clés d'API
@routeur.get("/api-keys", response_model=list[CleApiSortie])
def lister_cles(db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    return [{"id": c.id, "libelle": c.libelle, "active": c.active, "cree_le": c.cree_le}
            for c in db.scalars(select(CleApi).order_by(CleApi.cree_le))]


@routeur.post("/api-keys", response_model=CleApiSortie, status_code=status.HTTP_201_CREATED)
def creer_cle(entree: CleApiEntree, db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    """Crée une clé pour un système source. La clé en clair n'est affichée qu'ici, une seule fois."""
    cle = generer_cle()
    c = CleApi(libelle=entree.libelle, cle_hachee=hacher_cle(cle))
    db.add(c)
    db.commit()
    return {"id": c.id, "libelle": c.libelle, "active": c.active, "cree_le": c.cree_le, "cle": cle}


@routeur.delete("/api-keys/{cle_id}", status_code=status.HTTP_204_NO_CONTENT)
def desactiver_cle(cle_id: str, db: Session = Depends(obtenir_session), _: Utilisateur = Depends(admin)):
    c = db.get(CleApi, cle_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Clé introuvable")
    c.active = False
    db.commit()
