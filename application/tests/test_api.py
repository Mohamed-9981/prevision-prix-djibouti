"""Tests de l'API : python -m pytest tests
Le pipeline doit avoir ete lance une fois (dossier modeles rempli)."""
import os
import tempfile

import pytest

os.environ["DOSSIER_SIGNALEMENTS"] = tempfile.mkdtemp()

from fastapi.testclient import TestClient  # noqa: E402

from api.app import DOSSIER_MODELES, app  # noqa: E402

pytestmark = pytest.mark.skipif(not (DOSSIER_MODELES / "previsions.json").exists(),
                                reason="lancer d'abord python lancer_pipeline.py")
client = TestClient(app)


def test_sante():
    assert client.get("/sante").json()["statut"] == "ok"


def test_prevision_sucre_djibouti():
    r = client.get("/prevision", params={"marche": "Djibouti", "produit": "sucre"}).json()
    assert r["prix_actuel"] == 160
    assert 150 <= r["prevision_rf"] <= 170
    assert 0 <= r["proba_hausse"] <= 100
    assert len(r["historique"]) == 12


def test_produit_inconnu():
    assert client.get("/prevision", params={"produit": "chocolat"}).status_code == 404


def test_huile_prevue_au_litre():
    # Aout-septembre 2026 releves au bidon de 5 L, divises par 5 au nettoyage
    r = client.get("/prevision", params={"marche": "Tadjourah", "produit": "huile"}).json()
    assert r["dernier_mois"] == "2026-09"
    assert 250 <= r["prevision_rf"] <= 400


def test_pates_prevision_en_chaine():
    r = client.get("/prevision", params={"marche": "Arta", "produit": "pates"}).json()
    assert r["en_chaine"] is True
    assert r["dernier_mois"] == "2026-06"
    assert r["mois_prevu"] == "2026-10"
    assert 100 <= r["prevision_rf"] <= 180


def test_pates_djibouti_jamais_relevees():
    r = client.get("/prevision", params={"marche": "Djibouti", "produit": "pates"}).json()
    assert r["prevision_rf"] is None
    assert "pas relevé" in r["message"]


def test_marge_exemple_sucre():
    r = client.get("/marge", params={"prix_achat_sac": 11400, "prix_vente_kg": 160}).json()
    assert r["achat_kg"] == 114
    assert r["marge_kg"] == 46
    assert r["marge_par_sac"] == 4600
    assert r["taux_sur_achat"] == 40.4


def test_comparer_six_marches():
    r = client.get("/comparer", params={"produit": "sucre"}).json()
    assert len(r["marches"]) == 6


def test_alertes():
    r = client.get("/alertes").json()
    assert r["nb_previsions"] == 29  # 24 avec releve en sept. 2026 (huile comprise) + 5 pates en chaine
    assert all(a["proba_hausse"] >= 50 for a in r["alertes"])


def test_signaler_prix_normal():
    r = client.post("/signaler", json={"marche": "Djibouti", "produit": "sucre", "prix": 160})
    assert r.status_code == 200


def test_signaler_prix_anormal_refuse():
    r = client.post("/signaler", json={"marche": "Djibouti", "produit": "sucre", "prix": 1600})
    assert r.status_code == 422


def test_surveillance():
    r = client.get("/surveillance").json()
    assert r["test"]["naif"]["mae"] == 6.58
    assert len(r["par_trimestre"]) == 15


def test_page_accueil():
    r = client.get("/")
    assert r.status_code == 200
    assert "Prix Djibouti" in r.text
    assert client.get("/static/app.js").status_code == 200


def test_rapport_qualite():
    r = client.get("/qualite").json()
    assert r["resultat"] == "ACCEPTE"
    assert r["nb_echecs"] == 0


def test_manifeste():
    r = client.get("/manifeste").json()
    assert len(r["identite"]["sha256_donnees"]) == 64


def test_mois_suivants_jusqu_a_janvier():
    # Le riz a Djibouti a un releve en septembre 2026 : octobre a janvier 2027
    r = client.get("/prevision", params={"marche": "Djibouti", "produit": "riz"}).json()
    mois = [m["mois"] for m in r["mois_suivants"]]
    assert mois == ["2026-10", "2026-11", "2026-12", "2027-01"]
    # Le premier mois de la suite est la prevision affichee en grand
    assert r["mois_suivants"][0]["prevision_rf"] == r["prevision_rf"]


def test_pates_pas_plus_de_6_mois_estimes():
    # Pates : dernier releve juin 2026, donc au plus decembre 2026
    r = client.get("/prevision", params={"marche": "Tadjourah", "produit": "pates"}).json()
    assert r["mois_suivants"][-1]["mois"] == "2026-12"
    assert max(m["mois_estimes"] for m in r["mois_suivants"]) == 6


def test_erreur_par_horizon():
    h = client.get("/surveillance").json()["par_horizon"]
    assert [x["horizon"] for x in h] == [1, 2, 3, 4]
    # A 1 mois, on retrouve exactement le test principal
    met = client.get("/surveillance").json()["test"]
    assert h[0]["mae_rf"] == met["random_forest"]["mae"]
    assert h[0]["mae_naif"] == met["naif"]["mae"]
    # L'erreur grandit avec l'horizon
    assert h[0]["mae_rf"] < h[1]["mae_rf"] < h[2]["mae_rf"] < h[3]["mae_rf"]


def test_application_mobile_installable():
    # Manifeste et service worker servis a la racine (PWA telechargeable)
    rep = client.get("/manifest.webmanifest")
    assert rep.status_code == 200
    assert rep.json()["display"] == "standalone"
    assert client.get("/sw.js").status_code == 200
    assert client.get("/static/icone-512.png").status_code == 200


def test_surveillance_systeme():
    # Les requetes sont comptees et chronometrees
    client.get("/sante")
    s = client.get("/systeme").json()
    assert s["requetes"] >= 1
    assert s["etat"] in ("OK", "LENT", "ALERTE")
    assert s["temps_moyen_ms"] is not None
    assert s["dernieres_requetes"][0]["chemin"]


def test_derive_et_journal():
    dv = client.get("/derive").json()
    assert len(dv["variables"]) == 4 and "conclusion" in dv
    jd = client.get("/decisions").json()["decisions"]
    assert jd and jd[0]["decision"] in ("ACCEPTE", "REFUSE")
