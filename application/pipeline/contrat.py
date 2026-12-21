"""Contrat de donnees (cours MLOps 2, p. 5-7).

Liste de regles que le fichier de la Banque mondiale doit respecter AVANT
d'entrer dans le modele. Les regles sont rangees selon les 4 dimensions
de la qualite vues en cours :
  - completude      : les colonnes attendues sont presentes ;
  - validite        : prix positifs, marches et produits connus, dates
                      correctes, prix dans une fourchette normale ;
  - coherence       : pas de doublon, pas de changement d'unite cache ;
  - representativite: assez de mois releves, releves pas trop anciens.

Les trois premieres dimensions BLOQUENT le pipeline en cas d'echec.
La representativite donne seulement un AVERTISSEMENT.
Chaque lancement ecrit un rapport : modeles/rapport_qualite.json.

Limite (dite dans le cours) : le contrat prouve que les donnees respectent
nos regles, il ne prouve pas qu'elles sont justes ni representatives.
"""
import json
from datetime import date

import pandas as pd

from . import config

# Colonnes obligatoires du fichier brut
COLONNES_OBLIGATOIRES = ["mkt_name", "price_date"] + config.PRODUITS

# Fourchette normale d'un prix en FDJ, dans l'unite du projet
# (kg, litre, paquet de 500 g). Hors fourchette = probable erreur d'unite.
# Exemples : pates a 260 (paquet de 1 kg) ou huile a 1 500 (bidon de 5 L).
FOURCHETTES = {
    "rice": (50, 400),
    "wheat_flour": (40, 400),
    "sugar": (50, 400),
    "oil": (50, 1000),
    "pasta": (30, 250),
}

# Changement d'unite : au moins 80 % des marches (et au moins 3) changent
# de plus de 60 % (rapport > 1,6 ou < 1/1,6) le meme mois.
FACTEUR_SAUT = 1.6
PART_MARCHES = 0.8
MIN_MARCHES = 3
ECART_MAX_MOIS = 3     # on compare au releve precedent s'il date de 3 mois au plus

# Representativite (avertissements)
MIN_MOIS_PAR_SERIE = 36
RETARD_MAX_MOIS = 3


def _regle(dimension, nom, ok, detail, bloquante=True):
    if ok:
        statut = "OK"
    else:
        statut = "ECHEC" if bloquante else "AVERTISSEMENT"
    return {"dimension": dimension, "regle": nom, "statut": statut, "detail": detail}


def controler_schema(brut):
    """Completude : les colonnes obligatoires existent dans le fichier brut."""
    manquantes = [c for c in COLONNES_OBLIGATOIRES if c not in brut.columns]
    return [_regle("complétude", "colonnes obligatoires", not manquantes,
                   "manquantes : " + ", ".join(manquantes) if manquantes
                   else f"{len(COLONNES_OBLIGATOIRES)} colonnes presentes")]


def exiger_schema(brut):
    """Arrete tout de suite si une colonne obligatoire manque (avant le nettoyage)."""
    regle = controler_schema(brut)[0]
    if regle["statut"] == "ECHEC":
        raise ValueError("Donnees refusees par le contrat : colonnes " + regle["detail"])


def detecter_changements_unite(longue):
    """Cherche les mois ou presque tous les marches changent fortement en meme temps.

    longue : tableau avec mkt_name, price_date, produit, prix.
    Renvoie une liste de {produit, mois, marches_concernes, marches_releves}."""
    d = longue.dropna(subset=["prix"]).sort_values(["produit", "mkt_name", "price_date"]).copy()
    d["price_date"] = pd.to_datetime(d["price_date"])
    g = d.groupby(["produit", "mkt_name"])
    d["prix_avant"] = g["prix"].shift(1)
    d["date_avant"] = g["price_date"].shift(1)
    ecart = ((d["price_date"].dt.year - d["date_avant"].dt.year) * 12
             + d["price_date"].dt.month - d["date_avant"].dt.month)
    d = d[ecart.between(1, ECART_MAX_MOIS)].copy()
    rapport = d["prix"] / d["prix_avant"]
    d["saut"] = (rapport > FACTEUR_SAUT) | (rapport < 1 / FACTEUR_SAUT)

    trouves = []
    for (prod, mois), m in d.groupby(["produit", "price_date"]):
        n, nb_sauts = len(m), int(m["saut"].sum())
        if n >= MIN_MARCHES and nb_sauts >= PART_MARCHES * n:
            trouves.append({"produit": prod, "mois": mois.strftime("%Y-%m"),
                            "marches_concernes": nb_sauts, "marches_releves": n})
    return trouves


