"""Etape 4 bis : prevision des mois suivants (octobre 2026 a janvier 2027).

Les releves de la Banque mondiale arrivent avec environ 3 mois de retard.
Pour que le site reste utile, on prolonge la prevision en chaine :
le prix prevu d'octobre sert de prix d'octobre pour prevoir novembre,
et ainsi de suite jusqu'a FIN_HORIZON. Une serie n'est jamais estimee
plus de MAX_MOIS_EN_CHAINE mois apres son dernier releve.

On mesure aussi l'erreur selon l'horizon (1, 2, 3, 4 mois) sur le test
2023-2026, pour dire honnetement a partir de quand la prevision devient
moins fiable que le naif.
"""
import numpy as np
import pandas as pd

from . import config
from .variables import calculer_variables, matrice

UN_MOIS = pd.DateOffset(months=1)


def _prolonger(tab, fin_horizon):
    """Ajoute des lignes vides (prix inconnu) jusqu'a fin_horizon."""
    fin = tab["date"].max()
    mois_sup = pd.date_range(fin + UN_MOIS, fin_horizon, freq="MS")
    if len(mois_sup) == 0:
        return tab[["date", "prix", "mkt_name", "produit"]].copy()
    series = tab[["mkt_name", "produit"]].drop_duplicates()
    vide = series.merge(pd.DataFrame({"date": mois_sup}), how="cross")
    vide["prix"] = np.nan
    return pd.concat([tab[["date", "prix", "mkt_name", "produit"]], vide],
                     ignore_index=True)


def _chainer(t, foret, colonnes, debut, fin_horizon, limite, clf=None):
    """Avance mois par mois de debut a fin_horizon. Un prix n'est estime que
    s'il est inconnu (ou apres l'origine) et si le mois ne depasse pas la
    limite de sa serie. Renvoie le tableau complete et la liste des
    estimations (cle, mois, prix, proba)."""
    estimations = []
    mois = debut
    while mois < fin_horizon:
        suivant = mois + UN_MOIS
        depart = t[(t["date"] == mois) & t["prix"].notna()]
        if not depart.empty:
            X = matrice(depart, colonnes)
            variation = foret.predict(X)
            probas = clf.predict_proba(X)[:, 1] if clf is not None else [None] * len(X)
            index_t = t.set_index(["mkt_name", "produit", "date"]).index
            for (marche, prod, prix), var, proba in zip(
                    depart[["mkt_name", "produit", "prix"]].itertuples(index=False),
                    variation, probas):
                cle = (marche, prod)
                if cle not in limite or suivant > limite[cle]["max"]:
                    continue
                if suivant <= limite[cle]["dernier"]:
                    continue  # prix reel connu : on le garde
                pos = index_t.get_loc((marche, prod, suivant))
                nouveau = prix * (1 + var / 100)
                t.iloc[pos, t.columns.get_loc("prix")] = nouveau
                estimations.append((cle, suivant, nouveau, proba))
        t = calculer_variables(t)
        mois = suivant
    return t, estimations


def prevoir_mois_suivants(tab, foret, clf, colonnes, fin_horizon=None):
    """Pour chaque serie prevue, la liste des mois apres DATE_FIN jusqu'a
    fin_horizon (au plus MAX_MOIS_EN_CHAINE mois apres le dernier releve)."""
    fin_horizon = pd.Timestamp(fin_horizon or config.FIN_HORIZON)
    fin = pd.Timestamp(config.DATE_FIN)
    connus = tab[tab["prix"].notna()]
    derniers = connus.groupby(["mkt_name", "produit"])["date"].max()
    limite = {}
    for cle, d in derniers.items():
        ecart = (fin.year - d.year) * 12 + fin.month - d.month
        if ecart < config.MAX_MOIS_EN_CHAINE:
            limite[cle] = {"dernier": d, "max": d + pd.DateOffset(months=config.MAX_MOIS_EN_CHAINE)}
    if not limite:
        return {}
    t = calculer_variables(_prolonger(tab, fin_horizon))
    debut = min(v["dernier"] for v in limite.values())
    _, estimations = _chainer(t, foret, colonnes, debut, fin_horizon, limite, clf)

    suites = {}
    for (marche, prod), mois, prix, proba in estimations:
        if mois <= fin:
            continue  # mois deja passes dans les donnees (pates juillet-septembre)
        d = limite[(marche, prod)]["dernier"]
        suites.setdefault(f"{marche}|{prod}", []).append({
            "mois": mois.strftime("%Y-%m"),
            "prevision_rf": round(float(prix), 1),
            "proba_hausse": round(float(proba) * 100),
            "mois_estimes": (mois.year - d.year) * 12 + mois.month - d.month,
        })
    return suites


def erreur_par_horizon(tab, foret, colonnes, max_horizon=4):
    """Backtest sur le test 2023-2026 : depuis chaque mois d'origine, on
    prevoit en chaine 1 a max_horizon mois et on compare au vrai prix.
    Le naif garde le prix du mois d'origine."""
    debut_test = pd.Timestamp(config.DEBUT_TEST)
    fin = pd.Timestamp(config.DATE_FIN)
    base = tab[["date", "prix", "mkt_name", "produit"]].copy()
    vrais = base.set_index(["mkt_name", "produit", "date"])["prix"]
    erreurs = {h: {"rf": [], "naif": []} for h in range(1, max_horizon + 1)}

    origine = debut_test - UN_MOIS
    while origine < fin:
        # On efface tout ce qui suit l'origine : le modele ne le connait pas
        t = base[base["date"] <= origine + pd.DateOffset(months=max_horizon)].copy()
        t.loc[t["date"] > origine, "prix"] = np.nan
        t = calculer_variables(t)
        a_l_origine = t[(t["date"] == origine) & t["prix"].notna()]
        limite = {(m, p): {"dernier": origine,
                           "max": origine + pd.DateOffset(months=max_horizon)}
                  for m, p in zip(a_l_origine["mkt_name"], a_l_origine["produit"])}
        prix_origine = {(m, p): x for m, p, x in zip(
            a_l_origine["mkt_name"], a_l_origine["produit"], a_l_origine["prix"])}
        fin_chaine = min(origine + pd.DateOffset(months=max_horizon), fin)
        _, estimations = _chainer(t, foret, colonnes, origine, fin_chaine, limite)
        for (marche, prod), mois, prix, _ in estimations:
            h = (mois.year - origine.year) * 12 + mois.month - origine.month
            vrai = vrais.get((marche, prod, mois), np.nan)
            if pd.isna(vrai):
                continue
            erreurs[h]["rf"].append(abs(prix - vrai))
            erreurs[h]["naif"].append(abs(prix_origine[(marche, prod)] - vrai))
        origine = origine + UN_MOIS

    resultat = []
    for h, e in erreurs.items():
        if not e["rf"]:
            continue
        resultat.append({
            "horizon": h,
            "nb": len(e["rf"]),
            "mae_rf": round(float(np.mean(e["rf"])), 2),
            "mae_naif": round(float(np.mean(e["naif"])), 2),
        })
    return resultat
