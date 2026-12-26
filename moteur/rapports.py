"""Exports : CSV, graphiques, rapport PDF et e-mail prêt à envoyer."""

import csv
import re
import unicodedata
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from matplotlib import rcParams
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from . import graphiques
from .analyse import resumer
from .anomalies import detecter_anomalies
from .graphiques import ENCRE, ENCRE_2, formater_date
from .journal import enregistrer_nouvelles
from .signaux import comparer_seuils

MENTION = (
    "Analyse descriptive des tendances passées. "
    "Ce document n'est ni une prévision ni un conseil d'investissement."
)
A4 = (8.27, 11.69)
rcParams["pdf.fonttype"] = 42  # police TrueType : texte net et sélectionnable


def mention(donnees):
    """Mention légale, complétée quand les données sont celles de démonstration."""
    return MENTION + (" Données de démonstration fictives." if donnees["demo"] else "")


def nombre(valeur, decimales=2, signe=False):
    """Écrit un nombre à la française ; « n. c. » signifie non calculable."""
    if valeur is None:
        return "n. c."
    texte = f"{valeur:{'+' if signe else ''},.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",")


def nom_de_fichier(texte):
    """« Aurora Énergie » devient « aurora_energie »."""
    sans_accent = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sans_accent.lower()).strip("_")[:60] or "actif"


def cellule(valeur):
    """Prépare une valeur pour un CSV ouvert avec Excel en français."""
    if valeur is None:
        return ""
    if isinstance(valeur, bool):
        return "oui" if valeur else "non"
    if isinstance(valeur, float):
        return f"{valeur:.4f}".replace(".", ",")
    # Un texte importé commençant par « = » serait exécuté comme une formule.
    if isinstance(valeur, str) and valeur[:1] in ("=", "+", "-", "@"):
        return "'" + valeur
    return valeur


def ecrire_csv(chemin, colonnes, lignes):
    """`colonnes` associe chaque clé des données à son titre dans le fichier."""
    with open(chemin, "w", newline="", encoding="utf-8-sig") as fichier:
        redacteur = csv.writer(fichier, delimiter=";")
        redacteur.writerow(colonnes.values())
        for ligne in lignes:
            redacteur.writerow([cellule(ligne.get(cle)) for cle in colonnes])


def lister_jours_inhabituels(marche, config):
    """Jours signalés par le modèle ou par la règle, pour tous les actifs."""
    lignes = []
    for actif, points in marche.items():
        for jour in detecter_anomalies(points, config["part_anomalies"], config)["jours"]:
            if jour.get("signale_modele") or jour.get("signale_regle"):
                lignes.append({"actif": actif, **jour})
    return lignes


