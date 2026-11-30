# Les bookmakers sont-ils bien calibrés sur le tennis ?

*Mesuré sur 2335 matchs dénoués. Mise à jour du 2026-11-30.*

Quand une cote implique 30 % de chances, le joueur gagne-t-il vraiment 30 % du temps ? Les probabilités ci-dessous sont **dévigées** : la marge de l'opérateur est retirée, sinon on mesurerait surtout ce qu'il prélève.

| Probabilité annoncée | Observé | Écart | n |
|---|---:|---:|---:|
| 0 – 15 % | 6.7 % | -3.4 pts | 180 |
| 15 – 30 % | 22.7 % | -1.1 pts | 633 |
| 30 – 45 % | 39.7 % | +1.9 pts | 1169 |
| 45 – 55 % | 50.0 % | +0.0 pts | 706 |
| 55 – 70 % | 60.3 % | -1.9 pts | 1169 |
| 70 – 85 % | 77.3 % | +1.1 pts | 633 |
| 85 – 100 % | 93.3 % | +3.4 pts | 180 |

## Qualité prédictive par opérateur

| Opérateur | Score de Brier | n |
|---|---:|---:|
| bwin | 0.2093 | 4028 |
| pinnacle | 0.2097 | 4028 |
| unibet | 0.2099 | 4028 |

Le **score de Brier** mesure la qualité d'une prédiction probabiliste : 0,25 correspond à un pile ou face, plus bas est meilleur. Il ne dépend d'aucun découpage en tranches. Échantillon commun : 2014 matchs cotés par tous les opérateurs listés.

---

Un écart de calibration n'est pas exploitable tel quel : la marge de l'opérateur l'absorbe. C'est une information sur la qualité de ce que vous achetez, pas sur un rendement.

18+ · Jouer comporte des risques · joueurs-info-service.fr
