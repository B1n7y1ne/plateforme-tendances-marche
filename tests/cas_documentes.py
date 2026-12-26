"""Cas de test documentés : entrée, résultat attendu, résultat obtenu.

Le résultat obtenu est réellement calculé à chaque exécution :
    python main.py tests
"""

import tempfile
from pathlib import Path

from moteur.calculs import ecart_relatif, moyenne_mobile, variation
from moteur.journal import enregistrer_nouvelles
from moteur.lecture import ErreurDonnees, analyser_texte, charger_fichier
from moteur.signaux import comparer_seuils, detecter_signaux

ENTETE = "date,actif,prix,volume\n"
PRIX_MAIN = [10, 12, 11, 13, 14, 15, 16, 15, 17, 17]


def points_depuis_ecarts(ecarts):
    """Fabrique des points dont seul l'écart compte, pour tester les signaux."""
    return [
        {
            "date": f"2026-01-{i + 1:02d}",
            "prix": 100.0,
            "mm_courte": 100.0,
            "mm_longue": 100.0,
            "ecart": ecart,
        }
        for i, ecart in enumerate(ecarts)
    ]


def message_erreur(fonction, *arguments):
    """Renvoie le message de l'erreur attendue, ou « aucune erreur »."""
    try:
        fonction(*arguments)
    except ErreurDonnees as erreur:
        return str(erreur)
    return "aucune erreur"


def cas_moyennes():
    courte = moyenne_mobile(PRIX_MAIN, 5)[-1]
    longue = moyenne_mobile(PRIX_MAIN, 10)[-1]
    return [courte, longue, round(ecart_relatif(courte, longue), 2)]


def cas_croisement():
    signaux = detecter_signaux(points_depuis_ecarts([-1, -2, 1, 2]), 0.5)
    return [(s["date"], s["type"]) for s in signaux]


def cas_deux_seuils():
    points = points_depuis_ecarts([-3, 1, 1, 3, -1, 1, -3])
    c = comparer_seuils(points, 0.5, 2)
    return [c["nb_bas"], c["nb_haut"], c["nb_confirmes"], c["retard_moyen"]]


def cas_serie_courte():
    prix = [20, 21, 22, 23, 24, 25, 26, 27, 28]
    return [moyenne_mobile(prix, 5)[-1], moyenne_mobile(prix, 10)[-1]]


def cas_sans_changement():
    return len(detecter_signaux(points_depuis_ecarts([-1, 1, 1.2, 0.1, 1.5]), 0.5))


def cas_relance():
    alerte = {"actif": "A", "date": "2026-01-03", "type": "haussier", "seuil": 0.5}
    alerte["periodes"] = "5/10"
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / "journal.json"
        return [len(enregistrer_nouvelles(chemin, [alerte])) for _ in range(2)]


def cas_doublon_et_trou():
    texte = ENTETE + "2026-01-01,A,10,5\n2026-01-01,A,10,5\n2026-01-04,A,11,6\n"
    d = analyser_texte(texte)
    return [d["nb_valides"], d["rejets"][0]["motif"], d["trous"][0]["jours"]]


def cas_ligne_invalide():
    d = analyser_texte(ENTETE + "2026-01-01,A,10,5\n2026-02-30,A,11,5\n2026-01-03,A,-4,5\n")
    return [d["nb_valides"], [r["motif"].split(" :")[0] for r in d["rejets"]]]


