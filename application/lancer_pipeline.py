"""Lance tout le pipeline : python lancer_pipeline.py

Resultat dans le dossier "modeles" :
  modeles.joblib    les deux Random Forest entraines
  metriques.json    les erreurs sur le test 2023-2026
  previsions.json   les previsions du mois prochain et des mois suivants
  historique.json   les 12 derniers prix de chaque serie
"""
from pipeline import (config, contrat, derive, donnees, horizons, manifeste, entrainer, prevoir,
                      promotion, variables)


def main():
    print("1. Lecture et nettoyage des donnees")
    brut = donnees.charger_brut()
    contrat.exiger_schema(brut)
    propre = donnees.nettoyer(brut)
    print("   lignes propres :", len(propre))

    print("1 bis. Contrat de donnees (rapport : modeles/rapport_qualite.json)")
    rapport = contrat.appliquer(brut, propre)
    print("   resultat :", rapport["resultat"], "|", rapport["nb_ok"], "regles OK,",
          rapport["nb_avertissements"], "avertissement(s)")
    for r in rapport["regles"]:
        if r["statut"] != "OK":
            print("   ", r["statut"], ":", r["regle"], "-", r["detail"][:90])
    for s in rapport["changements_unite_dans_le_brut"]:
        print("   changement d'unite dans le fichier brut (corrige au nettoyage) :",
              s["produit"], s["mois"])

    print("2. Construction des variables")
    tab = variables.construire_tableau(propre)
    train, test = variables.decouper(variables.lignes_apprentissage(tab))
    print("   entrainement :", len(train), "lignes | test :", len(test), "lignes")

    print("2 bis. Derive des donnees (rapport : modeles/rapport_derive.json)")
    rap_derive = derive.analyser(tab)
    derive.sauvegarder(rap_derive)
    for v in rap_derive["variables"]:
        f = v["fenetres"][-1]
        print(f"   {v['variable']:15s} PSI {f.get('psi', '-')} | KS D {f.get('ks_d', '-')} -> {v['statut_final']}"
              + ("  (ALERTE persistante)" if v["alerte"] else ""))
    print("  ", rap_derive["conclusion"])

    print("3. Entrainement et evaluation")
    foret, clf, colonnes = entrainer.entrainer(train)
    metriques = entrainer.evaluer(foret, clf, colonnes, test)
    metriques["par_horizon"] = horizons.erreur_par_horizon(tab, foret, colonnes,
                                                         config.MAX_HORIZON_TEST)

    print("3 bis. Regle de promotion (journal : modeles/journal_decisions.jsonl)")
    en_service = promotion.version_en_service()
    decision = promotion.decider(metriques, rapport, en_service)
    for c in decision["controles"]:
        print(f"   {'OK   ' if c['ok'] else 'ECHEC'} {c['controle']:15s} {c['critere']} ({c['valeur']})")
    print("   decision :", decision["decision"], "-", decision["raison"])
    if decision["decision"] == "REFUSE":
        m = manifeste.construire(metriques, [], rapport, len(train), len(test))
        promotion.journaliser(decision, m["identite"]["sha256_donnees"], m["identite"]["run_id"],
                              en_service)
        print("   Candidat refuse : la version en service est gardee. Arret.")
        return
    entrainer.sauvegarder(foret, clf, colonnes, metriques)
    print("   naif          MAE", metriques["naif"]["mae"], "| RMSE", metriques["naif"]["rmse"])
    print("   Random Forest MAE", metriques["random_forest"]["mae"], "| RMSE", metriques["random_forest"]["rmse"])
    print("   alerte AUC   ", metriques["alerte_auc"])
    for h in metriques["par_horizon"]:
        print(f"   a {h['horizon']} mois : naif MAE {h['mae_naif']} | Random Forest MAE {h['mae_rf']}")

    print("4. Previsions du mois prochain")
    prev = prevoir.prevoir_dernier_mois(tab, foret, clf, colonnes)
    chaine = prevoir.prevoir_en_chaine(tab, foret, clf, colonnes)
    print("   series avec releve en", config.DATE_FIN[:7], ":", len(prev))
    print("   series prevues en chaine (pates) :", len(chaine))
    prev = prev + chaine
    suites = horizons.prevoir_mois_suivants(tab, foret, clf, colonnes)
    for p in prev:
        p["mois_suivants"] = suites.get(f"{p['marche']}|{p['produit']}", [])
    print("   mois suivants prevus jusqu'a", config.FIN_HORIZON[:7],
          "(au plus", config.MAX_MOIS_EN_CHAINE, "mois apres le dernier releve)")
    prevoir.sauvegarder(prev, prevoir.historique(propre))
    print("   series prevues :", len(prev), "| alertes :", sum(p["alerte"] for p in prev))

    print("5. Manifeste d'experience (modeles/manifeste.json)")
    m = manifeste.construire(metriques, prev, rapport, len(train), len(test))
    manifeste.sauvegarder(m)
    promotion.journaliser(decision, m["identite"]["sha256_donnees"], m["identite"]["run_id"],
                          en_service)
    print("   run :", m["identite"]["run_id"])
    print("   SHA-256 des donnees :", m["identite"]["sha256_donnees"][:16] + "...")
    print("   Python", m["environnement"]["python"], "| scikit-learn",
          m["environnement"]["bibliotheques"]["scikit-learn"])

    print("Termine. Fichiers dans :", config.DOSSIER_MODELES)


if __name__ == "__main__":
    main()
