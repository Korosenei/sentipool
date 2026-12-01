"""Paramètres de l'API, lus dans les variables d'environnement (ou valeurs par défaut)."""
from __future__ import annotations

import os
from pathlib import Path

from ml import config

# Base de données : SQLite par défaut (aucune installation) ; PostgreSQL possible, par ex.
#   set SENTIPOOL_BD=postgresql+psycopg://sentipool:motdepasse@localhost:5432/sentipool
URL_BD = os.getenv("SENTIPOOL_BD", f"sqlite:///{(config.RACINE / 'sentipool.db').as_posix()}")

# Dossier des artefacts produits par la phase 1
DOSSIER_ARTEFACTS = Path(os.getenv("SENTIPOOL_ARTEFACTS", str(config.DOSSIER_ARTEFACTS)))

# Jetons de connexion (JWT) : changer la clé secrète en dehors du développement
CLE_SECRETE_JWT = os.getenv("SENTIPOOL_SECRET", "cle-de-developpement-sentipool-a-changer-en-production")
DUREE_JETON_MINUTES = int(os.getenv("SENTIPOOL_DUREE_JETON", "480"))

# Origines autorisées à appeler l'API depuis un navigateur (interface Next.js)
ORIGINES_CORS = os.getenv("SENTIPOOL_CORS", "http://localhost:3000").split(",")

# Taille maximale d'un lot accepté par POST /score/batch
TAILLE_MAX_LOT = int(os.getenv("SENTIPOOL_TAILLE_MAX_LOT", "100000"))
