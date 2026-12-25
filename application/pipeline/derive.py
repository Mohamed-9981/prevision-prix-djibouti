"""Surveillance de la derive des donnees (cours MLOps 7).

On compare une periode de REFERENCE (les mois d'entrainement, 2008-2022)
a des FENETRES COURANTES de 12 mois (2023, 2024, 2025, et les 12 derniers mois).
Pour chaque variable surveillee, deux mesures :
  - KS  (Kolmogorov-Smirnov) : ecart maximal entre les deux fonctions de
        repartition, avec une p-value. Avec m tests, on compare la p-value
        a alpha / m (correction de Bonferroni) pour eviter les fausses alertes ;
  - PSI (Population Stability Index) : somme de (q - p) * ln(q / p) sur
        10 intervalles fixes definis sur la reference (deciles).
        Repere habituel : < 0,10 stable ; 0,10 a 0,25 a surveiller ; > 0,25 derive.
Regle d'alerte : une variable est en DERIVE si le PSI depasse 0,25 ET si le
test KS est significatif, sur la derniere fenetre ET sur la fenetre precedente
(persistance). Une derive ne prouve pas une baisse de qualite : on regarde
aussi l'erreur du modele (route /surveillance).
"""
import json
import math

import numpy as np
import pandas as pd

from . import config

VARIABLES_SURVEILLEES = {
    "prix": "Prix du mois (FDJ)",
    "var_1m": "Variation sur 1 mois (%)",
    "var_3m": "Variation sur 3 mois (%)",
    "ecart_national": "Écart à la moyenne nationale (%)",
}
ALPHA = 0.05
SEUIL_PSI_SURVEILLER = 0.10
SEUIL_PSI_DERIVE = 0.25
LISSAGE = 1e-4          # evite ln(0) quand un intervalle est vide (lissage documente)
MIN_OBSERVATIONS = 30   # en dessous, la fenetre n'est pas testee


def ks_deux_echantillons(a, b):
    """Statistique D de KS et p-value asymptotique (sans SciPy)."""
    a = np.sort(np.asarray(a, dtype=float))
    b = np.sort(np.asarray(b, dtype=float))
    n, m = len(a), len(b)
    tout = np.concatenate([a, b])
    fa = np.searchsorted(a, tout, side="right") / n
    fb = np.searchsorted(b, tout, side="right") / m
    d = float(np.max(np.abs(fa - fb)))
    ne = n * m / (n + m)
    lam = (math.sqrt(ne) + 0.12 + 0.11 / math.sqrt(ne)) * d
    if lam < 1e-3:
        return d, 1.0
    p = 2 * sum((-1) ** (k - 1) * math.exp(-2 * (k * lam) ** 2) for k in range(1, 101))
    return d, float(min(1.0, max(0.0, p)))


def psi(reference, courant, nb_intervalles=10):
    """PSI avec des intervalles fixes (deciles de la reference)."""
    reference = np.asarray(reference, dtype=float)
    courant = np.asarray(courant, dtype=float)
    bornes = np.unique(np.quantile(reference, np.linspace(0, 1, nb_intervalles + 1)))
    bornes[0], bornes[-1] = -np.inf, np.inf
    p = np.histogram(reference, bornes)[0] / len(reference)
    q = np.histogram(courant, bornes)[0] / len(courant)
    p = np.clip(p, LISSAGE, None)
    q = np.clip(q, LISSAGE, None)
    return float(np.sum((q - p) * np.log(q / p)))


def fenetres(date_fin=config.DATE_FIN):
    """Fenetres courantes de 12 mois : 2023, 2024, 2025 et les 12 derniers mois."""
    fin = pd.Timestamp(date_fin)
    f = [("2023", "2023-01-01", "2023-12-01"),
         ("2024", "2024-01-01", "2024-12-01"),
         ("2025", "2025-01-01", "2025-12-01")]
    debut_12 = fin - pd.DateOffset(months=11)
    f.append(("12 derniers mois", debut_12.strftime("%Y-%m-%d"), fin.strftime("%Y-%m-%d")))
    return f


def analyser(tab):
    """Retourne le rapport de derive (dict) a partir du tableau des variables."""
    ref = tab[tab["date"] < config.DEBUT_TEST]
    liste_f = fenetres()
    nb_tests = len(VARIABLES_SURVEILLEES) * len(liste_f)
    alpha_corrige = ALPHA / nb_tests
    lignes = []
    for var, nom in VARIABLES_SURVEILLEES.items():
        r = ref[var].dropna()
        resultats = []
        for nom_f, debut, fin in liste_f:
            c = tab[(tab["date"] >= debut) & (tab["date"] <= fin)][var].dropna()
            if len(c) < MIN_OBSERVATIONS:
                resultats.append({"fenetre": nom_f, "n": int(len(c)), "statut": "TROP PEU"})
                continue
            d, p = ks_deux_echantillons(r, c)
            v = psi(r, c)
            significatif = p < alpha_corrige
            if v >= SEUIL_PSI_DERIVE and significatif:
                statut = "DERIVE"
            elif v >= SEUIL_PSI_SURVEILLER or significatif:
                statut = "A SURVEILLER"
            else:
                statut = "STABLE"
            resultats.append({"fenetre": nom_f, "debut": debut[:7], "fin": fin[:7], "n": int(len(c)),
                              "ks_d": round(d, 3), "ks_p": float(f"{p:.2e}"), "psi": round(v, 3),
                              "statut": statut})
        derniers = [x["statut"] for x in resultats[-2:]]
        persistante = all(s == "DERIVE" for s in derniers)
        lignes.append({"variable": var, "nom": nom, "n_reference": int(len(r)),
                       "fenetres": resultats,
                       "alerte": persistante,
                       "statut_final": resultats[-1]["statut"]})
    nb_alertes = sum(x["alerte"] for x in lignes)
    return {
        "reference": f"{config.DATE_DEBUT[:7]} à 2022-12 (mois d'entraînement)",
        "alpha": ALPHA, "nb_tests": nb_tests, "alpha_bonferroni": round(alpha_corrige, 5),
        "seuils_psi": {"surveiller": SEUIL_PSI_SURVEILLER, "derive": SEUIL_PSI_DERIVE},
        "regle": "DERIVE si PSI >= 0,25 et KS significatif (alpha / m), "
                 "alerte si c'est le cas sur les 2 dernières fenêtres",
        "variables": lignes,
        "nb_alertes": nb_alertes,
        "conclusion": ("Dérive persistante : vérifier les données (unités, marchés), puis "
                       "comparer l'erreur du modèle avant de réentraîner."
                       if nb_alertes else
                       "Pas de dérive persistante sur les variables surveillées."),
    }


def sauvegarder(rapport, dossier=config.DOSSIER_MODELES):
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / "rapport_derive.json", "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2)
