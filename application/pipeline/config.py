"""Reglages communs du pipeline (memes choix que dans le notebook)."""
from pathlib import Path

# Dossier "application" et dossier du projet (celui qui contient donnees\)
DOSSIER_APP = Path(__file__).resolve().parent.parent
DOSSIER_PROJET = DOSSIER_APP.parent

FICHIER_BRUT = DOSSIER_PROJET / "donnees" / "DJI_RTFP_mkt_2008_2026-12-14.csv"
DOSSIER_MODELES = DOSSIER_APP / "modeles"

MARCHES = ["Ali Sabieh", "Arta", "Dikhil", "Djibouti", "Obock", "Tadjourah"]
PRODUITS = ["rice", "wheat_flour", "sugar", "oil", "pasta"]

# Noms affiches dans l'application
NOMS_PRODUITS = {
    "rice": "Riz",
    "wheat_flour": "Farine",
    "sugar": "Sucre",
    "oil": "Huile",
    "pasta": "Pâtes",
}
UNITES = {
    "rice": "kg",
    "wheat_flour": "kg",
    "sugar": "kg",
    "oil": "litre",
    "pasta": "paquet 500 g",
}

DATE_DEBUT = "2008-05-01"
DATE_FIN = "2026-09-01"          # dernier mois avec des releves
DEBUT_TEST = "2023-01-01"        # entrainement 2008-2022, test 2023-2026 (on ne change pas)

VARIABLES = ["prix", "prix_m1", "prix_m3", "var_1m", "var_3m", "moy_6m",
             "ecart_national", "mois_annee"]

GRAINE = 0                       # graine des Random Forest (repetabilite)

SEUIL_HAUSSE = 0.05              # une hausse de plus de 5 % = "hausse"
SEUIL_ALERTE = 0.5               # alerte si la probabilite de hausse depasse 50 %

# Prevision en chaine : produits dont les releves s'arretent avant DATE_FIN.
# Les pates ne sont plus relevees apres juin 2026 : on prevoit mois par mois
# (juillet, aout, septembre) puis octobre, en reutilisant chaque prevision
# comme prix du mois suivant. L'huile n'est pas concernee : elle a un releve
# en septembre 2026 (bidon de 5 L ramene au litre).
PRODUITS_EN_CHAINE = ["pasta"]
MAX_MOIS_EN_CHAINE = 6           # au-dela, on refuse de prevoir

# Prevision des mois suivants : les releves arrivent avec ~3 mois de retard,
# on prolonge donc la chaine jusqu'a janvier 2027 pour tous les produits.
FIN_HORIZON = "2027-01-01"
MAX_HORIZON_TEST = 4             # erreur mesuree a 1, 2, 3 et 4 mois sur le test
