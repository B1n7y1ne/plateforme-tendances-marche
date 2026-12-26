"""Tests du moteur : règles de gestion, fichiers et exports."""

import email
import json
import random
from email import policy

import pytest

from moteur.analyse import analyser_marche, construire_points, resumer
from moteur.calculs import ecart_relatif, moyenne_mobile, variation
from moteur.config import CONFIG_PAR_DEFAUT, ErreurConfig, charger_config, valider_seuil
from moteur.generation import ecrire_donnees_demo, generer_lignes
from moteur.journal import ErreurJournal, enregistrer_nouvelles
from moteur.lecture import ErreurDonnees, analyser_texte, chercher_trous, decoder
from moteur.rapports import cellule, generer_tout, mention, nombre
from moteur.signaux import comparer_seuils, detecter_signaux
from tests.cas_documentes import CAS, ENTETE, points_depuis_ecarts


@pytest.fixture
def config():
    return dict(CONFIG_PAR_DEFAUT)


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    chemin = ecrire_donnees_demo(tmp_path_factory.mktemp("d") / "releves.csv")
    return analyser_texte(chemin.read_text(encoding="utf-8"), "releves.csv")


@pytest.mark.parametrize("cas", CAS, ids=[cas["nom"] for cas in CAS])
def test_cas_documentes(cas):
    assert cas["fonction"]() == cas["attendu"]


# --- Données de démonstration ---


def test_contenu_des_donnees_de_demonstration(demo):
    assert len(demo["releves"]) == 5
    assert all(len(serie) == 120 for serie in demo["releves"].values())
    assert len(demo["rejets"]) == 7
    assert demo["trous"]


def test_demo_reproductible():
    assert generer_lignes(24) == generer_lignes(24)
    assert generer_lignes(24) != generer_lignes(25)


# --- Calculs ---


def test_variation():
    assert variation(50, 60) == 20
    assert variation(None, 60) is None
    assert variation(50, 0) == -100
    assert ecart_relatif(1, 0) is None


def test_moyenne_exactement_dix_valeurs():
    moyennes = moyenne_mobile(list(range(1, 11)), 10)
    assert moyennes[:9] == [None] * 9
    assert moyennes[9] == 5.5
    assert moyenne_mobile([], 5) == []


# --- Signaux ---


def test_premiere_position_nest_pas_un_signal():
    assert detecter_signaux(points_depuis_ecarts([None, None, 3, 4]), 0.5) == []


def test_ecart_egal_au_seuil_reste_neutre():
    assert detecter_signaux(points_depuis_ecarts([-1, 0.5]), 0.5) == []
    assert len(detecter_signaux(points_depuis_ecarts([-1, 0.51]), 0.5)) == 1


def test_zone_neutre_conserve_la_position():
    signaux = detecter_signaux(points_depuis_ecarts([-1, 1, 0, -0.2, 1, -1]), 0.5)
    assert [s["type"] for s in signaux] == ["haussier", "baissier"]
    assert [s["duree"] for s in signaux] == [4, None]


def test_prix_constants_sans_faux_signal_au_seuil_zero(config):
    releves = [{"date": f"2026-01-{j:02d}", "prix": 0.1, "volume": 1} for j in range(1, 31)]
    assert detecter_signaux(construire_points(releves, config), 0) == []


def test_ordre_des_seuils_sans_effet():
    points = points_depuis_ecarts([-3, 1, 3, -1, -3, 4])
    assert comparer_seuils(points, 2, 0.5) == comparer_seuils(points, 0.5, 2)


def test_seuils_egaux_tout_est_confirme():
    c = comparer_seuils(points_depuis_ecarts([-3, 3, -3]), 1, 1)
    assert (c["nb_bas"], c["nb_confirmes"], c["retard_moyen"]) == (2, 2, 0)


def test_proprietes_sur_series_aleatoires():
    """Vrai pour toute série : alternance, pas d'information future, cohérence des seuils."""
    alea = random.Random(1)
    for _ in range(200):
        points = points_depuis_ecarts([alea.uniform(-4, 4) for _ in range(30)])
        signaux = detecter_signaux(points, 0.5)
        types = [s["type"] for s in signaux]
        assert all(a != b for a, b in zip(types, types[1:]))
        dates = [s["date"] for s in signaux]
        for taille in (10, 20):
            debut = [s["date"] for s in detecter_signaux(points[:taille], 0.5)]
            assert debut == dates[: len(debut)]
        c = comparer_seuils(points, 0.5, 2)
        assert c["nb_confirmes"] == c["nb_haut"] <= c["nb_bas"]
        assert c["nb_confirmes"] + c["nb_non_retenus"] == c["nb_bas"]


# --- Lecture et validation ---


@pytest.mark.parametrize(
    ("ligne", "motif"),
    [
        ("2026-01-02,A,,5", "valeur manquante : prix"),
        ("2026-01-02,,10,5", "valeur manquante : actif"),
        ("2026-01-02,A,10", "valeur manquante : volume"),
        ("02/01/2026,A,10,5", "date invalide"),
        ("2026-01-02,A,nan,5", "prix non numérique"),
        ("2026-01-02,A,inf,5", "prix non numérique"),
        ("2026-01-02,A,1_000,5", "prix non numérique"),
        ("2026-01-02,A,10,-5", "volume négatif"),
        ("2026-01-02,A,10,2.5", "volume non entier"),
        ("2026-01-02,A,10,5,7", "trop de colonnes"),
        ("2026-01-01,A,99,5", "doublon contradictoire"),
    ],
)
def test_motifs_de_rejet(ligne, motif):
    donnees = analyser_texte(ENTETE + "2026-01-01,A,10,5\n" + ligne)
    assert donnees["nb_valides"] == 1
    assert donnees["releves"]["A"][0]["prix"] == 10
    assert donnees["rejets"][0]["motif"].startswith(motif)
    assert donnees["rejets"][0]["ligne"] == 3


