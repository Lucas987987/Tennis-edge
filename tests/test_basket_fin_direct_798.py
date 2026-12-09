"""798 : match fini d'après la feuille officielle → score final et stats gardés (plus de « résultat à venir », plus de
score attendu incohérent quand le quart-temps n'est plus donné)."""
import json
import pathlib
import subprocess

R = pathlib.Path(__file__).resolve().parents[1]
B = (R / 'algo/basket.html').read_text(encoding='utf-8')
W = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')


def test_page():
    # 835 : finDirect reconnaît aussi une période 0 et « 00:00 » après le 4e quart (même résultat pour live faux)
    assert "const finDirect = d => !!d && (d.a + d.b) > 0 && d.a !== d.b && (d.live === false ||" in B
    assert 'function appliquerDirect()' in B and 'DIRECT = j.matchs; appliquerDirect();' in B
    assert "etat(m) === 'live' || etat(m) === 'attente'" in B
    assert "tx('📊 Les stats du match', '📊 Match stats')" in B
    assert 'carteDirectEquipes(m, dir || dirF)' in B


def test_worker_suit_jusqu_au_resultat():
    assert 'maintenant < Date.parse(m.debut) + 14 * 3600e3).slice(0, 16);' in W


def test_temps_et_score_fin_js():
    code = B[B.index('function tempsDirect(d)'):B.index('function ligneHistorique(m, d)')]
    entete = "const REP = c => ({}); const tx = (a, b) => a;\n"
    js = entete + code + """
const fin = {a: 92, b: 71, q: null, t: '00:00', live: false};
const enCours = {a: 60, b: 50, q: 3, t: '05:00', live: true};
console.log(JSON.stringify([tempsDirect(fin), scoreFin({comp: 'U', score_dom: 85, score_ext: 70}, fin), tempsDirect(enCours)]));"""
    v = json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)
    assert v[0] == [4, 0] and v[1] == [92, 71]               # plus de 157-131
    assert v[2][0] == 2 and abs(v[2][1] - 0.375) < 1e-9
