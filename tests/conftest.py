"""1033 — les tests ne dépendent pas de la date du jour : la bascule d'AllSportsApi en formule gratuite (scripts/
allsports.py, FIN_PRO) est repoussée au loin pendant les tests ; ceux qui la vérifient fixent leur propre date."""
import os

os.environ['ALLSPORTS_FIN_PRO'] = '9999-12-31'
