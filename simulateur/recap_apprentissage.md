# Récapitulatif de l’apprentissage — 2026-W50

Généré le 2026-12-07T14:01:26+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : densite_air.
- **Apprentissage sur nos propres pronostics** : non_adopte — 2159/400 matchs documentés ; en attente : 27 nouveaux matchs depuis le dernier jugement (il en faut 30)
- **Pronostics récents évalués** : 2155 matchs ; exactitude de la combinaison 68.03 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8634** matchs d’apprentissage et **2433** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63474 | 0.61699 | 0.01775 |
| Exactitude | 64.2 % | 65.9 % | 1.7 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0004 ± 0.0002, sur 3382 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3382 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | oui | pas adopté (cumul : gain +0.0001 ± 0.0000, garde -0.0001 ± 0.0000, sur 3382 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 2155 | 0.584486 | 0.201007 | 68.03 % | 3.07 % | 4.820177 |

## Recalibrage : décisions séparées

Direct : **2159** pronostics sur **8** semaine(s). Rejoué : **7307** pronostics sur **19** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | confirmation | -0.009929 | 0/2 | non |
| direct | Isotone | confirmation | -0.041088 | 0/2 | non |
| direct | Régression logistique | confirmation | -0.001498 | 0/2 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.002012 | 4/9 | non |
| rejoue | Isotone | confirmation | -0.04924 | 1/9 | non |
| rejoue | Régression logistique | confirmation | -0.001956 | 3/9 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : profils_hierarchiques.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 2155 matchs ; alertes : aucune.
- **Empreinte du champion** : `564ea6f674b95698aae036b34493213aef5620ffb81bc4a3db960756ff1fdfeb`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
