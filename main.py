"""Point d'entrée.

python main.py          menu en console
python main.py web      application web
python main.py tests    tableau des tests documentés

Adresse et port du serveur : variables TENDANCES_HOTE et TENDANCES_PORT.
"""

import logging
import os
import socket
import sys
import threading
import webbrowser
from logging.handlers import RotatingFileHandler

from moteur.analyse import analyser_marche, resumer
from moteur.anomalies import detecter_anomalies
from moteur.config import (
    DOSSIER_JOURNAUX,
    DOSSIER_SORTIES,
    RACINE,
    ErreurConfig,
    charger_config,
    valider_seuil,
)
from moteur.generation import charger_demo
from moteur.graphiques import formater_date
from moteur.journal import ErreurJournal
from moteur.lecture import ErreurDonnees, charger_fichier
from moteur.rapports import generer_tout, nombre
from moteur.signaux import comparer_seuils, detecter_signaux

MENU = """
=== TENDANCES DU MARCHÉ ===
 1. Vue d'ensemble du marché
 2. Analyser un actif
 3. Comparer les deux seuils
 4. Qualité des données
 5. Charger un autre fichier CSV
 6. Modifier les seuils
 7. Générer les rapports et les alertes
 8. Jours inhabituels (IA)
 9. Ouvrir l'application web
 0. Quitter"""


def afficher_tableau(entetes, lignes):
    """Aligne les colonnes sur leur contenu le plus long."""
    toutes = [entetes] + [[str(valeur) for valeur in ligne] for ligne in lignes]
    largeurs = [max(len(ligne[i]) for ligne in toutes) for i in range(len(entetes))]
    for rang, ligne in enumerate(toutes):
        print("  ".join(texte.ljust(largeur) for texte, largeur in zip(ligne, largeurs)))
        if rang == 0:
            print("  ".join("-" * largeur for largeur in largeurs))


def afficher_marche(marche, config):
    lignes = []
    for actif, points in marche.items():
        resume = resumer(actif, points, config["seuil_a"], config)
        etat = "série trop courte" if resume["serie_trop_courte"] else resume["position"]
        lignes.append(
            [
                actif,
                resume["nb_releves"],
                nombre(resume["prix"]),
                nombre(resume["variation"], 2, signe=True),
                nombre(resume["variation_totale"], 1, signe=True),
                etat or "indéterminée",
                resume["nb_signaux"],
            ]
        )
    print(f"\nSeuil utilisé : {nombre(config['seuil_a'], 1)} %")
    afficher_tableau(
        ["Actif", "Relevés", "Prix", "Var. (%)", "Période (%)", "Position", "Signaux"], lignes
    )


def choisir_actif(marche):
    """Redemande tant que le choix n'est pas valable ; vide pour revenir au menu."""
    actifs = list(marche)
    for rang, actif in enumerate(actifs, start=1):
        print(f" {rang}. {actif}")
    while True:
        choix = input("Numéro de l'actif (Entrée pour revenir) : ").strip()
        if choix == "":
            return None
        if choix.isdecimal() and 1 <= int(choix) <= len(actifs):
            return actifs[int(choix) - 1]
        print(f"Choix invalide : entrez un nombre entre 1 et {len(actifs)}.")


def afficher_actif(actif, points, config):
    print(f"\n{actif} : 10 derniers relevés (n. c. = non calculable)")
    afficher_tableau(
        ["Date", "Prix", "Var. (%)", "Moy. courte", "Moy. longue", "Écart (%)", "Volume"],
        [
            [
                formater_date(p["date"]),
                nombre(p["prix"]),
                nombre(p["variation"], 2, signe=True),
                nombre(p["mm_courte"]),
                nombre(p["mm_longue"]),
                nombre(p["ecart"], 2, signe=True),
                p["volume"],
            ]
            for p in points[-10:]
        ],
    )
    if len(points) < config["moyenne_longue"]:
        print(f"Série trop courte : {config['moyenne_longue']} relevés sont nécessaires.")
        return
    signaux = detecter_signaux(points, config["seuil_a"])
    print(f"\nSignaux au seuil de {nombre(config['seuil_a'], 1)} % : {len(signaux)}")
    if signaux:
        afficher_tableau(
            ["Date", "Signal", "Prix", "Écart (%)", "Durée (obs.)"],
            [
                [
                    formater_date(s["date"]),
                    s["type"],
                    nombre(s["prix"]),
                    nombre(s["ecart"], 2, signe=True),
                    "en cours" if s["duree"] is None else s["duree"],
                ]
                for s in signaux
            ],
        )


