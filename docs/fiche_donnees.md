# Fiche des données (data sheet)

Rédigé par : MOHAMED HOUMED ADLAO (gouvernance)

## Provenance
- Banque mondiale, Real-Time Food Prices (RTFP), Djibouti, fichier DJI_RTFP_mkt_2008_2026-12-14.csv (version du 14/12/2026).
- Conditions d'utilisation acceptées sur le site de la Banque mondiale. Empreinte SHA-256 : 19fc6085f48b071f…

## Composition
- Prix mensuels en FDJ, 2008-05 à 2026-09, 6 marchés (Ali Sabieh, Arta, Dikhil, Djibouti, Obock, Tadjourah), 5 produits.
- Unités : riz, farine, sucre au kg ; huile au litre ; pâtes au paquet de 500 g.
- Seuls les prix réellement relevés sont gardés (les colonnes estimées c_* sont exclues).
- Exclusions : "Market Average", Ali Addeh, Djibouti City FAO.

## Préparation
- Pâtes avant mai 2025 divisées par 2 (paquet 1 kg remplacé par 500 g).
- Huile août-septembre 2026 divisée par 5 (bidon de 5 L).
- Contrat de données à chaque run (complétude, validité, cohérence, représentativité) : modeles/rapport_qualite.json.
- Découpage temporel : entraînement avant 2023, test 2023-2026.

## Limites
- Retard de publication d'environ 3 mois ; pâtes jamais relevées à Djibouti-ville ; sucre Djibouti 25 mois seulement.
- Les prix de boutique privés (prix_boutique_albert.xlsx) servent seulement à la validation terrain et ne sont pas publiés.
