# Méthode, résultats et limites

## Résultats sur les données de démonstration

Le fichier `donnees/releves.csv` contient 607 lignes : 600 relevés valides (120 par actif) et
7 lignes rejetées. Il manque 25 jours de relevés, répartis en 18 trous.

| Actif | Signaux à 0,5 % | Signaux à 2 % | Retard moyen (observations) |
|---|---|---|---|
| Aurora Énergie | 4 | 1 | 2,0 |
| Boréal Café | 10 | 5 | 1,4 |
| Cobalt Métaux | 5 | 1 | 12,0 |
| Delta Textile | 2 | 0 | non calculable |
| Écume Tech | 6 | 2 | 6,0 |
| **Total** | **27** | **9** | |

- Passer de 0,5 % à 2 % retient trois fois moins de signaux.
- En contrepartie, les signaux retenus arrivent plus tard : 12 observations pour Cobalt Métaux.
- Delta Textile varie trop peu pour franchir 2 %. Un seuil unique ne convient donc pas à tous.
- Aucun des deux seuils n'est « le bon » : le choix dépend du bruit que l'on accepte.

## Module IA : que vaut le modèle ?

La page Anomalies IA utilise Isolation Forest, un modèle d'apprentissage non supervisé de
scikit-learn. Pour chaque jour, il reçoit la variation du prix et le volume relatif. Il est
comparé à une règle simple : le plus grand écart à la moyenne, compté en écarts types.

**Évaluation** : 300 anomalies cachées dans 50 séries simulées. Chaque méthode signale
autant de jours qu'il y a d'anomalies cachées.

| Anomalie cachée | Modèle | Règle simple |
|---|---|---|
| Choc de prix | 79 sur 100 | **88 sur 100** |
| Pic de volume | 95 sur 100 | 96 sur 100 |
| Forte variation avec un volume faible | **86 sur 100** | 54 sur 100 |
| **Total** | **260 sur 300 (87 %)** | 238 sur 300 (79 %) |

- Le modèle est meilleur au total, grâce aux combinaisons inhabituelles : la règle regarde chaque
  mesure séparément, le modèle les regarde ensemble.
- Pour un simple choc de prix, la règle fait mieux. Un modèle plus complexe ne gagne pas toujours.
- Ces chiffres dépendent des anomalies simulées. Ils ne disent pas ce que
  le modèle vaudrait sur un marché réel.

## Choix de conception

| Cas | Règle |
|---|---|
| Valeur précédente nulle | Variation « non calculable », jamais 0 % |
| Jour manquant | Signalé, jamais remplacé ; les moyennes portent sur les observations présentes |
| Doublon contradictoire | Le premier relevé est conservé, le second est rejeté avec son motif |
| Écart égal au seuil | Zone neutre, la position précédente est conservée |
| Première position connue | Point de départ, pas un signal |

## Limites

- Les résultats ci-dessus viennent des données de démonstration, qui sont fictives. Ils ne disent rien
  d'un marché réel.
- Une moyenne mobile réagit en retard par construction. Un signal constate un changement passé.
- Après un trou, une moyenne sur 5 observations couvre plus de 5 jours.
- Un prix nul est accepté, mais il fait chuter les moyennes pendant 5 à 10 observations.
- Le modèle signale toujours la part de jours demandée, même si rien d'étrange ne s'est produit.
- Le modèle étudie toute la période d'un coup : il décrit le passé et ne sert pas dans la simulation.
- Il n'y a pas de flux en temps réel : les données arrivent par import CSV et la page Simulation rejoue
  l'historique jour par jour.
- L'e-mail est préparé, pas envoyé. Il faut l'ouvrir, le relire et l'envoyer soi-même.
- Un seul jeu de données est actif à la fois, partagé par tous les visiteurs, sans comptes utilisateurs.
- Le journal reconnaît une alerte à l'actif, la date, le sens, le seuil et les périodes. Deux
  fichiers différents avec les mêmes actifs et les mêmes dates partageraient donc leurs alertes.
