# Récapitulatif de l’apprentissage — 2026-W53

Généré le 2027-01-02T06:33:14+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2576/400 matchs documentés ; sur les 33 matchs joués les plus récents : poids appris sur nos matchs 0.5773 contre poids de l'archive 0.5869 (Elo seul 0.621) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2539 matchs ; exactitude de la combinaison 68.69 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **10206** matchs d’apprentissage et **1301** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63303 | 0.60875 | 0.02428 |
| Exactitude | 64.1 % | 66.5 % | 2.4 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3706 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3706 matchs ; il en faut 300 et 2 erreurs types) |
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
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2539 matchs ; alertes : aucune.
- **Empreinte du champion** : `403a34bdf949157a15a45c4b33923d425bbf575aa1af17083b40fdc8f6c831a7`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
