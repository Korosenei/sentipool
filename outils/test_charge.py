"""Test de charge de l'API (hypothèse H3, section 3.7 du mémoire).

Mesure le temps de réponse :
  1. d'une transaction unitaire, avec 1, 5, 10 puis 20 clients simultanés ;
  2. d'un lot, pour des tailles de 100 à 10 000 transactions.

Usage (API lancée dans un autre terminal) :
    python -m outils.test_charge --cle sp_xxx
Résultats : data/processed/resultats_H3.csv
"""
from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np
import pandas as pd

from ml import config
from outils.rejouer_transactions import charger_periode_test


def mesurer_unitaire(url, cle, transactions: list[dict], clients: int) -> dict:
    limites = httpx.Limits(max_connections=clients, max_keepalive_connections=clients)
    with httpx.Client(base_url=url, headers={"X-API-Key": cle}, timeout=60, limits=limites) as c:
        def appel(tx):
            t0 = time.perf_counter()
            r = c.post("/score", json=tx)
            return (time.perf_counter() - t0) * 1000, r.status_code

        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=clients) as pool:
            res = list(pool.map(appel, transactions))
    duree_totale = time.perf_counter() - t0
    temps = np.array([d for d, s in res if s == 200])
    return {"scenario": "unitaire", "clients_simultanes": clients, "taille_lot": 1,
            "nb_requetes": len(res), "nb_erreurs": sum(s != 200 for _, s in res),
            "temps_moyen_ms": temps.mean(), "temps_median_ms": np.median(temps),
            "temps_p95_ms": np.percentile(temps, 95), "temps_max_ms": temps.max(),
            "debit_tx_par_s": len(res) / duree_totale}


def mesurer_lot(url, cle, transactions: list[dict], repetitions: int = 3) -> dict:
    temps = []
    with httpx.Client(base_url=url, headers={"X-API-Key": cle}, timeout=600) as c:
        for _ in range(repetitions):
            t0 = time.perf_counter()
            c.post("/score/batch", json={"transactions": transactions}).raise_for_status()
            temps.append((time.perf_counter() - t0) * 1000)
    temps = np.array(temps)
    return {"scenario": "lot", "clients_simultanes": 1, "taille_lot": len(transactions),
            "nb_requetes": repetitions, "nb_erreurs": 0, "temps_moyen_ms": temps.mean(),
            "temps_median_ms": np.median(temps), "temps_p95_ms": np.percentile(temps, 95),
            "temps_max_ms": temps.max(), "debit_tx_par_s": len(transactions) / (temps.mean() / 1000)}


def main() -> None:
    p = argparse.ArgumentParser(description="Test de charge SentiPool (H3)")
    p.add_argument("--cle", required=True)
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--fichier", default=str(config.FICHIER_PAYSIM))
    p.add_argument("--requetes", type=int, default=200, help="requêtes unitaires par palier")
    p.add_argument("--nom", default="resultats_H3", help="nom du fichier de résultats (sans .csv)")
    a = p.parse_args()

    tailles = [100, 1000, 5000, 10000]
    df = charger_periode_test(a.fichier, 356, max(tailles) + a.requetes)
    records = df.to_dict("records")
    lignes = []
    for clients in (1, 5, 10, 20):
        r = mesurer_unitaire(a.url, a.cle, records[:a.requetes], clients)
        lignes.append(r)
        print(f"unitaire, {clients:>2} clients : moyenne {r['temps_moyen_ms']:.0f} ms, "
              f"p95 {r['temps_p95_ms']:.0f} ms, {r['debit_tx_par_s']:.0f} tx/s")
    for taille in tailles:
        r = mesurer_lot(a.url, a.cle, records[a.requetes:a.requetes + taille])
        lignes.append(r)
        print(f"lot de {taille:>5} : {r['temps_moyen_ms']:.0f} ms, {r['debit_tx_par_s']:.0f} tx/s")
    sortie = config.DOSSIER_PREPARE / f"{a.nom}.csv"
    pd.DataFrame(lignes).to_csv(sortie, index=False)
    print(f"\nRésultats : {sortie}")


if __name__ == "__main__":
    main()
