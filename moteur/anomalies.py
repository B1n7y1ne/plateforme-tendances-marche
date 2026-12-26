"""Module IA : repérer les jours inhabituels avec scikit-learn.

Deux méthodes classent les jours du plus inhabituel au plus ordinaire :
- un modèle d'apprentissage non supervisé, Isolation Forest ;
- une règle statistique simple, qui sert de point de comparaison.

Un jour « inhabituel » se distingue des autres jours du même actif. Ce n'est
ni une erreur certaine, ni une prévision.
"""

import random
from datetime import timedelta
from functools import lru_cache

from .analyse import construire_points
from .generation import ACTIFS, DATE_DEBUT, NB_RELEVES, generer_serie

MINIMUM_JOURS = 30
METHODES = ("modele", "regle")


def preparer(points, periode):
    """Décrit chaque jour par deux nombres, sans utiliser les jours suivants.

    - la variation du prix en % ;
    - le volume relatif : volume du jour / volume moyen des `periode` jours d'avant.
    """
    jours = []
    for i in range(periode, len(points)):
        point = points[i]
        moyenne = sum(p["volume"] for p in points[i - periode : i]) / periode
        if point["variation"] is None or moyenne == 0:
            continue
        jours.append(
            {
                "indice": i,
                "date": point["date"],
                "prix": point["prix"],
                "variation": point["variation"],
                "volume_relatif": point["volume"] / moyenne,
            }
        )
    return jours


def scores_modele(tableau, config):
    """Score d'Isolation Forest : plus il est proche de 1, plus le jour est isolé.

    Le modèle découpe les données au hasard dans de nombreux arbres. Un jour
    inhabituel se retrouve seul après peu de découpes.
    """
    # Importé ici : le reste de l'application fonctionne sans scikit-learn.
    from sklearn.ensemble import IsolationForest

    modele = IsolationForest(n_estimators=config["nb_arbres"], random_state=config["graine"])
    modele.fit(tableau)
    return [float(score) for score in -modele.score_samples(tableau)]


def scores_regle(tableau):
    """Plus grand écart à la moyenne, compté en écarts types (« score z »)."""
    scores = [0.0] * len(tableau)
    for colonne in range(len(tableau[0])):
        valeurs = [ligne[colonne] for ligne in tableau]
        moyenne = sum(valeurs) / len(valeurs)
        ecart_type = (sum((v - moyenne) ** 2 for v in valeurs) / len(valeurs)) ** 0.5
        if ecart_type > 0:
            for i, valeur in enumerate(valeurs):
                scores[i] = max(scores[i], abs(valeur - moyenne) / ecart_type)
    return scores


def plus_eleves(scores, nombre):
    """Positions des `nombre` scores les plus élevés ; à égalité, le jour le plus ancien."""
    ordre = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    return set(ordre[:nombre])


def detecter_anomalies(points, part, config):
    """Signale la même part de jours (en %) avec chacune des deux méthodes."""
    jours = preparer(points, config["moyenne_longue"])
    if len(jours) < MINIMUM_JOURS:
        return {"suffisant": False, "minimum": MINIMUM_JOURS, "jours": jours, "nb_signales": 0}

    tableau = [[jour["variation"], jour["volume_relatif"]] for jour in jours]
    scores = {"modele": scores_modele(tableau, config), "regle": scores_regle(tableau)}
    nombre = max(1, round(len(jours) * part / 100))
    for methode in METHODES:
        retenus = plus_eleves(scores[methode], nombre)
        for i, jour in enumerate(jours):
            jour[f"score_{methode}"] = scores[methode][i]
            jour[f"signale_{methode}"] = i in retenus
    return {
        "suffisant": True,
        "minimum": MINIMUM_JOURS,
        "jours": jours,
        "nb_signales": nombre,
        "nb_communs": sum(j["signale_modele"] and j["signale_regle"] for j in jours),
    }


# --- Expérience : que vaut le modèle face à la règle simple ? ---

