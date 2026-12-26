# Plateforme d'analyse des tendances du marché

Application web qui contrôle des relevés de prix, calcule des moyennes mobiles, signale les
changements de tendance et repère les jours inhabituels. Elle décrit le passé : elle ne fournit ni
prévision ni conseil d'investissement.

## Aperçu

![Page Marché : évolution d'un actif et résumé des cinq actifs suivis](docs/captures/01_marche.png)

| Analyse d'un actif | Comparaison de deux seuils |
|---|---|
| ![Prix, moyennes mobiles, volumes et signaux d'un actif](docs/captures/02_analyse.png) | ![Écart entre les moyennes et signaux à deux seuils](docs/captures/03_seuils.png) |

| Simulation en direct | Anomalies IA |
|---|---|
| ![Historique rejoué jour par jour avec la liste des alertes](docs/captures/04_simulation.png) | ![Jours inhabituels repérés par le modèle et par la règle simple](docs/captures/05_anomalies_ia.png) |

| Qualité des données | Rapports et alertes |
|---|---|
| ![Lignes rejetées avec leur motif](docs/captures/06_donnees.png) | ![Liste des fichiers créés](docs/captures/07_rapports.png) |

<details>
<summary>Thème clair</summary>

![Page Marché avec le thème clair](docs/captures/08_theme_clair.png)

</details>

Les captures montrent les données de démonstration, qui sont fictives.

## Fonctions

| Page | Contenu |
|---|---|
| Marché | Vue d'ensemble, évolutions comparées en base 100 |
| Analyse | Prix, moyennes mobiles, volumes et signaux d'un actif |
| Seuils | Effet de deux seuils sur les signaux : nombre, confirmation, retard |
| Simulation | Historique rejoué jour par jour, sans information future |
| Anomalies IA | Jours inhabituels selon Isolation Forest, comparé à une règle statistique |
| Données | Import CSV, lignes rejetées avec leur motif, jours sans relevé |
| Rapports | PDF, CSV, graphiques, journal des alertes et e-mail prêt à envoyer |

## Installation

**Windows** : installez Python 3.12 ou plus récent, puis double-cliquez sur `lancer.bat`. Le premier
lancement installe les bibliothèques ; il demande internet et peut durer plusieurs minutes.

**Autres systèmes** :

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py web
```

**Docker** : `docker compose up -d --build`

L'application s'ouvre sur <http://127.0.0.1:8024>. Après l'installation, elle fonctionne sans
internet, sauf la page `/docs` qui présente l'API.

| Commande | Effet |
|---|---|
| `python main.py web` | Application web (`--sans-navigateur` pour un serveur) |
| `python main.py` | Menu en console |
| `python main.py tests` | Cas de test documentés, écrits dans `docs/tableau_des_tests.md` |

## Importer vos données

Colonnes `date` (AAAA-MM-JJ), `actif`, `prix`, `volume`, 5 Mo au maximum. Le séparateur peut être
`,` ou `;`. Avec `;`, les prix peuvent s'écrire avec une virgule (`12,50`).

Au premier démarrage, l'application affiche des données de démonstration fictives. Le dernier
fichier importé est conservé et rechargé à chaque démarrage. Le bouton « Données de démo » l'efface
de l'application ; votre fichier d'origine n'est pas touché.

## Réglages

`config.json`, relu au démarrage :

| Paramètre | Valeur | Rôle |
|---|---|---|
| `moyenne_courte`, `moyenne_longue` | 5 et 10 | Nombre d'observations des moyennes |
| `seuil_a`, `seuil_b` | 0,5 et 2 % | Seuils comparés ; le plus bas sert aux alertes des rapports |
| `variation_notable` | 4 % | Variation quotidienne comptée comme notable |
| `signal_bref` | 5 | Un signal inversé avant ce nombre d'observations est dit bref |
| `part_anomalies` | 5 % | Part de jours signalés comme inhabituels |
| `nb_arbres` | 100 | Nombre d'arbres du modèle Isolation Forest |
| `ignorer_week_ends` | `false` | `true` si le marché est fermé le week-end |
| `graine` | 24 | Rend les données de démonstration et le modèle reproductibles |
| `email_expediteur`, `email_destinataire` | adresses d'exemple | **À remplacer par les vôtres** |

Variables d'environnement :

| Variable | Défaut | Rôle |
|---|---|---|
| `TENDANCES_HOTE` | `127.0.0.1` | Adresse d'écoute |
| `TENDANCES_PORT` | `8024` | Port |
| `TENDANCES_HOTES` | vide | Noms de domaine acceptés en plus de `localhost`, séparés par des virgules |

## Exploitation

- **Santé** : `GET /api/sante` renvoie `{"etat": "ok"}`.
- **Journal technique** : `journaux/application.log`, 5 fichiers de 1 Mo au maximum.
- **À sauvegarder** : `config.json`, `donnees/import_courant.json` et `sorties/`.
- **Recevoir de nouveau toutes les alertes** : supprimez `sorties/journal_alertes.json`.

### Sécurité

L'application n'a **ni comptes ni mot de passe**, et tous les visiteurs partagent les mêmes données.
Par défaut, elle n'est accessible que depuis l'ordinateur où elle tourne. Pour l'ouvrir à d'autres,
placez-la derrière un serveur qui gère le HTTPS et l'authentification, et déclarez votre domaine
dans `TENDANCES_HOTES`. Ne l'exposez jamais directement sur internet.

## Organisation

```
main.py            menu console et lancement du serveur
config.json        réglages
moteur/            calculs, règles, module IA et rapports
api/serveur.py     API web FastAPI, sans aucun calcul
interface/         interface React et TypeScript ; dist/ contient la version compilée
donnees/           données de démonstration et exemples d'import
sorties/           rapports et journal des alertes
tests/             tests automatisés
docs/              méthode et limites, tableau des tests, captures, exemples d'exports
```

## Développement

```
pip install -r requirements-dev.txt
pytest
ruff check .
cd interface && npm ci && npm run typecheck && npm run build
```