CAS = [
    {
        "nom": "Moyennes et écart vérifiés à la main",
        "type": "Normal",
        "entree": f"Prix : {', '.join(map(str, PRIX_MAIN))}",
        "attendu": [16.0, 14.0, 14.29],
        "fonction": cas_moyennes,
    },
    {
        "nom": "Croisement haussier",
        "type": "Normal",
        "entree": "Écarts : −1, −2, +1, +2 % ; seuil 0,5 %",
        "attendu": [("2026-01-03", "haussier")],
        "fonction": cas_croisement,
    },
    {
        "nom": "Comparaison de deux seuils : signaux bas, hauts, confirmés, retard",
        "type": "Normal",
        "entree": "Écarts : −3, +1, +1, +3, −1, +1, −3 % ; seuils 0,5 et 2 %",
        "attendu": [4, 2, 2, 1.0],
        "fonction": cas_deux_seuils,
    },
    {
        "nom": "Série trop courte",
        "type": "Limite",
        "entree": "9 prix ; moyennes sur 5 puis sur 10",
        "attendu": [26.0, None],
        "fonction": cas_serie_courte,
    },
    {
        "nom": "Jours sans changement de signal",
        "type": "Limite",
        "entree": "Écarts : −1, +1, +1,2, +0,1, +1,5 % ; seuil 0,5 %",
        "attendu": 1,
        "fonction": cas_sans_changement,
    },
    {
        "nom": "Valeur précédente nulle",
        "type": "Limite",
        "entree": "Prix de 0 puis 12",
        "attendu": None,
        "fonction": lambda: variation(0, 12),
    },
    {
        "nom": "Même alerte enregistrée deux fois",
        "type": "Limite",
        "entree": "Le programme est relancé sur les mêmes données",
        "attendu": [1, 0],
        "fonction": cas_relance,
    },
    {
        "nom": "Doublon et trou de deux jours",
        "type": "Limite",
        "entree": "Le 01/01 en double, puis le 04/01",
        "attendu": [2, "doublon identique", 2],
        "fonction": cas_doublon_et_trou,
    },
    {
        "nom": "Lignes invalides écartées avec leur motif",
        "type": "Erreur",
        "entree": "Date 2026-02-30, puis prix −4",
        "attendu": [1, ["date invalide", "prix négatif"]],
        "fonction": cas_ligne_invalide,
    },
    {
        "nom": "Fichier vide",
        "type": "Erreur",
        "entree": "Fichier sans contenu",
        "attendu": "Le fichier est vide.",
        "fonction": lambda: message_erreur(analyser_texte, ""),
    },
    {
        "nom": "Fichier absent",
        "type": "Erreur",
        "entree": "absent.csv",
        "attendu": "Fichier introuvable : absent.csv",
        "fonction": lambda: message_erreur(charger_fichier, "absent.csv"),
    },
    {
        "nom": "Colonne absente",
        "type": "Erreur",
        "entree": "En-têtes : date, actif, prix",
        "attendu": "Colonne(s) absente(s) : volume.",
        "fonction": lambda: message_erreur(analyser_texte, "date,actif,prix\n2026-01-01,A,10"),
    },
]

CALCUL_A_LA_MAIN = """
## Vérification à la main (cas 1)

- Moyenne 5 : (15 + 16 + 15 + 17 + 17) / 5 = 80 / 5 = **16**
- Moyenne 10 : (10 + 12 + 11 + 13 + 14 + 15 + 16 + 15 + 17 + 17) / 10 = 140 / 10 = **14**
- Écart : (16 − 14) / 14 × 100 = **14,29 %**, donc une position haussière au seuil de 2 %.
"""


def en_texte(valeur):
    """Écrit un résultat de façon lisible dans le tableau."""
    if valeur is None:
        return "non calculable"
    if isinstance(valeur, list | tuple):
        return ", ".join(en_texte(element) for element in valeur) or "aucun"
    return str(valeur).replace(".", ",") if isinstance(valeur, float) else str(valeur)


def executer_et_ecrire(chemin):
    """Exécute tous les cas, écrit le tableau et renvoie True si tout est conforme."""
    lignes = [
        "# Tableau des tests",
        "",
        "Fichier produit par `python main.py tests`. Les résultats obtenus sont calculés "
        "à chaque exécution.",
        "",
        "| N° | Type | Cas | Entrée | Attendu | Obtenu | Bilan |",
        "|---|---|---|---|---|---|---|",
    ]
    reussis = 0
    for numero, cas in enumerate(CAS, start=1):
        obtenu = cas["fonction"]()
        conforme = obtenu == cas["attendu"]
        reussis += conforme
        bilan = "Conforme" if conforme else "**Échec**"
        lignes.append(
            f"| {numero} | {cas['type']} | {cas['nom']} | {cas['entree']} "
            f"| {en_texte(cas['attendu'])} | {en_texte(obtenu)} | {bilan} |"
        )
        print(f"{'OK   ' if conforme else 'ÉCHEC'} {numero:2}. [{cas['type']}] {cas['nom']}")
    lignes += ["", f"**{reussis} cas conformes sur {len(CAS)}.**", CALCUL_A_LA_MAIN]
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin).write_text("\n".join(lignes), encoding="utf-8")
    print(f"\n{reussis} cas conformes sur {len(CAS)}. Tableau écrit dans {chemin}")
    return reussis == len(CAS)
