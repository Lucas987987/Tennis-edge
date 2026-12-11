"""875 (11/12/2026, Lucas : « donner l'information : quand tel joueur a une cote de tant, il gagne tant de fois ») : le
bilan de chaque joueur face à ses cotes de clôture (tennis-data, circuit principal), à l'accès Plus seulement — calcul,
rapprochement des noms sans doute, mise à jour de l'historique (ajout seul), pages (un appel sans chiffre), worker,
workflows. Sans réseau."""
import csv
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402
import maj_tennis_data as MT  # noqa: E402


def test_noms():
    assert BC.cle_source('De Minaur A.') == ('deminaur', 'a') and BC.cle_source('Struff J.L.') == ('struff', 'j')
    assert BC.cle_source('Bublik') is None
    assert ('deminaur', 'a') in BC.cles_site('Alex de Minaur') and ('minaur', 'a') in BC.cles_site('Alex de Minaur')
    noms = {'alex de minaur': 'Alex de Minaur', 'andy murray': 'Andy Murray', 'anna murray': 'Anna Murray',
            'jamie murray': 'Jamie Murray', 'iga swiatek': 'Iga Swiatek'}
    L = BC.associer(noms, {'iga swiatek', 'anna murray'})
    assert L[('ATP', 'deminaur', 'a')] == 'alex de minaur' and L[('WTA', 'swiatek', 'i')] == 'iga swiatek'
    assert L[('ATP', 'murray', 'a')] == 'andy murray' and L[('WTA', 'murray', 'a')] == 'anna murray'   # le circuit sépare
    noms['alexander murray'] = 'Alexander Murray'
    assert ('ATP', 'murray', 'a') not in BC.associer(noms, {'iga swiatek', 'anna murray'})   # deux joueurs : rien


def lignes(n=40):
    d0 = dt.date(2026, 1, 1)
    out = []
    for i in range(n):                                   # Alpha A. favori à 1,40 contre 3,00 : gagne 3 fois sur 4
        g = i % 4 != 0
        out.append((d0 + dt.timedelta(days=i), 'ATP', 'Alpha A.' if g else 'Beta B.', 'Beta B.' if g else 'Alpha A.',
                    1.40 if g else 3.00, 3.00 if g else 1.40, 'Clay'))
    return out


def test_calcul():
    B = BC.calculer(lignes(), {'adam alpha': 'Adam Alpha', 'bob beta': 'Bob Beta'}, set(), dt.date(2026, 3, 1))
    a, b = B['adam alpha'], B['bob beta']
    p = round(100 * (1 / 1.4) / (1 / 1.4 + 1 / 3.0), 1)
    assert a['n'] == 40 and a['tranches'] == [['1,25–1,50', 40, 30, 75.0, p]] and a['favori'] == [40, 30, 75.0, p]
    assert a['outsider'] is None and a['surfaces']['Clay']['favori'][0] == 40 and 'Hard' not in a['surfaces']
    assert b['tranches'] == [['3,00–5,00', 40, 10, 25.0, round(100 - p, 1)]] and b['outsider'][1] == 10
    assert a['recent']['favori'][0] == 40 and a['depuis'] == 2026 and a['n_challenger'] == 0
    assert a['niveaux'] == {'A': {'favori': a['favori'], 'outsider': None}} and a['saisons']['2026']['favori'] == a['favori']
    assert BC.calculer(lignes(9), {'adam alpha': 'Adam Alpha'}, set()) == {}            # moins de 10 : rien
    assert [BC.tranche(x) for x in (1.1, 1.25, 1.79, 2.2, 4.99, 9)] == [0, 1, 2, 4, 5, 6]


def test_ecrire(tmp_path):
    n = BC.ecrire({'adam alpha': {'n': 1}, 'andy b': {'n': 2}, 'zed': {'n': 3}}, str(tmp_path / 'bc'))
    assert n == 2 and json.loads((tmp_path / 'bc' / 'a.json').read_text()) == {'adam alpha': {'n': 1}, 'andy b': {'n': 2}}


