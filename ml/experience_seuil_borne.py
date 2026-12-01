"""Expérience complémentaire H2 : seuil adaptatif encadré par le seuil fixe.

Usage (depuis le dossier sentipool, après ml.calibrer_evaluer) :
    python -m ml.experience_seuil_borne

Deux variantes, sur l'échelle de surprise t = -ln(1 - θ), avec t_f le seuil fixe :
  - encadrement : t_lot ramené dans [t_f (1 - b), t_f (1 + b)] ;
  - plafonnement : t_lot <= t_f (on ne garde que l'adaptation à la baisse).
La largeur b (0 à 50 %) et, pour le plafonnement, le coefficient k sont choisis sur la
VALIDATION (F1), puis mesurés une seule fois sur le TEST. Aucun modèle n'est réentraîné :
on réutilise les scores, le calibrage et les profils SOM de calibrer_evaluer.

Produit : data/processed/resultats_H2_borne.csv
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config
from .evaluation import metriques_decision
from .hybride import Normaliseur, combiner
from .seuillage import SeuilleurSOM, lots_par_steps, profils_par_lot, seuils_par_lot, surprise

GRILLE_B = np.round(np.arange(0.0, 0.5001, 0.01), 2)
GRILLE_K = [float(k) for k in np.arange(1.0, 15.01, 0.25)]


def evaluer(y, hybride, lots, seuil_tx) -> dict:
    alerte = hybride >= seuil_tx
    g = metriques_decision(y, alerte)
    alertes_lot = [int(alerte[lots == l].sum()) for l in np.unique(lots)]
    return {"precision": g["precision"], "rappel": g["rappel"], "f1": g["f1"], "mcc": g["mcc"],
            "alertes_par_lot": float(np.mean(alertes_lot)), "cout_pondere": g["cout"]}


def main() -> pd.DataFrame:
    P = config.DOSSIER_PREPARE
    lire = lambda n: pd.read_parquet(P / n)
    cal = json.loads((config.DOSSIER_ARTEFACTS / "calibrage.json").read_text(encoding="utf-8"))
    rapport = json.loads((P / "rapport_evaluation.json").read_text(encoding="utf-8"))
    sc_val, sc_test = lire("validation_scores.parquet"), lire("test_scores.parquet")
    y_val = lire("validation_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
    y_test = lire("test_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
    lots_val = lots_par_steps(lire("validation_meta.parquet")["step"].to_numpy())
    lots_test = lots_par_steps(lire("test_meta.parquet")["step"].to_numpy())

    n_if = Normaliseur.from_dict(cal["normalisation_if"])
    n_ae = Normaliseur.from_dict(cal["normalisation_ae"])
    hyb = lambda sc: combiner(n_if.transform(sc["s_if"]), n_ae.transform(sc["s_ae"]), cal["alpha"])
    h_val, h_test = hyb(sc_val), hyb(sc_test)
    brut = lambda sc: (sc["s_if"].to_numpy(), sc["s_ae"].to_numpy())
    seuil_fixe = cal["seuil_fixe"]
    t_f = float(surprise(seuil_fixe))

    seuilleur = SeuilleurSOM(robuste=True)       # v2, la variante déployée
    reference = seuilleur.profil_normal(*brut(sc_val), h_val)
    k_v2 = rapport["k"]["Seuil adaptatif SOM v2 (robuste)"]
    print("Profils SOM des lots (validation, test) ...")
    pv = profils_par_lot(seuilleur, lots_val, *brut(sc_val), h_val)
    pt = profils_par_lot(seuilleur, lots_test, *brut(sc_test), h_test)

    def seuils(profils, k, lots):
        return seuils_par_lot(profils, k, lots, seuil_fixe, reference=reference)[0]

    def encadrer(s_tx, b):
        t = np.clip(surprise(s_tx), t_f * (1 - b), t_f * (1 + b))
        return 1.0 - np.exp(-t)

    lignes = []

    def ajouter(nom, s_test, **param):
        lignes.append({"strategie": nom, **param, **evaluer(y_test, h_test, lots_test, s_test)})

    ajouter("Seuil fixe", np.full(len(h_test), seuil_fixe))
    sv, st = seuils(pv, k_v2, lots_val), seuils(pt, k_v2, lots_test)
    ajouter("Adaptatif v2 non borné", st, k=k_v2)
    for b in (0.05, 0.10):
        ajouter(f"Encadré b = {b:.0%}", encadrer(st, b), k=k_v2, b=b)
    b_val = max(GRILLE_B, key=lambda b: evaluer(y_val, h_val, lots_val, encadrer(sv, b))["f1"])
    ajouter("Encadré, b réglé sur la validation", encadrer(st, b_val), k=k_v2, b=float(b_val))
    ajouter("Plafonné, k d'origine", np.minimum(st, seuil_fixe), k=k_v2)
    k_val = max(GRILLE_K, key=lambda k: evaluer(y_val, h_val, lots_val,
                                                 np.minimum(seuils(pv, k, lots_val), seuil_fixe))["f1"])
    ajouter("Plafonné, k réglé sur la validation", np.minimum(seuils(pt, k_val, lots_test), seuil_fixe), k=k_val)

    df = pd.DataFrame(lignes)
    df.to_csv(P / "resultats_H2_borne.csv", index=False)
    pd.set_option("display.width", 200)
    print(df.to_string(index=False, float_format="%.4f"))
    return df


if __name__ == "__main__":
    main()
