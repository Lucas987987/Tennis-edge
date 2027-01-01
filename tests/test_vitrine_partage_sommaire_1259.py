# 1259 (01/01/2027, Lucas : « il faut qu'on décolle », points 1, 2 et 4) — la vitrine de 📈 Match par match sur les deux
# matchs offerts du jour (ouverte à tous), l'image à partager du bloc vedette, et le sommaire collant de la fiche.
import importlib.util
from pathlib import Path

R = Path(__file__).resolve().parent.parent
I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def _mpm():
    spec = importlib.util.spec_from_file_location('mpm_tennis_1259', R / 'scripts' / 'mpm_tennis.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_version_libre_garde_les_seuls_matchs_offerts():
    T = _mpm()
    doc = {'paquet': 1068, 'suivi': {}, 'matchs': {'u1': {'k': ['a', 'b']}, 'u2': {'k': ['c', 'd']}, 'u3': {'k': ['e', 'f']}},
           'joueurs': {x: [[x]] for x in 'abcdef'}}
    D = {'match_du_jour': {'uid': 'u1'}, 'match_offert': {'uid': 'u3'}}
    L = T.version_libre(doc, D)
    assert L['libre'] == 1 and set(L['matchs']) == {'u1', 'u3'} and set(L['joueurs']) == set('abef')
    assert L['paquet'] == 1068 and 'suivi' in L and doc['matchs'].keys() == {'u1', 'u2', 'u3'}   # l'original intact
    assert T.version_libre(doc, {}) ['matchs'] == {} and T.version_libre(doc, None)['joueurs'] == {}


def test_main_ecrit_la_vitrine_a_cote(tmp_path, monkeypatch):
    T = _mpm()
    doc = {'matchs': {'u1': {'k': ['a', 'b'], 'p': {}}}, 'joueurs': {'a': [], 'b': []}}
    monkeypatch.setattr(T, 'construire', lambda racine: doc)
    (tmp_path / 'algo').mkdir(); (tmp_path / 'algo' / 'donnees.json').write_text('{"match_du_jour":{"uid":"u1"}}', encoding='utf-8')
    assert T.main(['x', str(tmp_path), str(tmp_path / 'bc' / 'mpm_tennis.json')]) == 0
    import json
    L = json.loads((tmp_path / 'bc' / 'mpm_tennis_libre.json').read_text(encoding='utf-8'))
    assert set(L['matchs']) == {'u1'} and L['libre'] == 1


def test_page_vitrine_partage_sommaire():
    assert "const mpmOffert = uid => !mpmPlus() && estCourbeOfferte(uid);" in I and "fetch('/bc/mpm_tennis_libre.json'" in I
    assert 'if (!mpmPlus() && !off) return' in I and 'Offert aujourd’hui sur ce match' in I and 'data-mpm-cta' in I
    k = I.index('function mpmImage(uid){'); img = I[k:I.index('function rendMpm(m) {', k)]
    assert 'gamesetalgo.com' in img and 'partagerPng(blob' in img and "stat('mpm_partage')" in img
    assert 'prevu' not in img and 'mpmPct' not in img                      # jamais le % de l'algo d'un match à venir
    assert 'data-mpm-img="${esc(uid)}"' in I
    assert 'function sommaireFiche(f){' in I and 'sommaireFiche(f);' in I and '.fiche-som{position:sticky;top:0' in I
    assert 'capture' not in I and I.count('href="methode.html"') == 2 and 'onclick="' not in I


def test_atelier():
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_mpm_libre_1259.mjs' in d
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "if (chemin === MPM_TENNIS_LIBRE) return mpmLibre(req, env);" in w
