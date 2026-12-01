"""Tests de l'API : artefacts miniatures construits sur des données synthétiques."""
import json

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.modeles_bd import CleApi, Utilisateur
from api.securite import hacher_cle, hacher_mot_de_passe
from ml.features import Preprocesseur, construire_variables
from ml.hybride import Normaliseur
from ml.modeles import ModeleAutoencodeur, ModeleIsolationForest
from tests.echantillon import generer

CLE = "sp_cle_de_test"


@pytest.fixture(scope="module")
def artefacts(tmp_path_factory):
    dossier = tmp_path_factory.mktemp("artefacts")
    df = generer(8000, 50)
    x_df = construire_variables(df)
    prep = Preprocesseur().fit(x_df)
    prep.sauvegarder(dossier / "preprocesseur.joblib")
    x = prep.transform(x_df)
    iforest = ModeleIsolationForest(n_arbres=30).entrainer(x)
    iforest.sauvegarder(dossier / "isolation_forest.joblib")
    ae = ModeleAutoencodeur(d=x.shape[1], epoques=2, taille_lot=512).entrainer(x)
    ae.sauvegarder(dossier)
    calibrage = {
        "normalisation_if": Normaliseur("rang").fit(iforest.scorer(x)).to_dict(),
        "normalisation_ae": Normaliseur("rang").fit(ae.scorer(x)).to_dict(),
        "alpha": 0.9, "seuil_fixe": 0.5,
        # k = 0 : seuil bas, pour garantir des alertes dans les tests
        "seuillage_adaptatif": {"k": 0.0, "robuste": True, "part_normale": 0.9, "cote": 4,
                                "iterations": 200, "taille_apprentissage": 2000,
                                "taille_lot_steps": 24, "taille_min_lot": 200,
                                "reference": [0.7, 0.7], "n0": 50000},
        "dernier_seuil_connu": 0.5,
    }
    (dossier / "calibrage.json").write_text(json.dumps(calibrage), encoding="utf-8")
    return dossier, df


@pytest.fixture(scope="module")
def client(artefacts, tmp_path_factory):
    dossier, _ = artefacts
    url = f"sqlite:///{(tmp_path_factory.mktemp('bd') / 'test.db').as_posix()}"
    app = create_app(url_bd=url, dossier_artefacts=dossier)
    with TestClient(app) as c:
        with app.state.fabrique_sessions() as s:
            s.add_all([
                Utilisateur(nom="Admin", email="admin@sentipool.local", role="ADMINISTRATEUR",
                            mot_de_passe_hache=hacher_mot_de_passe("admin1234")),
                Utilisateur(nom="Ana", email="ana@test.io", role="ANALYSTE",
                            mot_de_passe_hache=hacher_mot_de_passe("ana12345")),
                CleApi(libelle="test", cle_hachee=hacher_cle(CLE)),
            ])
            s.commit()
        yield c


def _transactions(df, n, debut=0):
    lignes = df.iloc[debut:debut + n].drop(columns=["isFraud", "isFlaggedFraud"])
    return [dict(r, id_externe=f"T{debut + i}") for i, r in enumerate(lignes.to_dict("records"))]


def _jeton(client, email, mdp):
    r = client.post("/auth/login", json={"email": email, "mot_de_passe": mdp})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['jeton']}"}


def test_sante(client):
    assert client.get("/sante").json()["modele_charge"] is True


def test_cle_api_obligatoire(client, artefacts):
    tx = _transactions(artefacts[1], 1)[0]
    assert client.post("/score", json=tx).status_code == 401
    assert client.post("/score", json=tx, headers={"X-API-Key": "fausse"}).status_code == 401


def test_format_invalide(client):
    r = client.post("/score", json={"step": 1, "type": "INCONNU"}, headers={"X-API-Key": CLE})
    assert r.status_code == 422


