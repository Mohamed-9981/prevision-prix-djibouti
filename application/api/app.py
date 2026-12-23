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
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from pipeline import config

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
