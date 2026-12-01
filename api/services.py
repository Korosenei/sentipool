"""Traitement d'une ou plusieurs transactions (diagrammes de séquence du scoring)."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .modeles_bd import Alerte, CleApi, Lot, ResultatScoring, Transaction, VersionModele
from .moteur import DecisionSeuil, MoteurScoring
from .schemas import TransactionEntree


def _historique(db: Session, colonne, comptes: list[str]) -> dict[str, int]:
    """Nombre de transactions déjà enregistrées pour chaque compte."""
    resultat: dict[str, int] = {}
    uniques = list(set(comptes))
    for i in range(0, len(uniques), 900):          # limite de paramètres SQLite
        morceau = uniques[i:i + 900]
        requete = select(colonne, func.count()).where(colonne.in_(morceau)).group_by(colonne)
        resultat.update({c: n for c, n in db.execute(requete)})
    return resultat


def traiter(db: Session, moteur: MoteurScoring, version: VersionModele, cle: CleApi,
            entrees: list[TransactionEntree], par_lot: bool) -> dict:
    """Score, décide, enregistre ; retourne un résumé pour la réponse HTTP."""
    t0 = time.perf_counter()
    df = pd.DataFrame([e.model_dump() for e in entrees])
    # Ordre chronologique stable (historique des comptes) ; on retrouve l'ordre d'arrivée ensuite
    ordre = np.argsort(df["step"].to_numpy(), kind="stable")
    df = df.iloc[ordre].reset_index(drop=True)

    hist_o = _historique(db, Transaction.compte_origine, df["nameOrig"].tolist())
    hist_d = _historique(db, Transaction.compte_destination, df["nameDest"].tolist())
    scores = moteur.scorer(df, df["nameOrig"].map(hist_o), df["nameDest"].map(hist_d))

    # Dernier seuil adaptatif connu, relu en base : correct même avec plusieurs processus (--workers)
    dernier = db.scalar(select(Lot.seuil)
                        .where(Lot.version_id == version.id, Lot.methode_seuil == "SOM")
                        .order_by(Lot.recu_le.desc()).limit(1))
    if dernier is not None:
        moteur.dernier_seuil = dernier
    decision: DecisionSeuil = moteur.seuil_lot(scores) if par_lot else moteur.seuil_courant()
    anomalies = scores.hybride >= decision.seuil
    duree_ms = (time.perf_counter() - t0) * 1000

    lot = None
    if par_lot:
        lot = Lot(nb_transactions=len(df), seuil=decision.seuil, methode_seuil=decision.methode,
                  poids_local=decision.poids_local, nb_alertes=int(anomalies.sum()),
                  duree_traitement_ms=0.0, cle_api_id=cle.id, version_id=version.id)
        db.add(lot)
        db.flush()

    duree_par_tx = duree_ms / len(df)
    lignes = []
    for i, ligne in enumerate(df.itertuples(index=False)):
        tx = Transaction(
            id_externe=ligne.id_externe, step=int(ligne.step), type=ligne.type,
            montant=ligne.amount, compte_origine=ligne.nameOrig,
            ancien_solde_origine=ligne.oldbalanceOrg, nouveau_solde_origine=ligne.newbalanceOrig,
            compte_destination=ligne.nameDest, ancien_solde_destination=ligne.oldbalanceDest,
            nouveau_solde_destination=ligne.newbalanceDest,
            lot_id=lot.id if lot else None, cle_api_id=cle.id)
        res = ResultatScoring(
            transaction=tx, version_id=version.id,
            score_if=float(scores.s_if[i]), score_ae=float(scores.s_ae[i]),
            score_hybride=float(scores.hybride[i]), seuil_applique=decision.seuil,
            est_anomalie=bool(anomalies[i]), duree_traitement_ms=duree_par_tx)
        alerte = Alerte(resultat=res) if anomalies[i] else None
        db.add_all([tx, res] + ([alerte] if alerte else []))
        lignes.append((tx, res, alerte))
    db.flush()

    duree_totale = (time.perf_counter() - t0) * 1000
    if lot is not None:
        lot.duree_traitement_ms = duree_totale
    if not par_lot:
        lignes[0][1].duree_traitement_ms = duree_totale
    db.commit()

    # Réponse dans l'ordre d'arrivée des transactions
    rang = np.empty_like(ordre)
    rang[ordre] = np.arange(len(ordre))
    resultats = []
    for j in range(len(df)):
        tx, res, alerte = lignes[rang[j]]
        resultats.append({"id": tx.id, "id_externe": tx.id_externe, "score": res.score_hybride,
                          "est_anomalie": res.est_anomalie, "alerte_id": alerte.id if alerte else None})
    return {"lot": lot, "decision": decision, "resultats": resultats,
            "nb_alertes": int(anomalies.sum()), "duree_ms": duree_totale}
