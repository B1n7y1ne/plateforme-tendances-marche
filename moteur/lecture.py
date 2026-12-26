"""Lecture d'un fichier CSV et contrôle de chaque ligne.

Une ligne invalide n'est jamais corrigée en silence : elle est rejetée et
son motif est conservé.
"""

import csv
import io
import math
from datetime import date, datetime, timedelta
from pathlib import Path

COLONNES = ["date", "actif", "prix", "volume"]


class ErreurDonnees(Exception):
    """Le fichier entier est inutilisable."""


def convertir_nombre(texte):
    """Convertit « 12.5 » ou « 12,5 » en nombre ; renvoie None si c'est impossible."""
    texte = texte.strip().replace(",", ".")
    if "_" in texte:  # float() accepterait « 1_000 »
        return None
    try:
        nombre = float(texte)
    except ValueError:
        return None
    if not math.isfinite(nombre):  # refuse « nan » et « inf »
        return None
    return nombre


def valider_ligne(ligne):
    """Contrôle une ligne. Renvoie (relevé, None) ou (None, motif du rejet)."""
    if None in ligne:
        return None, "trop de colonnes"
    valeurs = {colonne: (ligne.get(colonne) or "").strip() for colonne in COLONNES}
    for colonne in COLONNES:
        if valeurs[colonne] == "":
            return None, f"valeur manquante : {colonne}"

    try:
        jour = datetime.strptime(valeurs["date"], "%Y-%m-%d").date()
    except ValueError:
        return None, f"date invalide : {valeurs['date']} (attendu : AAAA-MM-JJ)"

    prix = convertir_nombre(valeurs["prix"])
    if prix is None:
        return None, f"prix non numérique : {valeurs['prix']}"
    if prix < 0:
        return None, f"prix négatif : {valeurs['prix']}"

    volume = convertir_nombre(valeurs["volume"])
    if volume is None:
        return None, f"volume non numérique : {valeurs['volume']}"
    if volume < 0:
        return None, f"volume négatif : {valeurs['volume']}"
    if volume != int(volume):
        return None, f"volume non entier : {valeurs['volume']}"

    releve = {
        "date": jour.isoformat(),
        "actif": valeurs["actif"],
        "prix": prix,
        "volume": int(volume),
    }
    return releve, None


def chercher_trous(dates, ignorer_week_ends=False):
    """Repère les jours absents entre deux relevés qui se suivent.

    `dates` est une liste triée de dates au format AAAA-MM-JJ.
    """
    trous = []
    for precedente, suivante in zip(dates, dates[1:]):
        jour = date.fromisoformat(precedente) + timedelta(days=1)
        fin = date.fromisoformat(suivante)
        absents = []
        while jour < fin:
            if not (ignorer_week_ends and jour.weekday() >= 5):
                absents.append(jour.isoformat())
            jour += timedelta(days=1)
        if absents:
            trous.append({"debut": absents[0], "fin": absents[-1], "jours": len(absents)})
    return trous


def analyser_texte(texte, source="fichier", ignorer_week_ends=False):
    """Transforme le texte d'un CSV en relevés triés, lignes rejetées et trous."""
    texte = texte.lstrip("\ufeff")
    if not texte.strip():
        raise ErreurDonnees("Le fichier est vide.")

    premiere_ligne = texte.strip().splitlines()[0]
    separateur = ";" if premiere_ligne.count(";") > premiere_ligne.count(",") else ","
    lecteur = csv.DictReader(io.StringIO(texte, newline=""), delimiter=separateur)
    lecteur.fieldnames = [(nom or "").strip().lower() for nom in lecteur.fieldnames or []]
    absentes = [colonne for colonne in COLONNES if colonne not in lecteur.fieldnames]
    if absentes:
        raise ErreurDonnees(f"Colonne(s) absente(s) : {', '.join(absentes)}.")

    series = {}  # actif -> {date -> relevé} : retrouver un doublon est immédiat
    rejets = []
    nb_lignes = 0
    try:
        for ligne in lecteur:
            nb_lignes += 1
            releve, motif = valider_ligne(ligne)
            if releve is not None:
                serie = series.setdefault(releve["actif"], {})
                existant = serie.get(releve["date"])
                if existant is None:
                    serie[releve["date"]] = releve
                elif existant == releve:
                    motif = "doublon identique"
                else:
                    motif = "doublon contradictoire : le premier relevé est conservé"
            if motif is not None:
                contenu = separateur.join(
                    str(valeur) for valeur in ligne.values() if valeur is not None
                )
                rejets.append(
                    {
                        "ligne": lecteur.line_num,
                        "actif": (ligne.get("actif") or "").strip(),
                        "contenu": contenu,
                        "motif": motif,
                    }
                )
    except csv.Error as erreur:
        raise ErreurDonnees(f"Le format CSV est illisible : {erreur}") from None

    if nb_lignes == 0:
        raise ErreurDonnees("Le fichier ne contient que des en-têtes.")
    if not series:
        exemple = rejets[0]
        raise ErreurDonnees(
            f"Aucune ligne exploitable sur {nb_lignes}. "
            f"Exemple, ligne {exemple['ligne']} : {exemple['motif']}."
        )

    releves = {}
    trous = []
    for actif in sorted(series):
        dates = sorted(series[actif])
        releves[actif] = [series[actif][jour] for jour in dates]
        for trou in chercher_trous(dates, ignorer_week_ends):
            trous.append({"actif": actif, **trou})

    return {
        "source": source,
        "demo": False,
        "nb_lignes": nb_lignes,
        "nb_valides": sum(len(serie) for serie in releves.values()),
        "releves": releves,
        "rejets": rejets,
        "trous": trous,
    }


def decoder(octets):
    """Décode un fichier en UTF-8, ou dans l'encodage Windows d'Excel à défaut."""
    try:
        return octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        return octets.decode("cp1252", errors="replace")


def charger_fichier(chemin, ignorer_week_ends=False):
    """Lit un fichier du disque puis en analyse le contenu."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise ErreurDonnees(f"Fichier introuvable : {chemin}")
    try:
        octets = chemin.read_bytes()
    except OSError as erreur:
        raise ErreurDonnees(f"Lecture impossible : {erreur}") from None
    return analyser_texte(decoder(octets), chemin.name, ignorer_week_ends)
