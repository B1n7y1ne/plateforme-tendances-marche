"""Journal des alertes : une même alerte n'est enregistrée qu'une seule fois,
même si le programme est relancé."""

import json
from pathlib import Path


class ErreurJournal(Exception):
    """Le fichier du journal est illisible."""


def cle_alerte(alerte):
    """Ce qui identifie une alerte : actif, date, sens et réglages utilisés."""
    return (
        alerte["actif"],
        alerte["date"],
        alerte["type"],
        alerte["seuil"],
        alerte["periodes"],
    )


def lire_journal(chemin):
    chemin = Path(chemin)
    if not chemin.exists():
        return []
    try:
        alertes = json.loads(chemin.read_text(encoding="utf-8"))
        for alerte in alertes:
            cle_alerte(alerte)
    except (ValueError, KeyError, TypeError):
        raise ErreurJournal(
            f"{chemin.name} est illisible. Renommez-le ou supprimez-le, puis recommencez."
        ) from None
    return alertes


def enregistrer_nouvelles(chemin, candidates):
    """Ajoute au journal les alertes encore inconnues et renvoie celles-ci."""
    chemin = Path(chemin)
    alertes = lire_journal(chemin)
    connues = {cle_alerte(alerte) for alerte in alertes}
    nouvelles = []
    for alerte in candidates:
        if cle_alerte(alerte) not in connues:
            connues.add(cle_alerte(alerte))
            nouvelles.append(alerte)
    if nouvelles:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        # Écriture dans un fichier temporaire : une coupure n'abîme pas le journal.
        temporaire = chemin.with_suffix(".tmp")
        temporaire.write_text(
            json.dumps(alertes + nouvelles, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporaire.replace(chemin)
    return nouvelles
