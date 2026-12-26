"""Lecture et contrôle des paramètres : tous les seuils sont dans config.json."""

import json
import math
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CONFIG = RACINE / "config.json"
FICHIER_DEMO = RACINE / "donnees" / "releves.csv"
DOSSIER_SORTIES = RACINE / "sorties"
DOSSIER_DONNEES = RACINE / "donnees"
DOSSIER_JOURNAUX = RACINE / "journaux"

SEUIL_MAX = 50.0

CONFIG_PAR_DEFAUT = {
    "moyenne_courte": 5,
    "moyenne_longue": 10,
    "seuil_a": 0.5,
    "seuil_b": 2.0,
    "variation_notable": 4.0,
    "signal_bref": 5,
    "part_anomalies": 5.0,
    "nb_arbres": 100,
    "ignorer_week_ends": False,
    "graine": 24,
    "email_expediteur": "plateforme@example.com",
    "email_destinataire": "equipe@example.com",
}


class ErreurConfig(Exception):
    """Un paramètre est absent, illisible ou incohérent."""


def valider_seuil(valeur, nom="seuil"):
    """Renvoie le seuil en nombre, ou lève ErreurConfig avec une explication."""
    # En Python, True vaut 1 : on refuse les booléens explicitement.
    if isinstance(valeur, bool):
        raise ErreurConfig(f"{nom} : un nombre est attendu.")
    try:
        seuil = float(str(valeur).strip().replace(",", "."))
    except ValueError:
        raise ErreurConfig(f"{nom} : « {valeur} » n'est pas un nombre.") from None
    if not math.isfinite(seuil) or seuil < 0 or seuil > SEUIL_MAX:
        raise ErreurConfig(f"{nom} : la valeur doit être comprise entre 0 et {SEUIL_MAX:g} %.")
    return seuil


def valider_config(config):
    """Contrôle la cohérence de tous les paramètres."""
    for cle in ("moyenne_courte", "moyenne_longue", "signal_bref", "nb_arbres", "graine"):
        valeur = config[cle]
        if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
            raise ErreurConfig(f"{cle} : un entier supérieur ou égal à 1 est attendu.")
    if config["moyenne_courte"] >= config["moyenne_longue"]:
        raise ErreurConfig("moyenne_courte doit être strictement inférieure à moyenne_longue.")
    for cle in ("seuil_a", "seuil_b", "variation_notable"):
        config[cle] = valider_seuil(config[cle], cle)
    config["part_anomalies"] = valider_seuil(config["part_anomalies"], "part_anomalies")
    if not isinstance(config["ignorer_week_ends"], bool):
        raise ErreurConfig("ignorer_week_ends : true ou false est attendu.")
    for cle in ("email_expediteur", "email_destinataire"):
        adresse = config[cle]
        if not isinstance(adresse, str) or "@" not in adresse or "\n" in adresse:
            raise ErreurConfig(f"{cle} : adresse e-mail invalide.")
    return config


def charger_config(chemin=FICHIER_CONFIG):
    """Lit config.json ; un paramètre absent prend sa valeur par défaut."""
    config = dict(CONFIG_PAR_DEFAUT)
    chemin = Path(chemin)
    if chemin.exists():
        try:
            contenu = json.loads(chemin.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError) as erreur:
            raise ErreurConfig(f"{chemin.name} est illisible : {erreur}") from None
        if not isinstance(contenu, dict):
            raise ErreurConfig(f"{chemin.name} doit contenir un objet JSON.")
        inconnus = [cle for cle in contenu if cle not in CONFIG_PAR_DEFAUT]
        if inconnus:
            raise ErreurConfig(f"Paramètre inconnu : {', '.join(inconnus)}.")
        config.update(contenu)
    return valider_config(config)
