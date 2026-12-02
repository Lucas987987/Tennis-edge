"""574 (Lucas, match Oliveira – Hernandez Ramirez du 29/11/2026) : l'année de naissance retirée des noms affichés,
le score archivé pour un match terminé (le direct avait gardé un set impossible, 4-5), la même cote juste partout."""
import json
import os
import subprocess
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
sys.path.insert(0, os.path.join(R, 'scripts'))
import vitrine as V  # noqa: E402
import pages_seo as P  # noqa: E402

PAGE = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def test_annee_de_naissance_retiree_des_noms_affiches():
    for f in (V.nom_affiche, P.nom_affiche):
        assert f('Bruno (2002) Oliveira') == 'Bruno Oliveira'
        assert f('Oliveira B. (2002)') == 'Oliveira B.'
        assert f('Sebastian (1987) Serrano') == 'Sebastian Serrano'
        assert f('Carlos Alcaraz') == 'Carlos Alcaraz'
    doc = {'matchs': [{'uid': '2026-11-29_bruno_2002_oliveira_x', 'home': 'Bruno (2002) Oliveira', 'away': 'X Y',
                       'tournoi': 'Bogota (2026)'}],
           'apres_match': {'2026-11-29_bruno_2002_oliveira_x': {'home': 'Bruno (2002) Oliveira'}}}
    V.noms_affiches(doc)
    assert doc['matchs'][0]['home'] == 'Bruno Oliveira'
    assert doc['matchs'][0]['uid'] == '2026-11-29_bruno_2002_oliveira_x'          # l'identifiant ne change pas
    assert doc['matchs'][0]['tournoi'] == 'Bogota (2026)'                         # seulement home et away
    assert doc['apres_match']['2026-11-29_bruno_2002_oliveira_x']['home'] == 'Bruno Oliveira'
    src = open(os.path.join(R, 'simulateur', 'vitrine.py'), encoding='utf-8').read()
    assert 'doc = noms_affiches(construire(racine))' in src
    assert 'noms_affiches(doc)' in open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()


def _js():
    import re
    sc = max(re.findall(r'<script>(.*?)</script>', PAGE, re.S), key=len)
    return sc[sc.index('function scoreArchive'):sc.index('function relierLive')]


def test_score_archive_pour_un_match_termine():
    code = 'let D;\n' + _js() + """
D = {apres_match: {u: {reel: {score: '3-6 3-6', gagnant: 'away'}}}};
const x = {statut: {type: 'finished'}, score_home: {sets: [4, 3], tb: [null, null]}, score_away: {sets: [5, 6]}};
const fin = corrigerFin({uid: 'u'}, {x, inverse: false}), inv = corrigerFin({uid: 'u'}, {x, inverse: true});
const enCours = corrigerFin({uid: 'u'}, {x: {...x, statut: {type: 'inprogress'}}, inverse: false});
console.log(JSON.stringify([fin.x.score_home.sets, fin.x.score_away.sets, inv.x.score_home.sets, enCours.x.score_home.sets,
  corrigerFin({uid: 'z'}, {x, inverse: false}).x.score_home.sets,
  setsValides([4, 3], [5, 6]), setsValides([3, 3], [6, 6]), setsValides([7, 6, 2], [6, 7, 1]), setsValides([6, 7], [5, 5])]));
"""
    with open('/tmp/_574.js', 'w', encoding='utf-8') as f:
        f.write(code)
    r = subprocess.run(['node', '/tmp/_574.js'], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [[3, 3], [6, 6], [6, 6], [4, 3], [4, 3], False, True, True, False]


def test_relier_et_post_resultat_utilisent_l_archive():
    assert 'out[m.uid] = corrigerFin(m, {x, inverse:false, uid:m.uid})' in PAGE and 'out[m.uid] = corrigerFin(m, {x, inverse:true, uid:m.uid})' in PAGE   # 627 : + uid
    assert "if (!(R && R.gagnant && R.score) && r && st && st.o && st.o.stats && setsValides(" in PAGE


def test_meme_cote_juste_que_la_fiche():
    assert "j => ({ p: pj(j), cj: (m.cotes_justes || [])[j] || null })" in PAGE
    assert "odds(o.cj && !o.live ? o.cj : v > .001 ? Math.round(100 / v) / 100 : null)" in PAGE
