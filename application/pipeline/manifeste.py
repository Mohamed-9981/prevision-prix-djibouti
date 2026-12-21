"""Manifeste d'experience (cours MLOps 1 p. 19 et MLOps 2 p. 13 et 19).

Carte d'identite de chaque entrainement, ecrite dans modeles/manifeste.json
(et une copie datee dans modeles/historique_runs/). Quatre rubriques :
  - identite      : numero du run, date, fichier de donnees et son SHA-256 ;
  - protocole     : decoupage, graine, reglages des modeles, seuils ;
  - environnement : versions de Python et des bibliotheques, systeme ;
  - resultats     : metriques du test et previsions produites.

Deux runs avec le meme SHA-256, la meme graine et les memes versions
doivent donner les memes resultats. Si les resultats different, on compare
les deux manifestes pour trouver la cause (par exemple la version de
scikit-learn).
Limite : un meme SHA-256 prouve que le fichier n'a pas change, pas qu'il est juste.
"""
import hashlib
import json
import platform
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version

from . import config

BIBLIOTHEQUES = ["pandas", "numpy", "scikit-learn", "joblib", "fastapi"]


def empreinte_sha256(fichier):
    """Empreinte SHA-256 du fichier (64 caracteres), lu par morceaux."""
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for morceau in iter(lambda: f.read(1024 * 1024), b""):
            h.update(morceau)
    return h.hexdigest()


def _version(nom):
    try:
        return version(nom)
    except PackageNotFoundError:
        return "non installee"


def construire(metriques, previsions, rapport_qualite, nb_train, nb_test,
               fichier=config.FICHIER_BRUT):
    maintenant = datetime.now()
    return {
        "identite": {
            "run_id": "run_" + maintenant.strftime("%Y%m%d_%H%M%S"),
            "date": maintenant.strftime("%Y-%m-%d %H:%M:%S"),
            "fichier_donnees": fichier.name,
            "sha256_donnees": empreinte_sha256(fichier),
            "contrat_donnees": rapport_qualite["resultat"],
        },
        "protocole": {
            "periode": [config.DATE_DEBUT, config.DATE_FIN],
            "decoupage": "temporel : entrainement mois cible avant "
                         f"{config.DEBUT_TEST}, test a partir de {config.DEBUT_TEST}",
            "lignes_entrainement": nb_train,
            "lignes_test": nb_test,
            "variables": config.VARIABLES + ["produit (0/1)", "marche (0/1)"],
            "cible": "variation en % du prix du mois suivant",
            "modele": "RandomForestRegressor(n_estimators=300, min_samples_leaf=20)",
            "modele_alerte": "RandomForestClassifier(n_estimators=300, min_samples_leaf=20, "
                             "class_weight='balanced')",
            "graine": config.GRAINE,
            "seuil_hausse": config.SEUIL_HAUSSE,
            "seuil_alerte": config.SEUIL_ALERTE,
            "produits_en_chaine": config.PRODUITS_EN_CHAINE,
        },
        "environnement": {
            "python": platform.python_version(),
            "systeme": f"{platform.system()} {platform.release()}",
            "bibliotheques": {b: _version(b) for b in BIBLIOTHEQUES},
        },
        "resultats": {
            "naif": metriques["naif"],
            "random_forest": metriques["random_forest"],
            "alerte_auc": metriques["alerte_auc"],
            "nb_previsions": len(previsions),
            "nb_alertes": sum(p["alerte"] for p in previsions),
            "fichiers": ["modeles.joblib", "metriques.json", "previsions.json",
                         "historique.json", "rapport_qualite.json"],
        },
    }


def sauvegarder(manifeste, dossier=config.DOSSIER_MODELES):
    """Ecrit modeles/manifeste.json et une copie datee dans historique_runs/."""
    runs = dossier / "historique_runs"
    runs.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(manifeste, ensure_ascii=False, indent=2)
    (dossier / "manifeste.json").write_text(texte, encoding="utf-8")
    (runs / f"{manifeste['identite']['run_id']}.json").write_text(texte, encoding="utf-8")
