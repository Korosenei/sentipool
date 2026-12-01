"""Seuillage : seuil fixe de référence et seuil adaptatif par carte auto-organisatrice (section 3.5).

Principe du seuil adaptatif (inspiré d'Adejoh et al., 2025 ; Kohonen, 1990) :

1. Pour chaque lot, une carte auto-organisatrice (SOM, 8 × 8 unités) est entraînée sur les
   couples de scores bruts (log s_IF, log s_AE), standardisés dans le lot.
2. Les unités sont triées de la plus peuplée à la moins peuplée. Les plus peuplées, qui
   couvrent 90 % des transactions du lot, représentent le comportement normal dominant.
   Les anomalies, rares, tombent dans les unités peu peuplées et sont donc écartées.
3. Sur les transactions de ces unités « normales », on mesure la moyenne μ et l'écart-type σ
   du score hybride exprimé en « surprise » t = −ln(1 − s). Le seuil du lot est
   t* = μ + k·σ, puis reconverti : θ_lot = 1 − exp(−t*).

Le seuil suit donc l'état du lot : si le comportement normal se décale, μ et σ se décalent
avec lui. Aucune étiquette n'intervient ; k est le seul réglage, choisi sur la validation.

Variante robuste (v2), ajoutée après analyse des résultats de la v1 :
- le profil normal est mesuré par la médiane et l'écart absolu médian (MAD), qui résistent
  à une forte proportion de fraudes dans le lot, au lieu de la moyenne et de l'écart-type ;
- le profil d'un lot est rapproché d'un profil de référence (mesuré sur la validation) d'autant
  plus que le lot est petit : poids w = n / (n + n0). Un petit lot, dont l'estimation locale est
  peu fiable, s'appuie davantage sur la référence ; un gros lot suit sa propre distribution.

Pourquoi t = −ln(1 − s) : avec la mise à l'échelle par rang, s est proche d'une loi uniforme
pour le trafic normal et t suit alors une loi exponentielle de paramètre 1. Cette
transformation « étire » la zone haute des scores, là où se jouent les décisions.
"""
from __future__ import annotations

import numpy as np
from minisom import MiniSom

from . import config

TAILLE_LOT_STEPS = 24          # un lot = une journée de transactions (24 pas horaires)
TAILLE_MIN_LOT = 200           # en dessous, on garde le dernier seuil connu
N0_REFERENCE = 50_000          # v2 : taille de lot pour laquelle local et référence pèsent autant
_EPS = 1e-9


def surprise(s: np.ndarray) -> np.ndarray:
    """t = −ln(1 − s), prolongé de façon croissante au-delà de s = 1."""
    s = np.asarray(s, dtype="float64")
    return -np.log(np.maximum(1.0 - s, _EPS)) + 1e3 * np.maximum(s - 1.0, 0.0)


def depuis_surprise(t: float) -> float:
    return float(1.0 - np.exp(-t))


def lots_par_steps(steps: np.ndarray, taille: int = TAILLE_LOT_STEPS) -> np.ndarray:
    """Numéro de lot de chaque transaction (lots consécutifs de `taille` pas de temps)."""
    steps = np.asarray(steps)
    return (steps - steps.min()) // taille


def entree_som(s_if: np.ndarray, s_ae: np.ndarray) -> np.ndarray:
    """Scores bruts passés au log puis standardisés (médiane, écart interquartile) dans le lot."""
    z = np.column_stack([np.log(np.maximum(s_if, _EPS)), np.log(np.maximum(s_ae, _EPS))])
    med = np.median(z, axis=0)
    eiq = np.subtract(*np.percentile(z, [75, 25], axis=0))
    return (z - med) / np.where(eiq > 0, eiq, 1.0)