def exporter_csv(dossier, donnees, marche, comparaisons, inhabituels):
    """Écrit les six fichiers CSV et renvoie leurs chemins."""
    fichiers = []

    def ajouter(nom, colonnes, lignes):
        ecrire_csv(dossier / nom, colonnes, lignes)
        fichiers.append(dossier / nom)

    ajouter(
        "analyse_detaillee.csv",
        {
            "actif": "Actif",
            "date": "Date",
            "prix": "Prix",
            "volume": "Volume",
            "variation": "Variation du prix (%)",
            "variation_volume": "Variation du volume (%)",
            "mm_courte": "Moyenne courte",
            "mm_longue": "Moyenne longue",
            "ecart": "Écart des moyennes (%)",
        },
        [{"actif": actif, **point} for actif, points in marche.items() for point in points],
    )

    historique = []
    for actif, comparaison in comparaisons.items():
        signaux = comparaison["signaux_bas"]
        if comparaison["seuil_haut"] != comparaison["seuil_bas"]:
            signaux = signaux + comparaison["signaux_haut"]
        historique += [{"actif": actif, **signal} for signal in signaux]
    historique.sort(key=lambda signal: (signal["date"], signal["actif"], signal["seuil"]))
    ajouter(
        "historique_signaux.csv",
        {
            "date": "Date",
            "actif": "Actif",
            "type": "Signal",
            "seuil": "Seuil (%)",
            "prix": "Prix",
            "mm_courte": "Moyenne courte",
            "mm_longue": "Moyenne longue",
            "ecart": "Écart (%)",
            "duree": "Durée (observations, vide si en cours)",
        },
        historique,
    )
    ajouter(
        "comparaison_seuils.csv",
        {
            "actif": "Actif",
            "seuil_bas": "Seuil bas (%)",
            "seuil_haut": "Seuil haut (%)",
            "nb_bas": "Signaux au seuil bas",
            "nb_haut": "Signaux au seuil haut",
            "brefs_bas": "Signaux brefs au seuil bas",
            "brefs_haut": "Signaux brefs au seuil haut",
            "nb_confirmes": "Confirmés au seuil haut",
            "nb_non_retenus": "Non retenus au seuil haut",
            "retard_moyen": "Retard moyen (observations)",
        },
        [{"actif": actif, **comparaison} for actif, comparaison in comparaisons.items()],
    )
    ajouter(
        "jours_inhabituels.csv",
        {
            "actif": "Actif",
            "date": "Date",
            "prix": "Prix",
            "variation": "Variation du prix (%)",
            "volume_relatif": "Volume relatif (1 = habituel)",
            "score_modele": "Score du modèle",
            "signale_modele": "Signalé par le modèle",
            "score_regle": "Score de la règle (écarts types)",
            "signale_regle": "Signalé par la règle",
        },
        inhabituels,
    )
    ajouter(
        "lignes_rejetees.csv",
        {"ligne": "Ligne", "actif": "Actif", "contenu": "Contenu", "motif": "Motif"},
        donnees["rejets"],
    )
    ajouter(
        "trous.csv",
        {"actif": "Actif", "debut": "Premier jour absent", "fin": "Dernier jour absent"}
        | {"jours": "Nombre de jours"},
        donnees["trous"],
    )
    return fichiers


def nouvelle_page(titre, numero, pied):
    """Prépare une page A4 avec son titre, sa mention et son numéro."""
    page = Figure(figsize=A4)
    page.text(0.08, 0.945, titre, fontsize=17, fontweight="bold", color=ENCRE)
    page.text(0.08, 0.03, pied, fontsize=6.5, color=ENCRE_2)
    page.text(0.92, 0.03, str(numero), fontsize=8, color=ENCRE_2, ha="right")
    return page


def dessiner_tableau(page, zone, entetes, lignes, largeurs, gauche=(0,)):
    """Tableau sobre : les colonnes listées dans `gauche` contiennent du texte."""
    axe = page.add_axes(zone)
    axe.axis("off")
    tableau = axe.table(
        cellText=lignes, colLabels=entetes, colWidths=largeurs, loc="upper left", cellLoc="right"
    )
    tableau.AXESPAD = 0  # aligne le tableau sur la marge de la page
    tableau.auto_set_font_size(False)
    tableau.set_fontsize(8)
    for (rang, colonne), case in tableau.get_celld().items():
        case.set_height(0.028 / zone[3])
        case.visible_edges = "B"
        case.set_edgecolor("#e7e7e7" if rang else "#666666")
        case.get_text().set_color(ENCRE if rang else ENCRE_2)
        case.PAD = 0.02
        if colonne in gauche:
            case.get_text().set_horizontalalignment("left")


def pages_de_tableau(pdf, titre, entetes, lignes, largeurs, numero, pied, gauche=(0,), par_page=28):
    """Répartit un long tableau sur plusieurs pages ; renvoie le numéro suivant."""
    for debut in range(0, len(lignes), par_page):
        page = nouvelle_page(titre if debut == 0 else f"{titre} (suite)", numero, pied)
        dessiner_tableau(
            page,
            [0.08, 0.08, 0.84, 0.83],
            entetes,
            lignes[debut : debut + par_page],
            largeurs,
            gauche,
        )
        pdf.savefig(page)
        numero += 1
    return numero