def controler_propre(propre, aujourd_hui=None):
    """Validite, coherence et representativite sur les donnees nettoyees."""
    regles = []
    dates = pd.to_datetime(propre["price_date"])
    aujourd_hui = pd.Timestamp(aujourd_hui or date.today())

    # --- Validite ---
    vides = int(propre["prix"].isna().sum())
    regles.append(_regle("validité", "aucun prix vide", vides == 0, f"{vides} prix vides"))
    negatifs = int((propre["prix"] <= 0).sum())
    regles.append(_regle("validité", "prix strictement positifs", negatifs == 0,
                         f"{negatifs} prix negatifs ou nuls"))
    inconnus = sorted(set(propre["mkt_name"]) - set(config.MARCHES))
    regles.append(_regle("validité", "marchés connus (6)", not inconnus,
                         "inconnus : " + ", ".join(inconnus) if inconnus else "6 marches attendus"))
    inconnus = sorted(set(propre["produit"]) - set(config.PRODUITS))
    regles.append(_regle("validité", "produits connus (5)", not inconnus,
                         "inconnus : " + ", ".join(inconnus) if inconnus else "5 produits attendus"))
    futures = int((dates > aujourd_hui).sum())
    regles.append(_regle("validité", "pas de date dans le futur", futures == 0,
                         f"{futures} dates apres {aujourd_hui:%Y-%m-%d}"))

    hors = []
    for prod, (bas, haut) in FOURCHETTES.items():
        m = propre[(propre["produit"] == prod) & ~propre["prix"].between(bas, haut)]
        for _, l in m.iterrows():
            hors.append(f"{prod} {l['mkt_name']} {pd.Timestamp(l['price_date']):%Y-%m} = {l['prix']:g}")
    regles.append(_regle("validité", "prix dans la fourchette normale (unité)", not hors,
                         "; ".join(hors[:10]) if hors else "tous les prix dans leur fourchette"))

    # --- Coherence ---
    doublons = int(propre.duplicated(["mkt_name", "price_date", "produit"]).sum())
    regles.append(_regle("cohérence", "pas de doublon", doublons == 0, f"{doublons} doublons"))
    sauts = detecter_changements_unite(propre)
    regles.append(_regle("cohérence", "pas de changement d'unité caché", not sauts,
                         "; ".join(f"{s['produit']} {s['mois']} ({s['marches_concernes']}/"
                                   f"{s['marches_releves']} marches)" for s in sauts)
                         if sauts else "aucun saut simultane sur les marches"))

    # --- Representativite (avertissements seulement) ---
    nb = propre.groupby(["mkt_name", "produit"]).size()
    courtes = [f"{m} {config.NOMS_PRODUITS[p]} : {n} mois" for (m, p), n in nb.items() if n < MIN_MOIS_PAR_SERIE]
    regles.append(_regle("représentativité", f"au moins {MIN_MOIS_PAR_SERIE} mois par série",
                         not courtes, "; ".join(courtes) if courtes else "toutes les series",
                         bloquante=False))
    absentes = [f"{m} {config.NOMS_PRODUITS[p]}" for m in config.MARCHES for p in config.PRODUITS if (m, p) not in nb.index]
    regles.append(_regle("représentativité", "chaque marché relève chaque produit",
                         not absentes, "jamais relevé : " + ", ".join(absentes) if absentes
                         else "30 series presentes", bloquante=False))
    dernier = dates.max()
    retard = (aujourd_hui.year - dernier.year) * 12 + aujourd_hui.month - dernier.month
    regles.append(_regle("représentativité", f"retard des données <= {RETARD_MAX_MOIS} mois",
                         retard <= RETARD_MAX_MOIS,
                         f"dernier relevé {dernier:%Y-%m}, retard {retard} mois", bloquante=False))
    return regles


def appliquer(brut, propre, dossier=config.DOSSIER_MODELES, aujourd_hui=None):
    """Applique tout le contrat, ecrit le rapport, et arrete le pipeline si besoin."""
    regles = controler_schema(brut) + controler_propre(propre, aujourd_hui)

    # Information : changements d'unite trouves dans le fichier BRUT
    # (avant nos corrections). Ils doivent correspondre aux regles de nettoyage.
    colonnes = [c for c in config.PRODUITS if c in brut.columns]
    brut6 = brut[brut["mkt_name"].isin(config.MARCHES)]
    longue = brut6.melt(id_vars=["mkt_name", "price_date"], value_vars=colonnes,
                        var_name="produit", value_name="prix")
    sauts_brut = detecter_changements_unite(longue)

    echecs = [r for r in regles if r["statut"] == "ECHEC"]
    rapport = {
        "date_controle": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
        "lignes_controlees": int(len(propre)),
        "resultat": "REFUSE" if echecs else "ACCEPTE",
        "nb_ok": sum(r["statut"] == "OK" for r in regles),
        "nb_echecs": len(echecs),
        "nb_avertissements": sum(r["statut"] == "AVERTISSEMENT" for r in regles),
        "regles": regles,
        "changements_unite_dans_le_brut": sauts_brut,
    }
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / "rapport_qualite.json", "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)

    if echecs:
        raise ValueError("Donnees refusees par le contrat : "
                         + " | ".join(f"{r['regle']} ({r['detail']})" for r in echecs))
    return rapport
