# Politique de réponse à une alerte

Rédigé par : MOHAMED HOUMED ADLAO (gouvernance)

## Ce qui est surveillé
| Niveau | Mesure | Seuil | Où |
|---|---|---|---|
| Service | Disponibilité (/sante répond) | 3 essais échoués | GitHub Actions, toutes les 30 min |
| Service | Temps de réponse p95 | > 1 000 ms : "lent" | Route /systeme |
| Service | Erreurs serveur 5xx | > 5 % : "alerte" | Route /systeme |
| Données | Contrat de données | une règle en ÉCHEC : run refusé | rapport_qualite.json |
| Données | Dérive (KS + PSI) | PSI >= 0,25 et KS significatif (alpha / m) sur 2 fenêtres | rapport_derive.json |
| Modèle | Erreur par trimestre | MAE > 1,5 x la moyenne | Route /surveillance |
| Modèle | Règle de promotion | un contrôle bloquant en échec | journal_decisions.jsonl |

## Que faire quand une alerte arrive
1. **Vérifier** : la collecte (fichier complet ?), la version du modèle, les unités, le nombre de relevés par marché.
2. **Diagnostiquer** : panne du service, changement des données, ou baisse de la qualité du modèle ? Comparer les fenêtres et l'erreur par trimestre.
3. **Contenir** : si le site est en panne, redéployer la dernière image qui fonctionne ; si le modèle est moins bon, garder la version en service (la règle de promotion le fait déjà).
4. **Corriger** : réparer la donnée (exemple : unité), ou entraîner un candidat.
5. **Valider** : le candidat passe les 45 tests et la règle de promotion avant d'être mis en service.
6. **Documenter** : noter la cause, la date et la décision ; mettre à jour le registre des risques.
