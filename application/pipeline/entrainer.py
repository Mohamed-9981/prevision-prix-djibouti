"""Etape 3 : entrainer le Random Forest (prix) et le classifieur (alerte), puis evaluer."""
import json

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, roc_auc_score
from sklearn.pipeline import make_pipeline

from . import config
from .variables import matrice


def entrainer(train):
    """Memes reglages que le notebook."""
    X_train = matrice(train)
    y_prix = (train["cible"] / train["prix"] - 1) * 100
    y_hausse = (train["cible"] > train["prix"] * (1 + config.SEUIL_HAUSSE)).astype(int)

    foret = make_pipeline(SimpleImputer(strategy="median"),
                          RandomForestRegressor(n_estimators=300, min_samples_leaf=20,
                                                random_state=config.GRAINE, n_jobs=-1))
    foret.fit(X_train, y_prix)

    clf = make_pipeline(SimpleImputer(strategy="median"),
                        RandomForestClassifier(n_estimators=300, min_samples_leaf=20,
                                               class_weight="balanced", random_state=config.GRAINE, n_jobs=-1))
    clf.fit(X_train, y_hausse)
    return foret, clf, list(X_train.columns)


def _erreurs(vrai, pred):
    return round(float(mean_absolute_error(vrai, pred)), 2), round(float(np.sqrt(mean_squared_error(vrai, pred))), 2)


def evaluer(foret, clf, colonnes, test):
    """MAE / RMSE du naif et du RF sur 2023-2026, AUC de l'alerte, MAE par trimestre."""
    X_test = matrice(test, colonnes)
    test = test.copy()
    test["pred_naif"] = test["prix"]
    test["pred_rf"] = test["prix"] * (1 + foret.predict(X_test) / 100)
    hausse = (test["cible"] > test["prix"] * (1 + config.SEUIL_HAUSSE)).astype(int)
    proba = clf.predict_proba(X_test)[:, 1]

    mae_n, rmse_n = _erreurs(test["cible"], test["pred_naif"])
    mae_r, rmse_r = _erreurs(test["cible"], test["pred_rf"])

    test["trimestre"] = test["mois_cible"].dt.to_period("Q").astype(str)
    par_trimestre = []
    for trim, d in test.groupby("trimestre"):
        par_trimestre.append({
            "trimestre": trim,
            "nb_previsions": int(len(d)),
            "mae_naif": round(float((d["cible"] - d["pred_naif"]).abs().mean()), 2),
            "mae_rf": round(float((d["cible"] - d["pred_rf"]).abs().mean()), 2),
        })

    return {
        "periode_test": "2023-01 a 2026-09",
        "nb_lignes_test": int(len(test)),
        "naif": {"mae": mae_n, "rmse": rmse_n},
        "random_forest": {"mae": mae_r, "rmse": rmse_r},
        "alerte_auc": round(float(roc_auc_score(hausse, proba)), 3),
        "par_trimestre": par_trimestre,
    }


def sauvegarder(foret, clf, colonnes, metriques, dossier=config.DOSSIER_MODELES):
    dossier.mkdir(parents=True, exist_ok=True)
    joblib.dump({"foret": foret, "clf": clf, "colonnes": colonnes}, dossier / "modeles.joblib")
    with open(dossier / "metriques.json", "w", encoding="utf-8") as f:
        json.dump(metriques, f, ensure_ascii=False, indent=2)
