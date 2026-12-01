"""Métriques de détection (section 2.10 du mémoire).

Les étiquettes ne servent ici qu'à MESURER des scores ou des décisions déjà calculés,
ou à régler un seuil sur la VALIDATION (usage n° 2 de la section 2.8).
"""
from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

# Coûts opérationnels (tableau 2.3) : une fraude manquée coûte plus qu'une alerte inutile.
COUT_FAUX_NEGATIF = 50.0
COUT_FAUX_POSITIF = 1.0


def metriques_rang(y: np.ndarray, score: np.ndarray) -> dict:
    """Métriques indépendantes du seuil : AUC-ROC, AUC-PR et taux de fausses alertes à rappel 90 %."""
    return {
        "auc_roc": float(roc_auc_score(y, score)),
        "auc_pr": float(average_precision_score(y, score)),
        "far_rappel_90": far_a_rappel(y, score, 0.90),
        "taux_fraude": float(np.mean(y)),   # AUC-PR d'un score aléatoire
    }


def far_a_rappel(y: np.ndarray, score: np.ndarray, rappel_cible: float = 0.90) -> float:
    """Taux de fausses alertes (FP / négatifs) au premier seuil qui atteint le rappel cible."""
    fpr, tpr, _ = roc_curve(y, score)
    return float(fpr[np.searchsorted(tpr, rappel_cible)])


def metriques_decision(y: np.ndarray, alerte: np.ndarray) -> dict:
    """Métriques d'une décision binaire (alerte / pas d'alerte)."""
    y = np.asarray(y, dtype=bool)
    a = np.asarray(alerte, dtype=bool)
    vp = int(np.sum(a & y)); fp = int(np.sum(a & ~y))
    fn = int(np.sum(~a & y)); vn = int(np.sum(~a & ~y))
    precision = vp / (vp + fp) if vp + fp else 0.0
    rappel = vp / (vp + fn) if vp + fn else 0.0
    f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
    denom = np.sqrt(float(vp + fp) * (vp + fn) * (vn + fp) * (vn + fn))
    mcc = (vp * vn - fp * fn) / denom if denom else 0.0
    return {
        "precision": precision, "rappel": rappel, "f1": f1, "mcc": float(mcc),
        "far": fp / (fp + vn) if fp + vn else 0.0,
        "nb_alertes": vp + fp, "vp": vp, "fp": fp, "fn": fn, "vn": vn,
        "cout": COUT_FAUX_NEGATIF * fn + COUT_FAUX_POSITIF * fp,
    }


def seuil_meilleur_f1(y: np.ndarray, score: np.ndarray) -> float:
    """Seuil qui maximise le F1 — à n'utiliser QUE sur la validation."""
    p, r, s = precision_recall_curve(y, score)
    f1 = np.where(p + r > 0, 2 * p * r / np.maximum(p + r, 1e-12), 0)[:-1]
    return float(s[int(np.argmax(f1))])
