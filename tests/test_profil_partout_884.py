"""884 (11/12/2026, Lucas : « 1-2-3-4 ») : (1) le profil des matchs dans la fiche du match de l'appli (/pm/<lettre>.json,
public) ; (2) la page Comparer (profil des matchs, et pour Plus le bilan en favori, en outsider et en Grand Chelem) ;
(3) le profil en questions-réponses sur la page du joueur, avec le balisage FAQPage ; (4) le chiffre du circuit du
vendredi, brouillon X (seul post où le mot « cote » est permis, sans jamais dire de parier)."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402
import post_x_tennis as X  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
W = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker')


def _h(j, g, sc):
    return (j, 'C', 'T', 'R32', 'd', 'Adv', 'adv', g, sc)


class _R:
    def __init__(self):
        H = [_h(f'2026-{1 + i // 20:02d}-{1 + i % 20:02d}', int(i % 3 > 0), ('6-4 3-6 7-6' if i % 2 else '7-6 6-4') if i % 3 else '4-6 6-7')
             for i in range(60)]
        H.sort(reverse=True)
        self.hist = {'adam alpha': H, 'bob beta': H[:3]}
        self.femmes = set()
        self.noms = {'adam alpha': 'Adam Alpha', 'bob beta': 'Bob Beta'}


def test_questions_reponses_et_faq():
    vieux = P.TOUS[0]
    try:
        P.TOUS[0] = _R()
        Q, x = P.profil_qr('adam alpha', 'fr')
        assert Q[0][0] == 'Combien de fois Adam Alpha gagne-t-il le match après avoir gagné le 1er set ?'
        assert Q[0][1].endswith('sur ses 24 derniers mois.') and x['n'] == 60
        f = P.faq_ld('adam alpha', 'en', 'Adam Alpha')
        assert f['@type'] == 'FAQPage' and len(f['mainEntity']) == len(Q)
        assert f['mainEntity'][0]['name'] == 'How often does Adam Alpha win the match after winning the first set?'
        assert f['mainEntity'][0]['acceptedAnswer']['@type'] == 'Answer'
        assert P.faq_ld('bob beta', 'fr') is None and P.faq_ld('personne', 'fr') is None
        h = P.bloc_profil_matchs('adam alpha', 'fr', 'Adam Alpha')
        for q, a in Q:                                                   # les questions sont visibles dans la page
            assert q.replace("'", '&#x27;') in h or q in h
        J = P.profils_json(P.TOUS[0])
        assert set(J) == {'a'} and J['a']['adam alpha']['n'] == 60 and 'depuis' not in J['a']['adam alpha']
    finally:
        P.TOUS[0] = vieux
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert src.count('+ ([faq] if faq else [])') == 2
    assert "_ecrire(dossier, f'pm/{l_}.json'" in src


def test_route_publique():
    m = re.search(r'export const PROFILS_MATCHS = /(.+?)/;', W)
    rx = re.compile(m.group(1).replace('\\/', '/'))
    assert rx.match('/pm/a.json') and rx.match('/pm/0.json') and not rx.match('/pm/ab.json') and not rx.match('/pm/../x.json')
    assert '|| (PROFILS_MATCHS.test(chemin) ? chemin.slice(1) : null);' in W


def test_fiche_du_match():
    assert '<div class="am-itf am-pm" data-pm-u="${esc(m.uid)}" hidden></div>' in I and 'setTimeout(remplirPM, 0);' in I
    i = I.index('// 884 (Lucas'); j = I.index('function remplirPM()', i); k = I.index('// 879 (Lucas', j)
    bloc = I[i:k]
    assert "fetch('/pm/' + l + '.json'" in bloc and 'LE PROFIL DE LEURS MATCHS' in bloc and 'Résultats seulement' in bloc
    for mot in INTERDITS:
        assert not re.search(mot, bloc), mot


def test_comparer():
    js = P.CMP_JS
    assert 'O.innerHTML=h;extras(a,b)}' in js and js.count('function extras(a,b)') == 1
    assert "get('/pm/'+lettreN(ka)+'.json')" in js and "get('/bc/'+lettreN(ka)+'.json')" in js and 'R[2]===403' in js
    for mot in INTERDITS:
        assert not re.search(mot, js), mot


def test_post_du_vendredi():
    vus = set()
    for k in range(12):                                                  # 12 vendredis : chaque thème revient
        jour = dt.date(2026, 12, 11) + dt.timedelta(days=7 * k)
        t = X.post_circuit(str(R), jour.isoformat())
        assert t and X.longueur_x(t) <= 280 and 'https://gamesetalgo.com' in t and '{' not in t
        assert not re.search(r'(?i)\b(parie[rz]?|mise|value|march[ée]|pinnacle|bookmakers?)\b', t)
        vus.add(t)
    assert len(vus) == len(X.THEMES_CIRCUIT)                             # les six thèmes, à tour de rôle
    assert X.post_circuit(str(R), '2026-12-10') is None                  # jeudi : rien
    t = X.post_circuit(str(R), '2026-12-11')
    assert '90,7 %' in t and '88,2 %' in t and '3 268 matchs' in t     # Grand Chelem ATP, favori à 1,01–1,25
    y = (R / '.github' / 'workflows' / 'post_x_tennis.yml').read_text(encoding='utf-8')
    assert '/scripts/bilan_cotes.py' in y and '/historique/tennis_data.csv.gz' in y
    s = (R / 'scripts' / 'post_x_tennis.py').read_text(encoding='utf-8')
    assert "(['circuit'] if jd.weekday() == 4 else [])" in s and "post_circuit(racine, jour)" in s


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '884']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
