"""Chargement, contrôle et transformation des transactions PaySim.

Ce module est partagé par la phase 1 (entraînement) et la phase 2 (API) :
la même fonction `construire_variables` et le même `Preprocesseur`
sont utilisés des deux côtés, ce qui garantit un traitement identique.

Règle méthodologique (section 2.8 du mémoire) : les colonnes isFraud et
isFlaggedFraud ne sont JAMAIS utilisées comme variables d'entrée.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler

from . import config

# Types compacts : ~6,3 M lignes tiennent en mémoire sur un PC standard.
TYPES_COLONNES = {
    "step": "int16",
    "type": "category",
    "amount": "float64",
    "nameOrig": "string",
    "oldbalanceOrg": "float64",
    "newbalanceOrig": "float64",
    "nameDest": "string",
    "oldbalanceDest": "float64",
    "newbalanceDest": "float64",
    "isFraud": "int8",
    "isFlaggedFraud": "int8",
}
COLONNES_ATTENDUES = list(TYPES_COLONNES)

VARIABLES_NUMERIQUES = [
    "montant_log",
    "ancien_solde_orig_log",
    "nouveau_solde_orig_log",
    "ancien_solde_dest_log",
    "nouveau_solde_dest_log",
    "erreur_solde_orig",
    "erreur_solde_dest",
    "ratio_montant_solde",
    "nb_tx_prec_orig",
    "nb_tx_prec_dest",
]
VARIABLES_NON_NORMALISEES = [
    "solde_orig_vide",
    "dest_marchand",
    "dest_soldes_nuls",
    "heure_sin",
    "heure_cos",
]
VARIABLES_TYPE = [f"type_{t}" for t in config.TYPES_OPERATION]


# ---------------------------------------------------------------------------
# 1. Chargement
# ---------------------------------------------------------------------------
def charger_paysim(chemin: Path | str, nrows: int | None = None) -> pd.DataFrame:
    """Lit le CSV PaySim avec des types compacts et vérifie ses colonnes."""
    df = pd.read_csv(chemin, dtype=TYPES_COLONNES, nrows=nrows)
    manquantes = set(COLONNES_ATTENDUES) - set(df.columns)
    if manquantes:
        raise ValueError(f"Colonnes PaySim manquantes : {sorted(manquantes)}")
    return df[COLONNES_ATTENDUES]


# ---------------------------------------------------------------------------
# 2. Contrôle de cohérence (section 3.3.2, point 1)
# ---------------------------------------------------------------------------
def controler_coherence(df: pd.DataFrame) -> dict:
    """Retourne un rapport chiffré sur la qualité des données (sans rien modifier)."""
    tol = 0.01
    ecart_orig = (df["oldbalanceOrg"] - df["amount"] - df["newbalanceOrig"]).abs()
    ecart_dest = (df["oldbalanceDest"] + df["amount"] - df["newbalanceDest"]).abs()
    return {
        "nb_transactions": int(len(df)),
        "nb_pas_de_temps": int(df["step"].nunique()),
        "valeurs_manquantes": int(df.isna().sum().sum()),
        "doublons": int(df.duplicated().sum()),
        "montants_negatifs": int((df["amount"] < 0).sum()),
        "montants_nuls": int((df["amount"] == 0).sum()),
        "types_inconnus": int((~df["type"].isin(config.TYPES_OPERATION)).sum()),
        "part_soldes_orig_incoherents": float((ecart_orig > tol).mean()),
        "part_soldes_dest_incoherents": float((ecart_dest > tol).mean()),
        "repartition_types": df["type"].value_counts().astype(int).to_dict(),
        # Information descriptive uniquement : n'entre dans aucun calcul de variable.
        "taux_fraude_global": float(df[config.COLONNE_ETIQUETTE].mean())
        if config.COLONNE_ETIQUETTE in df
        else None,
    }


# ---------------------------------------------------------------------------
# 3. Variables dérivées (section 3.3.2, points 2 et 3)
# ---------------------------------------------------------------------------
def _log_signe(x: pd.Series) -> pd.Series:
    """log(1 + |x|) en conservant le signe : écrase les valeurs extrêmes."""
    return np.sign(x) * np.log1p(np.abs(x))


def construire_variables(df: pd.DataFrame,
                         historique_orig: pd.Series | None = None,
                         historique_dest: pd.Series | None = None) -> pd.DataFrame:
    """Construit les variables d'entrée des modèles à partir des colonnes PaySim.

    Les identifiants de comptes ne sont pas utilisés tels quels : ils servent
    seulement à compter l'historique de chaque compte (transactions antérieures).
    Le DataFrame doit être trié par `step` pour que cet historique soit correct.

    En exploitation (API), `historique_orig` / `historique_dest` donnent, pour chaque
    ligne, le nombre de transactions du compte déjà enregistrées en base ; il s'ajoute
    au décompte fait à l'intérieur du lot.
    """
    x = pd.DataFrame(index=df.index)
    montant = df["amount"].astype("float64")
    anc_o, nouv_o = df["oldbalanceOrg"], df["newbalanceOrig"]
    anc_d, nouv_d = df["oldbalanceDest"], df["newbalanceDest"]

    # Montants et soldes (échelle logarithmique)
    x["montant_log"] = np.log1p(montant)
    x["ancien_solde_orig_log"] = np.log1p(anc_o)
    x["nouveau_solde_orig_log"] = np.log1p(nouv_o)
    x["ancien_solde_dest_log"] = np.log1p(anc_d)
    x["nouveau_solde_dest_log"] = np.log1p(nouv_d)

    # Écarts comptables : 0 si les soldes sont cohérents avec le montant
    x["erreur_solde_orig"] = _log_signe(nouv_o + montant - anc_o)
    x["erreur_solde_dest"] = _log_signe(anc_d + montant - nouv_d)

    # Part du solde disponible engagée par l'opération
    x["ratio_montant_solde"] = np.log1p(montant / (anc_o + 1.0))

    # Historique des comptes : nombre de transactions antérieures
    prec_orig = df.groupby("nameOrig", sort=False).cumcount()
    prec_dest = df.groupby("nameDest", sort=False).cumcount()
    if historique_orig is not None:
        prec_orig = prec_orig + historique_orig.fillna(0).astype("int64")
    if historique_dest is not None:
        prec_dest = prec_dest + historique_dest.fillna(0).astype("int64")
    x["nb_tx_prec_orig"] = np.log1p(prec_orig)
    x["nb_tx_prec_dest"] = np.log1p(prec_dest)

    # Indicateurs binaires
    retrait = df["type"].isin(["CASH_OUT", "TRANSFER"])
    x["solde_orig_vide"] = (retrait & (anc_o > 0) & (nouv_o == 0)).astype("float32")
    x["dest_marchand"] = df["nameDest"].str.startswith("M").astype("float32")
    x["dest_soldes_nuls"] = ((anc_d == 0) & (nouv_d == 0) & (x["dest_marchand"] == 0)).astype("float32")

    # Heure de la journée (1 pas = 1 heure), encodée de façon cyclique
    heure = (df["step"].astype("int32") - 1) % 24
    x["heure_sin"] = np.sin(2 * np.pi * heure / 24)
    x["heure_cos"] = np.cos(2 * np.pi * heure / 24)

    # Type d'opération (one-hot, catégories fixes)
    for t in config.TYPES_OPERATION:
        x[f"type_{t}"] = (df["type"] == t).astype("float32")

    return x.astype("float32")


# ---------------------------------------------------------------------------
# 4. Découpage temporel (section 3.3.3)
# ---------------------------------------------------------------------------
def bornes_decoupage(steps: pd.Series, mode: str = config.MODE_DECOUPAGE) -> tuple[int, int]:
    """Retourne (dernier step d'entraînement, dernier step de validation)."""
    p1 = config.PART_ENTRAINEMENT
    p2 = config.PART_ENTRAINEMENT + config.PART_VALIDATION
    if mode == "pas_de_temps":
        s_min, s_max = int(steps.min()), int(steps.max())
        n = s_max - s_min + 1
        return s_min + int(round(p1 * n)) - 1, s_min + int(round(p2 * n)) - 1
    if mode == "transactions":
        cumul = steps.value_counts().sort_index().cumsum() / len(steps)
        return int(cumul[cumul >= p1].index[0]), int(cumul[cumul >= p2].index[0])
    raise ValueError(f"Mode de découpage inconnu : {mode}")


def decouper(df: pd.DataFrame, mode: str = config.MODE_DECOUPAGE) -> dict[str, pd.Index]:
    """Index des lignes d'entraînement, de validation et de test (ordre chronologique)."""
    fin_train, fin_val = bornes_decoupage(df["step"], mode)
    return {
        "entrainement": df.index[df["step"] <= fin_train],
        "validation": df.index[(df["step"] > fin_train) & (df["step"] <= fin_val)],
        "test": df.index[df["step"] > fin_val],
    }


# ---------------------------------------------------------------------------
# 5. Mise à l'échelle (section 3.3.2, point 5)
# ---------------------------------------------------------------------------
class Preprocesseur:
    """Mise à l'échelle robuste des variables numériques, ajustée sur l'entraînement seul.

    Les variables binaires, cycliques et one-hot sont déjà dans [-1, 1] et ne
    sont pas transformées. L'objet est sauvegardé dans les artefacts et
    rechargé tel quel par l'API.
    """

    def __init__(self) -> None:
        self.scaler = RobustScaler(quantile_range=(5.0, 95.0))
        self.noms_variables = VARIABLES_NUMERIQUES + VARIABLES_NON_NORMALISEES + VARIABLES_TYPE

    def fit(self, x: pd.DataFrame) -> "Preprocesseur":
        self.scaler.fit(x[VARIABLES_NUMERIQUES].to_numpy())
        return self

    def transform(self, x: pd.DataFrame) -> np.ndarray:
        num = self.scaler.transform(x[VARIABLES_NUMERIQUES].to_numpy())
        autres = x[VARIABLES_NON_NORMALISEES + VARIABLES_TYPE].to_numpy()
        return np.hstack([num, autres]).astype("float32")

    def sauvegarder(self, chemin: Path | str) -> None:
        joblib.dump(self, chemin)

    @staticmethod
    def charger(chemin: Path | str) -> "Preprocesseur":
        return joblib.load(chemin)
