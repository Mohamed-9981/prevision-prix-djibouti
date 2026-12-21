# Application Prix Djibouti

Prototype d'application qui prevoit le prix du mois prochain de 5 produits
(riz, farine, sucre, huile, pates) dans 6 marches de Djibouti, a partir des
releves de la Banque mondiale (RTFP).

## Environnement reproductible

Python 3.12 et les versions exactes de `requirements.txt` (versions figees).
Installation (Anaconda Prompt, dans le dossier application) :

    pip install -r requirements.txt

Pourquoi : avec les memes donnees (meme SHA-256) et la meme graine, mais
scikit-learn 1.9.1 au lieu de 1.8.0, le modele donne 6 alertes au lieu de 3.
Le test `tests/test_environnement.py` verifie la version de scikit-learn.
Chaque lancement ecrit `modeles/manifeste.json` (donnees, protocole,
environnement, resultats) pour comparer deux executions.

## Etape 1 : le pipeline (fait)

Le pipeline refait les etapes du notebook `prevision_prix_djibouti.ipynb` :

1. `pipeline/donnees.py` : lecture, nettoyage ; `pipeline/contrat.py` : contrat de donnees
   (4 dimensions de la qualite, rapport `modeles/rapport_qualite.json`)
2. `pipeline/variables.py` : variables du passe, cible, decoupage 2008-2022 / 2023-2026
3. `pipeline/entrainer.py` : Random Forest (prix) et Random Forest classifieur (alerte)
4. `pipeline/prevoir.py` : previsions du mois prochain (pates : prevision en chaine)
5. `pipeline/manifeste.py` : manifeste d'experience (`modeles/manifeste.json`)

Lancer (Invite de commandes Windows, dans le dossier application) :

    python lancer_pipeline.py
    python -m pytest tests

## Etape 2 : l'API FastAPI (fait)

`api/app.py` lit les fichiers du dossier `modeles` et repond aux questions :

| Route | Ecran | Reponse |
|---|---|---|
| /prevision | 1. Prix | prix actuel, prevu (Random Forest), risque de hausse, 12 derniers mois |
| /marge | 2. Commercant | marge a partir du prix d'achat du sac et du prix de vente |
| /comparer | 3. Villes | prix dans les 6 marches |
| /alertes | 4. Alertes | series avec un risque de hausse > 50 % |
| /signaler | 5. Signaler | enregistre un prix (controle : entre la moitie et le double du dernier prix) |
| /surveillance | 6. Admin | erreur par trimestre, retard des donnees, conseil |

Lancer :

    uvicorn api.app:app --reload

Puis ouvrir http://127.0.0.1:8000/docs

## Etape 3 : la page web (fait)

`web/index.html`, `web/style.css`, `web/app.js` : une page pour le telephone, en vert,
avec 6 ecrans (Prix, Commercant, Villes, Alertes, Signaler, Admin). L'API la sert a
l'adresse d'accueil : http://127.0.0.1:8000

Pour l'ouvrir sur un telephone du meme Wi-Fi :

    uvicorn api.app:app --host 0.0.0.0 --port 8000

puis ouvrir http://ADRESSE-IP-DU-PC:8000 sur le telephone (ipconfig donne l'adresse IPv4).

## Etape 4 : Docker (fait)

`Dockerfile` construit une image avec Python 3.12, les versions figees, le
fichier de donnees et le code. Pendant la construction, il lance le pipeline
puis les 33 tests : si un test echoue, l'image n'est pas construite.
`Dockerfile.dockerignore` exclut le notebook, les sauvegardes et les anciens modeles.

Docker Desktop doit etre ouvert. Dans le dossier du PROJET (celui qui contient
`donnees` et `application`) :

    docker build -t prix-djibouti -f application\Dockerfile .
    docker run -p 8000:8000 prix-djibouti

Puis ouvrir http://127.0.0.1:8000 (Ctrl+C pour arreter).

Pour garder les prix signales apres l'arret du conteneur :

    docker run -p 8000:8000 -v "%cd%\application\signalements:/projet/application/signalements" prix-djibouti

Resultat attendu : meme SHA-256 des donnees, scikit-learn 1.8.0, 3 alertes,
comme dans l'environnement Anaconda (voir l'ecran Admin et /manifeste).

## Etape suivante

5. GitHub et tests automatiques (GitHub Actions)
