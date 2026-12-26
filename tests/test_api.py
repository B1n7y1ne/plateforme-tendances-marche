"""Tests de l'API web et de la simulation."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api.serveur import creer_application
from tests.cas_documentes import ENTETE


@pytest.fixture
def client(tmp_path):
    with TestClient(creer_application(tmp_path, tmp_path / "donnees")) as client:
        yield client


def test_marche_et_analyse(client):
    marche = client.get("/api/marche?seuil=0.5").json()
    assert len(marche["actifs"]) == 5
    premier = marche["actifs"][0]
    analyse = client.get("/api/analyse", params={"actif": premier["actif"], "seuil": 0.5}).json()
    assert len(analyse["points"]) == 120
    assert len(analyse["signaux"]) == premier["nb_signaux"]


@pytest.mark.parametrize("seuil", ["-1", "abc", "nan", "99"])
def test_seuil_invalide(client, seuil):
    assert client.get(f"/api/marche?seuil={seuil}").status_code == 422


def test_actif_inconnu(client):
    assert client.get("/api/analyse?actif=Rien&seuil=1").status_code == 404


def test_import_puis_retour_a_la_demo(client):
    reponse = client.post("/api/import?nom=x.csv", content=ENTETE + "2026-01-01,A,10,5\n")
    assert reponse.json()["nb_valides"] == 1
    assert client.get("/api/marche?seuil=1").json()["actifs"][0]["serie_trop_courte"]
    assert client.post("/api/demo").json()["nb_valides"] == 600


def test_import_refuse_conserve_les_donnees(client):
    reponse = client.post("/api/import", content="")
    assert reponse.status_code == 422
    assert "vide" in reponse.json()["detail"]
    assert client.get("/api/qualite").json()["nb_valides"] == 600
    assert client.post("/api/import", content=b"x" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_rapports(client):
    assert client.get("/api/rapports").json() == {"fichiers": [], "nb_alertes": 0}
    corps = {"seuil_a": 0.5, "seuil_b": 2}
    resultat = client.post("/api/rapports", json=corps).json()
    assert len(resultat["nouvelles"]) == resultat["nb_alertes"] > 0
    assert client.get("/api/rapports/rapport_tendances.pdf").content.startswith(b"%PDF")
    assert client.get("/api/rapports/..%2Fconfig.json").status_code == 404


def test_simulation_identique_a_lanalyse(client):
    """Rejouer jour par jour doit donner exactement les signaux de l'analyse complète."""
    nouveaux, jours = [], 0
    with client.websocket_connect("/ws/simulation?seuil=0.5") as prise:
        prise.send_json({"action": "vitesse", "valeur": 60})
        while (message := prise.receive_json())["type"] != "fin":
            if message["type"] == "jour":
                jours += 1
                nouveaux += [(s["actif"], s["date"], s["type"]) for s in message["nouveaux"]]
    attendus = []
    for actif in client.get("/api/marche?seuil=0.5").json()["actifs"]:
        analyse = client.get("/api/analyse", params={"actif": actif["actif"], "seuil": 0.5})
        attendus += [(actif["actif"], s["date"], s["type"]) for s in analyse.json()["signaux"]]
    assert jours == 125
    assert sorted(nouveaux) == sorted(attendus)


def test_simulation_seuil_invalide(client):
    with client.websocket_connect("/ws/simulation?seuil=abc") as prise:
        assert prise.receive_json()["type"] == "erreur"


def test_import_conserve_apres_redemarrage(tmp_path):
    def ouvrir():
        return TestClient(creer_application(tmp_path, tmp_path / "donnees"))

    with ouvrir() as client:
        assert client.get("/api/marche?seuil=1").json()["demo"]
        client.post("/api/import?nom=ventes.csv", content=ENTETE + "2026-01-01,A,10,5\n")
    with ouvrir() as client:
        marche = client.get("/api/marche?seuil=1").json()
        assert (marche["source"], marche["demo"]) == ("ventes.csv", False)
        client.post("/api/demo")
    with ouvrir() as client:
        assert client.get("/api/marche?seuil=1").json()["demo"]


def test_import_enregistre_illisible(tmp_path):
    dossier = tmp_path / "donnees"
    dossier.mkdir()
    (dossier / "import_courant.json").write_text("{abîmé", encoding="utf-8")
    with TestClient(creer_application(tmp_path, dossier)) as client:
        assert client.get("/api/qualite").json()["nb_valides"] == 600


def test_sante_et_protections(client):
    reponse = client.get("/api/sante")
    assert reponse.json()["etat"] == "ok"
    assert reponse.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in reponse.headers["Content-Security-Policy"]
    assert client.post("/api/demo", headers={"Origin": "http://autre.site"}).status_code == 403
    assert client.post("/api/demo", headers={"Origin": "http://testserver"}).status_code == 200
    assert client.get("/api/sante", headers={"Host": "autre.site"}).status_code == 400


def test_websocket_refuse_un_autre_site(client):
    entetes = {"Origin": "http://autre.site"}
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws/simulation?seuil=1", headers=entetes) as prise,
    ):
        prise.receive_json()
