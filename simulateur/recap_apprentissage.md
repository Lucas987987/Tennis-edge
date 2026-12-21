# Récapitulatif de l’apprentissage — 2026-W52

Généré le 2026-12-21T12:28:22+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Match Charting, densite_air.
- **Apprentissage sur nos propres pronostics** : non_adopte — 2543/400 matchs documentés ; en attente : 0 nouveaux matchs depuis le dernier jugement (il en faut 30)
- **Pronostics récents évalués** : 2539 matchs ; exactitude de la combinaison 68.69 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **9609** matchs d’apprentissage et **1898** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.6314 | 0.61014 | 0.02126 |
| Exactitude | 64.5 % | 65.8 % | 1.3 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3706 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3706 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3706 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2539 | 0.580729 | 0.199287 | 68.69 % | 3.12 % | 4.814009 |

## Recalibrage : décisions séparées

Direct : **2543** pronostics sur **9** semaine(s). Rejoué : **7747** pronostics sur **20** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.007458 | 1/3 | non |
| direct | Isotone | confirmation | -0.039358 | 0/3 | non |
| direct | Régression logistique | confirmation | -0.000936 | 1/3 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001943 | 4/9 | non |
| rejoue | Isotone | confirmation | -0.046974 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001778 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : profils_hierarchiques.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2539 matchs ; alertes : aucune.
- **Empreinte du champion** : `8b76bd407f69f0eb93ef44a9aef660510977f93e7bdcc3fff666be45132b08fa`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