def test_maj_tennis_data(tmp_path):
    h = tmp_path / 'historique'
    h.mkdir()
    with gzip.open(h / 'tennis_data.csv.gz', 'wt', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(MT.CHAMPS)
        w.writerow(['2026-01-04', 'ATP', 'Alpha A.', 'Beta B.', '1.500', '2.600', 'Brisbane', 'Hard'])
    d = tmp_path / 'saisons'
    d.mkdir()
    with open(d / 'atp_2026.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Date', 'Winner', 'Loser', 'PSW', 'PSL', 'Tournament', 'Surface', 'Comment'])
        w.writerow(['2026-01-04', 'Alpha A.', 'Beta B.', '1.5', '2.6', 'Brisbane', 'Hard', 'Completed'])     # déjà là
        w.writerow(['2026-06-01', 'Gamma G.', 'Delta D.', '1.8', '2.0', 'Paris', 'Clay', 'Completed'])
        w.writerow(['2026-06-02', 'Eps E.', 'Zeta Z.', '1.8', '2.0', 'Paris', 'Clay', 'Retired'])          # abandon : non
        w.writerow(['2026-06-03', 'Eta E.', 'Theta T.', '', '2.0', 'Paris', 'Clay', 'Completed'])           # sans cote : non
    assert MT.fusionner(str(h / 'tennis_data.csv.gz'), MT.lire_saisons(str(d))) == (1, 1)
    assert MT.fusionner(str(h / 'tennis_data.csv.gz'), MT.lire_saisons(str(d))) == (2, 0)
    rows = list(csv.DictReader(gzip.open(h / 'tennis_data.csv.gz', 'rt', encoding='utf-8')))
    assert [r['vainqueur'] for r in rows] == ['Alpha A.', 'Gamma G.'] and rows[1]['psw'] == '1.800' and rows[1]['surface'] == 'Clay'
    assert BC.lire_source(str(h / 'tennis_data.csv.gz'))[1][:4] == (dt.date(2026, 6, 1), 'ATP', 'Gamma G.', 'Delta D.')


def test_pages():
    sys.path.insert(0, str(R / 'simulateur'))
    import pages_seo as PS
    PS.BC.clear()
    assert PS.bloc_cotes('adam alpha', 'fr') == ''
    PS.BC['adam alpha'] = {'depuis': 2016, 'n': 321, 'tranches': [['1,25–1,50', 40, 30, 75.0, 70.0]]}
    h = PS.bloc_cotes('adam alpha', 'fr')
    assert 'data-bc="adam alpha"' in h and 'data-l="a"' in h and 'depuis 2016 (321 matchs)' in h and 'Plus' in h
    assert '75' not in h and '%' not in h                              # aucun chiffre du bilan dans la page
    assert 'Unlock with Plus' in PS.bloc_cotes('adam alpha', 'en')
    PS.BC.clear()
    for x in (h, PS.BC_JS):
        for mot in (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet'):
            assert not re.search(mot, x), mot
    assert "fetch('/bc/'+z.getAttribute('data-l')+'.json'" in PS.BC_JS and 'cote' not in PS.BC_JS.lower() and 'peu de matchs' in PS.BC_JS
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert '{bloc_cotes(PSA.cle(nom), L)}' in src and '{bloc_cotes(k, L)}' in src and "BCM.ecrire(BC, os.path.join(dossier, '..', 'bilan_cotes'))" in src
    assert 'script=HIST_JS + BC_JS)' in src and 'script=FAV_JOUEUR + HIST_JS + BC_JS)' in src


def test_worker():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const BILAN_COTES = /(.+?)/;', w).group(1).replace('\\/', '/'))
    assert regle.match('/bc/a.json') and not regle.match('/bc/ab.json') and not regle.match('/bc/../x.json')
    i = w.index('export async function bilanCotes')
    corps = w[i:i + 600]
    assert 'if (!(await accesPlus(req, env)))' in corps and "status: 403" in corps and "'prive/site/bilan_cotes/' + chemin.slice(4)" in corps
    assert "'Cache-Control': 'private, no-store'" in corps
    j = w.index('export async function publique(req, chemin, env) {')
    assert 'if (BILAN_COTES.test(chemin)) return bilanCotes(req, chemin, env);' in w[j:j + 200]


def test_workflows():
    p = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'scripts/bilan_cotes.py' in p and 'historique/tennis_data.csv.gz' in p
    i, j = p.index('Bilan face aux cotes, jamais sur GitHub Pages'), p.index('Ne garder sur GitHub Pages que le site public')
    assert i < j and 'rm -rf _site/bilan_cotes' in p[i:j] and 'if: always()' in p[i:j]
    m = (R / '.github' / 'workflows' / 'tennis_data_maj.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name: (.+)$', m, re.M).group(1)
    assert ': ' not in nom and "cron: '41 6 * * 1'" in m and 'python scripts/maj_tennis_data.py "$D" .' in m
    assert 'git add -- historique/tennis_data.csv.gz' in m and 'push --force' not in m and 'secrets.' not in m


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '875']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value'):
        assert mot not in e[-1]['quoi'].lower()


