"""Tests du manifeste d'experience (cours MLOps 2) : python -m pytest tests"""
import json

from pipeline import config, manifeste


def test_sha256_64_caracteres_et_stable():
    a = manifeste.empreinte_sha256(config.FICHIER_BRUT)
    b = manifeste.empreinte_sha256(config.FICHIER_BRUT)
    assert len(a) == 64 and a == b


def test_sha256_change_si_le_fichier_change(tmp_path):
    f = tmp_path / "essai.csv"
    f.write_text("prix\n160\n")
    avant = manifeste.empreinte_sha256(f)
    f.write_text("prix\n161\n")
    assert manifeste.empreinte_sha256(f) != avant


def test_manifeste_quatre_rubriques(tmp_path):
    metriques = {"naif": {"mae": 6.53}, "random_forest": {"mae": 7.23}, "alerte_auc": 0.7}
    previsions = [{"alerte": True}, {"alerte": False}]
    m = manifeste.construire(metriques, previsions, {"resultat": "ACCEPTE"}, 3856, 1083)
    assert set(m) == {"identite", "protocole", "environnement", "resultats"}
    assert m["protocole"]["graine"] == config.GRAINE
    assert m["resultats"]["nb_alertes"] == 1
    manifeste.sauvegarder(m, dossier=tmp_path)
    assert json.loads((tmp_path / "manifeste.json").read_text(encoding="utf-8")) == m
    assert (tmp_path / "historique_runs" / f"{m['identite']['run_id']}.json").exists()
