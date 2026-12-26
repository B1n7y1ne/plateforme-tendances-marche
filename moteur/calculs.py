"""Formules de base, écrites à la main (sans numpy ni pandas)."""


def variation(precedente, actuelle):
    """Variation en % entre deux valeurs successives.

    Règle : si la valeur précédente est absente ou nulle, la variation n'est
    pas calculable. On renvoie None, surtout pas 0 qui voudrait dire « stable ».
    """
    if precedente is None or precedente == 0:
        return None
    return (actuelle - precedente) / precedente * 100


def moyenne_mobile(valeurs, periode):
    """Moyenne des `periode` dernières observations, pour chaque position.

    Tant qu'il n'y a pas assez d'observations, le résultat est None.
    """
    if periode < 1:
        raise ValueError("La période doit être supérieure ou égale à 1.")
    moyennes = []
    for i in range(len(valeurs)):
        if i + 1 < periode:
            moyennes.append(None)
            continue
        somme = 0
        for j in range(i - periode + 1, i + 1):
            somme += valeurs[j]
        moyennes.append(somme / periode)
    return moyennes


def ecart_relatif(courte, longue):
    """Écart en % entre la moyenne courte et la moyenne longue."""
    if courte is None or longue is None or longue == 0:
        return None
    # L'arrondi efface les erreurs minuscules des nombres décimaux
    # (0,1 + 0,2 ne vaut pas exactement 0,3), qui créeraient de faux signaux.
    return round((courte - longue) / longue * 100, 10)
