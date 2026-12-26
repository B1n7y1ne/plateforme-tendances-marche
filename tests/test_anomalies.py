"""Tests du module IA."""

import pytest
from fastapi.testclient import TestClient

from api.serveur import creer_application
from moteur.analyse import construire_points
from moteur.anomalies import detecter_anomalies, evaluer, plus_eleves, preparer, scores_regle
from moteur.config import CONFIG_PAR_DEFAUT

CONFIG = dict(CONFIG_PAR_DEFAUT)


def fabriquer_points(nombre=80, jour_etrange=None):
    """Série calme, avec au besoin un jour très inhabituel."""
    releves = []
    for i in range(nombre):
        releves.append({"date": f"J{i:03d}", "prix": 100 + (i % 3), "volume": 1000 + 10 * (i % 7)})
    if jour_etrange is not None:
        releves[jour_etrange]["prix"] = 140
        releves[jour_etrange]["volume"] = 9000
    return construire_points(releves, CONFIG)


def test_jour_evident_trouve_par_les_deux_methodes():
    resultat = detecter_anomalies(fabriquer_points(jour_etrange=50), 1, CONFIG)
    signales = [j["date"] for j in resultat["jours"] if j["signale_modele"] and j["signale_regle"]]
    assert signales == ["J050"]


def test_meme_nombre_de_jours_et_resultat_reproductible():
    points = fabriquer_points(jour_etrange=50)
    premier = detecter_anomalies(points, 10, CONFIG)
    assert premier == detecter_anomalies(points, 10, CONFIG)
    assert premier["nb_signales"] == 7  # 10 % de 70 jours exploitables
    for methode in ("modele", "regle"):
        assert sum(j[f"signale_{methode}"] for j in premier["jours"]) == 7


def test_historique_insuffisant():
    assert not detecter_anomalies(fabriquer_points(39), 5, CONFIG)["suffisant"]
    assert detecter_anomalies(fabriquer_points(40), 5, CONFIG)["suffisant"]
    assert detecter_anomalies([], 5, CONFIG)["jours"] == []


def test_description_dun_jour_sans_information_future():
    points = fabriquer_points(60)
    assert preparer(points[:40], 10) == preparer(points, 10)[:30]


def test_volumes_nuls_et_serie_constante():
    releves = [{"date": f"J{i}", "prix": 5, "volume": 0} for i in range(60)]
    assert preparer(construire_points(releves, CONFIG), 10) == []
    for releve in releves:
        releve["volume"] = 10
    resultat = detecter_anomalies(construire_points(releves, CONFIG), 5, CONFIG)
    assert all(j["score_regle"] == 0 for j in resultat["jours"])


def test_regle_verifiee_a_la_main():
    # Moyenne 2, écart type 2 : le score de 6 vaut (6 - 2) / 2 = 2.
    assert scores_regle([[1], [1], [1], [1], [6]]) == [0.5, 0.5, 0.5, 0.5, 2.0]
    assert plus_eleves([1, 3, 3, 2], 2) == {1, 2}


def test_experience_coherente():
    bilan = evaluer(CONFIG, repetitions=1)
    assert bilan["nb_series"] == 5 and bilan["nb_cachees"] == 30
    for methode in ("modele", "regle"):
        assert bilan[methode] == sum(t[methode] for t in bilan["types"])
        # Le hasard en retrouverait moins de 2 sur 30.
        assert 15 <= bilan[methode] <= 30


def test_api(tmp_path):
    with TestClient(creer_application(tmp_path, tmp_path / "donnees")) as client:
        reponse = client.get("/api/anomalies", params={"actif": "Écume Tech", "part": 5})
        assert reponse.json()["nb_signales"] == 6
        assert client.get("/api/anomalies?actif=Rien&part=5").status_code == 404
        for part in ("0", "50", "abc"):
            assert client.get(f"/api/anomalies?actif=x&part={part}").status_code == 422


@pytest.mark.parametrize("part", [1, 15])
def test_parts_extremes(part):
    assert detecter_anomalies(fabriquer_points(), part, CONFIG)["nb_signales"] >= 1