class SeuilleurSOM:
    def __init__(self, k: float = 5.0, part_normale: float = 0.90, cote: int = 8,
                 iterations: int = 2000, taille_apprentissage: int = 20000,
                 robuste: bool = False) -> None:
        self.k = k
        self.robuste = robuste
        self.part_normale = part_normale
        self.cote = cote
        self.iterations = iterations
        self.taille_apprentissage = taille_apprentissage

    def profil_normal(self, s_if: np.ndarray, s_ae: np.ndarray, hybride: np.ndarray,
                      graine: int = config.GRAINE) -> tuple[float, float]:
        """(centre, échelle) de la surprise du score hybride sur les unités normales du lot.

        v1 : moyenne et écart-type ; v2 (robuste) : médiane et MAD × 1,4826.
        """
        z = entree_som(s_if, s_ae)
        rng = np.random.default_rng(graine)
        n = len(z)
        echantillon = z[rng.choice(n, min(n, self.taille_apprentissage), replace=False)]
        som = MiniSom(self.cote, self.cote, 2, sigma=1.0, learning_rate=0.5, random_seed=graine)
        som.random_weights_init(echantillon)
        som.train_random(echantillon, self.iterations)

        unites = self._unites_gagnantes(som, z)
        effectifs = np.bincount(unites, minlength=self.cote * self.cote)
        ordre = np.argsort(-effectifs, kind="stable")
        nb = int(np.searchsorted(np.cumsum(effectifs[ordre]) / n, self.part_normale)) + 1
        t = surprise(hybride[np.isin(unites, ordre[:nb])])
        if self.robuste:
            med = float(np.median(t))
            return med, float(1.4826 * np.median(np.abs(t - med)))
        return float(t.mean()), float(t.std())

    def seuil(self, s_if, s_ae, hybride, graine: int = config.GRAINE) -> float:
        mu, sigma = self.profil_normal(s_if, s_ae, hybride, graine)
        return depuis_surprise(mu + self.k * sigma)

    @staticmethod
    def _unites_gagnantes(som: MiniSom, x: np.ndarray, taille: int = 200_000) -> np.ndarray:
        poids = som.get_weights().reshape(-1, x.shape[1])
        res = []
        for i in range(0, len(x), taille):
            d = ((x[i:i + taille, None, :] - poids[None, :, :]) ** 2).sum(axis=2)
            res.append(np.argmin(d, axis=1))
        return np.concatenate(res)

    def parametres(self) -> dict:
        return {"k": self.k, "robuste": self.robuste, "part_normale": self.part_normale, "cote": self.cote,
                "iterations": self.iterations, "taille_apprentissage": self.taille_apprentissage,
                "taille_lot_steps": TAILLE_LOT_STEPS, "taille_min_lot": TAILLE_MIN_LOT}


def profils_par_lot(seuilleur: SeuilleurSOM, lots, s_if, s_ae, hybride) -> dict[int, tuple[float, float] | None]:
    """Profil normal (μ, σ) de chaque lot ; None si le lot est trop petit.

    Le profil ne dépend pas de k : on le calcule une fois, puis on essaie plusieurs k.
    """
    profils = {}
    for lot in np.unique(lots):
        m = lots == lot
        profils[int(lot)] = (seuilleur.profil_normal(s_if[m], s_ae[m], hybride[m],
                                                     graine=config.GRAINE + int(lot))
                             if m.sum() >= TAILLE_MIN_LOT else None)
    return profils


def seuils_par_lot(profils: dict, k: float, lots: np.ndarray, seuil_initial: float,
                   reference: tuple[float, float] | None = None, n0: int = N0_REFERENCE
                   ) -> tuple[np.ndarray, list[dict]]:
    """Seuil appliqué à chaque transaction, lot par lot dans l'ordre chronologique.

    Un lot trop petit reprend le dernier seuil connu (seuil_initial au départ).
    Si `reference` est fourni (v2), le profil du lot est rapproché de la référence
    avec le poids w = n / (n + n0).
    """
    seuil_tx = np.empty(len(lots))
    details, dernier = [], seuil_initial
    for lot, profil in sorted(profils.items()):
        m = lots == lot
        n = int(m.sum())
        poids = None
        if profil is not None:
            centre, echelle = profil
            if reference is not None:
                poids = n / (n + n0)
                centre = poids * centre + (1 - poids) * reference[0]
                echelle = poids * echelle + (1 - poids) * reference[1]
            dernier, methode = depuis_surprise(centre + k * echelle), "SOM"
        else:
            methode = "DERNIER_SEUIL_CONNU"
        seuil_tx[m] = dernier
        details.append({"lot": lot, "nb_transactions": n, "seuil": dernier, "methode": methode,
                        "poids_local": poids})
    return seuil_tx, details
