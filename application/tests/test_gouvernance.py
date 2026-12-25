"""Tests de la derive des donnees (MLOps 7) et de la regle de promotion (MLOps 8)."""
import numpy as np

from pipeline import derive, promotion


def test_psi_nul_si_memes_donnees():
    x = np.random.default_rng(0).normal(size=2000)
    assert derive.psi(x, x) < 0.01


def test_psi_et_ks_detectent_un_decalage():
    rng = np.random.default_rng(0)
    ref, cour = rng.normal(size=2000), rng.normal(loc=1.0, size=500)
    assert derive.psi(ref, cour) > derive.SEUIL_PSI_DERIVE
    d, p = derive.ks_deux_echantillons(ref, cour)
    assert d > 0.3 and p < 0.001


def test_ks_stable_si_meme_loi():
    rng = np.random.default_rng(1)
    d, p = derive.ks_deux_echantillons(rng.normal(size=1000), rng.normal(size=1000))
    assert p > 0.01


CANDIDAT = {"naif": {"mae": 6.58, "rmse": 17.42}, "random_forest": {"mae": 7.27, "rmse": 16.09},
            "alerte_auc": 0.697}


def test_promotion_premiere_version_acceptee():
    d = promotion.decider(CANDIDAT, {"resultat": "ACCEPTE"}, None)
    assert d["decision"] == "ACCEPTE"


def test_promotion_refusee_si_contrat_refuse():
    d = promotion.decider(CANDIDAT, {"resultat": "REFUSE"}, None)
    assert d["decision"] == "REFUSE" and "Données" in d["raison"]


def test_promotion_refusee_si_regression():
    en_service = {"random_forest": {"rmse": 15.0}}
    d = promotion.decider(CANDIDAT, {"resultat": "ACCEPTE"}, en_service)
    assert d["decision"] == "REFUSE" and "Non-régression" in d["raison"]
