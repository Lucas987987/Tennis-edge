# Récapitulatif de l’apprentissage — 2026-W51

Généré le 2026-12-20T18:29:40+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Match Charting, densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2542/400 matchs documentés ; sur les 30 matchs joués les plus récents : poids appris sur nos matchs 0.5538 contre poids de l'archive 0.5698 (Elo seul 0.588) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2534 matchs ; exactitude de la combinaison 68.67 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **9513** matchs d’apprentissage et **1989** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63174 | 0.61095 | 0.02079 |
| Exactitude | 64.4 % | 65.7 % | 1.3 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3701 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3701 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3701 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2534 | 0.580891 | 0.199362 | 68.67 % | 3.12 % | 4.809806 |

## Recalibrage : décisions séparées

Direct : **2538** pronostics sur **9** semaine(s). Rejoué : **7742** pronostics sur **20** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.007494 | 1/3 | non |
| direct | Isotone | confirmation | -0.039347 | 0/3 | non |
| direct | Régression logistique | confirmation | -0.000942 | 1/3 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001943 | 4/9 | non |
| rejoue | Isotone | confirmation | -0.046974 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001778 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2534 matchs ; alertes : aucune.
- **Empreinte du champion** : `4f60d660250f528c6225c2320eacc439735245153828a7e959ae38ba9c19bdb6`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
