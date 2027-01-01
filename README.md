# Prévision et surveillance des prix alimentaires à Djibouti

![CI](https://github.com/Mohamed-9981/prevision-prix-djibouti/actions/workflows/ci.yml/badge.svg)

Projet du cours **Déploiement des modèles IA** (Master 2 IAMD, Université de Djibouti,
Pr Engelbert Mephu, décembre 2026).

L'application prévoit le **prix du mois prochain** de 5 produits de base (riz, farine,
sucre, huile, pâtes) dans **6 marchés** de Djibouti, donne une **alerte** quand une hausse
de plus de 5 % est probable, et aide les commerçants (conseil de stock, calcul de marge,
comparaison des villes).

![Application](docs/application.png)

## Le problème

À Djibouti, les prix des denrées de base sont encadrés et changent peu : dans les données,
le prix est **inchangé 68 % du temps**. Mais quand ils bougent (rupture, changement de
fournisseur), la hausse arrive sans prévenir. Le but est double :

1. **prévoir** le prix du mois suivant, produit par produit et marché par marché ;
2. **surveiller** : les prix (alertes de hausse), les données (contrôle qualité) et
   le modèle (erreur dans le temps).

## Les données

| | |
|---|---|
| Source | Banque mondiale, *Real Time Food Prices* (RTFP), Djibouti, version du 14/12/2026 |
| Marchés | Ali Sabieh, Arta, Dikhil, Djibouti, Obock, Tadjourah |
| Produits | riz (kg), farine (kg), sucre (kg), huile (litre), pâtes (paquet 500 g) |
| Période | mai 2008 à septembre 2026, un prix par mois |
| Après nettoyage | **5 151 prix** (relevés réels seulement) |

Problèmes de qualité trouvés et corrigés :
- **pâtes** : le paquet passe de 1 kg à 500 g en mai 2025 (prix divisé par 2 avant cette date) ;
- **huile** : août et septembre 2026 relevés au bidon de 5 L (environ 1 500 FDJ) : divisés par 5 pour revenir au prix du litre ;
- **Djibouti-ville** : les pâtes n'y sont jamais relevées, le sucre seulement depuis août 2024.

## La méthode

- **Découpage temporel** : apprentissage 2008-2022 (3 856 lignes), test 2023-2026 (1 095 lignes).
- **Variables** : prix du mois, prix d'il y a 1 et 3 mois, variations, moyenne sur 6 mois,
  écart à la moyenne nationale, mois de l'année, produit, marché.
- **Modèle principal** : Random Forest (300 arbres), qui prévoit la variation en %.
- **Référence** : modèle naïf (le mois prochain = le prix de ce mois).
- **Alerte** : Random Forest classifieur, alerte si la probabilité d'une hausse de plus de 5 % dépasse 50 %.
- Comparés aussi dans le notebook et dans Orange : régression linéaire, arbre de décision,
  moyenne mobile, LightGBM, XGBoost, clustering des marchés.

## Les résultats (test 2023-2026, en FDJ)

| Modèle | MAE | RMSE |
|---|---|---|
| Naïf (référence) | **6,58** | 17,42 |
| Random Forest | 7,27 | **16,09** |

- En **MAE**, le naïf reste difficile à battre, car les prix bougent rarement.
- En **RMSE** (les grosses erreurs comptent plus), le Random Forest est meilleur :
  il se trompe moins quand les prix bougent vraiment.
- **Alerte de hausse** : AUC 0,70. Le naïf ne peut, par construction, jamais donner d'alerte.
- **Stabilité** : avec 5 graines différentes, MAE 7,26 ± 0,01.
- **Prévisions d'octobre 2026** : 29 séries (huile comprise), **3 alertes** (sucre à Arta 55 %, Ali Sabieh 54 %, Obock 52 %).
  Les pâtes sont prévues **en chaîne** depuis leur dernier relevé (juin 2026).
- **Mois suivants** : comme les relevés ont 3 mois de retard, chaque série est aussi prévue en chaîne jusqu'en **janvier 2027** (au plus 6 mois après le dernier relevé). Sur le test 2023-2026, l'erreur passe de 7,3 FDJ à 1 mois à 12,7 FDJ à 4 mois (naïf : 6,6 à 12,4).

### Validation sur le terrain (prix de vente en boutique)

| Produit | Boutique | Prévision | Commentaire |
|---|---|---|---|
| Sucre, Djibouti-ville | 160 | 160,5 | juste |
| Farine, Tadjourah (déc. 2026) | 120 | 120,5 | juste |
| Pâtes 500 g, Tadjourah (déc. 2026) | 130 | 129,6 | juste (prévision en chaîne) |
| Riz, Tadjourah (déc. 2026) | 120 | 126,1 | trop haut |
| Sucre, Tadjourah (déc. 2026) | 140 | 151,7 | alerte de hausse non confirmée |
| Huile, Tadjourah (déc. 2026) | 450 | 304,7 (naïf 310) | trop bas : hausse après la rupture d'huile de 2026 |

## Lancer l'application

