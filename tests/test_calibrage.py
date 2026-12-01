"""Tests de la combinaison hybride et du seuillage adaptatif."""
import numpy as np

from ml.hybride import Normaliseur, combiner
from ml.seuillage import SeuilleurSOM, depuis_surprise, surprise


def test_normalisation_par_rang_conserve_l_ordre():
    rng = np.random.default_rng(0)
    s = rng.lognormal(0, 2, 50_000)
    n = Normaliseur("rang").fit(s)
    t = np.sort(rng.lognormal(0, 2, 1000))
    r = n.transform(np.append(t, [s.max() * 2, s.max() * 3]))
    assert np.all(np.diff(r) >= 0)
    assert 0.0 <= r.min() and r[-1] > r[-2] > 1.0 - 1e-6
    recharge = Normaliseur.from_dict(n.to_dict())
    np.testing.assert_allclose(recharge.transform(t), n.transform(t))


def test_combinaison():
    assert np.allclose(combiner(np.array([1.0]), np.array([0.0]), 0.3), 0.3)


def test_surprise_inverse():
    assert abs(depuis_surprise(float(surprise(np.array([0.99]))[0])) - 0.99) < 1e-9


def test_seuil_adaptatif_suit_le_lot():
    rng = np.random.default_rng(1)
    n = 20_000
    s_if, s_ae = rng.normal(0.4, 0.03, n), rng.lognormal(-5, 0.8, n)
    h = np.clip(rng.random(n), 0, 0.999999)
    s = SeuilleurSOM(k=5, iterations=500)
    th_calme = s.seuil(s_if, s_ae, h * 0.9)      # lot aux scores plus bas
    th_charge = s.seuil(s_if, s_ae, h)
    assert 0 < th_calme < th_charge < 1


def test_variante_robuste_et_rapprochement_de_la_reference():
    import numpy as np
    from ml.seuillage import seuils_par_lot
    rng = np.random.default_rng(2)
    n = 20_000
    s_if, s_ae = rng.normal(0.4, 0.03, n), rng.lognormal(-5, 0.8, n)
    h = np.clip(rng.random(n), 0, 0.999999)
    centre, echelle = SeuilleurSOM(robuste=True, iterations=500).profil_normal(s_if, s_ae, h)
    assert 0.5 < centre < 0.9 and 0.5 < echelle < 1.2       # proche d'une loi exponentielle(1)
    lots = np.array([0] * 100 + [1] * 1_000_000)
    profils = {0: (5.0, 5.0), 1: (5.0, 5.0)}
    s_tx, details = seuils_par_lot(profils, 2.0, lots, 0.99, reference=(0.7, 0.7), n0=50_000)
    assert s_tx[0] < s_tx[-1]          # le petit lot reste proche de la référence
    assert details[0]["poids_local"] < 0.01 < 0.9 < details[1]["poids_local"]
