"""Tests du contrat de donnees (cours MLOps 2) : python -m pytest tests"""
import pandas as pd
import pytest

from pipeline import contrat, donnees

AUJOURD_HUI = "2026-12-21"


@pytest.fixture(scope="module")
def brut():
    return donnees.charger_brut()


@pytest.fixture(scope="module")
def propre(brut):
    return donnees.nettoyer(brut)


def test_vraies_donnees_acceptees(brut, propre, tmp_path):
    rapport = contrat.appliquer(brut, propre, dossier=tmp_path, aujourd_hui=AUJOURD_HUI)
    assert rapport["resultat"] == "ACCEPTE"
    assert (tmp_path / "rapport_qualite.json").exists()


def test_changements_unite_trouves_dans_le_brut(brut, propre, tmp_path):
    # Les deux cas connus : pates mai 2025 (1 kg -> 500 g), huile aout 2026
    rapport = contrat.appliquer(brut, propre, dossier=tmp_path, aujourd_hui=AUJOURD_HUI)
    trouves = {(s["produit"], s["mois"]) for s in rapport["changements_unite_dans_le_brut"]}
    assert ("pasta", "2025-05") in trouves
    assert ("oil", "2026-08") in trouves


def test_colonne_manquante_refusee(brut):
    with pytest.raises(ValueError, match="colonnes"):
        contrat.exiger_schema(brut.drop(columns=["sugar"]))


def test_pates_en_paquet_de_1kg_refusees(brut, propre, tmp_path):
    # Un prix de pates a 260 (paquet de 1 kg) sort de la fourchette 30-250
    mauvais = propre.copy()
    i = mauvais.index[mauvais["produit"] == "pasta"][-1]
    mauvais.loc[i, "prix"] = 260
    with pytest.raises(ValueError, match="fourchette"):
        contrat.appliquer(brut, mauvais, dossier=tmp_path, aujourd_hui=AUJOURD_HUI)


def test_changement_unite_cache_refuse(brut, propre, tmp_path):
    # Riz multiplie par 2 sur tous les marches a partir de sept. 2026 :
    # chaque prix reste dans la fourchette, mais le saut simultane est detecte.
    mauvais = propre.copy()
    masque = (mauvais["produit"] == "rice") & (pd.to_datetime(mauvais["price_date"]) >= "2026-09-01")
    mauvais.loc[masque, "prix"] = mauvais.loc[masque, "prix"] * 2
    with pytest.raises(ValueError, match="changement d'unit"):
        contrat.appliquer(brut, mauvais, dossier=tmp_path, aujourd_hui=AUJOURD_HUI)


def test_date_future_refusee(brut, propre, tmp_path):
    mauvais = propre.copy()
    mauvais.loc[mauvais.index[0], "price_date"] = pd.Timestamp("2030-01-01")
    with pytest.raises(ValueError, match="futur"):
        contrat.appliquer(brut, mauvais, dossier=tmp_path, aujourd_hui=AUJOURD_HUI)