**Avec Docker** (rien d'autre à installer). Dans le dossier du dépôt :

```
docker build -t prix-djibouti -f application/Dockerfile .
docker run -p 8000:8000 prix-djibouti
```

Puis ouvrir **http://127.0.0.1:8000** dans le navigateur (pas l'adresse 0.0.0.0).

**Sans Docker** (Python 3.12, Anaconda Prompt) :

```
cd application
pip install -r requirements.txt
python lancer_pipeline.py
python -m pytest tests
uvicorn api.app:app --reload
```

L'application a 6 écrans : Prix, Commerçant, Villes, Alertes, Signaler un prix, Admin (surveillance).
Documentation de l'API : http://127.0.0.1:8000/docs

## Ce que fait le pipeline

```
python lancer_pipeline.py
  1. lecture et nettoyage des données
  1 bis. contrat de données          -> modeles/rapport_qualite.json
  2. variables et découpage temporel
  3. entraînement et évaluation      -> modeles/modeles.joblib, metriques.json
  4. prévisions du mois prochain     -> modeles/previsions.json
  5. manifeste d'expérience          -> modeles/manifeste.json
```

## MLOps : ce qui est mis en place

| Notion du cours | Dans le projet |
|---|---|
| Cycle de vie (cadrage, données, entraînement, validation, déploiement, exploitation) | notebook, pipeline, API, application |
| Qualité des données, contrat de données | `pipeline/contrat.py` : complétude, validité, cohérence, représentativité ; détection automatique des changements d'unité ; le pipeline s'arrête si une règle échoue |
| Découpage temporel, test gelé | apprentissage jusqu'à 2022, test 2023-2026 |
| Traçabilité, empreinte des données | `pipeline/manifeste.py` : SHA-256 du fichier, graine, versions, résultats |
| Environnement reproductible | `requirements.txt` avec versions figées, image Docker |
| Inférence batch | prévisions calculées une fois par mois, lues par l'API |
| Surveillance du modèle | écran Admin : erreur par trimestre, seuil d'alerte, retard des données |
| CI (intégration continue) | GitHub Actions : versions figées, pipeline, 45 tests, image Docker |

**Reproductibilité vérifiée** : mêmes données (même SHA-256), même graine et mêmes versions
donnent les mêmes 29 prévisions et les mêmes 3 alertes sous Windows (Anaconda) et sous
Linux (Docker). Avec une autre version de scikit-learn (1.9.1 au lieu de 1.8.0),
on obtient 6 alertes au lieu de 3 : d'où les versions figées.

## Surveillance et gouvernance

Gouvernance (règles, risques, fiches et politique d'alerte) réalisée par **MOHAMED HOUMED ADLAO**.

- **Dérive des données** (KS et PSI, référence 2008-2022, fenêtres de 12 mois) : `modeles/rapport_derive.json`, route `/derive`.
- **Santé du service** (requêtes, latence p95, erreurs 5xx) : route `/systeme` ; vérification du site toutes les 30 minutes (`.github/workflows/surveillance.yml`).
- **Règle de promotion** : un nouveau modèle remplace l'ancien seulement si le contrat de données est accepté, si le RMSE du Random Forest est inférieur à celui du naïf, si l'AUC est d'au moins 0,65 et s'il n'y a pas plus de 2 % d'erreur en plus. Chaque décision est notée dans `modeles/journal_decisions.jsonl` (route `/decisions`).
- **Documents** : [fiche du modèle](docs/model_card.md), [fiche des données](docs/fiche_donnees.md), [registre des risques](docs/registre_risques.md), [politique d'alerte](docs/politique_alerte.md).

## Organisation du dépôt

```
prevision_prix_djibouti.ipynb   notebook : exploration, modèles, alertes, surveillance
orange/                         schémas Orange (.ows) et leur explication (PDF)
figures/                        graphiques du notebook
donnees/                        données de la Banque mondiale (RTFP, Pink Sheet) et INSTAD
application/
  pipeline/                     nettoyage, contrat, variables, entraînement, prévision, manifeste
  api/                          API FastAPI
  web/                          page web mobile (HTML, CSS, JavaScript)
  tests/                        45 tests (pytest)
  Dockerfile                    image Docker
.github/workflows/ci.yml        intégration continue (GitHub Actions)
```

## Limites

- Données mensuelles avec **3 mois de retard** (dernier relevé : septembre 2026).
- Une rupture de stock (huile, 2026) ne peut pas être prévue à partir des prix passés.
- Les alertes sont des signaux à surveiller : environ 1 alerte sur 4 se confirme.
- Prototype : 5 produits, 6 marchés, pas encore hébergé en ligne.

## Outils

Jupyter, Python (pandas, scikit-learn, FastAPI), Orange, Docker, GitHub (Actions).

## Application en ligne et application mobile

- Site : https://prix-djibouti.onrender.com (hébergement gratuit Render, construit depuis `application/Dockerfile`).
- Application mobile : sur le site, bouton « Télécharger l'application ». C'est une application web installable (PWA) : elle s'installe sur Android et iPhone depuis le navigateur, sans magasin d'applications.
