# Les bookmakers sont-ils bien calibrés sur le tennis ?

*Mesuré sur 2387 matchs dénoués. Mise à jour du 2026-12-15.*

Quand une cote implique 30 % de chances, le joueur gagne-t-il vraiment 30 % du temps ? Les probabilités ci-dessous sont **dévigées** : la marge de l'opérateur est retirée, sinon on mesurerait surtout ce qu'il prélève.

| Probabilité annoncée | Observé | Écart | n |
|---|---:|---:|---:|
| 0 – 15 % | 6.4 % | -3.7 pts | 187 |
| 15 – 30 % | 22.3 % | -1.5 pts | 650 |
| 30 – 45 % | 39.4 % | +1.7 pts | 1192 |
| 45 – 55 % | 50.0 % | +0.0 pts | 716 |
| 55 – 70 % | 60.6 % | -1.7 pts | 1192 |
| 70 – 85 % | 77.7 % | +1.5 pts | 650 |
| 85 – 100 % | 93.6 % | +3.7 pts | 187 |

## Qualité prédictive par opérateur

| Opérateur | Score de Brier | n |
|---|---:|---:|
| bwin | 0.2088 | 4044 |
| pinnacle | 0.2093 | 4044 |
| unibet | 0.2094 | 4044 |

Le **score de Brier** mesure la qualité d'une prédiction probabiliste : 0,25 correspond à un pile ou face, plus bas est meilleur. Il ne dépend d'aucun découpage en tranches. Échantillon commun : 2022 matchs cotés par tous les opérateurs listés.

---

Un écart de calibration n'est pas exploitable tel quel : la marge de l'opérateur l'absorbe. C'est une information sur la qualité de ce que vous achetez, pas sur un rendement.

18+ · Jouer comporte des risques · joueurs-info-service.fr
