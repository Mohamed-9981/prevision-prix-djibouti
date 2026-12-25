"""Regle de promotion et journal de decision (cours MLOps 8).

Le pipeline entraine un modele CANDIDAT. Il ne remplace la version EN SERVICE
que si tous les controles bloquants passent :
  1. Donnees    : le contrat de donnees donne ACCEPTE ;
  2. Modele     : le Random Forest fait moins de grosses erreurs que le naif
                  (RMSE du RF < RMSE du naif sur le test 2023-2026) ;
  3. Alerte     : AUC de l'alerte de hausse >= 0,65 ;
  4. Non-regression : RMSE du candidat <= RMSE de la version en service + 2 %.
Un seul controle en echec suffit a REFUSER : la version en service est gardee.
Chaque decision (acceptee ou refusee) est ajoutee a modeles/journal_decisions.jsonl
avec le commit Git, le SHA-256 des donnees et la date (UTC). On n'y ecrit ni
secret ni donnee personnelle. Les tests pytest sont le 5e controle : ils sont
lances par GitHub Actions et dans le Dockerfile, qui s'arrete s'ils echouent.
"""
import json
import subprocess
from datetime import datetime, timezone

from . import config

AUC_MIN = 0.65
TOLERANCE_REGRESSION = 0.02


def version_en_service(dossier=config.DOSSIER_MODELES):
    f = dossier / "metriques.json"
    if not f.exists():
        return None
    with open(f, encoding="utf-8") as fh:
        return json.load(fh)


def commit_git():
    try:
        sortie = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True, cwd=config.DOSSIER_APP, timeout=5)
        return sortie.stdout.strip() or "inconnu"
    except (OSError, subprocess.SubprocessError):
        return "inconnu"


def decider(candidat, rapport_qualite, en_service):
    rf, naif = candidat["random_forest"], candidat["naif"]
    controles = [
        {"controle": "Données", "critere": "contrat de données ACCEPTE",
         "valeur": rapport_qualite["resultat"], "ok": rapport_qualite["resultat"] == "ACCEPTE"},
        {"controle": "Modele", "critere": "RMSE Random Forest < RMSE naif",
         "valeur": f"{rf['rmse']} < {naif['rmse']}", "ok": rf["rmse"] < naif["rmse"]},
        {"controle": "Alerte", "critere": f"AUC >= {AUC_MIN}",
         "valeur": candidat["alerte_auc"], "ok": candidat["alerte_auc"] >= AUC_MIN},
    ]
    if en_service is None:
        controles.append({"controle": "Non-régression", "critere": "pas de version en service",
                          "valeur": "première version", "ok": True})
    else:
        limite = round(en_service["random_forest"]["rmse"] * (1 + TOLERANCE_REGRESSION), 2)
        controles.append({"controle": "Non-régression",
                          "critere": f"RMSE <= RMSE en service + {int(TOLERANCE_REGRESSION * 100)} %",
                          "valeur": f"{rf['rmse']} <= {limite}", "ok": rf["rmse"] <= limite})
    echecs = [c["controle"] for c in controles if not c["ok"]]
    return {"decision": "ACCEPTE" if not echecs else "REFUSE",
            "raison": "tous les contrôles bloquants passent" if not echecs
                      else "échec : " + ", ".join(echecs),
            "controles": controles}


def journaliser(decision, sha256, run_id, en_service, dossier=config.DOSSIER_MODELES):
    ligne = {
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": run_id,
        "commit": commit_git(),
        "sha256_donnees": sha256,
        "precedent_rmse": en_service["random_forest"]["rmse"] if en_service else None,
        "decision": decision["decision"],
        "raison": decision["raison"],
        "controles": decision["controles"],
        "validateur": "pipeline automatique (relecture : lot 3 Qualité et CI)",
    }
    dossier.mkdir(parents=True, exist_ok=True)
    with open(dossier / "journal_decisions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return ligne


def lire_journal(dossier=config.DOSSIER_MODELES, n=20):
    f = dossier / "journal_decisions.jsonl"
    if not f.exists():
        return []
    lignes = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    return lignes[-n:][::-1]