def afficher_comparaison(marche, config):
    lignes = []
    for actif, points in marche.items():
        c = comparer_seuils(points, config["seuil_a"], config["seuil_b"], config["signal_bref"])
        lignes.append(
            [actif, c["nb_bas"], c["nb_haut"], c["nb_confirmes"], c["nb_non_retenus"]]
            + [c["brefs_bas"], c["brefs_haut"], nombre(c["retard_moyen"], 1)]
        )
    bas, haut = sorted([config["seuil_a"], config["seuil_b"]])
    print(f"\nSeuil bas : {nombre(bas, 1)} %, seuil haut : {nombre(haut, 1)} %")
    afficher_tableau(
        ["Actif", "Sig. bas", "Sig. haut", "Confirmés", "Non retenus"]
        + ["Brefs bas", "Brefs haut", "Retard moyen (obs.)"],
        lignes,
    )


def afficher_qualite(donnees):
    print(f"\nSource : {donnees['source']}{' (démonstration)' if donnees['demo'] else ''}")
    print(f"{donnees['nb_lignes']} lignes lues, {donnees['nb_valides']} relevés valides")
    print(f"\nLignes rejetées : {len(donnees['rejets'])}")
    if donnees["rejets"]:
        afficher_tableau(
            ["Ligne", "Actif", "Motif"],
            [[r["ligne"], r["actif"], r["motif"]] for r in donnees["rejets"]],
        )
    print(f"\nTrous dans les séries : {len(donnees['trous'])}")
    if donnees["trous"]:
        afficher_tableau(
            ["Actif", "Du", "Au", "Jours"],
            [
                [t["actif"], formater_date(t["debut"]), formater_date(t["fin"]), t["jours"]]
                for t in donnees["trous"]
            ],
        )


def afficher_anomalies(actif, points, config):
    try:
        resultat = detecter_anomalies(points, config["part_anomalies"], config)
    except ImportError:
        print("scikit-learn est absent : pip install -r requirements.txt")
        return
    if not resultat["suffisant"]:
        print(f"Historique insuffisant : il faut {resultat['minimum']} jours exploitables.")
        return
    signales = [j for j in resultat["jours"] if j["signale_modele"] or j["signale_regle"]]
    print(f"\n{actif} : les {resultat['nb_signales']} jours les plus inhabituels par méthode")
    afficher_tableau(
        ["Date", "Var. (%)", "Volume relatif", "Modèle IA", "Règle simple"],
        [
            [
                formater_date(j["date"]),
                nombre(j["variation"], 2, signe=True),
                nombre(j["volume_relatif"]),
                "oui" if j["signale_modele"] else "-",
                "oui" if j["signale_regle"] else "-",
            ]
            for j in signales
        ],
    )


def modifier_seuils(config):
    for cle, nom in (("seuil_a", "Premier seuil"), ("seuil_b", "Second seuil")):
        while True:
            saisie = input(f"{nom} en % (actuel : {nombre(config[cle], 1)}) : ").strip()
            if saisie == "":
                break
            try:
                config[cle] = valider_seuil(saisie, nom)
                break
            except ErreurConfig as erreur:
                print(erreur)


def port_occupe(port):
    with socket.socket() as prise:
        prise.settimeout(0.5)
        return prise.connect_ex(("127.0.0.1", port)) == 0


def preparer_journal():
    """Journal technique : 5 fichiers de 1 Mo au maximum, plus les alertes à l'écran."""
    DOSSIER_JOURNAUX.mkdir(exist_ok=True)
    fichier = RotatingFileHandler(
        DOSSIER_JOURNAUX / "application.log", maxBytes=1_000_000, backupCount=4, encoding="utf-8"
    )
    ecran = logging.StreamHandler()
    ecran.setLevel(logging.WARNING)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s : %(message)s",
        handlers=[fichier, ecran],
        force=True,
    )
    for bavard in ("fontTools", "matplotlib"):
        logging.getLogger(bavard).setLevel(logging.WARNING)


