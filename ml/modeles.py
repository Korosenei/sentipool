"""Les deux détecteurs non supervisés de SentiPool (section 3.4 du mémoire).

Convention commune : `scorer(X)` renvoie un score d'anomalie où
une valeur PLUS ÉLEVÉE signifie une transaction PLUS ATYPIQUE.
Aucun des deux modèles ne reçoit d'étiquette.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
import torch
from sklearn.ensemble import IsolationForest
from torch import nn

from . import config


# ---------------------------------------------------------------------------
# Isolation Forest (section 3.4.1)
# ---------------------------------------------------------------------------
class ModeleIsolationForest:
    def __init__(self, n_arbres: int = 200, taille_echantillon: int = 256) -> None:
        self.modele = IsolationForest(
            n_estimators=n_arbres,
            max_samples=taille_echantillon,
            contamination="auto",      # le seuil est géré à part (section 3.5)
            random_state=config.GRAINE,
            n_jobs=-1,
        )

    def entrainer(self, x: np.ndarray) -> "ModeleIsolationForest":
        self.modele.fit(x)
        return self

    def scorer(self, x: np.ndarray) -> np.ndarray:
        # score_samples : plus bas = plus anormal -> on inverse le signe
        return -self.modele.score_samples(x)

    def parametres(self) -> dict:
        return {"n_arbres": self.modele.n_estimators, "taille_echantillon": self.modele.max_samples}

    def sauvegarder(self, chemin: Path) -> None:
        joblib.dump(self, chemin)

    @staticmethod
    def charger(chemin: Path) -> "ModeleIsolationForest":
        return joblib.load(chemin)


# ---------------------------------------------------------------------------
# Autoencodeur (section 3.4.2) — PyTorch
# ---------------------------------------------------------------------------
class _Reseau(nn.Module):
    """Réseau symétrique d -> c1 -> c2 -> latent -> c2 -> c1 -> d."""

    def __init__(self, d: int, couches: list[int], latent: int) -> None:
        super().__init__()
        tailles = [d, *couches, latent]
        enc, dec = [], []
        for a, b in zip(tailles[:-1], tailles[1:]):
            enc += [nn.Linear(a, b), nn.ReLU()]
        inverse = tailles[::-1]
        for i, (a, b) in enumerate(zip(inverse[:-1], inverse[1:])):
            dec.append(nn.Linear(a, b))
            if i < len(inverse) - 2:
                dec.append(nn.ReLU())
        self.encodeur = nn.Sequential(*enc[:-1])   # pas d'activation sur la couche latente
        self.decodeur = nn.Sequential(*dec)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decodeur(self.encodeur(x))


class ModeleAutoencodeur:
    def __init__(self, d: int, couches: list[int] | None = None, latent: int = 4,
                 epoques: int = 20, taille_lot: int = 4096, taux_apprentissage: float = 1e-3,
                 patience: int = 3) -> None:
        self.hp = {"d": d, "couches": couches or [16, 8], "latent": latent, "epoques": epoques,
                   "taille_lot": taille_lot, "taux_apprentissage": taux_apprentissage,
                   "patience": patience}
        torch.manual_seed(config.GRAINE)
        self.reseau = _Reseau(d, self.hp["couches"], latent)
        self.historique: list[dict] = []

    def entrainer(self, x: np.ndarray, part_controle: float = 0.1) -> "ModeleAutoencodeur":
        """Minimise l'erreur de reconstruction (MSE).

        Une petite partie des données d'entraînement (sans étiquette) sert au
        contrôle de l'arrêt anticipé : on s'arrête quand la perte ne baisse plus.
        """
        rng = np.random.default_rng(config.GRAINE)
        idx = rng.permutation(len(x))
        n_ctrl = int(len(x) * part_controle)
        x_ctrl = torch.from_numpy(x[idx[:n_ctrl]])
        x_app = torch.from_numpy(x[idx[n_ctrl:]])

        opt = torch.optim.Adam(self.reseau.parameters(), lr=self.hp["taux_apprentissage"])
        perte_fn = nn.MSELoss()
        meilleure, sans_progres, meilleur_etat = np.inf, 0, None
        g = torch.Generator().manual_seed(config.GRAINE)

        for ep in range(1, self.hp["epoques"] + 1):
            t0 = time.time()
            self.reseau.train()
            ordre = torch.randperm(len(x_app), generator=g)
            total = 0.0
            for i in range(0, len(x_app), self.hp["taille_lot"]):
                lot = x_app[ordre[i:i + self.hp["taille_lot"]]]
                opt.zero_grad()
                perte = perte_fn(self.reseau(lot), lot)
                perte.backward()
                opt.step()
                total += perte.item() * len(lot)
            perte_app = total / len(x_app)
            perte_ctrl = float(self._erreurs(x_ctrl).mean())
            self.historique.append({"epoque": ep, "perte_apprentissage": perte_app,
                                    "perte_controle": perte_ctrl, "duree_s": round(time.time() - t0, 1)})
            print(f"    époque {ep:>2}  perte {perte_app:.5f}  contrôle {perte_ctrl:.5f}"
                  f"  ({time.time() - t0:.0f} s)")
            if perte_ctrl < meilleure - 1e-6:
                meilleure, sans_progres = perte_ctrl, 0
                meilleur_etat = {k: v.clone() for k, v in self.reseau.state_dict().items()}
            else:
                sans_progres += 1
                if sans_progres >= self.hp["patience"]:
                    print("    arrêt anticipé")
                    break
        if meilleur_etat is not None:
            self.reseau.load_state_dict(meilleur_etat)
        return self

    @torch.no_grad()
    def _erreurs(self, x: torch.Tensor, taille: int = 65536) -> np.ndarray:
        self.reseau.eval()
        sorties = []
        for i in range(0, len(x), taille):
            lot = x[i:i + taille]
            sorties.append(((self.reseau(lot) - lot) ** 2).mean(dim=1).numpy())
        return np.concatenate(sorties)

    def scorer(self, x: np.ndarray) -> np.ndarray:
        """Erreur de reconstruction moyenne par transaction."""
        return self._erreurs(torch.from_numpy(np.ascontiguousarray(x, dtype=np.float32)))

    def parametres(self) -> dict:
        return dict(self.hp)

    def sauvegarder(self, dossier: Path) -> None:
        torch.save(self.reseau.state_dict(), dossier / "autoencodeur.pt")
        (dossier / "autoencodeur.json").write_text(
            json.dumps({"hyperparametres": self.hp, "historique": self.historique}, indent=2),
            encoding="utf-8")

    @staticmethod
    def charger(dossier: Path) -> "ModeleAutoencodeur":
        meta = json.loads((dossier / "autoencodeur.json").read_text(encoding="utf-8"))
        hp = meta["hyperparametres"]
        m = ModeleAutoencodeur(**hp)
        m.reseau.load_state_dict(torch.load(dossier / "autoencodeur.pt", weights_only=True))
        m.historique = meta["historique"]
        return m
