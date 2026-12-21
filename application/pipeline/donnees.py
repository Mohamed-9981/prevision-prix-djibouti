"""Etape 1 : lire le fichier de la Banque mondiale et le nettoyer."""
import pandas as pd

from . import config


def charger_brut(fichier=config.FICHIER_BRUT):
    """Lit le CSV RTFP et garde les colonnes utiles."""
    df = pd.read_csv(fichier)
    colonnes = ["mkt_name", "price_date"] + config.PRODUITS
    # On garde les colonnes presentes : s'il en manque une, le contrat
    # de donnees (pipeline/contrat.py) le signale et arrete le pipeline.
    return df[[c for c in colonnes if c in df.columns]].copy()


def nettoyer(brut):
    """Memes regles que le notebook :
    1. garder les 6 marches et la periode des releves ;
    2. passer en format long (une ligne = marche, mois, produit, prix) ;
    3. supprimer les cases vides ;
    4. pates : diviser par 2 avant mai 2025 (paquet 1 kg -> 500 g) ;
    5. huile : aout et septembre 2026 releves au bidon de 5 litres -> diviser par 5
       (prix au litre ; ex. 1500 FDJ le bidon = 300 FDJ le litre).
    """
    p6 = brut[brut["mkt_name"].isin(config.MARCHES)]
    p6 = p6[(p6["price_date"] >= config.DATE_DEBUT) & (p6["price_date"] <= config.DATE_FIN)]

    long = p6.melt(id_vars=["mkt_name", "price_date"], value_vars=config.PRODUITS,
                   var_name="produit", value_name="prix")
    propre = long.dropna(subset=["prix"]).copy()
    propre["price_date"] = pd.to_datetime(propre["price_date"])

    masque_pates = (propre["produit"] == "pasta") & (propre["price_date"] < "2025-05-01")
    propre.loc[masque_pates, "prix"] = propre.loc[masque_pates, "prix"] / 2

    masque_huile = (propre["produit"] == "oil") & (propre["price_date"] >= "2026-08-01")
    propre.loc[masque_huile, "prix"] = propre.loc[masque_huile, "prix"] / 5

    return propre.reset_index(drop=True)


def verifier(propre):
    """Controles simples : si un controle echoue, le pipeline s'arrete."""
    erreurs = []
    if propre["prix"].isna().any():
        erreurs.append("il reste des prix vides")
    if (propre["prix"] <= 0).any():
        erreurs.append("il y a des prix negatifs ou nuls")
    if not set(propre["mkt_name"]) <= set(config.MARCHES):
        erreurs.append("marche inconnu")
    if not set(propre["produit"]) <= set(config.PRODUITS):
        erreurs.append("produit inconnu")
    if propre.duplicated(["mkt_name", "price_date", "produit"]).any():
        erreurs.append("lignes en double")
    if erreurs:
        raise ValueError("Donnees refusees : " + ", ".join(erreurs))
    return True
