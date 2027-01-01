# Fiche du modèle (model card)

Rédigé par : MOHAMED HOUMED ADLAO (gouvernance)

## Identité
- Modèle : Random Forest de régression (prévision) + Random Forest de classification (alerte de hausse).
- Réglages : 300 arbres, min_samples_leaf = 20, graine 0 ; alerte avec class_weight = "balanced".
- Version : identifiée par le run (modeles/manifeste.json), le commit Git et le SHA-256 du fichier de données (19fc6085…).
- Responsables : lot 2 Modèles (entraînement, évaluation), lot 3 Qualité et CI (validation), lot 4 Déploiement (mise en service).

## Usage prévu
- Prévoir le prix du mois suivant (et jusqu'à janvier 2027) de 5 produits (riz, farine, sucre, huile, pâtes) dans 6 marchés de Djibouti.
- Signaler un risque de hausse de plus de 5 % le mois suivant.
- Utilisateurs : familles et commerçants, à titre indicatif.

## Usages non prévus
- Fixer un prix officiel ou prendre une décision de contrôle.
- Prévoir d'autres produits, d'autres marchés ou un horizon de plus de 6 mois après le dernier relevé.
- Détecter une rupture de stock (exemple : huile en août-septembre 2026).

## Données
- Banque mondiale RTFP (prix mensuels 2008-2026), 5 151 prix après nettoyage (voir docs/fiche_donnees.md).
- Entraînement : mois cible 2008-2022 (3 856 lignes) ; test : 2023-2026 (1 095 lignes). Découpage temporel, jamais changé.

## Évaluation (test 2023-2026, FDJ)
| Méthode | MAE | RMSE |
|---|---|---|
| Naïf (le prix ne change pas) | 6,58 | 17,42 |
| Random Forest | 7,27 | 16,09 |
- Alerte de hausse : AUC 0,70 ; 47 % des hausses repérées.
- Selon l'horizon (MAE naïf / RF) : 1 mois 6,58 / 7,27 ; 4 mois 12,42 / 12,73.
- Validation terrain (Tadjourah, déc. 2026) : bon pour farine, pâtes, riz, sucre ; huile très sous-estimée (450 en boutique, 294 prévu).

## Limites connues
- Prix encadrés par l'État : le naïf reste difficile à battre en erreur moyenne.
- Données publiées avec environ 3 mois de retard.
- Dérive des données mesurée sur les 12 derniers mois (PSI > 0,25 sur les 4 variables surveillées) : les prix changent plus souvent qu'avant 2023.
- Le résultat dépend de la version de scikit-learn (1.8.0 : 3 alertes ; 1.9.1 : 6 alertes) : versions figées et Docker.

## Maintenance
- Réentraînement mensuel par `python lancer_pipeline.py`, soumis à la règle de promotion (modeles/journal_decisions.jsonl).
- Aucune donnée personnelle : pas de traitement RGPD nécessaire ; prototype éducatif sans audit juridique.
