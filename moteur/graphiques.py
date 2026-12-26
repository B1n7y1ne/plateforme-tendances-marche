"""Graphiques du rapport, avec matplotlib.

On utilise la classe Figure directement (et non pyplot), car le serveur web
peut dessiner depuis plusieurs fils d'exécution.
"""

from datetime import date

from matplotlib.dates import DateFormatter, MonthLocator
from matplotlib.figure import Figure

ENCRE = "#191919"
ENCRE_2 = "#666666"
GRILLE = "#e7e7e7"
COULEUR_COURTE = "#257de0"
COULEUR_LONGUE = "#f47230"
COULEUR_HAUSSE = "#008a17"
COULEUR_BAISSE = "#dc3c3d"
COULEUR_SEUIL_BAS = "#00b894"
COULEUR_SEUIL_HAUT = "#6a4ce2"

MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin"]
MOIS += ["juil.", "août", "sept.", "oct.", "nov.", "déc."]


def formater_date(jour):
    """2026-08-01 devient 01/08/2026."""
    annee, mois, numero = jour.split("-")
    return f"{numero}/{mois}/{annee}"


def habiller(axe, titre, unite):
    """Applique le même style à tous les graphiques."""
    axe.set_title(titre, loc="left", fontsize=11, color=ENCRE, fontweight="bold", pad=12)
    axe.set_ylabel(unite, color=ENCRE_2, fontsize=9)
    axe.grid(axis="y", color=GRILLE, linewidth=0.8)
    axe.set_axisbelow(True)
    axe.tick_params(colors=ENCRE_2, labelsize=8, length=0)
    for cote in ("top", "right", "left"):
        axe.spines[cote].set_visible(False)
    axe.spines["bottom"].set_color("#c2c2c2")


def axe_des_dates(axe, dates):
    """Un repère par mois si la série est assez longue."""
    if (dates[-1] - dates[0]).days > 62:
        axe.xaxis.set_major_locator(MonthLocator())
        axe.xaxis.set_major_formatter(lambda x, _: MOIS[_mois(x)])
    else:
        axe.xaxis.set_major_formatter(DateFormatter("%d/%m"))


def _mois(x):
    from matplotlib.dates import num2date

    return num2date(x).month - 1


def tracer_actif(figure, zones, actif, points, signaux, config):
    """Prix, moyennes et signaux en haut ; volumes en bas."""
    haut, bas = zones
    dates = [date.fromisoformat(point["date"]) for point in points]
    courte, longue = config["moyenne_courte"], config["moyenne_longue"]

    haut.plot(dates, [p["prix"] for p in points], color="#9a9a9a", linewidth=1, label="Prix")
    # None devient « nan » : la courbe commence seulement quand la moyenne existe.
    for cle, couleur, nom in (
        ("mm_courte", COULEUR_COURTE, f"Moyenne {courte} obs."),
        ("mm_longue", COULEUR_LONGUE, f"Moyenne {longue} obs."),
    ):
        valeurs = [float("nan") if p[cle] is None else p[cle] for p in points]
        haut.plot(dates, valeurs, color=couleur, linewidth=1.8, label=nom)
    for sens, marque, couleur, nom in (
        ("haussier", "^", COULEUR_HAUSSE, "Signal haussier"),
        ("baissier", "v", COULEUR_BAISSE, "Signal baissier"),
    ):
        choisis = [signal for signal in signaux if signal["type"] == sens]
        if choisis:
            haut.scatter(
                [date.fromisoformat(signal["date"]) for signal in choisis],
                [signal["mm_courte"] for signal in choisis],
                marker=marque,
                s=70,
                color=couleur,
                edgecolors="white",
                linewidths=1.2,
                zorder=5,
                label=nom,
            )
    habiller(haut, f"{actif} : prix et moyennes mobiles", "Prix")
    haut.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=5, frameon=False, fontsize=8)
    axe_des_dates(haut, dates)

    bas.bar(dates, [p["volume"] for p in points], color="#9dc8f7", width=0.75)
    habiller(bas, f"{actif} : volumes échangés", "Volume (unités)")
    bas.yaxis.set_major_formatter(lambda y, _: f"{y:,.0f}".replace(",", " "))
    axe_des_dates(bas, dates)


def figure_actif(actif, points, signaux, config):
    figure = Figure(figsize=(10, 6.6), layout="constrained")
    zones = figure.subplots(2, 1, height_ratios=[3, 1])
    tracer_actif(figure, zones, actif, points, signaux, config)
    return figure


def tracer_comparaison(axe, comparaisons):
    """Nombre de signaux par actif, sous chacun des deux seuils."""
    actifs = list(comparaisons)
    premier = comparaisons[actifs[0]]
    largeur = 0.36
    for decalage, cle, seuil, couleur in (
        (-0.19, "nb_bas", premier["seuil_bas"], COULEUR_SEUIL_BAS),
        (0.19, "nb_haut", premier["seuil_haut"], COULEUR_SEUIL_HAUT),
    ):
        barres = axe.bar(
            [i + decalage for i in range(len(actifs))],
            [comparaisons[actif][cle] for actif in actifs],
            width=largeur,
            color=couleur,
            label=f"Seuil {seuil:g} %".replace(".", ","),
        )
        axe.bar_label(barres, fontsize=9, color=ENCRE, padding=2)
    axe.set_xticks(range(len(actifs)), actifs)
    axe.yaxis.get_major_locator().set_params(integer=True)
    axe.margins(y=0.15)
    habiller(axe, "Nombre de signaux selon le seuil", "Signaux (nombre)")
    axe.legend(loc="upper right", frameon=False, fontsize=9, ncol=2, bbox_to_anchor=(1, 1.13))


def figure_comparaison(comparaisons):
    figure = Figure(figsize=(10, 4.6), layout="constrained")
    tracer_comparaison(figure.subplots(), comparaisons)
    return figure
