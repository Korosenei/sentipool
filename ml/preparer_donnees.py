"""Étape 1 du pipeline : préparation des données PaySim.

Usage (depuis le dossier sentipool) :
    python -m ml.preparer_donnees
    python -m ml.preparer_donnees --nrows 500000        # essai rapide
    python -m ml.preparer_donnees --mode pas_de_temps   # découpage par pas de temps

Produit :
    data/processed/{entrainement,validation,test}_X.parquet   variables mises à l'échelle
    data/processed/{validation,test}_y.parquet                étiquettes (évaluation uniquement)
    data/processed/{entrainement,validation,test}_meta.parquet step, type, montant (analyses)
    data/processed/rapport_preparation.json                   rapport chiffré
    artefacts/preprocesseur.joblib                            mise à l'échelle ajustée
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd

from . import config
from .features import (
    Preprocesseur,
    bornes_decoupage,
    charger_paysim,
    construire_variables,
    controler_coherence,
    decouper,
)


def nettoyer(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Retire les lignes inexploitables ; retourne aussi le nombre de lignes retirées par motif."""
    retraits = {}
    avant = len(df)
    df = df.dropna()
    retraits["valeurs_manquantes"] = avant - len(df)

    avant = len(df)
    df = df.drop_duplicates()
    retraits["doublons"] = avant - len(df)

    avant = len(df)
    df = df[(df["amount"] >= 0) & df["type"].isin(config.TYPES_OPERATION)]
    retraits["montant_negatif_ou_type_inconnu"] = avant - len(df)
    return df, retraits


def main(fichier: Path, nrows: int | None, mode: str) -> dict:
    t0 = time.time()
    config.DOSSIER_PREPARE.mkdir(parents=True, exist_ok=True)
    config.DOSSIER_ARTEFACTS.mkdir(parents=True, exist_ok=True)

    print(f"[1/6] Lecture de {fichier} ...")
    df = charger_paysim(fichier, nrows=nrows)
    rapport = {"fichier": str(fichier), "controle_initial": controler_coherence(df)}

    print("[2/6] Nettoyage ...")
    df, retraits = nettoyer(df)
    # Tri chronologique stable : indispensable pour l'historique des comptes et le découpage
    df = df.sort_values("step", kind="stable").reset_index(drop=True)
    rapport["lignes_retirees"] = retraits

    print("[3/6] Construction des variables ...")
    x = construire_variables(df)

    print(f"[4/6] Découpage temporel (mode = {mode}) ...")
    parts = decouper(df, mode)
    fin_train, fin_val = bornes_decoupage(df["step"], mode)

    print("[5/6] Mise à l'échelle (ajustée sur l'entraînement uniquement) ...")
    prep = Preprocesseur().fit(x.loc[parts["entrainement"]])
    prep.sauvegarder(config.DOSSIER_ARTEFACTS / "preprocesseur.joblib")

    print("[6/6] Écriture des fichiers ...")
    rapport["decoupage"] = {"mode": mode, "dernier_step_entrainement": fin_train,
                            "dernier_step_validation": fin_val}
    rapport["variables"] = prep.noms_variables
    rapport["parties"] = {}
    for nom, idx in parts.items():
        x_part = pd.DataFrame(prep.transform(x.loc[idx]), columns=prep.noms_variables)
        x_part.to_parquet(config.DOSSIER_PREPARE / f"{nom}_X.parquet", index=False)

        meta = df.loc[idx, ["step", "type", "amount"]].reset_index(drop=True)
        meta.to_parquet(config.DOSSIER_PREPARE / f"{nom}_meta.parquet", index=False)

        infos = {"nb_transactions": int(len(idx)),
                 "steps": [int(df.loc[idx, "step"].min()), int(df.loc[idx, "step"].max())]}
        # Les étiquettes ne sont écrites que pour la validation et le test :
        # l'entraînement n'a physiquement aucun accès à isFraud.
        if nom != "entrainement":
            y = df.loc[idx, [config.COLONNE_ETIQUETTE]].reset_index(drop=True)
            y.to_parquet(config.DOSSIER_PREPARE / f"{nom}_y.parquet", index=False)
            infos["nb_fraudes"] = int(y[config.COLONNE_ETIQUETTE].sum())
            infos["taux_fraude"] = float(y[config.COLONNE_ETIQUETTE].mean())
        rapport["parties"][nom] = infos

    rapport["duree_secondes"] = round(time.time() - t0, 1)
    chemin_rapport = config.DOSSIER_PREPARE / "rapport_preparation.json"
    chemin_rapport.write_text(json.dumps(rapport, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nRésumé :")
    for nom, infos in rapport["parties"].items():
        print(f"  {nom:<13} {infos['nb_transactions']:>10,} transactions  steps {infos['steps']}"
              + (f"  fraudes {infos['nb_fraudes']:,}" if "nb_fraudes" in infos else ""))
    print(f"  {len(prep.noms_variables)} variables  |  rapport : {chemin_rapport}")
    print(f"  Durée : {rapport['duree_secondes']} s")
    return rapport


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Préparation des données PaySim")
    parser.add_argument("--fichier", type=Path, default=config.FICHIER_PAYSIM)
    parser.add_argument("--nrows", type=int, default=None, help="limiter le nombre de lignes lues")
    parser.add_argument("--mode", choices=["transactions", "pas_de_temps"], default=config.MODE_DECOUPAGE)
    args = parser.parse_args()
    main(args.fichier, args.nrows, args.mode)