def test_enchainement_des_seuils(client, artefacts):
    df = artefacts[1]
    h = {"X-API-Key": CLE}
    r = client.post("/score", json=_transactions(df, 1)[0], headers=h).json()
    assert r["methode_seuil"] == "SEUIL_FIXE" and r["seuil"] == 0.5

    lot = client.post("/score/batch", json={"transactions": _transactions(df, 500, 10)}, headers=h).json()
    assert lot["methode_seuil"] == "SOM" and lot["nb_transactions"] == 500
    assert [x["id_externe"] for x in lot["resultats"][:3]] == ["T10", "T11", "T12"]
    assert lot["nb_alertes"] > 0

    r = client.post("/score", json=_transactions(df, 1, 600)[0], headers=h).json()
    assert r["methode_seuil"] == "DERNIER_SEUIL_CONNU" and r["seuil"] == pytest.approx(lot["seuil"])

    petit = client.post("/score/batch", json={"transactions": _transactions(df, 50, 700)}, headers=h).json()
    assert petit["methode_seuil"] == "DERNIER_SEUIL_CONNU"


def test_supervision_et_qualification(client):
    h = _jeton(client, "ana@test.io", "ana12345")
    page = client.get("/alerts?statut=OUVERTE&taille=5", headers=h).json()
    assert page["total"] > 0
    scores = [a["score"] for a in page["alertes"]]
    assert scores == sorted(scores, reverse=True)

    alerte_id = page["alertes"][0]["id"]
    detail = client.get(f"/alerts/{alerte_id}", headers=h).json()
    assert detail["transaction"]["montant"] >= 0 and detail["qualifications"] == []

    url = f"/alerts/{alerte_id}/qualification"
    assert client.post(url, json={"verdict": "A_INVESTIGUER"}, headers=h).json()["statut"] == "A_INVESTIGUER"
    fin = client.post(url, json={"verdict": "FAUX_POSITIF", "commentaire": "client connu"}, headers=h).json()
    assert fin["statut"] == "CLOTUREE" and len(fin["qualifications"]) == 2
    assert client.post(url, json={"verdict": "FAUX_POSITIF"}, headers=h).status_code == 409

    tdb = client.get("/dashboard", headers=h).json()
    assert tdb["nb_alertes"] == sum(tdb["alertes_par_type"].values()) == sum(tdb["alertes_par_statut"].values())
    assert tdb["lots"] and all(l["nb_alertes"] <= l["nb_transactions"] for l in tdb["lots"])
    assert tdb["activite_recente"][0]["verdict"] == "FAUX_POSITIF" and tdb["montant_alertes_ouvertes"] >= 0
    assert "historique_compte" in detail

    cible = page["alertes"][1]
    trouve = client.get(f"/alerts?q={cible['compte_origine']}", headers=h).json()
    assert any(a["id"] == cible["id"] for a in trouve["alertes"])
    recents = client.get("/alerts?tri=recent&taille=20", headers=h).json()["alertes"]
    assert [a["creee_le"] for a in recents] == sorted((a["creee_le"] for a in recents), reverse=True)

    filtre = client.get("/alerts?type=PAYMENT&score_min=0.99", headers=h).json()
    assert all(a["type"] == "PAYMENT" and a["score"] >= 0.99 for a in filtre["alertes"])


def test_droits_et_administration(client):
    ana = _jeton(client, "ANA@test.io ", "ana12345")      # casse et espaces ignorés
    assert client.get("/stats", headers=ana).status_code == 403
    assert client.get("/alerts").status_code == 401
    assert client.post("/auth/login", json={"email": "ana@test.io", "mot_de_passe": "faux"}).status_code == 401

    adm = _jeton(client, "admin@sentipool.local", "admin1234")
    stats = client.get("/stats", headers=adm).json()
    assert stats["nb_transactions"] >= 552 and stats["nb_lots"] == 2
    assert stats["duree_moyenne_unitaire_ms"] > 0
    versions = client.get("/models", headers=adm).json()
    assert len(versions) == 1 and versions[0]["active"] and versions[0]["alpha"] == 0.9

    cle = client.post("/api-keys", json={"libelle": "opérateur"}, headers=adm).json()
    assert cle["cle"].startswith("sp_")
    u = client.post("/users", json={"nom": "Bob", "email": "bob@test.io", "mot_de_passe": "bob12345",
                                    "role": "ANALYSTE"}, headers=adm)
    assert u.status_code == 201
    assert client.patch(f"/users/{u.json()['id']}", json={"actif": False}, headers=adm).json()["actif"] is False
    assert client.post("/auth/login", json={"email": "bob@test.io", "mot_de_passe": "bob12345"}).status_code == 401
