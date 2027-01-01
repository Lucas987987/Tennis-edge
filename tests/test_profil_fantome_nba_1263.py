# 1263 (01/01/2027, Lucas : « oui ») — le fantôme foot du profil (six lignes retenues par 1262, règle écrite avant, jugé
# à partir du 01/06/2027) et le profil du match NBA (étude + « déjà vu »). Données synthétiques ; tmp_path seulement.
import importlib.util
import json
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.modules.setdefault('scipy', None)


def _charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, R / chemin)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_fantome_foot_regle_et_calcul():
    sys.path.insert(0, str(R / 'foot'))
    F = _charger('fantome_profil_foot', 'foot/fantome_profil_foot.py')
    assert 'RÈGLE (écrite ici AVANT tout match suivi' in F.__doc__ and F.JUGE_LE == '2027-06-01' and F.N_MIN == 150
    C = F.coefficients()
    assert set(C) == {'N1', 'P1', 'B1', 'T1'} and set(C['T1']) == {'plus1.5', 'plus2.5', 'plus3.5'}
    co = {'B1': {'plus2.5': {'abc': [0.0, 1.0, 0.0], 'centre': 0.0}}}
    r = F.calculer('B1', {'btts': 0.5, 'plus': {2.5: 0.55}}, co)
    assert r == {'pub': {'plus2.5': 0.55}, 'cand': {'plus2.5': 0.55}}
    assert F.calculer('E0', {'btts': 0.5, 'plus': {2.5: 0.55}}, co) is None


def test_fantome_foot_juger():
    sys.path.insert(0, str(R / 'foot'))
    F = _charger('fantome_profil_foot_b', 'foot/fantome_profil_foot.py')
    S = {f'm{i}': {'div': 'B1', 'date': '2027-0%d-10' % (1 + i % 5), 'score': [2, 1] if i % 2 else [0, 0],
                   'prof_1262': {'pub': {'plus2.5': 0.5}, 'cand': {'plus2.5': 0.6 if i % 2 else 0.4}}} for i in range(200)}
    S['_x'] = {}
    S['avant'] = {'div': 'B1', 'date': '2026-12-31', 'score': [1, 0], 'prof_1262': {'pub': {'plus2.5': 0.5}, 'cand': {'plus2.5': 0.5}}}
    a = F.juger(S, '2027-03-01')
    assert a['statut'] == 'en attente' and a['lignes']['B1 plus2.5'] == {'n': 200}          # aucun gain lu avant le jugement
    j = F.juger(S, '2027-06-01')['lignes']['B1 plus2.5']
    assert j['n'] == 200 and j['gain'] > 0.001 and j['confirme'] is True and len(j['gain_moities']) == 2


def test_previsions_foot_branche():
    s = (R / 'foot' / 'previsions_foot.py').read_text(encoding='utf-8')
    assert 'pf = FP.calculer(div, p)' in s and 'm["_prof"] = pf' in s and 'suivi[m["id"]]["prof_1262"] = m["_prof"]' in s
    assert 'FP.juger(suivi, auj.isoformat())' in s


def test_nba_etude_et_deja_vu():
    N = _charger('etude_profil_nba', 'basket/nba/etude_profil_nba.py')
    assert 'RÈGLE (écrite ici AVANT tout calcul' in N.__doc__ and N.JUGEMENT == (2022, 2023, 2024, 2025)
    d = json.loads((R / 'basket' / 'nba' / 'etude_profil_nba.json').read_text(encoding='utf-8'))
    v = d['victoire_domicile']
    assert v['retenu'] is False and v['n'] >= 1000 and 'NON RETENU' in d['verdict']
    L = [{'s': 2023, 'p': 0.72, 'total': 231.0, 'pd': 110, 'pe': 100, 'prol': False}] * 30 + [{'s': 2023, 'p': 0.3, 'total': 231.0, 'pd': 100, 'pe': 99, 'prol': True}] * 2
    t = N.deja_vu(L)
    assert set(t) == {'2,3'} and t['2,3'][0] == 30 and t['2,3'][2][0] == 100.0


def test_nba_previsions_et_page():
    sys.path.insert(0, str(R / 'basket' / 'nba'))
    sys.path.insert(0, str(R / 'basket'))
    s = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    assert "b['profil'] = pf" in s and 'def profil_1263(p_dom, total):' in s
    e = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert "'paliers', 'profil')" in e                                       # retiré des matchs verrouillés
    H = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert 'function feCarteProfil(m) {' in H and 'feCartePaliers(m) + feCarteProfil(m)' in H and 'onclick="' not in H
