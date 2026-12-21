# Guide Orange : data mining des prix alimentaires à Djibouti

Dossier : `Prevision_surveillance_prix_alimentaires_Djibouti\orange\`

| Fichier | Contenu | Sert à |
|---|---|---|
| `prix_propres.csv` | 5 139 prix nettoyés (marché, date, produit, prix) | Schéma 0 : exploration |
| `donnees_orange.csv` | 4 939 lignes avec les variables de la partie 2 ; cible = variation du prix en % le mois suivant | Schéma 1 : prévision |
| `donnees_orange_alertes.csv` | Mêmes lignes ; cible = hausse de plus de 5 % (oui/non) | Schéma 2 : alertes |
| `profil_regions.csv` | Profil des 6 marchés (calculé sur 2008-2022) | Schéma 3 : clustering |

**Schéma tout prêt** : ouvrir `projet_prix_djibouti.ows` dans Orange (File > Open). Tous les widgets sont déjà placés, reliés et réglés. Si Orange demande de charger des données enregistrées dans le schéma, répondre **Oui**. Le guide ci-dessous explique chaque widget.

Découpage : dans Select Rows, la condition est `annee_cible` **is below** 2023 (même chose que `mois_cible` avant le 1er janvier 2023). Vérifier : 3 856 lignes en sortie Matching, 1 083 en Unmatched.

Les rôles des colonnes sont déjà écrits dans les en-têtes (par exemple `cC#` = cible numérique, `m` = meta, `D#` = catégorie, `T#` = date). Dans le widget File, il suffit de vérifier : la cible apparaît en **target**, les colonnes `mois_cible`, `prix_mois_suivant` et `hausse_5` apparaissent en **meta**.

Enregistrer le travail : **File > Save As** puis `orange\projet_prix_djibouti.ows`.

---

## Schéma 0 : exploration des données (data mining)

Chaîne : **File** (`prix_propres.csv`) suivi de chacun des widgets ci-dessous.

| Widget | Réglage | Ce qu'il faut observer (capture d'écran pour le rapport) |
|---|---|---|
| Data Table | aucun | 5 139 lignes, 4 colonnes, pas de case vide |
| Feature Statistics | aucun | Prix moyen, min, max par variable |
| Distributions | variable `prix`, *Split by* `produit` | Chaque produit a sa zone de prix ; l'huile (~300) est bien plus chère |
| Box Plot | variable `prix`, *Subgroups* `marche` | Obock légèrement plus cher ; repérer les valeurs extrêmes |
| Line Chart (add-on Timeseries, facultatif) | `prix` dans le temps | Évolution 2008-2026 |

Ensuite, **File** (`donnees_orange.csv`) :

