# Récapitulatif de l’apprentissage — 2026-W50

Généré le 2026-12-11T13:13:01+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Blessure, densite_air.
- **Apprentissage sur nos propres pronostics** : non_adopte — 2326/400 matchs documentés ; sur les 32 matchs joués les plus récents : poids appris sur nos matchs 0.6293 contre poids de l'archive 0.6087 (Elo seul 0.5797) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2291 matchs ; exactitude de la combinaison 68.53 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8898** matchs d’apprentissage et **2317** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63115 | 0.61303 | 0.01812 |
| Exactitude | 64.5 % | 66.4 % | 1.9 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3482 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3482 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3482 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2291 | 0.582 | 0.199808 | 68.53 % | 3.19 % | 4.827909 |

## Recalibrage : décisions séparées

Direct : **2295** pronostics sur **8** semaine(s). Rejoué : **7455** pronostics sur **19** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.009929 | 0/2 | non |
| direct | Isotone | confirmation | -0.041088 | 0/2 | non |
| direct | Régression logistique | confirmation | -0.001498 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001943 | 5/9 | non |
| rejoue | Isotone | confirmation | -0.047938 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001804 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : aucune.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2291 matchs ; alertes : aucune.
- **Empreinte du champion** : `4a552a1de4ff14a172ed3c800c52e0490acbdff14bb553a52e9fd6377a4728c2`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
