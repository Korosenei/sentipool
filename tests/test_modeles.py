"""Tests des deux détecteurs (lancer : python -m pytest tests)."""
import numpy as np

from ml.modeles import ModeleAutoencodeur, ModeleIsolationForest


def _donnees(n=3000, d=20, graine=0):
    rng = np.random.default_rng(graine)
    x = rng.normal(0, 1, (n, d)).astype("float32")
    anomalies = rng.normal(6, 1, (30, d)).astype("float32")
    return x, anomalies


def test_isolation_forest_score_plus_eleve_pour_les_anomalies(tmp_path):
    x, anomalies = _donnees()
    m = ModeleIsolationForest(n_arbres=50).entrainer(x)
    assert m.scorer(anomalies).mean() > m.scorer(x).mean()
    m.sauvegarder(tmp_path / "if.joblib")
    recharge = ModeleIsolationForest.charger(tmp_path / "if.joblib")
    np.testing.assert_allclose(m.scorer(x[:10]), recharge.scorer(x[:10]))


def test_autoencodeur_score_plus_eleve_pour_les_anomalies(tmp_path):
    x, anomalies = _donnees()
    m = ModeleAutoencodeur(d=x.shape[1], epoques=15, taille_lot=256).entrainer(x)
    assert m.scorer(anomalies).mean() > m.scorer(x).mean()
    m.sauvegarder(tmp_path)
    recharge = ModeleAutoencodeur.charger(tmp_path)
    np.testing.assert_allclose(m.scorer(x[:10]), recharge.scorer(x[:10]), rtol=1e-5)
