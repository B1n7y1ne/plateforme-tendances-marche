"""Détection des croisements et comparaison de deux seuils."""

HAUSSIER = "haussier"
BAISSIER = "baissier"
NEUTRE = "neutre"


def position(ecart, seuil):
    """Situe la moyenne courte par rapport à la longue, avec une zone neutre."""
    if ecart is None:
        return None
    if ecart > seuil:
        return HAUSSIER
    if ecart < -seuil:
        return BAISSIER
    return NEUTRE


def suivre_positions(points, seuil):
    """Position retenue à chaque date : la zone neutre garde la précédente."""
    retenues = []
    actuelle = None
    for point in points:
        nouvelle = position(point["ecart"], seuil)
        if nouvelle in (HAUSSIER, BAISSIER):
            actuelle = nouvelle
        retenues.append(actuelle)
    return retenues


def detecter_signaux(points, seuil):
    """Liste uniquement les changements de position.

    - La première position connue sert de point de départ : ce n'est pas un signal.
    - Rester dans la même position ne crée jamais de second signal.
    """
    signaux = []
    precedente = None
    for i, actuelle in enumerate(suivre_positions(points, seuil)):
        if precedente is not None and actuelle != precedente:
            point = points[i]
            signaux.append(
                {
                    "indice": i,
                    "date": point["date"],
                    "type": actuelle,
                    "prix": point["prix"],
                    "mm_courte": point["mm_courte"],
                    "mm_longue": point["mm_longue"],
                    "ecart": point["ecart"],
                    "seuil": seuil,
                }
            )
        precedente = actuelle

    # Durée : nombre d'observations avant le signal suivant (None si en cours).
    for signal, suivant in zip(signaux, signaux[1:]):
        signal["duree"] = suivant["indice"] - signal["indice"]
    if signaux:
        signaux[-1]["duree"] = None
    return signaux


def compter_brefs(signaux, limite):
    """Compte les signaux annulés en moins de `limite` observations."""
    nombre = 0
    for signal in signaux:
        if signal["duree"] is not None and signal["duree"] < limite:
            nombre += 1
    return nombre


def comparer_seuils(points, seuil_1, seuil_2, limite_bref=5):
    """Compare les signaux du seuil le plus bas à ceux du plus élevé.

    Chaque signal du seuil bas est soit confirmé au seuil élevé (avec un
    retard en observations), soit non retenu avant le signal suivant.
    """
    bas, haut = sorted([seuil_1, seuil_2])
    signaux_bas = detecter_signaux(points, bas)
    signaux_haut = detecter_signaux(points, haut)

    details = []
    for k, signal in enumerate(signaux_bas):
        fin = signaux_bas[k + 1]["indice"] if k + 1 < len(signaux_bas) else len(points)
        confirmation = None
        for candidat in signaux_haut:
            if signal["indice"] <= candidat["indice"] < fin:
                confirmation = candidat
                break
        details.append(
            {
                "date": signal["date"],
                "type": signal["type"],
                "duree": signal["duree"],
                "confirme": confirmation is not None,
                "date_confirmation": confirmation["date"] if confirmation else None,
                "retard": confirmation["indice"] - signal["indice"] if confirmation else None,
            }
        )

    retards = [detail["retard"] for detail in details if detail["confirme"]]
    return {
        "seuil_bas": bas,
        "seuil_haut": haut,
        "signaux_bas": signaux_bas,
        "signaux_haut": signaux_haut,
        "nb_bas": len(signaux_bas),
        "nb_haut": len(signaux_haut),
        "brefs_bas": compter_brefs(signaux_bas, limite_bref),
        "brefs_haut": compter_brefs(signaux_haut, limite_bref),
        "nb_confirmes": len(retards),
        "nb_non_retenus": len(details) - len(retards),
        "retard_moyen": sum(retards) / len(retards) if retards else None,
        "details": details,
    }
