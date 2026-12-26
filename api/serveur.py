"""API web : elle ne contient aucun calcul, elle appelle le moteur."""

import asyncio
import json
import logging
import os
from pathlib import Path
from threading import Lock
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from moteur.analyse import analyser_marche, resumer
from moteur.anomalies import detecter_anomalies, resultat_experience
from moteur.config import (
    DOSSIER_DONNEES,
    DOSSIER_SORTIES,
    RACINE,
    SEUIL_MAX,
    ErreurConfig,
    charger_config,
    valider_seuil,
)
from moteur.generation import charger_demo
from moteur.journal import ErreurJournal, lire_journal
from moteur.lecture import ErreurDonnees, analyser_texte, decoder
from moteur.rapports import generer_tout
from moteur.signaux import comparer_seuils, detecter_signaux

VERSION = "1.0.0"
TAILLE_MAX = 5 * 1024 * 1024
DOSSIER_INTERFACE = RACINE / "interface" / "dist"
EXTENSIONS = {".pdf", ".png", ".csv", ".eml", ".json"}
POLITIQUE_CONTENU = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'"
)

journal = logging.getLogger("tendances")

Seuil = Annotated[float, Query(ge=0, le=SEUIL_MAX, allow_inf_nan=False)]


class DemandeRapports(BaseModel):
    seuil_a: float = Field(ge=0, le=SEUIL_MAX, allow_inf_nan=False)
    seuil_b: float = Field(ge=0, le=SEUIL_MAX, allow_inf_nan=False)


def hotes_autorises():
    """Noms sous lesquels l'application accepte d'être appelée."""
    ajoutes = os.environ.get("TENDANCES_HOTES", "").split(",")
    return ["127.0.0.1", "localhost", "testserver"] + [h.strip() for h in ajoutes if h.strip()]


def meme_origine(entetes):
    """Refuse les demandes envoyées par un autre site ouvert dans le navigateur."""
    origine = entetes.get("origin")
    return origine is None or urlsplit(origine).netloc == entetes.get("host")


class Etat:
    """Données actuellement chargées. Le dernier fichier importé survit à un redémarrage."""

    def __init__(self, dossier_donnees):
        self.config = charger_config()
        self.verrou_rapports = Lock()
        self.verrou_experience = Lock()
        self.fichier_import = Path(dossier_donnees) / "import_courant.json"
        if not self.reprendre_import():
            self.remplacer(charger_demo(self.config))

    def lire(self, texte, nom):
        return analyser_texte(texte, nom, self.config["ignorer_week_ends"])

    def reprendre_import(self):
        if not self.fichier_import.exists():
            return False
        try:
            contenu = json.loads(self.fichier_import.read_text(encoding="utf-8"))
            self.remplacer(self.lire(contenu["texte"], contenu["nom"]))
        except (ValueError, KeyError, TypeError, OSError, ErreurDonnees):
            journal.exception("Dernier import illisible : données de démonstration chargées")
            return False
        journal.info("Import repris : %s", contenu["nom"])
        return True

    def importer(self, texte, nom):
        donnees = self.lire(texte, nom)
        self.fichier_import.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.fichier_import.with_suffix(".tmp")
        temporaire.write_text(
            json.dumps({"nom": nom, "texte": texte}, ensure_ascii=False), encoding="utf-8"
        )
        temporaire.replace(self.fichier_import)
        self.remplacer(donnees)
        journal.info("Import de %s : %d relevés valides", nom, donnees["nb_valides"])

    def revenir_a_la_demo(self):
        self.remplacer(charger_demo(self.config))
        self.fichier_import.unlink(missing_ok=True)

    def remplacer(self, donnees):
        # Tout est calculé avant l'affectation : une erreur laisse l'ancien état intact.
        self.contenu = (donnees, analyser_marche(donnees, self.config))


