"""Paramètres communs du pipeline SentiPool (phase 1 : préparation, entraînement, calibrage)."""
from pathlib import Path

# --- Chemins -----------------------------------------------------------------
RACINE = Path(__file__).resolve().parents[1]
DOSSIER_DONNEES = RACINE / "data"
DOSSIER_BRUT = DOSSIER_DONNEES / "raw"
DOSSIER_PREPARE = DOSSIER_DONNEES / "processed"
DOSSIER_ARTEFACTS = RACINE / "artefacts"

# Nom du fichier PaySim téléchargé depuis Kaggle
FICHIER_PAYSIM = DOSSIER_BRUT / "PS_20174392719_1491204439457_log.csv"

# --- Reproductibilité --------------------------------------------------------
GRAINE = 42

# --- Découpage temporel (section 3.3.3 du mémoire) ---------------------------
# Proportions entraînement / validation / test, dans l'ordre chronologique.
PART_ENTRAINEMENT = 0.60
PART_VALIDATION = 0.20
# Le reste (0.20) constitue le test.

# "transactions" : les coupures tombent entre deux pas de temps de sorte que
#                  chaque partie contienne ~60/20/20 % des transactions.
# "pas_de_temps" : les coupures se font à 60 % et 80 % du nombre de pas de temps.
MODE_DECOUPAGE = "transactions"

# --- Colonnes PaySim ---------------------------------------------------------
COLONNE_ETIQUETTE = "isFraud"            # jamais utilisée comme variable d'entrée
COLONNES_EXCLUES = ["isFraud", "isFlaggedFraud"]
TYPES_OPERATION = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]
