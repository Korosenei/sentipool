"""Tests de la préparation des données (lancer : python -m pytest tests)."""
import numpy as np
import pandas as pd
import pytest

from ml import config
from ml.features import (
    Preprocesseur,
    charger_paysim,
    construire_variables,
    controler_coherence,
    decouper,
)
from tests.echantillon import generer


@pytest.fixture
def df(tmp_path):
    chemin = tmp_path / "paysim.csv"
    generer().to_csv(chemin, index=False)
    return charger_paysim(chemin)


def test_aucune_etiquette_dans_les_variables(df):
    x = construire_variables(df)
    for col in config.COLONNES_EXCLUES:
        assert col not in x.columns
    # Modifier l'étiquette ne doit rien changer aux variables
    df2 = df.copy()
    df2["isFraud"] = 1 - df2["isFraud"]
    pd.testing.assert_frame_equal(x, construire_variables(df2))


def test_variables_finies(df):
    x = construire_variables(df)
    assert np.isfinite(x.to_numpy()).all()
    assert len(x.columns) == 20


def test_decoupage_chronologique_et_complet(df):
    parts = decouper(df)
    tr, va, te = (df.loc[parts[k], "step"] for k in ("entrainement", "validation", "test"))
    assert tr.max() < va.min() and va.max() < te.min()
    assert len(tr) + len(va) + len(te) == len(df)
    assert 0.5 < len(tr) / len(df) < 0.7


def test_decoupage_par_pas_de_temps(df):
    parts = decouper(df, mode="pas_de_temps")
    assert df.loc[parts["entrainement"], "step"].max() == 60


def test_preprocesseur_ajuste_sur_entrainement_seul(df, tmp_path):
    x = construire_variables(df)
    parts = decouper(df)
    prep = Preprocesseur().fit(x.loc[parts["entrainement"]])
    chemin = tmp_path / "prep.joblib"
    prep.sauvegarder(chemin)
    recharge = Preprocesseur.charger(chemin)
    np.testing.assert_array_equal(prep.transform(x), recharge.transform(x))
    assert prep.transform(x).shape == (len(df), len(prep.noms_variables))


def test_controle_coherence(df):
    r = controler_coherence(df)
    assert r["nb_transactions"] == len(df)
    assert r["valeurs_manquantes"] == 0