def creer_application(dossier_sorties=DOSSIER_SORTIES, dossier_donnees=DOSSIER_DONNEES):
    app = FastAPI(
        title="Plateforme d'analyse des tendances du marché",
        description="Analyse descriptive des tendances, comparaison de seuils et alertes.",
        version=VERSION,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hotes_autorises())
    etat = Etat(dossier_donnees)
    dossier_sorties = Path(dossier_sorties)

    def lister_rapports():
        if not dossier_sorties.exists():
            return []
        fichiers = [f for f in dossier_sorties.iterdir() if f.suffix in EXTENSIONS]
        return [
            {"nom": f.name, "taille": f.stat().st_size, "modifie": f.stat().st_mtime}
            for f in sorted(fichiers)
        ]

    @app.middleware("http")
    async def proteger(requete: Request, suite):
        if requete.method != "GET" and not meme_origine(requete.headers):
            return JSONResponse({"detail": "Origine refusée."}, status_code=403)
        reponse = await suite(requete)
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["X-Frame-Options"] = "DENY"
        reponse.headers["Referrer-Policy"] = "same-origin"
        if requete.url.path != "/docs":  # cette page charge des fichiers externes
            reponse.headers["Content-Security-Policy"] = POLITIQUE_CONTENU
        if requete.url.path.startswith("/api/"):
            reponse.headers["Cache-Control"] = "no-store"
        return reponse

    @app.get("/api/sante")
    def sante():
        return {"etat": "ok", "version": VERSION}

    @app.get("/api/marche")
    def marche(seuil: Seuil):
        donnees, points = etat.contenu
        return {
            "source": donnees["source"],
            "demo": donnees["demo"],
            "nb_valides": donnees["nb_valides"],
            "nb_rejets": len(donnees["rejets"]),
            "config": etat.config,
            "actifs": [
                {
                    **resumer(actif, serie, seuil, etat.config),
                    "dates": [point["date"] for point in serie],
                    "serie": [point["prix"] for point in serie],
                }
                for actif, serie in points.items()
            ],
        }

    @app.get("/api/analyse")
    def analyse(actif: str, seuil: Seuil):
        _, points = etat.contenu
        if actif not in points:
            raise HTTPException(404, f"Actif inconnu : {actif}")
        serie = points[actif]
        return {
            "resume": resumer(actif, serie, seuil, etat.config),
            "points": serie,
            "signaux": detecter_signaux(serie, seuil),
        }

    @app.get("/api/comparaison")
    def comparaison(seuil_a: Seuil, seuil_b: Seuil):
        _, points = etat.contenu
        return {
            actif: comparer_seuils(serie, seuil_a, seuil_b, etat.config["signal_bref"])
            for actif, serie in points.items()
        }

    @app.get("/api/anomalies")
    def anomalies(actif: str, part: Annotated[float, Query(ge=1, le=15, allow_inf_nan=False)]):
        _, points = etat.contenu
        if actif not in points:
            raise HTTPException(404, f"Actif inconnu : {actif}")
        return {"actif": actif, **detecter_anomalies(points[actif], part, etat.config)}

    @app.get("/api/experience")
    def experience():
        # Le verrou évite de lancer deux fois le même calcul en parallèle.
        with etat.verrou_experience:
            return resultat_experience(etat.config)

    @app.get("/api/qualite")
    def qualite():
        donnees, points = etat.contenu
        return {
            "source": donnees["source"],
            "nb_lignes": donnees["nb_lignes"],
            "nb_valides": donnees["nb_valides"],
            "par_actif": {actif: len(serie) for actif, serie in points.items()},
            "rejets": donnees["rejets"],
            "trous": donnees["trous"],
        }

    @app.post("/api/import")
    async def importer(requete: Request, nom: str = "import.csv"):
        octets = b""
        async for morceau in requete.stream():
            octets += morceau
            if len(octets) > TAILLE_MAX:
                raise HTTPException(413, "Fichier trop volumineux (5 Mo au maximum).")
        try:
            await asyncio.to_thread(etat.importer, decoder(octets), nom[:100])
        except ErreurDonnees as erreur:
            raise HTTPException(422, str(erreur)) from None
        return qualite()

    @app.post("/api/demo")
    def revenir_a_la_demo():
        try:
            etat.revenir_a_la_demo()
        except ErreurDonnees as erreur:
            raise HTTPException(422, str(erreur)) from None
        return qualite()

    @app.get("/api/rapports")
    def rapports():
        try:
            alertes = lire_journal(dossier_sorties / "journal_alertes.json")
        except ErreurJournal as erreur:
            raise HTTPException(409, str(erreur)) from None
        return {"fichiers": lister_rapports(), "nb_alertes": len(alertes)}

    @app.post("/api/rapports")
    def generer(demande: DemandeRapports):
        donnees, points = etat.contenu
        config = {**etat.config, "seuil_a": demande.seuil_a, "seuil_b": demande.seuil_b}
        with etat.verrou_rapports:
            try:
                resultat = generer_tout(dossier_sorties, donnees, points, config)
            except ErreurJournal as erreur:
                raise HTTPException(409, str(erreur)) from None
            except PermissionError as erreur:
                raise HTTPException(
                    409, f"Fermez ce fichier puis recommencez : {Path(erreur.filename or '').name}"
                ) from None
        return {
            "nouvelles": resultat["nouvelles"],
            "fichiers": lister_rapports(),
            "nb_alertes": len(lire_journal(dossier_sorties / "journal_alertes.json")),
        }

    @app.get("/api/rapports/{nom}")
    def telecharger(nom: str):
        # On ne sert que les fichiers listés : impossible de sortir du dossier.
        if nom not in {fichier["nom"] for fichier in lister_rapports()}:
            raise HTTPException(404, "Rapport introuvable.")
        return FileResponse(dossier_sorties / nom, filename=nom)

    @app.websocket("/ws/simulation")
    async def simulation(prise: WebSocket):
        """Rejoue l'historique jour par jour.

        Chaque jour, le moteur ne reçoit que les relevés déjà « arrivés » :
        aucune donnée future ne peut influencer un signal.
        """
        if not meme_origine(prise.headers):
            await prise.close(code=1008)
            return
        await prise.accept()
        try:
            seuil = valider_seuil(prise.query_params.get("seuil", etat.config["seuil_a"]))
        except ErreurConfig as erreur:
            await prise.send_json({"type": "erreur", "message": str(erreur)})
            await prise.close()
            return

        _, marche_complet = etat.contenu
        dates = sorted({p["date"] for serie in marche_complet.values() for p in serie})
        reglages = {"pause": False, "vitesse": 4.0}
        reprise = asyncio.Event()
        reprise.set()

        async def ecouter():
            while True:
                ordre = await prise.receive_json()
                if not isinstance(ordre, dict):
                    continue
                if ordre.get("action") == "pause":
                    reprise.clear()
                elif ordre.get("action") == "reprendre":
                    reprise.set()
                elif ordre.get("action") == "vitesse":
                    valeur = ordre.get("valeur")
                    if isinstance(valeur, int | float) and 0.5 <= valeur <= 60:
                        reglages["vitesse"] = float(valeur)

        async def diffuser():
            await prise.send_json(
                {"type": "debut", "actifs": list(marche_complet), "total": len(dates)}
            )
            avancement = dict.fromkeys(marche_complet, 0)
            nb_signaux = dict.fromkeys(marche_complet, 0)
            for rang, jour in enumerate(dates, start=1):
                await reprise.wait()
                releves, nouveaux = {}, []
                for actif, serie in marche_complet.items():
                    position = avancement[actif]
                    if position < len(serie) and serie[position]["date"] == jour:
                        avancement[actif] += 1
                        releves[actif] = serie[position]
                        signaux = detecter_signaux(serie[: position + 1], seuil)
                        for signal in signaux[nb_signaux[actif] :]:
                            nouveaux.append({"actif": actif, **signal})
                        nb_signaux[actif] = len(signaux)
                await prise.send_json(
                    {
                        "type": "jour",
                        "rang": rang,
                        "date": jour,
                        "releves": releves,
                        "nouveaux": nouveaux,
                    }
                )
                await asyncio.sleep(1 / reglages["vitesse"])
            await prise.send_json({"type": "fin"})

        taches = [asyncio.create_task(ecouter()), asyncio.create_task(diffuser())]
        try:
            await asyncio.wait(taches, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for tache in taches:
                tache.cancel()
            resultats = await asyncio.gather(*taches, return_exceptions=True)
        for resultat in resultats:
            attendues = (WebSocketDisconnect, asyncio.CancelledError, ValueError, RuntimeError)
            if isinstance(resultat, BaseException) and not isinstance(resultat, attendues):
                raise resultat
        if prise.client_state.name == "CONNECTED":
            await prise.close()

    if DOSSIER_INTERFACE.exists():
        app.mount("/", StaticFiles(directory=DOSSIER_INTERFACE, html=True), name="interface")
    return app