def ecrire_pdf(chemin, donnees, marche, comparaisons, inhabituels, config):
    """Rapport : synthèse, un historique illustré par actif, seuils et qualité."""
    pied = mention(donnees)
    exemple = next(iter(comparaisons.values()))
    bas, haut = exemple["seuil_bas"], exemple["seuil_haut"]
    dates = [point["date"] for points in marche.values() for point in points]
    resumes = [resumer(actif, points, bas, config) for actif, points in marche.items()]

    with PdfPages(chemin, metadata={"Title": "Analyse des tendances du marché"}) as pdf:
        page = nouvelle_page("Analyse des tendances du marché", 1, pied)
        page.text(
            0.08,
            0.918,
            f"Du {formater_date(min(dates))} au {formater_date(max(dates))}. "
            f"Source : {donnees['source'][:50]}. "
            f"Rapport du {datetime.now():%d/%m/%Y à %H:%M}.",
            fontsize=8.5,
            color=ENCRE_2,
        )
        total_bas = sum(c["nb_bas"] for c in comparaisons.values())
        total_haut = sum(c["nb_haut"] for c in comparaisons.values())
        chiffres = [
            (str(donnees["nb_valides"]), "relevés valides"),
            (str(len(donnees["rejets"])), "lignes rejetées"),
            (str(total_bas), f"signaux à {nombre(bas, 1)} %"),
            (str(total_haut), f"signaux à {nombre(haut, 1)} %"),
        ]
        for i, (valeur, legende) in enumerate(chiffres):
            page.text(0.08 + i * 0.215, 0.855, valeur, fontsize=24, color=ENCRE)
            page.text(0.08 + i * 0.215, 0.834, legende, fontsize=8.5, color=ENCRE_2)

        lignes = [
            [
                resume["actif"][:26],
                nombre(resume["prix"]),
                nombre(resume["variation_totale"], 1, signe=True),
                nombre(resume["minimum"]),
                nombre(resume["maximum"]),
                resume["position"] or "indéterminée",
                str(resume["nb_signaux"]),
            ]
            for resume in resumes[:12]
        ]
        dessiner_tableau(
            page,
            [0.08, 0.42, 0.84, 0.37],
            ["Actif", "Dernier prix", "Période (%)", "Minimum", "Maximum", "Position"]
            + ["Signaux"],
            lignes,
            [0.24, 0.13, 0.13, 0.12, 0.12, 0.15, 0.11],
        )
        courte, longue = config["moyenne_courte"], config["moyenne_longue"]
        methode = [
            "Méthode",
            f"• Les moyennes mobiles portent sur {courte} et {longue} observations, "
            "et non sur des jours calendaires.",
            f"• L'écart vaut (moyenne {courte} − moyenne {longue}) / moyenne {longue} × 100.",
            "• Position haussière si l'écart dépasse le seuil, baissière s'il passe sous "
            "le seuil opposé.",
            "• Entre les deux, la position précédente est conservée. Seul un changement "
            "crée un signal.",
            "• Une variation dont la valeur précédente est nulle est notée « n. c. » "
            "(non calculable).",
            "• Les jours sans relevé sont signalés et ne sont jamais remplacés par une "
            "valeur estimée.",
        ]
        hauteur_methode = 0.72 - 0.028 * len(lignes)  # juste sous le tableau
        for i, texte in enumerate(methode):
            page.text(
                0.08,
                hauteur_methode - i * 0.026,
                texte,
                fontsize=11 if i == 0 else 8.5,
                fontweight="bold" if i == 0 else "normal",
                color=ENCRE,
            )
        pdf.savefig(page)

        numero = 2
        for actif, points in marche.items():
            page = nouvelle_page(actif[:40], numero, pied)
            zones = [
                page.add_axes([0.11, 0.56, 0.81, 0.32]),
                page.add_axes([0.11, 0.34, 0.81, 0.10]),
            ]
            signaux = comparaisons[actif]["signaux_bas"]
            graphiques.tracer_actif(page, zones, actif[:40], points, signaux, config)
            derniers = signaux[-6:]
            if derniers:
                page.text(
                    0.08,
                    0.283,
                    f"Derniers signaux au seuil de {nombre(bas, 1)} % "
                    f"({len(derniers)} sur {len(signaux)})",
                    fontsize=10,
                    fontweight="bold",
                    color=ENCRE,
                )
                dessiner_tableau(
                    page,
                    [0.08, 0.06, 0.84, 0.21],
                    ["Date", "Signal", "Prix", "Écart (%)", "Durée (obs.)"],
                    [
                        [
                            formater_date(signal["date"]),
                            signal["type"],
                            nombre(signal["prix"]),
                            nombre(signal["ecart"], 2, signe=True),
                            "en cours" if signal["duree"] is None else str(signal["duree"]),
                        ]
                        for signal in derniers
                    ],
                    [0.2, 0.2, 0.2, 0.2, 0.2],
                    gauche=(0, 1),
                )
            else:
                raison = "Aucun signal au seuil choisi."
                if len(points) < longue:
                    raison = (
                        f"Série trop courte : {len(points)} relevé(s), il en faut {longue} "
                        "pour calculer la moyenne longue."
                    )
                page.text(0.08, 0.283, raison, fontsize=9, color=ENCRE)
            pdf.savefig(page)
            numero += 1

        page = nouvelle_page("Comparaison des deux seuils", numero, pied)
        graphiques.tracer_comparaison(page.add_axes([0.11, 0.6, 0.81, 0.27]), comparaisons)
        dessiner_tableau(
            page,
            [0.08, 0.16, 0.84, 0.37],
            ["Actif", f"À {nombre(bas, 1)} %", f"À {nombre(haut, 1)} %", "Confirmés"]
            + ["Non retenus", "Brefs (bas)", "Retard moyen"],
            [
                [
                    actif[:26],
                    str(c["nb_bas"]),
                    str(c["nb_haut"]),
                    str(c["nb_confirmes"]),
                    str(c["nb_non_retenus"]),
                    str(c["brefs_bas"]),
                    nombre(c["retard_moyen"], 1),
                ]
                for actif, c in list(comparaisons.items())[:12]
            ],
            [0.24, 0.11, 0.11, 0.13, 0.14, 0.13, 0.14],
        )
        page.text(
            0.08,
            0.44 - 0.028 * min(len(comparaisons), 12),
            "Le seuil élevé retient moins de signaux, mais les fait apparaître plus tard.\n"
            f"Un signal est dit bref s'il s'inverse en moins de {config['signal_bref']} "
            "observations. Le retard est exprimé en observations.",
            fontsize=8.5,
            color=ENCRE,
            linespacing=1.6,
        )
        pdf.savefig(page)
        numero += 1

        numero = pages_de_tableau(
            pdf,
            "Jours inhabituels repérés par IA",
            ["Actif", "Date", "Variation (%)", "Volume relatif", "Modèle", "Règle simple"],
            [
                [
                    j["actif"][:26],
                    formater_date(j["date"]),
                    nombre(j["variation"], 2, signe=True),
                    nombre(j["volume_relatif"]),
                    "oui" if j["signale_modele"] else "–",
                    "oui" if j["signale_regle"] else "–",
                ]
                for j in inhabituels
            ],
            [0.24, 0.16, 0.16, 0.16, 0.12, 0.16],
            numero,
            pied,
            gauche=(0, 1),
        )
        numero = pages_de_tableau(
            pdf,
            "Qualité des données : lignes rejetées",
            ["Ligne", "Actif", "Motif"],
            [[str(r["ligne"]), r["actif"][:26], r["motif"][:60]] for r in donnees["rejets"]],
            [0.12, 0.28, 0.6],
            numero,
            pied,
            gauche=(0, 1, 2),
        )
        pages_de_tableau(
            pdf,
            "Qualité des données : jours sans relevé",
            ["Actif", "Du", "Au", "Jours"],
            [
                [t["actif"][:26], formater_date(t["debut"]), formater_date(t["fin"])]
                + [str(t["jours"])]
                for t in donnees["trous"]
            ],
            [0.4, 0.22, 0.22, 0.16],
            numero,
            pied,
        )


