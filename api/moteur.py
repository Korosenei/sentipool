"""Moteur de scoring : charge les artefacts de la phase 1 et score des transactions.

Il réutilise exactement le code de la phase 1 (ml.features, ml.hybride, ml.seuillage),
ce qui garantit un traitement identique à celui de l'entraînement.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import os

import numpy as np
import pandas as pd
import torch

from ml.features import Preprocesseur, construire_variables
from ml.hybride import Normaliseur, combiner
from ml.modeles import ModeleAutoencodeur, ModeleIsolationForest
from ml.seuillage import N0_REFERENCE, TAILLE_MIN_LOT, SeuilleurSOM, depuis_surprise


class ArtefactsManquants(RuntimeError):
    pass


@dataclass
class Scores:
    s_if: np.ndarray
    s_ae: np.ndarray
    hybride: np.ndarray


@dataclass
class DecisionSeuil:
    seuil: float
    methode: str                 # SOM | DERNIER_SEUIL_CONNU | SEUIL_FIXE
    poids_local: float | None = None


class MoteurScoring:
    FICHIERS = ("preprocesseur.joblib", "isolation_forest.joblib", "autoencodeur.pt",
                "autoencodeur.json", "calibrage.json")

    def __init__(self, dossier: Path) -> None:
        manquants = [f for f in self.FICHIERS if not (dossier / f).exists()]
        if manquants:
            raise ArtefactsManquants(
                f"Artefacts manquants dans {dossier} : {', '.join(manquants)}. "
                "Lancer d'abord ml.preparer_donnees, ml.entrainer_modeles et ml.calibrer_evaluer.")
        self.dossier = dossier
        self.preprocesseur = Preprocesseur.charger(dossier / "preprocesseur.joblib")
        self.iforest = ModeleIsolationForest.charger(dossier / "isolation_forest.joblib")
        # En exploitation, les requêtes sont petites : le parallélisme interne coûte plus qu'il ne rapporte
        self.iforest.modele.n_jobs = 1
        # Un seul fil de calcul PyTorch par processus : évite que plusieurs workers se gênent
        torch.set_num_threads(int(os.getenv("SENTIPOOL_FILS_TORCH", "1")))
        self.autoencodeur = ModeleAutoencodeur.charger(dossier)
        texte = (dossier / "calibrage.json").read_text(encoding="utf-8")
        self.calibrage = json.loads(texte)
        self.numero_version = hashlib.sha1(texte.encode()).hexdigest()[:10]

        self.norm_if = Normaliseur.from_dict(self.calibrage["normalisation_if"])
        self.norm_ae = Normaliseur.from_dict(self.calibrage["normalisation_ae"])
        self.alpha = float(self.calibrage["alpha"])
        self.seuil_fixe = float(self.calibrage["seuil_fixe"])
        p = self.calibrage["seuillage_adaptatif"]
        self.seuilleur = SeuilleurSOM(k=p["k"], part_normale=p["part_normale"], cote=p["cote"],
                                      iterations=p["iterations"],
                                      taille_apprentissage=p["taille_apprentissage"],
                                      robuste=p.get("robuste", False))
        self.reference = tuple(p["reference"]) if p.get("reference") else None
        self.n0 = int(p.get("n0", N0_REFERENCE))
        self.taille_min_lot = int(p.get("taille_min_lot", TAILLE_MIN_LOT))
        # Seuil utilisé pour les transactions unitaires ; mis à jour après chaque lot
        self.dernier_seuil: float | None = None

    # ------------------------------------------------------------------ scores
    def scorer(self, df: pd.DataFrame, hist_orig: pd.Series | None = None,
               hist_dest: pd.Series | None = None) -> Scores:
        x = self.preprocesseur.transform(construire_variables(df, hist_orig, hist_dest))
        s_if = self.iforest.scorer(x)
        s_ae = self.autoencodeur.scorer(x)
        hyb = combiner(self.norm_if.transform(s_if), self.norm_ae.transform(s_ae), self.alpha)
        return Scores(s_if, s_ae, hyb)

    # ------------------------------------------------------------------ seuils
    def seuil_lot(self, scores: Scores) -> DecisionSeuil:
        """Seuil adaptatif d'un lot (SOM) ; petit lot : dernier seuil connu."""
        if len(scores.hybride) < self.taille_min_lot:
            return self.seuil_courant()
        centre, echelle = self.seuilleur.profil_normal(scores.s_if, scores.s_ae, scores.hybride)
        poids = None
        if self.reference is not None:
            n = len(scores.hybride)
            poids = n / (n + self.n0)
            centre = poids * centre + (1 - poids) * self.reference[0]
            echelle = poids * echelle + (1 - poids) * self.reference[1]
        decision = DecisionSeuil(depuis_surprise(centre + self.seuilleur.k * echelle), "SOM", poids)
        self.dernier_seuil = decision.seuil
        return decision

    def seuil_courant(self) -> DecisionSeuil:
        """Seuil d'une transaction unitaire : dernier seuil connu, sinon seuil fixe."""
        if self.dernier_seuil is not None:
            return DecisionSeuil(self.dernier_seuil, "DERNIER_SEUIL_CONNU")
        return DecisionSeuil(self.seuil_fixe, "SEUIL_FIXE")

    # -------------------------------------------------------------- description
    def description(self) -> dict:
        p = self.calibrage["seuillage_adaptatif"]
        return {
            "numero": self.numero_version,
            "alpha": self.alpha,
            "seuil_fixe": self.seuil_fixe,
            "parametres_if": self.iforest.parametres(),
            "parametres_ae": self.autoencodeur.parametres(),
            "parametres_som": {**p, "n0": self.n0},
            "chemin_artefacts": str(self.dossier),
        }
