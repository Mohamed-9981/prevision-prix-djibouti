"""Verifie que l'environnement installe correspond a requirements.txt.

scikit-learn est controle strictement : une autre version change les
probabilites de hausse, donc le nombre d'alertes (3 avec 1.8.0, 6 avec 1.9.1).
Pour les autres bibliotheques, une difference donne seulement un avertissement.
"""
import warnings
from importlib.metadata import version

from pipeline import config

STRICTES = {"scikit-learn"}


def versions_figees():
    figees = {}
    for ligne in (config.DOSSIER_APP / "requirements.txt").read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        if ligne and not ligne.startswith("#") and "==" in ligne:
            nom, v = ligne.split("==")
            figees[nom.strip()] = v.strip()
    return figees


def test_toutes_les_versions_sont_figees():
    figees = versions_figees()
    assert {"pandas", "numpy", "scikit-learn", "joblib", "fastapi"} <= set(figees)


def test_versions_installees():
    for nom, attendue in versions_figees().items():
        installee = version(nom)
        if nom in STRICTES:
            assert installee == attendue, (
                f"{nom} {installee} installe, {attendue} attendu : "
                "les alertes peuvent changer. Faire : pip install -r requirements.txt")
        elif installee != attendue:
            warnings.warn(f"{nom} {installee} installe, {attendue} attendu dans requirements.txt")
