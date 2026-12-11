"""885 (11/12/2026, Lucas : « 2-5 ») : (2) contre les gauchers et contre les droitiers, dans le profil des matchs (page du
joueur en questions-réponses, fiche du match : « contre la main de son adversaire », Comparer) ; (5) la vitesse des pages :
les scripts longs des pages Google partent dans des fichiers communs /js-<empreinte>.js, gardés en cache."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402
import profil_matchs as PM  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')


def _h(j, g, sc, adv):
    return (j, 'C', 'T', 'R32', 'd', adv, adv, g, sc)


def test_gauchers_droitiers():
    H = [_h(f'2026-03-{1 + i:02d}', int(i < 8), '6-4 6-4' if i < 8 else '4-6 4-6', 'gauche %d' % i) for i in range(12)]
    H += [_h(f'2026-04-{1 + i:02d}', int(i < 5), '6-4 6-4' if i < 5 else '4-6 4-6', 'droite %d' % i) for i in range(10)]
    H += [_h('2026-05-01', 1, '6-1 6-1', 'inconnu')]
    H.sort(reverse=True)
    mains = dict({'gauche %d' % i: 'L' for i in range(12)}, **{'droite %d' % i: 'R' for i in range(10)})
    x = PM.profil(H, mains)
    assert x['g'] == [12, 8] and x['d'] == [10, 5] and x['tout'] == [23, 14]
    assert 'g' not in PM.profil(H) and 'd' not in PM.profil(H)          # sans les mains : rien


class _R:
    def __init__(self):
        H = [_h(f'2026-{1 + i // 20:02d}-{1 + i % 20:02d}', int(i % 3 > 0), '6-4 6-4' if i % 3 else '4-6 4-6', 'g%d' % (i % 4)) for i in range(60)]
        H.sort(reverse=True)
        self.hist = {'adam alpha': H}
        self.femmes = set()
        self.noms = {'adam alpha': 'Adam Alpha'}
        self.bio = dict({'g%d' % i: {'main': 'L' if i < 2 else 'R'} for i in range(4)}, **{'adam alpha': {'main': 'L'}})


def test_question_et_fichier():
    vieux = P.TOUS[0]
    try:
        P.TOUS[0] = _R()
        Q, x = P.profil_qr('adam alpha', 'fr')
        assert Q[-1][0] == 'Quel est le bilan de Adam Alpha contre les gauchers ?'
        assert Q[-1][1] == f"{x['g'][1]} victoires sur {x['g'][0]} contre des gauchers ({P.pc(x['g'][1] / x['g'][0])}), {P.pc(x['d'][1] / x['d'][0])} contre des droitiers, sur ses 24 derniers mois."
        assert P.profil_qr('adam alpha', 'en')[0][-1][0] == "What is Adam Alpha's record against left-handers?"
        J = P.profils_json(P.TOUS[0])['a']['adam alpha']
        assert J['m'] == 'L' and J['g'] == x['g'] and J['d'] == x['d']
    finally:
        P.TOUS[0] = vieux


def test_fiche_et_comparer():
    i = I.index('// 885 : contre la main de son adversaire')
    bloc = I[i:I.index('el.innerHTML', i)]
    assert "o === 'L' ? P[i] && P[i].g : o === 'R' ? P[i] && P[i].d : null" in bloc and 'Contre la main de son adversaire' in bloc
    assert "['p1','r1','tb','dec','lend','g','d']" in P.CMP_JS and "g:'Contre les gauchers'" in P.CMP_JS


def test_scripts_communs():
    long_ = 'console.log(1);' * 400
    assert P.script_externe(long_) is None                              # hors construction : dans la page
    P.EXTERNALISER[0] = True
    P.EXTERNES.clear()
    try:
        h = P.page('fr', 'T', 'D', '/x', '<p>x</p>', script=long_)
        nom = P.script_externe(long_)
        assert re.fullmatch(r'js-[0-9a-f]{12}\.js', nom) and P.EXTERNES[nom] == long_
        assert f'<script src="/{nom}" defer></script>' in h and long_ not in h
        court = P.page('fr', 'T', 'D', '/x', '<p>x</p>', script='var a=1;')
        assert 'var a=1;' in court and 'defer' not in court
    finally:
        P.EXTERNALISER[0] = False
        P.EXTERNES.clear()
    m = re.search(r'export const EMPREINTES = /(.+?)/;', W)
    rx = re.compile(m.group(1).replace('\\/', '/'))
    assert rx.match('/js-0123456789ab.js') and rx.match('/app-0123456789ab.js') and not rx.match('/js-xyz.js')


def test_construire_ecrit_les_fichiers(tmp_path):
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    i = src.index('def construire('); j = src.index('def _construire(')
    w = src[i:j]
    assert 'EXTERNALISER[0] = True' in w and '_ecrire(dossier, nom, js)' in w and 'EXTERNALISER[0] = False' in w and 'finally:' in w


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '885']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
