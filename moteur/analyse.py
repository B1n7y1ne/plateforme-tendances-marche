"""Assemble les calculs pour un actif, puis pour tout le marché."""

from .calculs import ecart_relatif, moyenne_mobile, variation
from .signaux import detecter_signaux, suivre_positions


def construire_points(releves, config):
    """Ajoute à chaque relevé ses variations, ses moyennes et leur écart."""
    prix = [releve["prix"] for releve in releves]
    courtes = moyenne_mobile(prix, config["moyenne_courte"])
    longues = moyenne_mobile(prix, config["moyenne_longue"])
    points = []
    precedent = {"prix": None, "volume": None}
    for i, releve in enumerate(releves):
        points.append(
            {
                "date": releve["date"],
                "prix": releve["prix"],
                "volume": releve["volume"],
                "variation": variation(precedent["prix"], releve["prix"]),
                "variation_volume": variation(precedent["volume"], releve["volume"]),
                "mm_courte": courtes[i],
                "mm_longue": longues[i],
                "ecart": ecart_relatif(courtes[i], longues[i]),
            }
        )
        precedent = releve
    return points


def resumer(actif, points, seuil, config):
    """Chiffres clés d'un actif, pour la vue d'ensemble."""
    prix = [point["prix"] for point in points]
    signaux = detecter_signaux(points, seuil)
    notables = 0
    for point in points:
        if (
            point["variation"] is not None
            and abs(point["variation"]) >= config["variation_notable"]
        ):
            notables += 1
    dernier = points[-1]
    return {
        "actif": actif,
        "nb_releves": len(points),
        "date": dernier["date"],
        "prix": dernier["prix"],
        "variation": dernier["variation"],
        "variation_totale": variation(prix[0], prix[-1]) if len(prix) > 1 else None,
        "minimum": min(prix),
        "maximum": max(prix),
        "volume_moyen": sum(point["volume"] for point in points) / len(points),
        "position": suivre_positions(points, seuil)[-1],
        "serie_trop_courte": len(points) < config["moyenne_longue"],
        "nb_signaux": len(signaux),
        "dernier_signal": signaux[-1] if signaux else None,
        "variations_notables": notables,
    }


def analyser_marche(donnees, config):
    """Calcule les points de chaque actif : {actif: [points]}."""
    return {
        actif: construire_points(releves, config) for actif, releves in donnees["releves"].items()
    }