class _R:
    def __init__(self):
        self.hist = {'adam alpha': [('2026-07-02', 'C', 'Challenger X', 'R32', 't', 'Bob Beta', 'bob beta', 1, '6-4 6-4'),
                                    ('2026-07-10', 'A', 'Open Y', 'R32', 'd', 'Bob Beta', 'bob beta', 0, '4-6 4-6')],
                     'bob beta': [('2026-07-02', 'C', 'Challenger X', 'R32', 't', 'Adam Alpha', 'adam alpha', 0, '4-6 4-6'),
                                  ('2026-07-10', 'A', 'Open Y', 'R32', 'd', 'Adam Alpha', 'adam alpha', 1, '6-4 6-4')]}


def test_nos_clotures(tmp_path):
    (tmp_path / 'closing_lines').mkdir()
    e1 = {'home': 'Bob Beta', 'away': 'Adam Alpha', 'commence_time': '2026-07-01T23:00:00Z', 'clv_home': {'close': 3.1}, 'clv_away': {'close': 1.4}}
    e2 = {'home': 'Alpha Adam', 'away': 'Bob Beta', 'commence_time': '2026-07-10T12:00:00Z',     # nom à l'envers
          'history': [{'t': '2026-07-10T11:00:00Z', 'home': 1.5, 'away': 2.7}, {'t': '2026-07-10T11:59:00Z', 'home': 1.6, 'away': 2.4},
                      {'t': '2026-07-10T13:00:00Z', 'home': 9.0, 'away': 1.05}]}
    e3 = {'home': 'Inconnu Joueur', 'away': 'Bob Beta', 'commence_time': '2026-07-11T12:00:00Z', 'clv_home': {'close': 2}, 'clv_away': {'close': 2}}
    with open(tmp_path / 'closing_lines' / 'closing_lines_2026-07.jsonl', 'w') as f:
        for i, e in enumerate((e1, e2, e3)):
            f.write(json.dumps({'uid': f'u{i}', 'entry': e}) + '\n')
    E = BC.lire_clotures(str(tmp_path))
    assert len(E) == 3 and BC.cloture(e2) == (1.6, 2.4) and BC.cloture(e1) == (3.1, 1.4)
    L = BC.lignes_lab(E, _R())
    assert [x[:7] for x in L] == [(dt.date(2026, 7, 2), 'adam alpha', 'bob beta', 1.4, 3.1, 'Clay', 'C'),
                                  (dt.date(2026, 7, 10), 'bob beta', 'adam alpha', 2.4, 1.6, 'Hard', 'A')]
    assert L[1][7] == {'ow': 2.7, 'ol': 1.5, 'm': None}             # 878 : l'ouverture suit le joueur (nom à l'envers)
    deja = {(dt.date(2026, 7, 9), frozenset(('adam alpha', 'bob beta')))}
    assert len(BC.lignes_lab(E, _R(), deja)) == 1                       # déjà dans tennis-data : compté une fois
    B = BC.calculer_cles(L * 10, dt.date(2026, 12, 1))
    a = B['adam alpha']
    assert a['n'] == 20 and a['n_challenger'] == 10 and a['niveaux']['C']['favori'] == [10, 10, 100.0, a['niveaux']['C']['favori'][3]]
    assert a['niveaux']['A']['favori'][1] == 0 and a['niveaux']['A']['outsider'] is None and set(a['surfaces']) == {'Clay', 'Hard'}