TYPES_ANOMALIES = {
    "prix": "Choc de prix",
    "volume": "Pic de volume",
    "discret": "Forte variation avec un volume faible",
}


def serie_avec_anomalies(alea, description, nb_par_type=2):
    """Crée une série fictive et y cache des anomalies dont on connaît la date."""
    nom, prix_depart, agitation, volume_moyen, phases = description
    serie = generer_serie(alea, prix_depart, agitation, volume_moyen, phases)[:NB_RELEVES]
    prix = [p for p, _ in serie]
    volumes = [v for _, v in serie]

    # Jours tirés à au moins 3 jours d'écart, après la période de calcul du volume.
    positions = alea.sample(range(12, NB_RELEVES, 3), nb_par_type * len(TYPES_ANOMALIES))
    cachees = {}
    for rang, position in enumerate(positions):
        genre = list(TYPES_ANOMALIES)[rang % len(TYPES_ANOMALIES)]
        cachees[position] = genre
        sens = alea.choice([-1, 1])
        if genre == "prix":
            choc = sens * 4 * agitation
        elif genre == "discret":
            choc = sens * 2.5 * agitation
            volumes[position] = int(volumes[position] * 0.4)
        else:
            choc = 0
            volumes[position] = int(volumes[position] * 2.5)
        for j in range(position, NB_RELEVES):  # le choc change tous les prix suivants
            prix[j] = round(prix[j] * (1 + choc / 100), 2)

    releves = [
        {
            "date": (DATE_DEBUT + timedelta(days=i)).isoformat(),
            "actif": nom,
            "prix": prix[i],
            "volume": volumes[i],
        }
        for i in range(NB_RELEVES)
    ]
    return releves, cachees


def evaluer(config, repetitions=10):
    """Compte les anomalies cachées retrouvées par chaque méthode.

    Chaque méthode signale autant de jours qu'il y a d'anomalies cachées :
    la comparaison est donc équitable.
    """
    total = dict.fromkeys(TYPES_ANOMALIES, 0)
    trouvees = {methode: dict.fromkeys(TYPES_ANOMALIES, 0) for methode in METHODES}
    nb_series = 0
    for repetition in range(repetitions):
        for rang, description in enumerate(ACTIFS):
            alea = random.Random(1000 + repetition * len(ACTIFS) + rang)
            releves, cachees = serie_avec_anomalies(alea, description)
            points = construire_points(releves, config)
            jours = preparer(points, config["moyenne_longue"])
            tableau = [[jour["variation"], jour["volume_relatif"]] for jour in jours]
            scores = {"modele": scores_modele(tableau, config), "regle": scores_regle(tableau)}
            nb_series += 1
            for genre in cachees.values():
                total[genre] += 1
            for methode in METHODES:
                for i in plus_eleves(scores[methode], len(cachees)):
                    genre = cachees.get(jours[i]["indice"])
                    if genre:
                        trouvees[methode][genre] += 1
    return {
        "nb_series": nb_series,
        "nb_cachees": sum(total.values()),
        "types": [
            {
                "nom": nom,
                "total": total[genre],
                "modele": trouvees["modele"][genre],
                "regle": trouvees["regle"][genre],
            }
            for genre, nom in TYPES_ANOMALIES.items()
        ],
        "modele": sum(trouvees["modele"].values()),
        "regle": sum(trouvees["regle"].values()),
    }


@lru_cache(maxsize=4)
def evaluer_une_fois(moyenne_courte, moyenne_longue, nb_arbres, graine):
    """Garde le résultat en mémoire : l'expérience dure quelques secondes."""
    return evaluer(
        {
            "moyenne_courte": moyenne_courte,
            "moyenne_longue": moyenne_longue,
            "nb_arbres": nb_arbres,
            "graine": graine,
        }
    )


def resultat_experience(config):
    cles = ("moyenne_courte", "moyenne_longue", "nb_arbres", "graine")
    return evaluer_une_fois(*(config[cle] for cle in cles))
