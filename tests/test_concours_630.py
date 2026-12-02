"""630 (Lucas, 02/12/2026) : concours Open d'Australie dans l'Arena — pendant le tableau final, le défi du jour est pris
d'abord à l'Open d'Australie (même règle neutre : la somme des Elo), puis complété ; la page montre le concours."""
import datetime as dt
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import vitrine as V  # noqa: E402

ARENA = open(os.path.join(R, 'algo', 'arena.html'), encoding='utf-8').read()
CONC = open(os.path.join(R, 'workers', 'algo', 'concours.js'), encoding='utf-8').read()


def _m(uid, tournoi, h, a, debut):
    return {'uid': uid, 'home': h, 'away': a, 'tournoi': tournoi, 'circuit': 'ATP', 'debut': debut, 'cles': [h, a]}


def _defi(jour):
    etat = {'joueurs': {f'j{i}': {'elo': 2000 - 10 * i} for i in range(20)}}
    debut = f'{jour}T18:00'
    matchs = [_m(f'ch{i}', 'ATP Challenger X', f'j{i}', f'j{i + 10}', debut) for i in range(4)]            # les meilleurs Elo
    matchs += [_m(f'ao{i}', 'Australian Open', f'j{i + 4}', f'j{i + 14}', debut) for i in range(4)]
    maintenant = dt.datetime.fromisoformat(f'{jour}T08:00:00+00:00')
    return [x['uid'] for x in V.choisir_defi(matchs, etat, maintenant, None, {}, {})['matchs']]


def test_ao_d_abord_pendant_le_tableau_final():
    assert _defi('2027-01-20') == ['ao0', 'ao1', 'ao2', 'ao3', 'ch0']        # 4 matchs AO, complétés par le meilleur autre


def test_regle_habituelle_hors_concours():
    assert _defi('2027-01-14') == ['ch0', 'ch1', 'ch2', 'ch3', 'ao0']


def test_memes_dates_des_deux_cotes():
    c = V.CONCOURS_DEFI[0]
    assert f"du: '{c['du']}', au: '{c['au']}'" in CONC and "cle: '" + c['cle'] + "'" in CONC


def test_page_arena():
    assert '<div class="panel sobre" id="concours" hidden></div>' in ARENA and 'function rendConcours()' in ARENA
    assert "api('champion',{circuit:c,nom:s['value']||null})" in ARENA and "api('concours_noms')" in ARENA
    assert "1 mois d'accès Plus" in CONC and 'pari' in ARENA
    assert not re.search(r"fetch\('/arena/api/concours", ARENA)
