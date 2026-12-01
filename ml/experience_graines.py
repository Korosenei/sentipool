"""Expérience de robustesse H1 : répétition de l'entraînement avec plusieurs graines aléatoires.

Usage (depuis le dossier sentipool, environnement activé) :
    python -m ml.experience_graines                 # 10 graines (environ 30 à 40 minutes)
    python -m ml.experience_graines --graines 3     # essai rapide

Pour chaque graine : Isolation Forest et autoencodeur sont réentraînés sur l'entraînement
(sans étiquette), puis le protocole du mémoire est rejoué à l'identique :
  - VALIDATION : mise à l'échelle par rang, choix de alpha (max AUC-PR), seuil de chaque
    modèle (max F1) ;
  - TEST : mesure unique (précision, rappel, F1, AUC-ROC, AUC-PR).

Les modèles et les scores de production NE SONT PAS modifiés : rien n'est écrit dans
artefacts/ ni dans les fichiers *_scores.parquet.

Produit (reprise automatique si le script est relancé) :
    data/processed/resultats_graines.csv          une ligne par graine et par modèle
    data/processed/resultats_graines_resume.csv   moyenne et écart-type par modèle
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from . import config
from .evaluation import metriques_decision, metriques_rang, seuil_meilleur_f1
from .hybride import Normaliseur, combiner
from .modeles import ModeleAutoencodeur, ModeleIsolationForest

GRAINES = [42, 1, 2, 3, 4, 5, 6, 7, 8, 9]          # 42 = graine des résultats publiés
GRILLE_ALPHA = np.round(np.arange(0.0, 1.0001, 0.05), 2)
FICHIER = config.DOSSIER_PREPARE / "resultats_graines.csv"
RESUME = config.DOSSIER_PREPARE / "resultats_graines_resume.csv"


def charger(partie: str) -> np.ndarray:
    return pd.read_parquet(config.DOSSIER_PREPARE / f"{partie}_X.parquet").to_numpy(dtype=np.float32)


def mesurer(y_val, s_val, y_test, s_test) -> dict:
    """Seuil réglé sur la validation, mesure unique sur le test."""
    seuil = seuil_meilleur_f1(y_val, s_val)
    d = metriques_decision(y_test, s_test >= seuil)
    r = metriques_rang(y_test, s_test)
    return {"precision": d["precision"], "rappel": d["rappel"], "f1": d["f1"],
            "auc_roc": r["auc_roc"], "auc_pr": r["auc_pr"]}


def une_graine(graine: int, x_train, x_val, x_test, y_val, y_test) -> list[dict]:
    config.GRAINE = graine                      # lu par les modèles à la construction et à l'entraînement
    t0 = time.time()
    iforest = ModeleIsolationForest(n_arbres=200).entrainer(x_train)
    ae = ModeleAutoencodeur(d=x_train.shape[1], epoques=20).entrainer(x_train)
    v_if, t_if = iforest.scorer(x_val), iforest.scorer(x_test)
    v_ae, t_ae = ae.scorer(x_val), ae.scorer(x_test)

    n_if, n_ae = Normaliseur("rang").fit(v_if), Normaliseur("rang").fit(v_ae)
    a_v, b_v = n_if.transform(v_if), n_ae.transform(v_ae)
    alpha = max(GRILLE_ALPHA, key=lambda al: metriques_rang(y_val, combiner(a_v, b_v, al))["auc_pr"])
    h_v = combiner(a_v, b_v, alpha)
    h_t = combiner(n_if.transform(t_if), n_ae.transform(t_ae), alpha)

    duree = round(time.time() - t0, 1)
    lignes = []
    for modele, (sv, stt) in {"Isolation Forest": (v_if, t_if), "Autoencodeur": (v_ae, t_ae),
                              "Hybride": (h_v, h_t)}.items():
        lignes.append({"graine": graine, "modele": modele, "alpha": float(alpha) if modele == "Hybride" else None,
                       **mesurer(y_val, sv, y_test, stt), "duree_s": duree})
    return lignes


def resumer(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["precision", "rappel", "f1", "auc_roc", "auc_pr"]
    res = df.groupby("modele")[cols].agg(["mean", "std"])
    res.columns = [f"{c}_{s}" for c, s in res.columns]
    res.insert(0, "nb_graines", df.groupby("modele")["graine"].nunique())
    alphas = df[df.modele == "Hybride"]["alpha"]
    res["alpha_min"], res["alpha_max"] = np.nan, np.nan
    res.loc["Hybride", ["alpha_min", "alpha_max"]] = [alphas.min(), alphas.max()]
    return res.reset_index()


def main(nb_graines: int) -> None:
    graines = GRAINES[:nb_graines]
    deja = pd.read_csv(FICHIER) if FICHIER.exists() else pd.DataFrame()
    faites = set(deja["graine"]) if len(deja) else set()
    a_faire = [g for g in graines if g not in faites]
    print(f"Graines prévues : {graines}  ·  déjà faites : {sorted(faites)}  ·  à faire : {a_faire}")

    if a_faire:
        print("Chargement des données (sans étiquette pour l'entraînement) ...")
        x_train, x_val, x_test = charger("entrainement"), charger("validation"), charger("test")
        y_val = pd.read_parquet(config.DOSSIER_PREPARE / "validation_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
        y_test = pd.read_parquet(config.DOSSIER_PREPARE / "test_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
        for i, g in enumerate(a_faire, 1):
            print(f"\n=== Graine {g} ({i}/{len(a_faire)}) ===")
            lignes = une_graine(g, x_train, x_val, x_test, y_val, y_test)
            deja = pd.concat([deja, pd.DataFrame(lignes)], ignore_index=True)
            deja.to_csv(FICHIER, index=False)          # sauvegarde après chaque graine
            for l in lignes:
                print(f"  {l['modele']:<17} F1 {l['f1']:.3f}  AUC-PR {l['auc_pr']:.3f}  AUC-ROC {l['auc_roc']:.3f}")

    df = deja[deja.graine.isin(graines)]
    res = resumer(df)
    res.to_csv(RESUME, index=False)
    pd.set_option("display.width", 200)
    print("\n=== Résumé : moyenne ± écart-type sur", df.graine.nunique(), "graines ===")
    for _, r in res.iterrows():
        print(f"  {r['modele']:<17} F1 {r['f1_mean']:.3f} ± {r['f1_std']:.3f}   "
              f"AUC-PR {r['auc_pr_mean']:.3f} ± {r['auc_pr_std']:.3f}   "
              f"AUC-ROC {r['auc_roc_mean']:.3f} ± {r['auc_roc_std']:.3f}")
    piv = df.pivot(index="graine", columns="modele", values=["f1", "auc_pr"])
    for m in ("f1", "auc_pr"):
        bat_if = int((piv[(m, "Hybride")] > piv[(m, "Isolation Forest")]).sum())
        bat_ae = int((piv[(m, "Hybride")] > piv[(m, "Autoencodeur")]).sum())
        print(f"  {m.upper():<7} hybride > IF sur {bat_if}/{len(piv)} graines ; hybride > AE sur {bat_ae}/{len(piv)} graines")
    print(f"\nFichiers : {FICHIER}\n           {RESUME}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Robustesse de H1 sur plusieurs graines")
    p.add_argument("--graines", type=int, default=10, help="nombre de graines (1 à 10)")
    main(p.parse_args().graines)
