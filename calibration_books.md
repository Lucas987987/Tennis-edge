# Les bookmakers sont-ils bien calibrés sur le tennis ?

*Mesuré sur 2429 matchs dénoués. Mise à jour du 2026-12-21.*

Quand une cote implique 30 % de chances, le joueur gagne-t-il vraiment 30 % du temps ? Les probabilités ci-dessous sont **dévigées** : la marge de l'opérateur est retirée, sinon on mesurerait surtout ce qu'il prélève.

| Probabilité annoncée | Observé | Écart | n |
|---|---:|---:|---:|
| 0 – 15 % | 6.3 % | -3.6 pts | 205 |
| 15 – 30 % | 22.4 % | -1.3 pts | 673 |
| 30 – 45 % | 39.7 % | +1.9 pts | 1192 |
| 45 – 55 % | 50.0 % | +0.0 pts | 718 |
| 55 – 70 % | 60.3 % | -1.9 pts | 1192 |
| 70 – 85 % | 77.6 % | +1.3 pts | 673 |
| 85 – 100 % | 93.7 % | +3.6 pts | 205 |

## Qualité prédictive par opérateur

| Opérateur | Score de Brier | n |
|---|---:|---:|
| bwin | 0.2092 | 4014 |
| pinnacle | 0.2097 | 4014 |
| unibet | 0.2099 | 4014 |

Le **score de Brier** mesure la qualité d'une prédiction probabiliste : 0,25 correspond à un pile ou face, plus bas est meilleur. Il ne dépend d'aucun découpage en tranches. Échantillon commun : 2007 matchs cotés par tous les opérateurs listés.

---

Un écart de calibration n'est pas exploitable tel quel : la marge de l'opérateur l'absorbe. C'est une information sur la qualité de ce que vous achetez, pas sur un rendement.

18+ · Jouer comporte des risques · joueurs-info-service.fr