def test_prix_nul_accepte_et_variation_non_calculable(config):
    donnees = analyser_texte(ENTETE + "2026-01-01,A,0,0\n2026-01-02,A,5,3\n")
    points = construire_points(donnees["releves"]["A"], config)
    assert points[1]["variation"] is None
    assert points[1]["variation_volume"] is None


def test_format_excel_francais():
    octets = "Date;Actif;Prix;Volume\r\n2026-01-01;Énergie;12,50;5\r\n".encode("cp1252")
    donnees = analyser_texte(decoder(octets))
    assert donnees["releves"]["Énergie"][0]["prix"] == 12.5


def test_dates_remises_dans_lordre():
    donnees = analyser_texte(ENTETE + "2026-01-03,A,3,1\n2026-01-01,A,1,1\n2026-01-02,A,2,1\n")
    assert [r["prix"] for r in donnees["releves"]["A"]] == [1, 2, 3]
    assert donnees["trous"] == []


def test_week_ends_ignores_sur_demande():
    vendredi_lundi = ["2026-01-02", "2026-01-05"]
    assert chercher_trous(vendredi_lundi)[0]["jours"] == 2
    assert chercher_trous(vendredi_lundi, ignorer_week_ends=True) == []


@pytest.mark.parametrize("texte", ["  \n ", ENTETE, ENTETE + "x,A,1,1\n"])
def test_fichiers_inutilisables(texte):
    with pytest.raises(ErreurDonnees):
        analyser_texte(texte)


# --- Configuration ---


@pytest.mark.parametrize("valeur", ["abc", -1, 51, "nan", True, None, ""])
def test_seuil_refuse(valeur):
    with pytest.raises(ErreurConfig):
        valider_seuil(valeur)


def test_seuil_avec_virgule():
    assert valider_seuil("1,5") == 1.5


@pytest.mark.parametrize(
    "contenu", ["{", "[]", '{"moyenne_courte": 10}', '{"inconnu": 1}', '{"seuil_a": "x"}']
)
def test_config_refusee(tmp_path, contenu):
    chemin = tmp_path / "config.json"
    chemin.write_text(contenu, encoding="utf-8")
    with pytest.raises(ErreurConfig):
        charger_config(chemin)


# --- Exports ---


def test_format_des_nombres():
    assert nombre(1234.5) == "1 234,50"
    assert nombre(None) == "n. c."
    assert cellule("=1+1") == "'=1+1"
    assert cellule(-2.5) == "-2,5000"


def test_exports_complets_et_relance_sans_doublon(tmp_path, demo, config):
    marche = analyser_marche(demo, config)
    premier = generer_tout(tmp_path, demo, marche, config)
    attendues = sum(c["nb_bas"] for c in premier["comparaisons"].values())
    assert len(premier["nouvelles"]) == attendues > 0
    assert all(fichier.stat().st_size > 0 for fichier in premier["fichiers"])
    assert (tmp_path / "rapport_tendances.pdf").read_bytes().startswith(b"%PDF")
    lignes = (tmp_path / "analyse_detaillee.csv").read_text(encoding="utf-8-sig").splitlines()
    assert len(lignes) == 601

    message = email.message_from_bytes(
        (tmp_path / "alerte_email.eml").read_bytes(), policy=policy.default
    )
    assert "fictives" not in message.get_body().get_content()
    assert message["To"] == "equipe@example.com"
    assert [p.get_filename() for p in message.iter_attachments()] == ["rapport_tendances.pdf"]
    assert message.get_body().get_content().count("signal ") >= attendues

    second = generer_tout(tmp_path, demo, marche, config)
    assert second["nouvelles"] == []
    assert len(json.loads((tmp_path / "journal_alertes.json").read_text("utf-8"))) == attendues


def test_mention_fictive_seulement_pour_la_demonstration():
    assert "fictives" in mention({"demo": True})
    assert "fictives" not in mention({"demo": False})


def test_exports_avec_serie_courte(tmp_path, config):
    donnees = analyser_texte(ENTETE + "2026-01-01,Seul $x$ & <b>,10,5\n")
    resultat = generer_tout(tmp_path, donnees, analyser_marche(donnees, config), config)
    assert resultat["nouvelles"] == []
    assert not (tmp_path / "alerte_email.eml").exists()


def test_resume_serie_courte(config):
    donnees = analyser_texte(ENTETE + "2026-01-01,A,10,5\n")
    resume = resumer("A", analyser_marche(donnees, config)["A"], 0.5, config)
    assert resume["serie_trop_courte"] and resume["position"] is None


def test_journal_abime_est_signale_sans_etre_ecrase(tmp_path):
    chemin = tmp_path / "journal.json"
    chemin.write_text("{abîmé", encoding="utf-8")
    with pytest.raises(ErreurJournal):
        enregistrer_nouvelles(chemin, [])
    assert chemin.read_text(encoding="utf-8") == "{abîmé"
