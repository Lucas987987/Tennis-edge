# Récapitulatif de l’apprentissage — 2026-W48

Généré le 2026-11-29T12:24:13+00:00 · état **a_verifier**.

> Lecture seule des rapports hebdomadaires. Les populations restent séparées ; aucune adoption nouvelle n’est déclenchée par ce document et aucun gain de ROI n’est déduit.

## En bref

- **Facteurs adoptés** : Adversaires communs, Conditions, Contexte du tournoi, dotation, Durée, Face-à-face, Forme et fatigue, Matchup, Morphologie, Points importants, Pression, Profil de réaction, Styles, Vitesse du court, voyage.
- **Candidats encore en attente** : Match Charting.
- **Apprentissage sur nos propres pronostics** : non_adopte — 1812/400 matchs documentés ; en attente : 22 nouveaux matchs depuis le dernier jugement (il en faut 30)
- **Pronostics récents évalués** : 1808 matchs ; exactitude de la combinaison 66.87 %.
- **Dérive** : surveillance ; 0 alerte(s).
- **Champion modifié cette semaine** : oui.

## Facteurs : apprentissage et jugement

Effectifs : **8120** matchs d’apprentissage et **2549** matchs de jugement.

| Mesure sur le jugement | Avant | Après | Variation favorable |
|---|---:|---:|---:|
| Log loss | 0.63399 | 0.61753 | 0.01646 |
| Exactitude | 64.4 % | 66.0 % | 1.6 point(s) |

La log loss est plus faible quand elle est meilleure. Ce avant/après appartient au jugement des facteurs ; il n’est pas mélangé avec les pronostics récents ci-dessous.

### Groupes non adoptés ou en accumulation

| Groupe | Candidat brut | Statut |
|---|---|---|
| Blessure | non | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0003 ± 0.0002, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |
| Match Charting | oui | pas adopté (cumul : gain -0.0000 ± 0.0000, garde -0.0002 ± 0.0004, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |
| densite_air | non | pas adopté (cumul : gain +0.0000 ± 0.0000, garde -0.0001 ± 0.0000, sur 3119 matchs ; il en faut 300 et 2 erreurs types) |

## Performance des pronostics récents

| Matchs | Log loss | Brier | Exactitude | Score exact | Erreur moyenne de jeux |
|---:|---:|---:|---:|---:|---:|
| 1808 | 0.595856 | 0.205805 | 66.87 % | 3.16 % | 4.848337 |

## Recalibrage : décisions séparées

Direct : **1812** pronostics sur **6** semaine(s). Rejoué : **6909** pronostics sur **17** semaine(s). Les deux populations ne sont jamais agrégées.

| Population | Méthode | Statut | Gain pondéré de log loss | Fenêtres positives | Adopté |
|---|---|---|---:|---:|---|
| direct | Contraction hiérarchique | accumulation | -0.015882 | 0/1 | non |
| direct | Isotone | accumulation | -0.072072 | 0/1 | non |
| direct | Régression logistique | accumulation | -2e-06 | 0/1 | non |
| rejoue | Contraction hiérarchique | confirmation | -0.002006 | 4/8 | non |
| rejoue | Isotone | confirmation | -0.052005 | 0/8 | non |
| rejoue | Régression logistique | confirmation | -0.002032 | 3/8 | non |

## Gouvernance, dérive et champion

- **Gouvernance** : a_verifier.
- **Promotions retenues** : combinaison_continue.
- **Promotions différées** : aucune.
- **Dérive** : surveillance, sur 1808 matchs ; alertes : aucune.
- **Empreinte du champion** : `0666b0c23089070433baa3795035beb4a31128b5c5b1f9d26aa869065918c842`.
- **Sources manquantes** : aucune.

Ce récapitulatif décrit l’apprentissage et ses contrôles. Il ne constitue ni une preuve prospective supplémentaire ni une promesse d’amélioration future des vainqueurs, des scores ou du ROI.
