"""Etape 4 : previsions du mois prochain pour les 6 marches x 5 produits."""
import json

import pandas as pd

from . import config
from .variables import calculer_variables, matrice


def prevoir_dernier_mois(tab, foret, clf, colonnes):
    """Prevoit le mois suivant pour chaque serie qui a un prix au dernier mois
    (comme dans le notebook). L'huile d'aout et septembre 2026, relevee au
    bidon de 5 L, est ramenee au litre au nettoyage : elle est donc prevue."""
    lignes = []
    fin = tab[(tab["date"] == config.DATE_FIN) & tab["prix"].notna()]
    for (marche, prod), dernier in fin.groupby(["mkt_name", "produit"]):
        X = matrice(dernier, colonnes)
        prix = float(dernier["prix"].iloc[0])
        date = dernier["date"].iloc[0]
        prevu_rf = prix * (1 + float(foret.predict(X)[0]) / 100)
        proba = float(clf.predict_proba(X)[0, 1])
        lignes.append({
            "marche": marche,
            "produit": prod,
            "nom_produit": config.NOMS_PRODUITS[prod],
            "unite": config.UNITES[prod],
            "dernier_mois": date.strftime("%Y-%m"),
            "mois_prevu": (date + pd.DateOffset(months=1)).strftime("%Y-%m"),
            "prix_actuel": round(prix, 1),
            "prevision_naif": round(prix, 1),
            "prevision_rf": round(prevu_rf, 1),
            "proba_hausse": round(proba * 100),
            "alerte": proba >= config.SEUIL_ALERTE,
            "en_chaine": False,
            "mois_estimes": 1,
        })
    return lignes


def prevoir_en_chaine(tab, foret, clf, colonnes, produits=config.PRODUITS_EN_CHAINE):
    """Prevision en chaine pour les produits sans releve au dernier mois.

    Exemple des pates : dernier releve juin 2026. Le modele prevoit juillet
    a partir de juin, puis cette prevision sert de prix de juillet pour
    prevoir aout, et ainsi de suite jusqu'au mois apres DATE_FIN (octobre).
    Les 5 marches avancent ensemble car la variable ecart_national compare
    chaque marche a la moyenne des autres le meme mois.
    Attention : plus la chaine est longue, plus l'erreur s'accumule."""
    fin = pd.Timestamp(config.DATE_FIN)
    lignes = []
    for prod in produits:
        sous = tab[tab["produit"] == prod].copy()
        connus = sous[sous["prix"].notna()]
        if connus.empty:
            continue
        dernier_releve = connus["date"].max()
        nb_mois = (fin.year - dernier_releve.year) * 12 + fin.month - dernier_releve.month
        if nb_mois <= 0 or nb_mois > config.MAX_MOIS_EN_CHAINE:
            continue
        # Marches qui ont un prix au dernier releve (les autres restent vides)
        marches = connus.loc[connus["date"] == dernier_releve, "mkt_name"].tolist()
        prix_releve = connus[connus["date"] == dernier_releve].set_index("mkt_name")["prix"]

        # Etapes : mois du dernier releve -> mois suivant, jusqu'a DATE_FIN
        mois = dernier_releve
        while mois < fin:
            depart = sous[(sous["date"] == mois) & sous["mkt_name"].isin(marches)]
            variation = foret.predict(matrice(depart, colonnes))
            suivant = mois + pd.DateOffset(months=1)
            for marche, prix, var in zip(depart["mkt_name"], depart["prix"], variation):
                masque = (sous["date"] == suivant) & (sous["mkt_name"] == marche)
                sous.loc[masque, "prix"] = prix * (1 + var / 100)
            sous = calculer_variables(sous)
            mois = suivant

        # Derniere etape : DATE_FIN -> mois prevu (octobre)
        depart = sous[(sous["date"] == fin) & sous["mkt_name"].isin(marches)]
        X = matrice(depart, colonnes)
        variation = foret.predict(X)
        probas = clf.predict_proba(X)[:, 1]
        for marche, prix, var, proba in zip(depart["mkt_name"], depart["prix"], variation, probas):
            lignes.append({
                "marche": marche,
                "produit": prod,
                "nom_produit": config.NOMS_PRODUITS[prod],
                "unite": config.UNITES[prod],
                "dernier_mois": dernier_releve.strftime("%Y-%m"),
                "mois_prevu": (fin + pd.DateOffset(months=1)).strftime("%Y-%m"),
                "prix_actuel": round(float(prix_releve[marche]), 1),
                "prevision_naif": round(float(prix_releve[marche]), 1),
                "prevision_rf": round(float(prix * (1 + var / 100)), 1),
                "proba_hausse": round(float(proba) * 100),
                "alerte": bool(proba >= config.SEUIL_ALERTE),
                "en_chaine": True,
                "mois_estimes": nb_mois + 1,
            })
    return lignes


def historique(propre, nb_mois=12):
    """Les derniers prix de chaque serie, pour les graphiques de l'application."""
    hist = {}
    for (marche, prod), g in propre.groupby(["mkt_name", "produit"]):
        g = g.sort_values("price_date").tail(nb_mois)
        hist[f"{marche}|{prod}"] = [
            {"mois": d.strftime("%Y-%m"), "prix": round(float(p), 1)}
            for d, p in zip(g["price_date"], g["prix"])
        ]
    return hist


def sauvegarder(previsions, hist, dossier=config.DOSSIER_MODELES):
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / "previsions.json", "w", encoding="utf-8") as f:
        json.dump(previsions, f, ensure_ascii=False, indent=2)
    with open(dossier / "historique.json", "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)
