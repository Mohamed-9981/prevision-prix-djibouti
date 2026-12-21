"""Tests du pipeline : python -m pytest tests"""
import pandas as pd
import pytest

from pipeline import config, donnees, variables


@pytest.fixture(scope="module")
def propre():
    return donnees.nettoyer(donnees.charger_brut())


def test_nombre_de_lignes(propre):
    # Meme chiffre que le notebook
    assert len(propre) == 5151


def test_controles_passent(propre):
    assert donnees.verifier(propre)


def test_pates_divisees_par_deux(propre):
    pates = propre[propre["produit"] == "pasta"]
    avant = pates[pates["price_date"] < "2025-05-01"]["prix"].median()
    apres = pates[pates["price_date"] >= "2025-05-01"]["prix"].median()
    # Apres correction, les deux periodes ont le meme ordre de grandeur
    assert 0.5 < avant / apres < 1.5


def test_huile_aout_septembre_2026_au_litre(propre):
    # Releves au bidon de 5 L divises par 5 : on retrouve un prix au litre normal
    huile = propre[(propre["produit"] == "oil") & (propre["price_date"] >= "2026-08-01")]
    assert len(huile) == 12
    assert huile["prix"].between(250, 400).all()


def test_controle_refuse_prix_negatif(propre):
    mauvais = propre.copy()
    mauvais.loc[mauvais.index[0], "prix"] = -10
    with pytest.raises(ValueError):
        donnees.verifier(mauvais)


def test_decoupage_2008_2022_et_2023_2026(propre):
    tab = variables.construire_tableau(propre)
    train, test = variables.decouper(variables.lignes_apprentissage(tab))
    assert len(train) == 3856
    assert len(test) == 1095
    assert train["mois_cible"].max() < pd.Timestamp("2023-01-01")
    assert test["mois_cible"].min() >= pd.Timestamp("2023-01-01")


def test_pas_de_fuite_du_futur(propre):
    # La variable prix_m1 doit etre le prix du mois d'avant, jamais celui d'apres
    tab = variables.construire_tableau(propre)
    s = tab[(tab["mkt_name"] == "Djibouti") & (tab["produit"] == "sugar")].set_index("date")
    assert s.loc["2026-09-01", "prix_m1"] == s.loc["2026-08-01", "prix"]
    assert s.loc["2026-08-01", "cible"] == s.loc["2026-09-01", "prix"]