def ecrire_email(chemin, nouvelles, config, pied, piece_jointe=None):
    """Prépare un e-mail (.eml) à relire et à envoyer soi-même."""
    message = EmailMessage()
    message["From"] = config["email_expediteur"]
    message["To"] = config["email_destinataire"]
    message["Subject"] = f"Tendances du marché : {len(nouvelles)} nouveau(x) signal(aux)"
    message["X-Unsent"] = "1"  # Outlook ouvre alors le message comme un brouillon
    lignes = ["Bonjour,", "", "Nouveaux signaux détectés, du plus récent au plus ancien :", ""]
    for alerte in sorted(nouvelles, key=lambda a: a["date"], reverse=True):
        lignes.append(
            f"- {formater_date(alerte['date'])} : {alerte['actif']}, signal {alerte['type']} "
            f"(prix {nombre(alerte['prix'])}, écart {nombre(alerte['ecart'], 2, signe=True)} %, "
            f"seuil {nombre(alerte['seuil'], 1)} %)"
        )
    lignes += ["", pied, "", "Message préparé automatiquement."]
    message.set_content("\n".join(lignes))
    if piece_jointe is not None:
        message.add_attachment(
            Path(piece_jointe).read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=Path(piece_jointe).name,
        )
    Path(chemin).write_bytes(message.as_bytes())


