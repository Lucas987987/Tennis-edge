# Récapitulatif de l’apprentissage — 2026-W51

Généré le 2026-12-15T14:58:34+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : densite_air.
- **Apprentissage sur nos propres pronostics** : adopte — 2429/400 matchs documentés ; sur les 30 matchs joués les plus récents : poids appris sur nos matchs 0.5664 contre poids de l'archive 0.5743 (Elo seul 0.5828) ; marge exigée 0.001 et Brier non dégradé
- **Pronostics récents évalués** : 2401 matchs ; exactitude de la combinaison 68.51 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **9136** matchs d’apprentissage et **2227** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63377 | 0.61381 | 0.01996 |
| Exactitude | 64.2 % | 65.7 % | 1.5 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3573 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain +0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3573 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3573 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2401 | 0.582353 | 0.199932 | 68.51 % | 3.17 % | 4.838063 |

## Recalibrage : décisions séparées

Direct : **2405** pronostics sur **9** semaine(s). Rejoué : **7603** pronostics sur **20** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.008323 | 0/3 | non |
| direct | Isotone | confirmation | -0.042942 | 0/3 | non |
| direct | Régression logistique | confirmation | -0.000992 | 1/3 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.001943 | 4/9 | non |
| rejoue | Isotone | confirmation | -0.046971 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001779 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2401 matchs ; alertes : aucune.
- **Empreinte du champion** : `898b678ba18b4f0af4bc20b7a0122890730de291d2cddbb5417b25084cd59a1d`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