| Widget | Réglage | Ce qu'il faut observer |
|---|---|---|
| Distributions | variable `variation_cible` | Un très grand pic à 0 : le prix ne change pas la plupart des mois |
| Scatter Plot | x = `prix`, y = `prix_mois_suivant`, couleur = `produit` | Les points sont sur la diagonale : le prix du mois suivant ≈ prix actuel (d'où la force du naïf) |
| Correlations | Pearson | `prix`, `prix_m1`, `moy_6m` très corrélés entre eux (près de 1) |
| Rank | méthode *Univar. reg.* | `ecart_national` est la variable la plus liée à la variation (puis `var_3m`, `var_1m`) |

Conclusion de l'exploration : les prix sont très stables, et quand ils bougent, c'est surtout pour se rapprocher de la moyenne nationale.

---

## Schéma 1 : prévision (régression)

1. **File** : `donnees_orange.csv`.
2. **Select Rows** : condition `annee_cible` **is below** `2023`.
   - Sortie **Matching Data** = entraînement (3 856 lignes).
   - Sortie **Unmatched Data** = test (1 083 lignes).
3. **Preprocess** avec l'étape **Impute** (*Average/Most frequent*) pour les cases vides des variables. Le relier à l'entrée **Preprocessor** de Test and Score : la moyenne est alors calculée sur l'entraînement seulement, sans regarder le test.
4. Modèles (groupe *Model*) :
   - **Constant** : prédit la variation moyenne (proche du naïf, voir plus bas).
   - **Linear Regression** : *No regularization*.
   - **Tree** : *Limit the maximal tree depth to* 4 ; *Min. number of instances in leaves* 50.
   - **Random Forest** : *Number of trees* 300 ; *Do not split subsets smaller than* 20 ; cocher *Replicable training*.
5. **Test and Score** :
   - Matching Data → entrée **Data** ; Unmatched Data → entrée **Test Data** ; les 4 modèles → entrée **Learner** ; Preprocess → entrée **Preprocessor**.
   - Choisir **Test on test data**. Ne pas utiliser *Cross validation* ni le widget *Data Sampler* (découpage au hasard = le modèle voit le futur).
6. **Tree Viewer** relié au widget Tree (qui reçoit Matching Data) : dessin de l'arbre.

Résultats attendus (MAE et RMSE en **points de %**, car la cible est la variation) :

| Modèle | MAE | RMSE |
|---|---|---|
| Constant | 3,98 | 8,10 |
| Linear Regression | 4,25 | 7,53 |
| Tree | 3,97 | 7,71 |
| Random Forest | 4,29 | 7,47 |
| (Naïf = variation 0, calculé en Python) | 3,75 | 8,10 |

Vos chiffres peuvent bouger un peu pour le Random Forest (hasard). Même conclusion qu'en Python : le naïf est le meilleur en MAE, le Random Forest le meilleur en RMSE.

Remarque : *Constant* n'est pas exactement le naïf. Il prédit la variation **moyenne** (environ +0,4 %), alors que le naïf prédit 0. Comme le prix ne change pas la plupart des mois, le naïf fait mieux (3,75 contre 3,98).

Tree Viewer attendu : première coupure sur `ecart_national` (environ -30,6). Quand un marché est beaucoup moins cher que la moyenne nationale, le prix monte le mois suivant (+19 % en moyenne) : retour vers la moyenne, comme en Python.

---

## Schéma 2 : alertes de hausse (classification)

1. **File** : `donnees_orange_alertes.csv` (cible `hausse_5`).
2. **Select Rows** : même condition (`annee_cible` is below 2023).
3. **Preprocess (Impute)** → entrée Preprocessor de Test and Score.
4. **Random Forest** : 300 arbres, *Do not split subsets smaller than* 20, *Replicable training*, et cocher **Balance class distribution** (sinon, au seuil 0,5, le modèle ne lance aucune alerte car les hausses sont rares).
5. **Test and Score** : *Test on test data* ; *Target class* = `oui`.
6. **ROC Analysis** relié à Test and Score : courbe ROC.
7. **Confusion Matrix** relié à Test and Score : nombre d'alertes justes et fausses.

Résultat attendu : **AUC ≈ 0,68** avec l'équilibrage (0,70 sans ; Python : 0,70). Matrice de confusion : 192 alertes, dont 52 justes (27 %) ; 52 hausses détectées sur 142 (37 %). La précision globale (CA ≈ 0,87) est trompeuse : la plupart des mois n'ont pas de hausse, donc dire toujours « non » donne déjà un bon CA. C'est pour cela qu'on regarde l'AUC et la matrice de confusion.

---

## Schéma 3 : clustering des régions

1. **File** : `profil_regions.csv`.
2. **k-Means** (option *Normalize columns* cochée : standardise les 4 variables).
3. (suite) **k-Means** : *From* 2 *to* 4 clusters ; Orange affiche le **score de silhouette** pour chaque k.
4. **Data Table** après k-Means : voir dans quel cluster est chaque marché.
5. **Scatter Plot** : x = `volatilite`, y = `part_changements`, couleur = `Cluster`, étiquette = `marche`.
6. **Distances** puis **Hierarchical Clustering** : dendrogramme des 6 marchés.

Résultats attendus :

| k | Silhouette |
|---|---|
| 2 | **0,314** (le meilleur) |
| 3 | environ 0,16 à 0,22 |
| 4 | environ 0,25 |

Avec k = 2 : **Djibouti seule** contre les 5 régions, exactement comme en Python (Djibouti : prix qui changent souvent par petits pas ; régions : rarement, par gros sauts).

---

## Schéma 4 : tableau de comparaison Orange / Python

| Étape | Python (notebook) | Orange | Même conclusion ? |
|---|---|---|---|
| Meilleur modèle MAE | Naïf | Naïf / Constant | |
| Meilleur modèle RMSE | Random Forest | Random Forest | |
| AUC alertes | 0,70 | | |
| Silhouette k = 2 | 0,314 | | |
| Groupes | Djibouti seule | | |

Remplir la colonne Orange avec vos écrans. Différences possibles : réglages par défaut, imputation par la moyenne (Orange) au lieu de la médiane (Python), hasard du Random Forest.

Ce qu'Orange ne fait pas sans code (reste dans Jupyter) : création des variables du passé, prévision en chaîne sur 3 mois, comparaison avec la boutique, surveillance par trimestre, réentraînement.
