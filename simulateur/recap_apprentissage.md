# Récapitulatif de l’apprentissage — 2026-W49

Généré le 2026-12-04T18:50:59+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Blessure, densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2064/400 matchs documentés ; sur les 32 matchs joués les plus récents : poids appris sur nos matchs 0.5354 contre poids de l'archive 0.5477 (Elo seul 0.5595) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2035 matchs ; exactitude de la combinaison 67.47 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8409** matchs d’apprentissage et **2523** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.634 | 0.61741 | 0.01659 |
| Exactitude | 64.2 % | 65.7 % | 1.5 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0003 ± 0.0002, sur 3309 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3309 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3309 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2035 | 0.58855 | 0.202766 | 67.47 % | 3.15 % | 4.831659 |

## Recalibrage : décisions séparées

Direct : **2039** pronostics sur **7** semaine(s). Rejoué : **7172** pronostics sur **18** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.010341 | 0/2 | non |
| direct | Isotone | confirmation | -0.043801 | 0/2 | non |
| direct | Régression logistique | confirmation | -0.001391 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.002102 | 4/8 | non |
| rejoue | Isotone | confirmation | -0.051807 | 0/8 | non |
| rejoue | Régression logistique | confirmation | -0.002105 | 2/8 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2035 matchs ; alertes : aucune.
- **Empreinte du champion** : `73406ed858ddfa1372e02c9d80e920e8ec91683130c6d98dd2f35a058903951a`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
