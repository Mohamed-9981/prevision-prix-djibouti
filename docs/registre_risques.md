# Registre des risques (cadre NIST AI RMF : gouverner, cartographier, mesurer, gérer)

Rédigé par : MOHAMED HOUMED ADLAO (gouvernance)

Probabilité P et impact I notés de 1 (faible) à 3 (fort). Score = P x I. On traite d'abord les scores les plus élevés.

| Risque | P | I | P x I | Mesure de maîtrise | Responsable | État |
|---|---|---|---|---|---|---|
| Changement d'unité non détecté (comme l'huile en 2026 ou les pâtes en 2025) | 3 | 3 | 9 | Contrat de données : détection automatique d'un saut commun à 80 % des marchés ; correction documentée | Lot 1 Données | Maîtrisé |
| Données en retard ou arrêtées | 3 | 2 | 6 | Retard affiché dans l'écran administrateur ; prévision en chaîne limitée à 6 mois | Lot 1 Données | Maîtrisé |
| Dérive des données (prix plus instables depuis 2025) | 3 | 2 | 6 | KS + PSI à chaque run (rapport_derive.json), comparaison avec l'erreur du modèle avant de réentraîner | Lot 4 Déploiement | Ouvert, surveillé |
| Fausse alerte de hausse (2 alertes sur 3 non confirmées) | 2 | 2 | 4 | Alerte présentée comme "à surveiller", jamais comme certitude ; AUC suivie | Lot 2 Modèles | Accepté |
| Version non traçable ou résultat non reproductible | 2 | 2 | 4 | SHA-256 des données, commit Git, manifeste, versions figées, Docker | Lot 3 Qualité et CI | Maîtrisé |
| Modèle moins bon mis en service | 2 | 2 | 4 | Règle de promotion bloquante et journal des décisions | Lot 3 Qualité et CI | Maîtrisé |
| Site en panne ou lent | 2 | 2 | 4 | Route /systeme (latence p95, erreurs), vérification toutes les 30 min par GitHub Actions | Lot 4 Déploiement | Maîtrisé |
| Prix signalé faux ou malveillant | 2 | 1 | 2 | Contrôle 0,5x à 2x le prix connu ; signalements non utilisés pour entraîner | Lot 4 Déploiement | Maîtrisé |
| Fuite de données privées ou de secrets | 1 | 2 | 2 | .gitignore (prix de boutique, signalements), aucun secret dans le dépôt | Lot 3 Qualité et CI | Maîtrisé |

Le registre est relu à chaque mise à jour mensuelle. Un risque critique ouvert (score 9) bloque la mise en service.
