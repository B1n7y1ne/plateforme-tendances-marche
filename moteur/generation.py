"""Données de démonstration fictives. La graine fixe rend le résultat reproductible."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from .config import FICHIER_DEMO
from .lecture import charger_fichier

DATE_DEBUT = date(2026, 8, 1)
NB_RELEVES = 120  # relevés valides par actif
NB_JOURS = 125  # jours calendaires : 5 jours par actif resteront sans relevé valide

# nom, prix de départ, agitation quotidienne (%), volume moyen,
# puis phases de tendance : (nombre de jours, dérive quotidienne en %)
ACTIFS = [
    ("Aurora Énergie", 82.0, 1.1, 5200, [(35, 0.45), (30, -0.55), (25, 0.10), (35, 0.60)]),
    ("Boréal Café", 14.5, 1.6, 18000, [(25, -0.50), (40, 0.65), (30, -0.70), (30, 0.20)]),
    ("Cobalt Métaux", 236.0, 0.8, 2400, [(50, 0.05), (30, 0.55), (45, -0.35)]),
    ("Delta Textile", 47.0, 0.6, 7600, [(60, -0.12), (30, 0.10), (35, -0.20)]),
    ("Écume Tech", 128.0, 2.3, 11000, [(30, 0.90), (25, -1.10), (35, 0.80), (35, -0.40)]),
]

# Pour chaque actif : numéros des jours sans aucune ligne dans le fichier.
JOURS_ABSENTS = {
    "Aurora Énergie": [40, 41, 42, 90],
    "Boréal Café": [17, 58, 59, 101],
    "Cobalt Métaux": [30, 66, 67, 110],
    "Delta Textile": [22, 23, 75, 99],
    "Écume Tech": [48, 80, 81, 82],
}

# Pour chaque actif : un jour dont la ligne est volontairement invalide.
LIGNES_INVALIDES = {
    "Aurora Énergie": (70, "prix", "-81.20"),
    "Boréal Café": (34, "prix", ""),
    "Cobalt Métaux": (88, "volume", "-150"),
    "Delta Textile": (50, "prix", "abc"),
    "Écume Tech": (15, "date", "2026-08-32"),
}

JOURS_VOLUME_NUL = {"Delta Textile": [36], "Boréal Café": [72]}


def generer_serie(alea, prix_depart, agitation, volume_moyen, phases):
    """Fabrique des couples (prix, volume) en suivant les phases de tendance."""
    serie = []
    prix = prix_depart
    for duree, derive in phases:
        for _ in range(duree):
            choc = alea.gauss(derive, agitation)
            prix = max(0.5, prix * (1 + choc / 100))
            # Les volumes augmentent quand le prix bouge beaucoup.
            volume = volume_moyen * alea.uniform(0.7, 1.3) * (1 + abs(choc) / 8)
            serie.append((round(prix, 2), int(volume)))
    return serie


def generer_lignes(graine=24):
    """Renvoie les lignes du fichier de démonstration, anomalies comprises."""
    alea = random.Random(graine)
    lignes = []
    for nom, prix_depart, agitation, volume_moyen, phases in ACTIFS:
        serie = generer_serie(alea, prix_depart, agitation, volume_moyen, phases)
        for jour in range(NB_JOURS):
            if jour in JOURS_ABSENTS[nom]:
                continue
            prix, volume = serie[jour]
            if jour in JOURS_VOLUME_NUL.get(nom, []):
                volume = 0
            ligne = {
                "date": (DATE_DEBUT + timedelta(days=jour)).isoformat(),
                "actif": nom,
                "prix": f"{prix:.2f}",
                "volume": str(volume),
            }
            jour_invalide, champ, valeur = LIGNES_INVALIDES[nom]
            if jour == jour_invalide:
                ligne[champ] = valeur
            lignes.append(ligne)

    lignes.sort(key=lambda ligne: (ligne["date"], ligne["actif"]))
    # Deux doublons : l'un identique, l'autre avec un prix contradictoire.
    identique = dict(lignes[200])
    contradictoire = dict(lignes[411])
    contradictoire["prix"] = f"{float(contradictoire['prix']) + 3:.2f}"
    lignes.insert(201, identique)
    lignes.insert(413, contradictoire)
    return lignes


def ecrire_donnees_demo(chemin, graine=24):
    """Écrit le fichier CSV de démonstration."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as fichier:
        redacteur = csv.DictWriter(fichier, fieldnames=["date", "actif", "prix", "volume"])
        redacteur.writeheader()
        redacteur.writerows(generer_lignes(graine))
    return chemin


def charger_demo(config):
    """Charge les données de démonstration, en les recréant si le fichier est absent."""
    if not FICHIER_DEMO.exists():
        ecrire_donnees_demo(FICHIER_DEMO, config["graine"])
    return {**charger_fichier(FICHIER_DEMO, config["ignorer_week_ends"]), "demo": True}
