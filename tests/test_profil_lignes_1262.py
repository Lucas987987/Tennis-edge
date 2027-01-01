# 1262 (01/01/2027, Lucas : « voir les différents % que l'algo estime », « fais le 1 ») — le profil du match : les lignes
# de l'algo lues ensemble. Foot : étude sur le rejeu 2011 → 2026 + « déjà vu » ; tennis : « déjà vu » + étude jugée à partir
# du 01/03/2027 sur des matchs à venir. Données synthétiques ; tmp_path seulement.
import importlib.util
import json
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.modules.setdefault('scipy', None)


def _charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, R / chemin)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_foot_regle_et_resultats_publies():
    sys.path.insert(0, str(R / 'foot'))
    F = _charger('etude_profil_lignes_foot', 'foot/etude_profil_lignes_foot.py')
    assert 'RÈGLE (écrite ici AVANT tout calcul' in F.__doc__ and F.N_MIN == 1000 and F.GAIN_MIN == 0.001
    d = json.loads((R / 'foot' / 'etude_profil_lignes_foot.json').read_text(encoding='utf-8'))
    assert d['paquet'] == 1262 and 'RÈGLE' in d['regle'] and set(d['retenus']) <= set(d['championnats'])
    for div, L in d['retenus'].items():
        for x in L:
            v = d['championnats'][div][x]
            assert v['n'] >= 1000 and v['gain'] >= 0.001 and all(g > 0 for g in v['gain_moities']) and v['gain'] >= 2 * v['erreur_type']   # valeurs arrondies à 5 décimales (la règle juge les valeurs exactes)
    s = json.loads((R / 'foot' / 'profil_lignes_foot.json').read_text(encoding='utf-8'))
    assert s['n_case'] == 30 and s['tous'] and all(len(c) == 3 and len(c[1]) == 4 for c in s['tous'].values())


def test_foot_deja_vu_et_juger():
    sys.path.insert(0, str(R / 'foot'))
    F = _charger('etude_profil_lignes_foot_b', 'foot/etude_profil_lignes_foot.py')
    l = {'p': {'btts': 0.55, 'plus': {1.5: 0.78, 2.5: 0.56, 3.5: 0.33}}, 'tot': 3, 'btts': True, 's': '2324'}
    t = F.deja_vu([l, dict(l, tot=1, btts=False)])
    assert t == {'5,5': [2, [78.0, 56.0, 33.0, 55.0], [50.0, 50.0, 0.0, 50.0]]}


def test_foot_previsions_profil(tmp_path, monkeypatch):
    sys.path.insert(0, str(R / 'foot'))
    import previsions_foot as PF
    monkeypatch.setattr(PF, '_PROFIL_1262', {'n_case': 30, 'championnats': {'E0': {'5,5': [40, [78, 56, 33, 55], [80, 57, 34, 57]]}},
                                             'tous': {'5,5': [900, [1, 2, 3, 4], [5, 6, 7, 8]], '2,3': [10, [1, 1, 1, 1], [1, 1, 1, 1]]}})
    assert PF.profil_1262('E0', {'plus2.5': 0.56, 'btts': 0.55}) == {'n': 40, 'tous': False, 'an': [78, 56, 33, 55], 're': [80, 57, 34, 57], 't': [5, 5]}
    assert PF.profil_1262('F1', {'plus2.5': 0.56, 'btts': 0.55})['tous'] is True
    assert PF.profil_1262('F1', {'plus2.5': 0.25, 'btts': 0.35}) is None and PF.profil_1262('E0', {'plus2.5': 0.56}) is None
    src = (R / 'foot' / 'previsions_foot.py').read_text(encoding='utf-8')
    assert src.count('"attendu_corners", "attendu_jaunes", "profil")') == 2     # jamais dans la version sans Plus


def test_tennis_regle_et_attente():
    T = _charger('etude_profil_lignes_tennis', 'simulateur/etude_profil_lignes_tennis.py')
    assert 'RÈGLE (écrite ici AVANT tout calcul' in T.__doc__ and T.JUGE_LE == '2027-03-01' and T.N_MIN == 1000
    M = [{'c': 'CH', 'jour': '2026-12-%02d' % (1 + i % 28), 'uid': str(i), 'p': {'tie_break': 0.3 + (i % 5) / 50, 'set_decisif': 0.35, 'total_plus_20.5': 0.5},
          'y': {'tie_break': i % 3 == 0, 'set_decisif': i % 2 == 0, 'total_plus_20.5': i % 2 == 1}} for i in range(300)]
    res, site = T.etude(M, '2027-01-02', {}, journal=lambda *_: None)
    assert res['statut'].startswith('en attente') and res['coefficients_figes']['CH']['n'] == 300 and res['fige_le'] == '2027-01-02'
    fig = res['coefficients_figes']
    res2, _ = T.etude(M + [dict(M[0], jour='2027-01-10')], '2027-03-02', res, journal=lambda *_: None)
    assert res2['coefficients_figes'] == fig and 'jugement' in res2 and res2['jugement']['CH']['tie_break']['n'] == 1
    assert site['tous'] and site['n_case'] == 30


def test_tennis_vitrine_et_page():
    sys.path.insert(0, str(R / 'simulateur'))
    import vitrine as V
    V._PROFIL_1262.clear()
    src = (R / 'simulateur' / 'vitrine.py').read_text(encoding='utf-8')
    assert "ligne['profil_lignes'] = pf" in src
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'function profilLignesTennis(m){' in I and '${profilLignesTennis(m)}' in I
    assert "'profil_lignes'" in (R / 'scripts' / 'controle_fuites.py').read_text(encoding='utf-8')
    H = (R / 'algo' / 'foot.html').read_text(encoding='utf-8')
    assert 'd += profilMatch(m);' in H and 'function profilMatch(m) {' in H
    y = (R / '.github' / 'workflows' / 'pronostic.yml').read_text(encoding='utf-8')
    assert 'python simulateur/etude_profil_lignes_tennis.py' in y and 'simulateur/profil_lignes_tennis.json' in y
    for t in (I, H):
        assert 'onclick="' not in t
    assert not re.search(r'march[ée]|\bvalue\b|pinnacle', src[src.index('def profil_1262'):src.index('def profil_1262') + 1500], re.I)
