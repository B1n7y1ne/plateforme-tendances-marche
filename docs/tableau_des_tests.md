# Tableau des tests

Fichier produit par `python main.py tests`. Les résultats obtenus sont calculés à chaque exécution.

| N° | Type | Cas | Entrée | Attendu | Obtenu | Bilan |
|---|---|---|---|---|---|---|
| 1 | Normal | Moyennes et écart vérifiés à la main | Prix : 10, 12, 11, 13, 14, 15, 16, 15, 17, 17 | 16,0, 14,0, 14,29 | 16,0, 14,0, 14,29 | Conforme |
| 2 | Normal | Croisement haussier | Écarts : −1, −2, +1, +2 % ; seuil 0,5 % | 2026-01-03, haussier | 2026-01-03, haussier | Conforme |
| 3 | Normal | Comparaison de deux seuils : signaux bas, hauts, confirmés, retard | Écarts : −3, +1, +1, +3, −1, +1, −3 % ; seuils 0,5 et 2 % | 4, 2, 2, 1,0 | 4, 2, 2, 1,0 | Conforme |
| 4 | Limite | Série trop courte | 9 prix ; moyennes sur 5 puis sur 10 | 26,0, non calculable | 26,0, non calculable | Conforme |
| 5 | Limite | Jours sans changement de signal | Écarts : −1, +1, +1,2, +0,1, +1,5 % ; seuil 0,5 % | 1 | 1 | Conforme |
| 6 | Limite | Valeur précédente nulle | Prix de 0 puis 12 | non calculable | non calculable | Conforme |
| 7 | Limite | Même alerte enregistrée deux fois | Le programme est relancé sur les mêmes données | 1, 0 | 1, 0 | Conforme |
| 8 | Limite | Doublon et trou de deux jours | Le 01/01 en double, puis le 04/01 | 2, doublon identique, 2 | 2, doublon identique, 2 | Conforme |
| 9 | Erreur | Lignes invalides écartées avec leur motif | Date 2026-02-30, puis prix −4 | 1, date invalide, prix négatif | 1, date invalide, prix négatif | Conforme |
| 10 | Erreur | Fichier vide | Fichier sans contenu | Le fichier est vide. | Le fichier est vide. | Conforme |
| 11 | Erreur | Fichier absent | absent.csv | Fichier introuvable : absent.csv | Fichier introuvable : absent.csv | Conforme |
| 12 | Erreur | Colonne absente | En-têtes : date, actif, prix | Colonne(s) absente(s) : volume. | Colonne(s) absente(s) : volume. | Conforme |

**12 cas conformes sur 12.**

## Vérification à la main (cas 1)

- Moyenne 5 : (15 + 16 + 15 + 17 + 17) / 5 = 80 / 5 = **16**
- Moyenne 10 : (10 + 12 + 11 + 13 + 14 + 15 + 16 + 15 + 17 + 17) / 10 = 140 / 10 = **14**
- Écart : (16 − 14) / 14 × 100 = **14,29 %**, donc une position haussière au seuil de 2 %.
