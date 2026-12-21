"""Etape 2 : construire les variables (memes formules que le notebook)."""
import pandas as pd

from . import config


def construire_tableau(propre):
    """Calendrier complet + variables du passe + cible (prix du mois suivant)."""
    mois = pd.date_range(config.DATE_DEBUT, config.DATE_FIN, freq="MS")
    series = []
    for (marche, prod), g in propre.groupby(["mkt_name", "produit"]):
        g = g.set_index("price_date")[["prix"]].reindex(mois)
        g["mkt_name"] = marche
        g["produit"] = prod
        series.append(g)
    tab = pd.concat(series).rename_axis("date").reset_index()

    return calculer_variables(tab)


def calculer_variables(tab):
    """Calcule les variables du passe a partir de la colonne prix.
    Fonction separee pour pouvoir la relancer pendant la prevision en chaine."""
    tab = tab.sort_values(["mkt_name", "produit", "date"]).reset_index(drop=True)
    g = tab.groupby(["mkt_name", "produit"])["prix"]
    tab["prix_m1"] = g.shift(1)
    tab["prix_m3"] = g.shift(3)
    tab["var_1m"] = (tab["prix"] / tab["prix_m1"] - 1) * 100
    tab["var_3m"] = (tab["prix"] / tab["prix_m3"] - 1) * 100
    tab["moy_6m"] = g.transform(lambda s: s.rolling(6, min_periods=3).mean())
    moy_nat = tab.groupby(["produit", "date"])["prix"].transform("mean")
    tab["ecart_national"] = (tab["prix"] / moy_nat - 1) * 100
    tab["mois_annee"] = tab["date"].dt.month
    tab["cible"] = g.shift(-1)
    return tab


def lignes_apprentissage(tab):
    """Lignes ou l'on connait le prix du mois ET celui du mois suivant."""
    d = tab.dropna(subset=["prix", "cible"]).copy()
    d["mois_cible"] = d["date"] + pd.DateOffset(months=1)
    return d


def decouper(donnees_ml):
    """Entrainement : mois cible avant 2023. Test : 2023-2026."""
    train = donnees_ml[donnees_ml["mois_cible"] < config.DEBUT_TEST].copy()
    test = donnees_ml[donnees_ml["mois_cible"] >= config.DEBUT_TEST].copy()
    return train, test


def matrice(d, colonnes=None):
    """Variables + produit et marche en colonnes 0/1."""
    X = pd.get_dummies(d[config.VARIABLES + ["produit", "mkt_name"]],
                       columns=["produit", "mkt_name"], dtype=float)
    if colonnes is not None:
        X = X.reindex(columns=colonnes, fill_value=0)
    return X
