"""API de l'application Prix Djibouti.

Lancer (dans le dossier application) :
    uvicorn api.app:app --reload
Puis ouvrir http://127.0.0.1:8000/docs pour tester chaque route.

L'API n'entraine rien : elle lit les fichiers produits par lancer_pipeline.py
(prevision par lot, mise a jour une fois par mois).
"""
import csv
import json
import os
import time
from collections import deque
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pipeline import config, promotion

DOSSIER_MODELES = Path(os.environ.get("DOSSIER_MODELES", config.DOSSIER_MODELES))
DOSSIER_SIGNALEMENTS = Path(os.environ.get("DOSSIER_SIGNALEMENTS", config.DOSSIER_APP / "signalements"))

# Le produit peut etre donne en francais ou avec le code de la Banque mondiale
ALIAS_PRODUITS = {"riz": "rice", "farine": "wheat_flour", "sucre": "sugar",
                  "huile": "oil", "pates": "pasta"}
for code in config.PRODUITS:
    ALIAS_PRODUITS[code] = code

app = FastAPI(
    title="Prix Djibouti",
    description="Prevision du prix du mois prochain (5 produits, 6 marches). Prototype.",
    version="1.0",
)


# ---------- Surveillance du systeme en production ----------
# Chaque requete est mesuree (duree, code de reponse). Les compteurs sont gardes
# en memoire depuis le demarrage du serveur et lus par la route /systeme.
DEMARRAGE = datetime.now()
SYSTEME = {"requetes": 0, "erreurs_serveur": 0, "erreurs_client": 0}
DUREES_MS = deque(maxlen=500)
DERNIERES = deque(maxlen=10)
SEUIL_LENT_MS = 1000


@app.middleware("http")
async def mesurer_requete(request: Request, appel_suivant):
    debut = time.perf_counter()
    try:
        reponse = await appel_suivant(request)
        code = reponse.status_code
    except Exception:
        code = 500
        raise
    finally:
        chemin = request.url.path
        if not chemin.startswith("/static") and chemin not in ("/systeme", "/sw.js", "/favicon.ico"):
            duree = round((time.perf_counter() - debut) * 1000, 1)
            SYSTEME["requetes"] += 1
            if code >= 500:
                SYSTEME["erreurs_serveur"] += 1
            elif code >= 400:
                SYSTEME["erreurs_client"] += 1
            DUREES_MS.append(duree)
            DERNIERES.appendleft({"heure": datetime.now().strftime("%H:%M:%S"), "chemin": chemin,
                                  "code": code, "duree_ms": duree})
    return reponse


# La page web (dossier web) : servie a l'adresse d'accueil
DOSSIER_WEB = config.DOSSIER_APP / "web"
app.mount("/static", StaticFiles(directory=DOSSIER_WEB), name="static")


@app.get("/", include_in_schema=False)
def accueil():
    return FileResponse(DOSSIER_WEB / "index.html")


