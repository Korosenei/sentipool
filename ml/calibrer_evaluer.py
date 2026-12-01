"""Étape 3 du pipeline : combinaison hybride, seuillage et évaluation finale (H1, H2).

Usage (depuis le dossier sentipool, après ml.entrainer_modeles) :
    python -m ml.calibrer_evaluer

Déroulé :
  VALIDATION (réglages, usage n° 2 de la section 2.8)
    1. One-Class SVM (baseline) appris sur un sous-échantillon de l'entraînement
    2. mise à l'échelle des scores (sans étiquette) et choix de α (max AUC-PR)
    3. seuil fixe de référence (max F1) et réglage k du seuil adaptatif SOM (max F1)
  TEST (mesure uniquement, aucun réglage)
    4. H1 : IF seul, AE seul, One-Class SVM, hybride pondéré, hybride par empilement
    5. H2 : seuil fixe contre seuil adaptatif v1 et v2 (robuste), lot par lot (24 pas de temps)

Produit :
    artefacts/calibrage.json, artefacts/ocsvm.joblib
    data/processed/resultats_H1.csv, resultats_H2.csv, lots_H2.csv, rapport_evaluation.json
"""
from __future__ import annotations

import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.svm import OneClassSVM

from . import config
from .evaluation import metriques_decision, metriques_rang, seuil_meilleur_f1
from .hybride import Normaliseur, combiner
from .seuillage import (N0_REFERENCE, SeuilleurSOM, lots_par_steps, profils_par_lot,
                        seuils_par_lot, surprise)

GRILLE_ALPHA = np.round(np.arange(0.0, 1.0001, 0.05), 2)
GRILLE_K = [float(k) for k in np.arange(1.0, 15.01, 0.25)]
TAILLE_OCSVM = 20_000


def lire(nom: str) -> pd.DataFrame:
    return pd.read_parquet(config.DOSSIER_PREPARE / nom)


