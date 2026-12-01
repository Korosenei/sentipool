"""Architecture hybride : mise à l'échelle des scores et combinaison (section 3.4.3).

Les deux scores n'ont pas la même échelle (longueur de chemin inversée pour
Isolation Forest, erreur quadratique pour l'autoencodeur). Chacun est ramené
à [0, 1] avant d'être combiné : s = α·s_IF + (1 − α)·s_AE.

Deux mises à l'échelle sont proposées ; toutes deux s'ajustent sur la distribution
des scores de validation, SANS étiquette :
- "rang"   : fonction de répartition empirique (position du score parmi ceux de la validation) ;
- "minmax" : min–max robuste entre les quantiles 0,1 % et 99,9 %.
"""
from __future__ import annotations

import numpy as np

# Grille de quantiles resserrée dans la queue haute, là où se trouvent les anomalies
_NIVEAUX = np.unique(np.concatenate([
    np.linspace(0.0, 0.99, 991),
    1.0 - np.logspace(-2, -6, 81),
    [1.0],
]))


class Normaliseur:
    def __init__(self, methode: str = "rang") -> None:
        if methode not in ("rang", "minmax"):
            raise ValueError(methode)
        self.methode = methode
        self.quantiles: np.ndarray | None = None
        self.bas = self.haut = 0.0

    def fit(self, scores: np.ndarray) -> "Normaliseur":
        s = np.asarray(scores, dtype="float64")
        if self.methode == "rang":
            self.quantiles = np.maximum.accumulate(np.quantile(s, _NIVEAUX))
        else:
            self.bas, self.haut = (float(v) for v in np.quantile(s, [0.001, 0.999]))
        return self

    def transform(self, scores: np.ndarray) -> np.ndarray:
        s = np.asarray(scores, dtype="float64")
        if self.methode == "minmax":
            return np.clip((s - self.bas) / max(self.haut - self.bas, 1e-12), 0.0, None)
        q = self.quantiles
        r = np.interp(s, q, _NIVEAUX)
        # Au-delà du plus grand score vu : on garde l'ordre avec une petite marge croissante
        echelle = max(q[-1] - q[-11], 1e-12)
        au_dela = s > q[-1]
        r[au_dela] = 1.0 + 1e-3 * (1.0 - np.exp(-(s[au_dela] - q[-1]) / echelle))
        return r

    def to_dict(self) -> dict:
        return {"methode": self.methode,
                "quantiles": None if self.quantiles is None else self.quantiles.tolist(),
                "niveaux": _NIVEAUX.tolist() if self.methode == "rang" else None,
                "bas": self.bas, "haut": self.haut}

    @staticmethod
    def from_dict(d: dict) -> "Normaliseur":
        n = Normaliseur(d["methode"])
        n.quantiles = None if d["quantiles"] is None else np.asarray(d["quantiles"])
        n.bas, n.haut = d["bas"], d["haut"]
        return n


def combiner(n_if: np.ndarray, n_ae: np.ndarray, alpha: float) -> np.ndarray:
    """Score hybride pondéré."""
    return alpha * np.asarray(n_if) + (1.0 - alpha) * np.asarray(n_ae)