# Application mobile (PWA) : le manifeste et le service worker doivent etre
# servis a la racine du site pour que le telephone puisse l'installer.
@app.get("/manifest.webmanifest", include_in_schema=False)
def manifeste_pwa():
    return FileResponse(DOSSIER_WEB / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(DOSSIER_WEB / "sw.js", media_type="application/javascript")


# ---------- Lecture des fichiers du pipeline ----------

def _lire_json(nom):
    chemin = DOSSIER_MODELES / nom
    if not chemin.exists():
        raise HTTPException(503, f"Fichier {nom} absent : lancer d'abord python lancer_pipeline.py")
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def _produit(nom):
    code = ALIAS_PRODUITS.get(nom.strip().lower())
    if code is None:
        raise HTTPException(404, f"Produit inconnu : {nom}. Choix : riz, farine, sucre, huile, pates")
    return code


def _marche(nom):
    for m in config.MARCHES:
        if m.lower() == nom.strip().lower():
            return m
    raise HTTPException(404, f"Marche inconnu : {nom}. Choix : {', '.join(config.MARCHES)}")


def _mois_entre(debut, fin):
    return (fin.year - debut.year) * 12 + fin.month - debut.month


# ---------- Routes ----------

@app.get("/sante")
def sante():
    """Verifie que l'API tourne et que les fichiers du pipeline sont la."""
    fichiers = ["modeles.joblib", "metriques.json", "previsions.json", "historique.json"]
    presents = {f: (DOSSIER_MODELES / f).exists() for f in fichiers}
    return {"statut": "ok" if all(presents.values()) else "incomplet", "fichiers": presents}


@app.get("/listes")
def listes():
    """Marches et produits disponibles (pour remplir les menus de la page web)."""
    return {
        "marches": config.MARCHES,
        "produits": [{"code": c, "nom": config.NOMS_PRODUITS[c], "unite": config.UNITES[c]}
                     for c in config.PRODUITS],
    }


@app.get("/prevision")
def prevision(marche: str = Query("Djibouti"), produit: str = Query("sucre")):
    """Ecran 1 : prix actuel, prix prevu, risque de hausse et 12 derniers mois."""
    m, p = _marche(marche), _produit(produit)
    hist = _lire_json("historique.json").get(f"{m}|{p}", [])
    for ligne in _lire_json("previsions.json"):
        if ligne["marche"] == m and ligne["produit"] == p:
            return {**ligne, "modele_principal": "Random Forest", "historique": hist}
    # Pas de prevision : produit jamais releve dans ce marche (pates a Djibouti)
    # ou releve trop ancien / non fiable (huile en aout-septembre 2026)
    if not hist:
        message = "Ce produit n'est pas relevé dans ce marché par la Banque mondiale."
    else:
        message = "Pas de relevé fiable récent : pas de prévision."
    return {"marche": m, "produit": p, "nom_produit": config.NOMS_PRODUITS[p],
            "prevision_rf": None, "message": message,
            "historique": hist}


@app.get("/marge")
def marge(prix_achat_sac: float = Query(..., gt=0, description="Prix d'achat du sac (FDJ)"),
          poids_sac_kg: float = Query(100, gt=0, description="Poids du sac (kg)"),
          prix_vente_kg: float = Query(..., gt=0, description="Prix de vente au kg (FDJ)")):
    """Ecran 2 : calcul de la marge du commercant."""
    achat_kg = prix_achat_sac / poids_sac_kg
    marge_kg = prix_vente_kg - achat_kg
    return {
        "achat_kg": round(achat_kg, 1),
        "marge_kg": round(marge_kg, 1),
        "marge_pourcent": round(marge_kg / prix_vente_kg * 100, 1),
        "taux_sur_achat": round(marge_kg / achat_kg * 100, 1),
        "marge_par_sac": round(marge_kg * poids_sac_kg),
    }


@app.get("/comparer")
def comparer(produit: str = Query("sucre")):
    """Ecran 3 : prix du produit dans les 6 marches au dernier mois."""
    p = _produit(produit)
    lignes = [l for l in _lire_json("previsions.json") if l["produit"] == p]
    if not lignes:
        raise HTTPException(404, "Pas de relevé récent pour ce produit")
    moyenne = sum(l["prix_actuel"] for l in lignes) / len(lignes)
    return {
        "produit": p,
        "nom_produit": config.NOMS_PRODUITS[p],
        "mois": lignes[0]["dernier_mois"],
        "moyenne_nationale": round(moyenne, 1),
        "marches": sorted(
            [{"marche": l["marche"], "prix": l["prix_actuel"],
              "ecart_moyenne_pourcent": round((l["prix_actuel"] / moyenne - 1) * 100, 1)}
             for l in lignes],
            key=lambda x: x["prix"]),
    }


@app.get("/alertes")
def alertes():
    """Ecran 4 : series avec un risque de hausse de plus de 5 % superieur a 50 %."""
    prev = _lire_json("previsions.json")
    liste = sorted([l for l in prev if l["alerte"]], key=lambda l: -l["proba_hausse"])
    return {
        "mois_prevu": prev[0]["mois_prevu"] if prev else None,
        "nb_previsions": len(prev),
        "nb_alertes": len(liste),
        "attention": "Environ 1 alerte sur 4 se confirme : une alerte invite a surveiller.",
        "alertes": [{"marche": l["marche"], "produit": l["nom_produit"],
                     "proba_hausse": l["proba_hausse"]} for l in liste],
    }


class Signalement(BaseModel):
    marche: str
    produit: str
    prix: float = Field(gt=0)
    date: Optional[date] = None
    quartier: Optional[str] = Field(default=None, max_length=60)


@app.post("/signaler")
def signaler(s: Signalement):
    """Ecran 5 : enregistre un prix vu par un habitant.
    Controle : le prix doit rester entre la moitie et le double du dernier prix connu."""
    m, p = _marche(s.marche), _produit(s.produit)
    jour = s.date or date.today()
    if jour > date.today():
        raise HTTPException(422, "La date ne peut pas etre dans le futur")

    reference = next((l["prix_actuel"] for l in _lire_json("previsions.json")
                      if l["marche"] == m and l["produit"] == p), None)
    if reference is not None and not (reference / 2 <= s.prix <= reference * 2):
        raise HTTPException(422, f"Prix anormal : le dernier prix connu est {reference} FDJ")

    DOSSIER_SIGNALEMENTS.mkdir(parents=True, exist_ok=True)
    fichier = DOSSIER_SIGNALEMENTS / "signalements.csv"
    nouveau = not fichier.exists()
    with open(fichier, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nouveau:
            w.writerow(["recu_le", "date", "marche", "produit", "prix", "quartier"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), jour.isoformat(),
                    m, p, s.prix, s.quartier or ""])
    return {"statut": "enregistre", "marche": m, "produit": p, "prix": s.prix,
            "message": "Merci. Le prix sera verifie avant d'etre utilise."}


@app.get("/qualite")
def qualite():
    """Ecran 6 (administrateur) : rapport du contrat de donnees (MLOps 2)."""
    return _lire_json("rapport_qualite.json")


@app.get("/manifeste")
def manifeste():
    """Ecran 6 (administrateur) : carte d'identite du dernier entrainement."""
    return _lire_json("manifeste.json")


@app.get("/systeme")
def systeme():
    """Ecran 6 (administrateur) : sante du serveur en production."""
    durees = sorted(DUREES_MS)
    n = len(durees)
    moyenne = round(sum(durees) / n, 1) if n else None
    p95 = durees[min(n - 1, int(0.95 * n))] if n else None
    nb = SYSTEME["requetes"]
    taux = round(100 * SYSTEME["erreurs_serveur"] / nb, 2) if nb else 0.0
    if taux > 5:
        etat = "ALERTE"
    elif p95 is not None and p95 > SEUIL_LENT_MS:
        etat = "LENT"
    else:
        etat = "OK"
    return {
        "etat": etat,
        "demarre_le": DEMARRAGE.strftime("%Y-%m-%d %H:%M:%S"),
        "en_service_depuis_min": round((datetime.now() - DEMARRAGE).total_seconds() / 60, 1),
        "requetes": nb,
        "erreurs_serveur": SYSTEME["erreurs_serveur"],
        "erreurs_client": SYSTEME["erreurs_client"],
        "taux_erreurs_serveur_pct": taux,
        "temps_moyen_ms": moyenne,
        "temps_p95_ms": p95,
        "seuil_lent_ms": SEUIL_LENT_MS,
        "dernieres_requetes": list(DERNIERES),
    }


@app.get("/derive")
def derive():
    """Ecran 6 (administrateur) : derive des donnees (KS et PSI, cours MLOps 7)."""
    return _lire_json("rapport_derive.json")


@app.get("/decisions")
def decisions():
    """Ecran 6 (administrateur) : journal des decisions de promotion (cours MLOps 8)."""
    return {"decisions": promotion.lire_journal(DOSSIER_MODELES)}


@app.get("/surveillance")
def surveillance():
    """Ecran 6 (administrateur) : erreurs du modele et fraicheur des donnees."""
    met = _lire_json("metriques.json")
    prev = _lire_json("previsions.json")
    dernier = datetime.strptime(prev[0]["dernier_mois"], "%Y-%m").date() if prev else None
    retard = _mois_entre(dernier, date.today()) if dernier else None

    trimestres = met["par_trimestre"]
    moy_rf = sum(t["mae_rf"] for t in trimestres) / len(trimestres)
    seuil = round(1.5 * moy_rf, 2)
    for t in trimestres:
        t["meilleur"] = "RF" if t["mae_rf"] < t["mae_naif"] else "naif"
        t["alerte"] = t["mae_rf"] > seuil

    derniers = trimestres[-3:]
    conseil = ("Le Random Forest bat le naif sur les 3 derniers trimestres."
               if all(t["meilleur"] == "RF" for t in derniers)
               else "Comparer de nouveau apres la prochaine mise a jour.")
    return {
        "modele_principal": "Random Forest",
        "reference": "naif (le mois prochain = le prix de ce mois)",
        "test": {"naif": met["naif"], "random_forest": met["random_forest"],
                 "alerte_auc": met["alerte_auc"]},
        "dernieres_donnees": prev[0]["dernier_mois"] if prev else None,
        "retard_mois": retard,
        "seuil_alerte_mae": seuil,
        "par_trimestre": trimestres,
        "par_horizon": met.get("par_horizon", []),
        "conseil": conseil,
    }