def precharger_modele():
    try:
        import sklearn.ensemble  # noqa: F401
    except ImportError:
        print("scikit-learn est absent : la page Anomalies ne fonctionnera pas.")


def lancer_web():
    try:
        import uvicorn

        from api.serveur import DOSSIER_INTERFACE, creer_application
    except ImportError:
        print("Bibliothèques web absentes : pip install -r requirements.txt")
        return
    if not DOSSIER_INTERFACE.exists():
        print("Interface non compilée : dans interface/, lancez npm install puis npm run build.")
        return
    hote = os.environ.get("TENDANCES_HOTE", "127.0.0.1")
    port = os.environ.get("TENDANCES_PORT", "8024")
    if not port.isdecimal() or not 1 <= int(port) <= 65535:
        print(f"TENDANCES_PORT : « {port} » n'est pas un port valide.")
        return
    port = int(port)
    if port_occupe(port):
        print(f"Le port {port} est déjà utilisé. L'application est peut-être déjà ouverte :")
        print(f"http://127.0.0.1:{port}")
        return
    preparer_journal()
    adresse = f"http://127.0.0.1:{port}"
    print(f"\nApplication : {adresse}    Documentation de l'API : {adresse}/docs")
    print("Ctrl+C pour arrêter.")
    if "--sans-navigateur" not in sys.argv:
        threading.Timer(1.5, webbrowser.open, [adresse]).start()
    # Charge scikit-learn à l'avance : la page Anomalies s'ouvre alors sans attendre.
    threading.Thread(target=precharger_modele, daemon=True).start()
    uvicorn.run(creer_application(), host=hote, port=port, log_config=None, access_log=False)


def menu():
    config = charger_config()
    donnees = charger_demo(config)
    marche = analyser_marche(donnees, config)
    while True:
        print(MENU)
        choix = input("Votre choix : ").strip()
        try:
            if choix == "0":
                print("À bientôt !")
                return
            elif choix == "1":
                afficher_marche(marche, config)
            elif choix == "2":
                actif = choisir_actif(marche)
                if actif:
                    afficher_actif(actif, marche[actif], config)
            elif choix == "3":
                afficher_comparaison(marche, config)
            elif choix == "4":
                afficher_qualite(donnees)
            elif choix == "5":
                chemin = input("Chemin du fichier CSV : ").strip().strip('"')
                if chemin:
                    donnees = charger_fichier(chemin, config["ignorer_week_ends"])
                    marche = analyser_marche(donnees, config)
                    afficher_qualite(donnees)
            elif choix == "6":
                modifier_seuils(config)
            elif choix == "7":
                print("Génération en cours...")
                resultat = generer_tout(DOSSIER_SORTIES, donnees, marche, config)
                print(f"{len(resultat['fichiers'])} fichiers écrits dans {DOSSIER_SORTIES}")
                if resultat["nouvelles"]:
                    print(f"{len(resultat['nouvelles'])} nouvelles alertes, e-mail préparé.")
                else:
                    print("Aucune nouvelle alerte : toutes sont déjà dans le journal.")
            elif choix == "8":
                actif = choisir_actif(marche)
                if actif:
                    afficher_anomalies(actif, marche[actif], config)
            elif choix == "9":
                lancer_web()
            else:
                print("Choix invalide : entrez un nombre entre 0 et 9.")
        except (ErreurDonnees, ErreurJournal) as erreur:
            print(f"Erreur : {erreur}")
        except PermissionError as erreur:
            print(f"Fichier inaccessible (est-il ouvert ailleurs ?) : {erreur.filename}")


def main():
    # Évite les erreurs d'accents dans certaines consoles Windows.
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    commande = sys.argv[1] if len(sys.argv) > 1 else "menu"
    try:
        if commande == "web":
            lancer_web()
        elif commande == "tests":
            from tests.cas_documentes import executer_et_ecrire

            sys.exit(0 if executer_et_ecrire(RACINE / "docs" / "tableau_des_tests.md") else 1)
        elif commande == "menu":
            menu()
        else:
            print(__doc__)
            sys.exit(2)
    except (ErreurConfig, ErreurDonnees) as erreur:
        print(f"Erreur : {erreur}")
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print("\nProgramme arrêté.")


if __name__ == "__main__":
    main()
