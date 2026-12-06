# Récapitulatif de l’apprentissage — 2026-W49

Généré le 2026-12-06T17:09:27+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2130/400 matchs documentés ; sur les 30 matchs joués les plus récents : poids appris sur nos matchs 0.4944 contre poids de l'archive 0.5078 (Elo seul 0.5367) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2097 matchs ; exactitude de la combinaison 67.76 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8546** matchs d’apprentissage et **2458** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63265 | 0.61584 | 0.01681 |
| Exactitude | 64.5 % | 66.0 % | 1.5 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0003 ± 0.0002, sur 3375 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3375 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3375 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2097 | 0.58879 | 0.202794 | 67.76 % | 3.15 % | 4.830865 |

## Recalibrage : décisions séparées

Direct : **2101** pronostics sur **7** semaine(s). Rejoué : **7244** pronostics sur **18** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.009983 | 0/2 | non |
| direct | Isotone | confirmation | -0.043039 | 0/2 | non |
| direct | Régression logistique | confirmation | -0.00149 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.002102 | 4/8 | non |
| rejoue | Isotone | confirmation | -0.051807 | 0/8 | non |
| rejoue | Régression logistique | confirmation | -0.002105 | 2/8 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2097 matchs ; alertes : aucune.
- **Empreinte du champion** : `9ab33573109011137e1b90fe159fdfad0c0a6be46b8e8a95729d923ba39c5f33`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
