"""Rejoue des transactions PaySim de la période de TEST vers l'API, comme le ferait un système source.

Sert à alimenter la base pour la démonstration de l'interface de supervision.
Les colonnes isFraud et isFlaggedFraud ne sont jamais envoyées à l'API.

Usage (API lancée dans un autre terminal) :
    python -m outils.rejouer_transactions --cle sp_xxx --lots 5 --taille 2000
"""
from __future__ import annotations

import argparse
import time

import httpx
import pandas as pd

from ml import config

COLONNES = ["step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
            "nameDest", "oldbalanceDest", "newbalanceDest"]


def charger_periode_test(fichier, premier_step: int, nb_max: int) -> pd.DataFrame:
    """Lit le CSV par morceaux et garde les transactions à partir de `premier_step`."""
    morceaux, total = [], 0
    for m in pd.read_csv(fichier, usecols=COLONNES, chunksize=500_000):
        m = m[m["step"] >= premier_step]
        morceaux.append(m)
        total += len(m)
        if total >= nb_max:
            break
    df = pd.concat(morceaux).head(nb_max).reset_index(drop=True)
    df.insert(0, "id_externe", [f"PS-{i:08d}" for i in df.index])
    return df


def main() -> None:
    p = argparse.ArgumentParser(description="Rejouer des transactions PaySim vers l'API")
    p.add_argument("--cle", required=True, help="clé d'API du système source")
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--fichier", default=str(config.FICHIER_PAYSIM))
    p.add_argument("--premier-step", type=int, default=356, help="début de la période de test")
    p.add_argument("--lots", type=int, default=5)
    p.add_argument("--taille", type=int, default=2000)
    a = p.parse_args()

    print("Lecture des transactions ...")
    df = charger_periode_test(a.fichier, a.premier_step, a.lots * a.taille)
    with httpx.Client(base_url=a.url, headers={"X-API-Key": a.cle}, timeout=300) as client:
        for i in range(a.lots):
            lot = df.iloc[i * a.taille:(i + 1) * a.taille]
            if lot.empty:
                break
            t0 = time.perf_counter()
            r = client.post("/score/batch", json={"transactions": lot.to_dict("records")})
            r.raise_for_status()
            d = r.json()
            print(f"  lot {i + 1}: {d['nb_transactions']} transactions, {d['nb_alertes']} alertes, "
                  f"seuil {d['seuil']:.6f} ({d['methode_seuil']}), "
                  f"{(time.perf_counter() - t0) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
