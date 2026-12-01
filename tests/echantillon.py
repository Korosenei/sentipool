"""Génère un petit jeu de transactions au format PaySim, pour les tests uniquement."""
import numpy as np
import pandas as pd


def generer(n: int = 5000, n_steps: int = 100, graine: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(graine)
    types = rng.choice(["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"],
                       size=n, p=[0.22, 0.35, 0.01, 0.34, 0.08])
    montant = np.round(rng.lognormal(10, 1.2, n), 2)
    ancien_o = np.round(rng.lognormal(10, 2, n) * rng.integers(0, 2, n), 2)
    sortie = np.isin(types, ["CASH_OUT", "TRANSFER", "PAYMENT", "DEBIT"])
    nouveau_o = np.where(sortie, np.maximum(ancien_o - montant, 0), ancien_o + montant)
    marchand = types == "PAYMENT"
    ancien_d = np.where(marchand, 0, np.round(rng.lognormal(11, 2, n), 2))
    nouveau_d = np.where(marchand, 0, ancien_d + montant)
    fraude = (np.isin(types, ["CASH_OUT", "TRANSFER"]) & (rng.random(n) < 0.02)).astype(int)
    comptes_dest = [("M" if m else "C") + str(rng.integers(1, n // 3)) for m in marchand]
    return pd.DataFrame({
        "step": np.sort(rng.integers(1, n_steps + 1, n)),
        "type": types,
        "amount": montant,
        "nameOrig": [f"C{i}" for i in rng.integers(1, n, n)],
        "oldbalanceOrg": ancien_o,
        "newbalanceOrig": nouveau_o,
        "nameDest": comptes_dest,
        "oldbalanceDest": ancien_d,
        "newbalanceDest": nouveau_d,
        "isFraud": fraude,
        "isFlaggedFraud": 0,
    })
