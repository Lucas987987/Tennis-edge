# Récapitulatif de l’apprentissage — 2026-W49

Généré le 2026-12-03T21:40:37+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Aucun.
- **Apprentissage sur nos propres pronostics** : adopte — 2041/400 matchs documentés ; sur les 30 matchs joués les plus récents : poids appris sur nos matchs 0.5611 contre poids de l'archive 0.5636 (Elo seul 0.5545) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 1880 matchs ; exactitude de la combinaison 67.23 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8208** matchs d’apprentissage et **2534** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.6364 | 0.61933 | 0.01707 |
| Exactitude | 63.9 % | 65.8 % | 1.9 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0003 ± 0.0002, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | non | pas adopté (cumul : gain +0.0000 ± 0.0000, garde -0.0001 ± 0.0000, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 1880 | 0.590583 | 0.203592 | 67.23 % | 3.09 % | 4.865085 |

## Recalibrage : décisions séparées

Direct : **1884** pronostics sur **7** semaine(s). Rejoué : **6982** pronostics sur **17** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.011427 | 0/2 | non |
| direct | Isotone | confirmation | -0.048528 | 1/2 | non |
| direct | Régression logistique | confirmation | -0.001115 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.002026 | 4/8 | non |
| rejoue | Isotone | confirmation | -0.051643 | 0/8 | non |
| rejoue | Régression logistique | confirmation | -0.002102 | 2/8 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 1880 matchs ; alertes : aucune.
- **Empreinte du champion** : `c1c8d9ff94a7ae91465dca36345cc438b29f91c32319e4fb3c148ecd14379691`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
