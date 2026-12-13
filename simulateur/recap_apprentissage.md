# Récapitulatif de l’apprentissage — 2026-W50

Généré le 2026-12-13T12:52:05+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2366/400 matchs documentés ; sur les 32 matchs joués les plus récents : poids appris sur nos matchs 0.4575 contre poids de l'archive 0.4746 (Elo seul 0.4704) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2353 matchs ; exactitude de la combinaison 68.51 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **9044** matchs d’apprentissage et **2244** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.62997 | 0.61031 | 0.01966 |
| Exactitude | 64.5 % | 66.4 % | 1.9 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3555 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3555 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3555 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2353 | 0.581683 | 0.19965 | 68.51 % | 3.19 % | 4.832666 |

## Recalibrage : décisions séparées

Direct : **2357** pronostics sur **8** semaine(s). Rejoué : **7528** pronostics sur **19** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.009929 | 0/2 | non |
| direct | Isotone | confirmation | -0.041088 | 0/2 | non |
| direct | Régression logistique | confirmation | -0.001498 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001922 | 5/9 | non |
| rejoue | Isotone | confirmation | -0.047244 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001753 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2353 matchs ; alertes : aucune.
- **Empreinte du champion** : `6be56869f05ea6fa83570a2aec14fdbf0368f021717747b224942b4226fc790b`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