def main() -> dict:
    t_debut = time.time()
    rapport: dict = {}
    P = config.DOSSIER_PREPARE

    print("[1/6] Chargement des scores ...")
    sc_val, sc_test = lire("validation_scores.parquet"), lire("test_scores.parquet")
    y_val = lire("validation_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
    y_test = lire("test_y.parquet")[config.COLONNE_ETIQUETTE].to_numpy()
    steps_val = lire("validation_meta.parquet")["step"].to_numpy()
    steps_test = lire("test_meta.parquet")["step"].to_numpy()

    # ------------------------------------------------------------------ OCSVM
    print(f"[2/6] One-Class SVM (baseline, {TAILLE_OCSVM:,} transactions d'entraînement) ...")
    t0 = time.time()
    x_train = lire("entrainement_X.parquet").to_numpy(dtype=np.float32)
    idx = np.random.default_rng(config.GRAINE).choice(len(x_train), TAILLE_OCSVM, replace=False)
    ocsvm = OneClassSVM(nu=0.01, gamma="scale").fit(x_train[idx])
    del x_train
    joblib.dump(ocsvm, config.DOSSIER_ARTEFACTS / "ocsvm.joblib")
    for sc, partie in ((sc_val, "validation"), (sc_test, "test")):
        x = lire(f"{partie}_X.parquet").to_numpy(dtype=np.float32)
        sc["s_ocsvm"] = np.concatenate([-ocsvm.decision_function(x[i:i + 200_000])
                                        for i in range(0, len(x), 200_000)])
    rapport["ocsvm"] = {"nu": 0.01, "gamma": "scale", "taille_apprentissage": TAILLE_OCSVM,
                        "nb_vecteurs_support": int(len(ocsvm.support_)),
                        "duree_s": round(time.time() - t0, 1)}
    print(f"      terminé en {time.time() - t0:.0f} s")

    # ------------------------------------------------------ combinaison hybride
    print("[3/6] Mise à l'échelle par rang et choix de α sur la validation ...")
    # Mise à l'échelle par rang (section 3.4.3) : ajustée sur les scores de validation, sans étiquette
    methode = "rang"
    norm_if = Normaliseur(methode).fit(sc_val["s_if"])
    norm_ae = Normaliseur(methode).fit(sc_val["s_ae"])
    a, b = norm_if.transform(sc_val["s_if"]), norm_ae.transform(sc_val["s_ae"])
    grille = [{"alpha": float(al), "auc_pr_validation": metriques_rang(y_val, combiner(a, b, al))["auc_pr"]}
              for al in GRILLE_ALPHA]
    meilleure = max(grille, key=lambda d: d["auc_pr_validation"])
    alpha = meilleure["alpha"]
    pd.DataFrame(grille).to_csv(P / "grille_alpha.csv", index=False)
    print(f"      α = {alpha}  (AUC-PR validation = {meilleure['auc_pr_validation']:.4f})")

    def normaliser(sc):
        return norm_if.transform(sc["s_if"]), norm_ae.transform(sc["s_ae"])

    nv_if, nv_ae = normaliser(sc_val)
    nt_if, nt_ae = normaliser(sc_test)
    hyb_val, hyb_test = combiner(nv_if, nv_ae, alpha), combiner(nt_if, nt_ae, alpha)

    # Variante par empilement (méta-modèle sur les deux scores, étiquettes de validation)
    empil = LogisticRegression(class_weight="balanced", max_iter=1000)
    empil.fit(np.column_stack([nv_if, nv_ae]), y_val)
    emp_val = empil.predict_proba(np.column_stack([nv_if, nv_ae]))[:, 1]
    emp_test = empil.predict_proba(np.column_stack([nt_if, nt_ae]))[:, 1]

    # ---------------------------------------------------------------------- H1
    print("[4/6] H1 — comparaison des modèles sur le test ...")
    candidats = {
        "Isolation Forest (seul)": (sc_val["s_if"].to_numpy(), sc_test["s_if"].to_numpy()),
        "Autoencodeur (seul)": (sc_val["s_ae"].to_numpy(), sc_test["s_ae"].to_numpy()),
        "One-Class SVM (baseline)": (sc_val["s_ocsvm"].to_numpy(), sc_test["s_ocsvm"].to_numpy()),
        "Hybride IF + AE (pondéré)": (hyb_val, hyb_test),
        "Hybride IF + AE (empilement)": (emp_val, emp_test),
    }
    lignes_h1 = []
    for nom, (s_val, s_test) in candidats.items():
        seuil = seuil_meilleur_f1(y_val, s_val)            # réglé sur la validation
        d = metriques_decision(y_test, s_test >= seuil)     # mesuré sur le test
        r = metriques_rang(y_test, s_test)
        lignes_h1.append({"modele": nom, "precision": d["precision"], "rappel": d["rappel"],
                          "f1": d["f1"], "auc_roc": r["auc_roc"], "auc_pr": r["auc_pr"],
                          "far_rappel_90": r["far_rappel_90"], "seuil_validation": seuil})
    h1 = pd.DataFrame(lignes_h1)
    h1.to_csv(P / "resultats_H1.csv", index=False)

    # ---------------------------------------------------------------------- H2
    print("[5/6] H2 — seuil fixe contre seuil adaptatif ...")
    seuil_fixe = seuil_meilleur_f1(y_val, hyb_val)
    print(f"      seuil fixe = {seuil_fixe:.6f}")
    lots_val, lots_test = lots_par_steps(steps_val), lots_par_steps(steps_test)
    brut = lambda sc: (sc["s_if"].to_numpy(), sc["s_ae"].to_numpy())

    # v1 : moyenne / écart-type du lot ; v2 : médiane / MAD rapprochées d'une référence
    variantes = {"Seuil adaptatif SOM v1": SeuilleurSOM(robuste=False),
                 "Seuil adaptatif SOM v2 (robuste)": SeuilleurSOM(robuste=True)}
    reference = variantes["Seuil adaptatif SOM v2 (robuste)"].profil_normal(*brut(sc_val), hyb_val)
    strategies = {"Seuil fixe (baseline)": np.full(len(hyb_test), seuil_fixe)}
    reglages, details_variantes = {}, {}
    for nom, seuilleur in variantes.items():
        ref = reference if seuilleur.robuste else None
        profils_val = profils_par_lot(seuilleur, lots_val, *brut(sc_val), hyb_val)
        grille_k = []
        for k in GRILLE_K:
            s_tx, _ = seuils_par_lot(profils_val, k, lots_val, seuil_fixe, reference=ref)
            grille_k.append({"variante": nom, "k": k,
                             "f1_validation": metriques_decision(y_val, hyb_val >= s_tx)["f1"]})
        meilleur_k = max(grille_k, key=lambda d: d["f1_validation"])
        seuilleur.k = meilleur_k["k"]
        reglages[nom] = grille_k
        print(f"      {nom:<34} k = {seuilleur.k:<5} (F1 validation = {meilleur_k['f1_validation']:.4f})")
        profils_test = profils_par_lot(seuilleur, lots_test, *brut(sc_test), hyb_test)
        strategies[nom], details_variantes[nom] = seuils_par_lot(profils_test, seuilleur.k, lots_test,
                                                                seuil_fixe, reference=ref)
    pd.DataFrame([l for g in reglages.values() for l in g]).to_csv(P / "grille_k.csv", index=False)

    lignes_h2, lignes_lots = [], []
    for nom, s_tx in strategies.items():
        alerte = hyb_test >= s_tx
        g = metriques_decision(y_test, alerte)
        alertes_lot, seuils_lot = [], []
        for lot in np.unique(lots_test):
            m = lots_test == lot
            dl = metriques_decision(y_test[m], alerte[m])
            alertes_lot.append(dl["nb_alertes"])
            seuils_lot.append(float(s_tx[m][0]))
            lignes_lots.append({"strategie": nom, "lot": int(lot),
                                "steps": f"{steps_test[m].min()}-{steps_test[m].max()}",
                                "nb_transactions": int(m.sum()), "nb_fraudes": int(y_test[m].sum()),
                                "seuil": seuils_lot[-1], **{c: dl[c] for c in
                                ("nb_alertes", "vp", "fp", "fn", "precision", "rappel", "f1")}})
        seuils_lot = np.array(seuils_lot)
        lignes_h2.append({
            "strategie": nom, "precision": g["precision"], "rappel": g["rappel"], "f1": g["f1"],
            "mcc": g["mcc"], "far": g["far"],
            "alertes_par_lot": float(np.mean(alertes_lot)),
            "ecart_type_alertes_par_lot": float(np.std(alertes_lot)),
            "cout_pondere": g["cout"],
            # Stabilité mesurée sur l'échelle de surprise, où les écarts entre seuils sont visibles
            "stabilite_seuil": float(1 - surprise(seuils_lot).std() / surprise(seuils_lot).mean()),
        })
    h2 = pd.DataFrame(lignes_h2)
    h2.to_csv(P / "resultats_H2.csv", index=False)
    pd.DataFrame(lignes_lots).to_csv(P / "lots_H2.csv", index=False)

    # --------------------------------------------------------------- artefacts
    print("[6/6] Enregistrement du calibrage ...")
    retenu = variantes["Seuil adaptatif SOM v2 (robuste)"]
    details = details_variantes["Seuil adaptatif SOM v2 (robuste)"]
    calibrage = {
        "normalisation_if": norm_if.to_dict(),
        "normalisation_ae": norm_ae.to_dict(),
        "alpha": alpha,
        "seuil_fixe": seuil_fixe,
        "seuillage_adaptatif": {**retenu.parametres(), "reference": list(reference),
                                "n0": N0_REFERENCE},
        "dernier_seuil_connu": details[-1]["seuil"],
    }
    (config.DOSSIER_ARTEFACTS / "calibrage.json").write_text(json.dumps(calibrage), encoding="utf-8")

    rapport.update({
        "normalisation": methode, "alpha": alpha,
        "auc_pr_validation_hybride": meilleure["auc_pr_validation"],
        "seuil_fixe": seuil_fixe, "reference_v2": list(reference),
        "k": {nom: v.k for nom, v in variantes.items()},
        "lots_test": details_variantes, "H1": lignes_h1, "H2": lignes_h2,
        "couts": {"faux_negatif": 50.0, "faux_positif": 1.0},
        "duree_s": round(time.time() - t_debut, 1),
    })
    (P / "rapport_evaluation.json").write_text(json.dumps(rapport, indent=2, ensure_ascii=False),
                                              encoding="utf-8")

    pd.set_option("display.width", 200)
    print("\n=== H1 — test (seuils réglés sur la validation) ===")
    print(h1.drop(columns="seuil_validation").to_string(index=False, float_format="%.4f"))
    print("\n=== H2 — test, lots de 24 pas de temps ===")
    print(h2.to_string(index=False, float_format="%.4f"))
    print(f"\nFichiers : {P / 'resultats_H1.csv'}, {P / 'resultats_H2.csv'}, {P / 'lots_H2.csv'}")
    return rapport


if __name__ == "__main__":
    main()
