"""Étape 2 du pipeline : apprentissage d'Isolation Forest et de l'autoencodeur.

Usage (depuis le dossier sentipool, après ml.preparer_donnees) :
    python -m ml.entrainer_modeles
    python -m ml.entrainer_modeles --arbres 300 --epoques 30
    python -m ml.entrainer_modeles --max-lignes 500000      # essai rapide

Produit :
    artefacts/isolation_forest.joblib
    artefacts/autoencodeur.pt + autoencodeur.json
    data/processed/{validation,test}_scores.parquet   colonnes s_if, s_ae (scores bruts)
    data/processed/rapport_entrainement.json

Seules les données d'ENTRAÎNEMENT servent à l'apprentissage, sans étiquette.
Les scores de validation sont mesurés avec les étiquettes (contrôle intermédiaire) ;
ceux du test sont calculés mais NON évalués : le test est réservé à l'évaluation finale.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
import torch

from . import config
from .evaluation import metriques_rang
from .modeles import ModeleAutoencodeur, ModeleIsolationForest


def charger_x(partie: str) -> np.ndarray:
    return pd.read_parquet(config.DOSSIER_PREPARE / f"{partie}_X.parquet").to_numpy(dtype=np.float32)


def main(arbres: int, epoques: int, max_lignes: int | None) -> dict:
    torch.set_num_threads(max(1, torch.get_num_threads()))
    rapport: dict = {}

    print("[1/4] Chargement des données d'entraînement (sans étiquette) ...")
    x_train = charger_x("entrainement")
    if max_lignes and max_lignes < len(x_train):
        idx = np.random.default_rng(config.GRAINE).choice(len(x_train), max_lignes, replace=False)
        x_train = x_train[np.sort(idx)]
    print(f"      {x_train.shape[0]:,} transactions x {x_train.shape[1]} variables")
    rapport["nb_transactions_entrainement"] = int(len(x_train))

    print(f"[2/4] Isolation Forest ({arbres} arbres) ...")
    t0 = time.time()
    iforest = ModeleIsolationForest(n_arbres=arbres).entrainer(x_train)
    iforest.sauvegarder(config.DOSSIER_ARTEFACTS / "isolation_forest.joblib")
    rapport["isolation_forest"] = {"parametres": iforest.parametres(),
                                   "duree_s": round(time.time() - t0, 1)}
    print(f"      terminé en {time.time() - t0:.0f} s")

    print(f"[3/4] Autoencodeur (jusqu'à {epoques} époques) ...")
    t0 = time.time()
    ae = ModeleAutoencodeur(d=x_train.shape[1], epoques=epoques).entrainer(x_train)
    ae.sauvegarder(config.DOSSIER_ARTEFACTS)
    rapport["autoencodeur"] = {"parametres": ae.parametres(), "historique": ae.historique,
                               "duree_s": round(time.time() - t0, 1)}
    del x_train

    print("[4/4] Scores sur la validation et le test ...")
    for partie in ("validation", "test"):
        x = charger_x(partie)
        t0 = time.time()
        scores = pd.DataFrame({"s_if": iforest.scorer(x), "s_ae": ae.scorer(x)})
        scores.to_parquet(config.DOSSIER_PREPARE / f"{partie}_scores.parquet", index=False)
        rapport[f"duree_scoring_{partie}_s"] = round(time.time() - t0, 1)

        if partie == "validation":
            y = pd.read_parquet(config.DOSSIER_PREPARE / "validation_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
            rapport["validation"] = {"isolation_forest": metriques_rang(y, scores["s_if"]),
                                     "autoencodeur": metriques_rang(y, scores["s_ae"])}

    chemin = config.DOSSIER_PREPARE / "rapport_entrainement.json"
    chemin.write_text(json.dumps(rapport, indent=2, ensure_ascii=False), encoding="utf-8")

    v = rapport["validation"]
    print("\nContrôle sur la validation (le test reste intact) :")
    print(f"  {'modèle':<18}{'AUC-ROC':>9}{'AUC-PR':>9}")
    for nom, cle in (("Isolation Forest", "isolation_forest"), ("Autoencodeur", "autoencodeur")):
        print(f"  {nom:<18}{v[cle]['auc_roc']:>9.4f}{v[cle]['auc_pr']:>9.4f}")
    print(f"  (AUC-PR d'un score au hasard = taux de fraude = {v['autoencodeur']['taux_fraude']:.4f})")
    print(f"  Rapport : {chemin}")
    return rapport


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Apprentissage d'Isolation Forest et de l'autoencodeur")
    parser.add_argument("--arbres", type=int, default=200)
    parser.add_argument("--epoques", type=int, default=20)
    parser.add_argument("--max-lignes", type=int, default=None,
                        help="sous-échantillon aléatoire de l'entraînement (essai rapide)")
    args = parser.parse_args()
    main(args.arbres, args.epoques, args.max_lignes)
