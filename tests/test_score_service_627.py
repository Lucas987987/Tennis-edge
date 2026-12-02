"""627 (Lucas, 02/12/2026, Ivanovski-Faurel à Chisinau) : deux erreurs de la source sur la feuille d'un match terminé.
1. Un set fini impossible (5-5 au 1er set) : retrouvé par les statistiques (jeux de service gagnés + breaks), seulement
   si le total des jeux de service concorde et si le résultat est un set fini possible → 4-6.
2. Jeux de service joués répartis à l'envers (9/15 et 13/14) : la répartition qui concorde avec les breaks → 9/14, 13/15."""
import json
import os
import re
import subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
SC = max(re.findall(r'<script>(.*?)</script>', PAGE, re.S), key=len)


def _bloc(debut, fin):
    i = SC.index(debut)
    return SC[i:SC.index(fin, i)]


def _node(appel):
    code = (_bloc('function setsValides', 'function corrigerFin') + _bloc('const setFiniOk', 'function cotesLive')
            + _bloc('function jeuxServiceJustes', 'function rendStatsLive') + 'console.log(JSON.stringify(' + appel + '));')
    with open('/tmp/_627.js', 'w', encoding='utf-8') as f:
        f.write(code)
    r = subprocess.run(['node', '/tmp/_627.js'], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


S = {'serviceGamesWon': [9, 0, 13, 0], 'breakPointsScored': [2, 9, 5, 7], 'serviceGamesTotal': [15, 0, 14, 0]}
S_INV = {'serviceGamesWon': [13, 0, 9, 0], 'breakPointsScored': [5, 7, 2, 9], 'serviceGamesTotal': [14, 0, 15, 0]}


def test_set_impossible_retrouve():
    assert _node(f'reparerSets([5,7,1],[5,6,6],{json.dumps(S)},false)') == [[4, 7, 1], [6, 6, 6], 0]
    assert _node(f'reparerSets([5,7,1],[5,6,6],{json.dumps(S_INV)},true)') == [[4, 7, 1], [6, 6, 6], 0]


def test_rien_quand_ca_ne_concorde_pas():
    assert _node(f'reparerSets([6,7,1],[4,6,6],{json.dumps(S)},false)') is None        # score déjà possible
    assert _node(f'reparerSets([5,7],[5,6],{json.dumps(S)},false)') is None             # total des jeux faux
    assert _node(f'reparerSets([5,5,1],[5,5,6],{json.dumps(S)},false)') is None         # deux sets impossibles


def test_jeux_de_service_dans_le_bon_ordre():
    assert _node('[jeuxServiceJustes([9,0,13,0],[15,0,14,0],[2,0,5,0]), jeuxServiceJustes([9,0,13,0],[14,0,15,0],[2,0,5,0])]') == [[14, 15], [14, 15]]
    assert "const d = jeuxServiceJustes(sg, stt, g('breakPointsScored'))" in PAGE


def test_branche_sur_le_tableau():
    assert 'corrigerFin(m, {x, inverse:false, uid:m.uid})' in PAGE and 'corrigerFin(m, {x, inverse:true, uid:m.uid})' in PAGE
    assert 'reparerSets(h.sets || [], a.sets || [], st.o.stats, r.inverse)' in PAGE
