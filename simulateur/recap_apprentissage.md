# Récapitulatif de l’apprentissage — 2026-W51

Généré le 2026-12-18T07:15:34+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Match Charting, densite_air.
- **Apprentissage sur nos propres pronostics** : non_adopte — 2510/400 matchs documentés ; sur les 31 matchs joués les plus récents : poids appris sur nos matchs 0.579 contre poids de l'archive 0.5803 (Elo seul 0.5902) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2479 matchs ; exactitude de la combinaison 68.54 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **9392** matchs d’apprentissage et **2054** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63201 | 0.61081 | 0.0212 |
| Exactitude | 64.4 % | 65.7 % | 1.3 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0003 ± 0.0002, sur 3646 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3646 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3646 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2479 | 0.581035 | 0.199451 | 68.54 % | 3.15 % | 4.827526 |

## Recalibrage : décisions séparées

Direct : **2483** pronostics sur **9** semaine(s). Rejoué : **7686** pronostics sur **20** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.007908 | 0/3 | non |
| direct | Isotone | confirmation | -0.04056 | 0/3 | non |
| direct | Régression logistique | confirmation | -0.000873 | 1/3 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001943 | 4/9 | non |
| rejoue | Isotone | confirmation | -0.046974 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001778 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : aucune.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2479 matchs ; alertes : aucune.
- **Empreinte du champion** : `ad805629ef96c7b5047fbe14864c1ddcc2dc44de82fd1b956dd4917973b11eee`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
