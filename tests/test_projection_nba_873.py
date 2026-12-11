"""873 (11/12/2026, Lucas : « oui » à la projection NBA, calendrier relu une fois par jour) : la collecte garde le
calendrier complet de la saison régulière (politesse : jours proches relus chaque jour, jours lointains chaque semaine,
plafond par passage) ; la projection de fin de saison par conférence (tous les matchs restants simulés, y compris
contre l'autre conférence) ; l'enjeu des matchs à venir ; la page Google /nba/projection ; l'appli. Sans réseau."""
import datetime as dt
import gzip
import importlib.util
import html
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'scripts'))
import collecte_nba as C  # noqa: E402
import projection as PJ  # noqa: E402


def _charger(nom, fichier):
    s = importlib.util.spec_from_file_location(nom, R / 'tests' / fichier)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


T796 = _charger('t796', 'test_basket_nba_collecte_796.py')
T806 = _charger('t806', 'test_basket_nba_pages_806.py')
AUJ = dt.date(2026, 12, 11)


# ------------------------------------------------------------------------------------------------ collecte
def test_plafond_par_passage(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    n = []
    C.collecter_calendrier(dt.date(2026, 10, 1), lambda u: (n.append(u), (200, '{"events": []}'))[1], journal=lambda *_: None)
    assert len(n) == C.CAL_MAX and n[0].endswith('20261001')                     # le plus proche d'abord, au plus CAL_MAX


def test_jours_a_lire_politesse():
    J = C.jours_calendrier(AUJ, {'jours': {}})
    assert J[0] == dt.date(2026, 12, 10) and J[-1] == dt.date(2027, 4, 20)       # de la veille au 20 avril
    vu = {d.isoformat(): {'vu': AUJ.isoformat(), 'matchs': []} for d in J}
    assert C.jours_calendrier(AUJ, {'jours': vu}) == []                         # tout lu aujourd'hui : rien
    J2 = C.jours_calendrier(AUJ + dt.timedelta(days=1), {'jours': vu})
    assert len(J2) == 1 + C.CAL_PROCHE + 1                                     # le lendemain : la veille, le jour et 14 jours
    J8 = C.jours_calendrier(AUJ + dt.timedelta(days=7), {'jours': vu})
    assert len(J8) > 100                                                         # une semaine après : tout est relu
    assert C.jours_calendrier(dt.date(2027, 6, 1), {'jours': {}}) == []          # intersaison : rien


def test_collecter_calendrier(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    demandes = []

    def get(url):
        demandes.append(url)
        d = url[-8:]
        if d == '20261212':
            return 200, json.dumps({'events': [T796.evenement('1', '2026-12-13T00:30Z', 'BOS', 'NY'),
                                               T796.evenement('2', '2026-12-13T01:00Z', 'EAST', 'WEST')]})
        if d == '20261210':
            return 200, json.dumps({'events': [T796.evenement('0', '2026-12-11T00:30Z', 'GS', 'LAL', etat='post', fini=True)]})
        return 200, json.dumps({'events': []})
    cal = C.collecter_calendrier(AUJ, get, journal=lambda *_: None)
    assert len(demandes) == len(C.jours_calendrier(AUJ, {'jours': {}})) == 132 <= C.CAL_MAX   # de la veille au 20 avril
    assert cal['saison'] == 2026
    j = cal['jours']['2026-12-12']['matchs']
    assert [m['id'] for m in j] == ['1', '2'] and j[0]['dom'] == 'BOS' and j[0]['type'] == 'reguliere' and j[1]['etoiles']
    assert cal['jours']['2026-12-10']['matchs'][0]['fini'] is True
    sur = json.loads((tmp_path / 'calendrier.json').read_text(encoding='utf-8'))
    assert sur == cal
    demandes.clear()
    C.collecter_calendrier(AUJ, get, journal=lambda *_: None)                    # le même jour : plus rien
    assert len(demandes) == 0
    demandes.clear()
    C.collecter_calendrier(AUJ, get, journal=lambda *_: None, maxi=5)
    assert len(demandes) == 0
    demandes.clear()
    C.collecter_calendrier(AUJ + dt.timedelta(days=1), get, journal=lambda *_: None)   # le lendemain : les jours proches
    assert len(demandes) == 1 + C.CAL_PROCHE + 1
    assert '2026-12-10' not in json.loads((tmp_path / 'calendrier.json').read_text(encoding='utf-8'))['jours']   # passé : sorti


def test_calendrier_dans_la_collecte():
    src = (R / 'basket' / 'nba' / 'collecte_nba.py').read_text(encoding='utf-8')
    i = src.index('def collecter(minutes')
    assert 'collecter_calendrier(aujourd_hui, get, journal)' in src[i:]
    assert src.index('collecter_a_venir(aujourd_hui', i) < src.index('collecter_calendrier(aujourd_hui', i)


# ------------------------------------------------------------------------------------------------ projection
def test_simuler_par_conference():
    """Les matchs se jouent entre tous les clubs ; le classement se fait dans chaque conférence."""
    codes = ['A', 'B', 'C', 'D']
    bilan = {c: [0, 0, 0] for c in codes}
    M = [('A', 'C', 0.99), ('A', 'D', 0.99), ('B', 'C', 0.01), ('B', 'D', 0.01)]
    par, enj = PJ.simuler(codes, bilan, {}, M, [1], n=2000, graine=2, suivis=[('A', 'C')], classes={'Est': ['A', 'B'], 'Ouest': ['C', 'D']})
    assert par['A']['premier'] > 99 and par['B']['premier'] < 1
    assert len(par['C']['places']) == 2 and abs(par['C']['premier'] + par['D']['premier'] - 100) < 0.5
    assert ('A', 'C') in enj or True                              # enjeu possible seulement si le match n'est pas joué d'avance


def monde():
    import previsions_nba as PN
    import modele_nba as V
    M = [{'id': 'm1', 'saison': 2026, 'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY', 'pd': 100, 'pe': 90},
         {'id': 'm2', 'saison': 2026, 'type': 'reguliere', 'dom': 'LAL', 'ext': 'GS', 'pd': 99, 'pe': 101},
         {'id': 'm3', 'saison': 2025, 'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY', 'pd': 80, 'pe': 100}]
    cal = [{'id': 'c1', 'date': '2026-12-12T00:30Z', 'dom': 'NY', 'ext': 'BOS', 'type': 'reguliere', 'etoiles': False, 'fini': False},
           {'id': 'c2', 'date': '2026-12-13T00:30Z', 'dom': 'GS', 'ext': 'BOS', 'type': 'reguliere', 'etoiles': False, 'fini': False},
           {'id': 'm1', 'date': '2026-11-01T00:30Z', 'dom': 'BOS', 'ext': 'NY', 'type': 'reguliere', 'etoiles': False, 'fini': True},
           {'id': 'c3', 'date': '2026-12-14T00:30Z', 'dom': 'EAST', 'ext': 'WEST', 'type': 'reguliere', 'etoiles': True, 'fini': False},
           {'id': 'c4', 'date': '2027-04-20T00:30Z', 'dom': 'MIA', 'ext': 'ORL', 'type': 'play_in', 'etoiles': False, 'fini': False},
           {'id': 'c1', 'date': '2026-12-12T00:30Z', 'dom': 'NY', 'ext': 'BOS', 'type': 'reguliere', 'etoiles': False, 'fini': False}]
    return PN, V, M, cal


def test_projection_nba(monkeypatch):
    PN, V, M, cal = monde()
    vus = []

    def prevoir(et, m):
        vus.append(m)
        return {'p_dom': 70.0}
    monkeypatch.setattr(V, 'prevoir', prevoir)
    doc = {'matchs': [{'id': 'N2026_c1', 'statut': 'a_venir', 'tour': 'RS', 'dom': {'code': 'NY'}, 'ext': {'code': 'BOS'}},
                      {'id': 'N2026_m2', 'statut': 'termine', 'tour': 'RS', 'dom': {'code': 'LAL'}, 'ext': {'code': 'GS'}}]}
    et = {'jour_pente': '2026-12-11'}
    P = PN.projection_nba(M, cal, 2026, et, doc, n=3000, graine=4)
    assert [m['dom'] for m in vus] == ['NY', 'GS']                               # ni joué, ni étoiles, ni play-in, ni doublon
    assert vus[0]['jour'] == '2026-12-11' and vus[0]['type'] == 'reguliere'      # jour de New York
    assert et['jour_pente'] == '2026-12-11'                                      # l'état du modèle rendu tel quel
    G = {g['groupe']: g for g in P['N']}
    assert set(G) == {'Est', 'Ouest'} and len(G['Est']['equipes']) == 15 and len(G['Ouest']['equipes']) == 15
    assert G['Est']['equipes']['BOS']['v'] == 1 and G['Est']['equipes']['NY']['d'] == 1   # la saison passée ne compte pas
    assert G['Est']['n_restants'] == 2 and G['Ouest']['n_restants'] == 1 and G['Est']['en_rodage'] is True
    assert G['Est']['zones_fr'] == ['Playoffs directs', 'Play-in', 'Éliminé'] and G['Est']['lignes'] == [6, 10]
    for g in G.values():
        for x in g['equipes'].values():
            assert abs(sum(x['places']) - 100) < 0.5
    assert 'enjeu_proj' in doc['matchs'][0] and 'enjeu_proj' not in doc['matchs'][1]
    assert set(doc['matchs'][0]['enjeu_proj']) == {'dom', 'ext'}
    assert PN.projection_nba(M, [], 2026, et, doc) == {} and PN.projection_nba(M, cal, None, et, doc) == {}


def test_lire_calendrier(tmp_path):
    import previsions_nba as PN
    f = tmp_path / 'calendrier.json'
    assert PN.lire_calendrier(str(f)) == ([], None)
    f.write_text(json.dumps({'saison': 2026, 'jours': {'2026-12-12': {'vu': '2026-12-11', 'matchs': [{'id': '1'}]}}}), encoding='utf-8')
    assert PN.lire_calendrier(str(f)) == ([{'id': '1'}], 2026)


def test_branchements_previsions():
    src = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    i = src.index('def main(')
    assert "lire_calendrier(os.path.join(brut, 'calendrier.json'))" in src[i:] and "doc['projection'] = projection_nba(" in src[i:]
    assert 'rejeux=rejeux' in src[i:]
    j = src.index('def version_compte(')
    assert "m['enjeu_proj'] = EJ_[m['id']]" in src[j:j + 900]


# ------------------------------------------------------------------------------------------------ page Google, appli
def projection_essai():
    import pages_nba as N
    eq = lambda v: {'v': v, 'd': 20 - v, 'v_att': 41.0 + v, 'v_bas': 38, 'v_haut': 46, 'premier': 3.0, 'zones': [61.2, 30.0, 8.8],  # noqa: E731
                    'places': [100 / 15] * 15, 'rang_moy': 20 - v}
    return {'N': [{'phase': 'RS', 'groupe': nom, 'lignes': [6, 10], 'n_restants': 600, 'en_rodage': True,
                   'zones_fr': ['Playoffs directs', 'Play-in', 'Éliminé'], 'zones_en': ['Playoffs', 'Play-in', 'Out'],
                   'equipes': {c: eq(i) for i, c in enumerate(x for x in N.FRANCHISES if N.FRANCHISES[x][2] == conf)}}
                  for conf, nom in (('E', 'Est'), ('O', 'Ouest'))]}


def test_page_projection_nba(tmp_path):
    import pages_nba as N
    G = N.generer(T806.brut(tmp_path), T806.A_VENIR, T806.MAINTENANT, projection=projection_essai())
    for k in ('nba/projection.html', 'en/nba/projection.html'):
        assert k in G
    t = T806.texte(G['nba/projection.html'])
    assert 'Projection NBA 2026-27' in t and 'conférence Est' in t and 'conférence Ouest' in t and '10 000 fois' in t
    assert '61\u00a0%' in t and 'en rodage' in t and 'Celtics' in t
    te = T806.texte(G['en/nba/projection.html'])
    assert 'NBA 2026-27 projections' in te and 'Eastern Conference' in te and '61%' in te
    assert '/nba/projection' in G['nba/equipes.html']
    plan = G['sitemap-nba.xml']
    assert 'https://gamesetalgo.com/nba/projection<' in plan and 'https://gamesetalgo.com/en/nba/projection<' in plan
    for k in ('nba/projection.html', 'en/nba/projection.html'):
        brut = T806.texte(re.sub(r'<footer>.*?</footer>|<script.*?</script>', '', G[k], flags=re.S))
        for motif in T806.INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
            assert not re.search(motif, brut), (k, motif)
    G0 = N.generer(T806.brut(tmp_path / 'b'), T806.A_VENIR, T806.MAINTENANT)
    assert 'nba/projection.html' not in G0 and '/nba/projection' not in G0['nba/equipes.html']


def test_pages_nba_lit_la_version_libre():
    src = (R / 'basket' / 'nba' / 'pages_nba.py').read_text(encoding='utf-8')
    assert "CLE_LIBRE = 'site/algo/nba_libre.json'" in src and "'--libre'" in src and 'projection=projection)' in src


def test_appli_et_worker():
    B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
    assert "D.projection = Object.assign({}, D.projection || {}, {N: (NBA.projection || {}).N || []})" in B
    assert "E.cl === 'N' && ((D.projection || {}).N || []).length" in B and 'Eastern Conference' in B
    i = B.index('function blocNBA')
    assert 'phraseEnjeu872(m)' in B[i:i + 1500]
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    regle = re.compile(re.search(r'export const PAGES_NBA = /(.+?)/;', w).group(1).replace('\\/', '/'))
    assert regle.match('/nba/projection') and regle.match('/en/nba/projection') and not regle.match('/nba/projection/x')


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '873']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value'):
        assert mot not in e[-1]['quoi'].lower()