def generer_tout(dossier, donnees, marche, config):
    """Produit tous les exports. Renvoie les fichiers et les nouvelles alertes."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    comparaisons = {
        actif: comparer_seuils(points, config["seuil_a"], config["seuil_b"], config["signal_bref"])
        for actif, points in marche.items()
    }
    pdf = dossier / "rapport_tendances.pdf"
    inhabituels = lister_jours_inhabituels(marche, config)
    ecrire_pdf(pdf, donnees, marche, comparaisons, inhabituels, config)
    fichiers = [pdf]

    # Les graphiques d'une analyse précédente ne doivent pas se mélanger aux nouveaux.
    for ancien in dossier.glob("graphique_*.png"):
        ancien.unlink()
    for rang, (actif, points) in enumerate(marche.items(), start=1):
        figure = graphiques.figure_actif(actif, points, comparaisons[actif]["signaux_bas"], config)
        chemin = dossier / f"graphique_{rang:02d}_{nom_de_fichier(actif)}.png"
        figure.savefig(chemin, dpi=130)
        fichiers.append(chemin)
    chemin = dossier / "graphique_comparaison_seuils.png"
    graphiques.figure_comparaison(comparaisons).savefig(chemin, dpi=130)
    fichiers.append(chemin)

    fichiers += exporter_csv(dossier, donnees, marche, comparaisons, inhabituels)

    periodes = f"{config['moyenne_courte']}/{config['moyenne_longue']}"
    candidates = []
    for actif, comparaison in comparaisons.items():
        for signal in comparaison["signaux_bas"]:
            alerte = {"actif": actif, "periodes": periodes}
            for cle in ("date", "type", "seuil", "prix", "ecart"):
                alerte[cle] = signal[cle]
            candidates.append(alerte)
    nouvelles = enregistrer_nouvelles(dossier / "journal_alertes.json", candidates)
    email = dossier / "alerte_email.eml"
    if nouvelles:
        ecrire_email(email, nouvelles, config, mention(donnees), pdf)
        fichiers.append(email)
    return {"fichiers": fichiers, "nouvelles": nouvelles, "comparaisons": comparaisons}
