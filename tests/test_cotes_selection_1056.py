"""1056 (17/12/2026, Lucas : « On doit garder toutes les informations que l'on relève sur les côtes..ça peut toujours
servir. Fais les 3 points […] ») — scripts/cotes_selection.py : au moment où la sélection privée est figée, UNE requête
/fixtures/odds/main pour ses matchs (correspondance par uid puis par noms), TOUT ce qui revient rangé au coffre privé
(prive/selection/cotes/AAAA-MM-JJ.json), jamais deux fois le même jour, rien sous la réserve de quota, des comptes
seulement dans le journal. Puis selection_du_jour : la cote de la LIGNE EXACTE (relevé du jour, sinon la nuit : 6 h
avant, 2 h avant, clôture), « ligne non proposée » / « cote non relevée ». Pas de réseau : faux api, faux coffre."""
import datetime as dt
import gzip
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(ICI, '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import cotes_selection as CS  # noqa: E402
import selection_du_jour as SD  # noqa: E402

T = dt.datetime(2026, 12, 17, 7, 6, tzinfo=dt.timezone.utc)          # 8 h 06 à Paris, juste après la sélection
JOUR = '2026-12-17'
TABLE = {
    '121': {'marketName': 'Winner', 'handicap': 0.0, 'outcomes': {'121': '1', '122': '2'}},
    '1241': {'marketName': 'Total Games Over Under', 'handicap': 22.5, 'outcomes': {'1241': 'Over', '1242': 'Under'}},
    '1243': {'marketName': 'Total Games Over Under', 'handicap': 18.5, 'outcomes': {'1243': 'Over', '1244': 'Under'}},
    '12293': {'marketName': 'Total Aces', 'handicap': 6.5, 'outcomes': {'12293': 'Over', '12294': 'Under'}},
    '12295': {'marketName': 'Total Aces', 'handicap': 7.5, 'outcomes': {'12295': 'Over', '12296': 'Under'}},
}


class FauxR2:
    def __init__(self, o=None):
        self.o = {k: (v if isinstance(v, bytes) else json.dumps(v).encode()) for k, v in (o or {}).items()}

    def get(self, k):
        return self.o.get(k)

    def put(self, k, data, create_only=False, content_type=None, **kw):
        if create_only and k in self.o:
            raise RuntimeError('déjà là')
        self.o[k] = data

    def list(self, pre):
        return [(k, len(v)) for k, v in sorted(self.o.items()) if k.startswith(pre)]

    def json(self, k):
        return json.loads(self.o[k])


def _x(rub, uid, home, away, pari, debut='2026-12-17T13:00:00+00:00', **kw):
    x = {'rubrique': rub, 'uid': uid, 'debut': debut, 'circuit': 'ATP', 'tournoi': 'T', 'home': home, 'away': away,
         'pari': pari, 'p_algo': 0.6, 'reussite': 0.64, 'n_reussite': 412, 'cote_juste': 1.56}
    x.update(kw)
    return x


V1 = _x('victoire', '2026-12-17_ana_alba_bea_bruno', 'Ana Alba', 'Bea Bruno', 'Ana Alba gagne', cote_pinnacle=1.72,
        p_pinnacle=0.57)
J1 = _x('jeux', '2026-12-17_cid_coste_dan_durand', 'Cid Coste', 'Dan Durand', 'plus de 22,5 jeux')
A1 = _x('aces', '2026-12-17_eva_ernst_fay_fox', 'Eva Ernst', 'Fay Fox', 'moins de 6,5 aces dans le match')
A2 = _x('aces', '2026-12-17_gus_grand_hal_hart', 'Gus Grand', 'Hal Hart', 'plus de 9,5 aces dans le match')
X0 = _x('jeux', '2026-12-17_ivo_inconnu_jan_jarre', 'Ivo Inconnu', 'Jan Jarre', 'plus de 18,5 jeux')     # pas chez la source
DEJA = _x('jeux', '2026-12-17_kim_kent_leo_lenz', 'Kim Kent', 'Leo Lenz', 'plus de 18,5 jeux', debut='2026-12-17T06:00:00+00:00')


def _sel():
    return {'jour': JOUR, 'genere_le': '2026-12-17T07:05:00+00:00', 'victoire': [V1], 'jeux': [J1, X0, DEJA],
            'aces': [A1, A2], 'combine': {'jambes': [dict(V1, score=0.74), dict(J1, score=0.75)], 'reussite': 0.55,
                                          'cote_juste': 1.8}}


MATCHES = [   # matches_oddspapi.json : Ana–Bea et Cid–Dan par uid ; Eva–Fay inversé chez la source (par noms)
    {'id': 'id1', 'commence_time': '2026-12-17T13:00:00Z', 'home_team': 'Ana Alba', 'away_team': 'Bea Bruno'},
    {'id': 'id2', 'commence_time': '2026-12-17T13:00:00Z', 'home_team': 'Cid Coste', 'away_team': 'Dan Durand'},
    {'id': 'id3', 'commence_time': '2026-12-17T13:30:00Z', 'home_team': 'Fox Fay', 'away_team': 'Ernst Eva'},
]
CLOSING = {'atp_t_gus_grand_vs_hal_hart': {'fixture_id': 'id4', 'commence_time': '2026-12-17T13:00:00Z',
                                           'home': 'Gus Grand', 'away': 'Hal Hart', 'history': []}}


def _o(mid, oid, prix, ml=True):
    return {'marketId': int(mid), 'outcomeId': int(oid), 'price': prix, 'mainLine': ml, 'active': True}


def _fixtures():
    return [
        {'fixtureId': 'id1', 'odds': {'pinnacle': {'a': _o(121, 121, 1.70), 'b': _o(121, 122, 2.20)},
                                      'unibet': [_o(121, 121, 1.66), _o(121, 122, 2.15)]}},
        {'fixtureId': 'id2', 'odds': {'pinnacle': {'a': _o(1241, 1241, 1.87), 'b': _o(1241, 1242, 1.95),
                                                   'c': _o(1243, 1243, 1.20, False), 'z': _o(77777, 5, 3.3)},
                                      'bwin': {'a': _o(1241, 1241, 1.83)}}},
        {'fixtureId': 'id3', 'odds': {'pinnacle': {'a': _o(12293, 12293, 1.81), 'b': _o(12293, 12294, 1.99)}}},
        {'fixtureId': 'id4', 'odds': {'pinnacle': {'a': _o(12295, 12295, 1.9), 'b': _o(121, 121, 1.4)}}},
    ]


def _api(appels, rendu=None):
    def api(chemin, params):
        appels.append((chemin, dict(params)))
        return (rendu(params) if rendu else _fixtures()), 200
    return api


def _relever(r2, appels, journal=None, rendu=None, quota=None, environ=None, quand=T):
    return CS.relever(r2, quand, matches=MATCHES, closing=CLOSING, table=TABLE, api=_api(appels, rendu),
                      quota=quota or (lambda: {'remaining': 9000, 'limit': 50000, 'reset_s': 86400}),
                      journal=(journal if journal is not None else (lambda *_: None)), environ=environ or {},
                      books='pinnacle,unibet,bwin,betsson,winamax.fr,unibet.fr,bet365.fr,pmu',
                      books_surs='pinnacle,unibet,bwin,betsson')


def test_une_requete_tout_range_jamais_deux_fois():
    r2, appels, J = FauxR2({'prive/selection/2026-12-17.json': _sel()}), [], []
    assert _relever(r2, appels, J.append) == ('ok', 4)
    assert len(appels) == 1 and appels[0][0] == '/fixtures/odds/main'
    assert appels[0][1]['fixtureIds'] == 'id1,id2,id3,id4' and appels[0][1]['bookmakers'].startswith('pinnacle,')
    D = r2.json('prive/selection/cotes/2026-12-17.json')
    M = D['matchs']
    assert set(M) == {V1['uid'], J1['uid'], A1['uid'], A2['uid']}
    assert M[V1['uid']]['correspondance'] == 'uid' and M[A1['uid']]['correspondance'] == 'noms'
    assert M[A1['uid']]['inverse'] is True and M[J1['uid']]['inverse'] is False
    assert M[A2['uid']]['fixture_id'] == 'id4'                                     # trouvé dans closing_lines.json
    c = M[J1['uid']]['cotes']
    assert c['pinnacle']['total_jeux 22.5'] == {'Over': {'prix': 1.87, 'principale': True}, 'Under': {'prix': 1.95, 'principale': True}}
    assert c['pinnacle']['total_jeux 18.5']['Over'] == {'prix': 1.2, 'principale': False}      # lignes secondaires gardées
    assert c['pinnacle']['marche_77777'] == {'5': {'prix': 3.3, 'principale': True}}             # inconnu : gardé
    assert c['bwin']['total_jeux 22.5']['Over']['prix'] == 1.83                                  # tous les books gardés
    assert M[V1['uid']]['cotes']['unibet']['winner'] == {'1': {'prix': 1.66, 'principale': True}, '2': {'prix': 2.15, 'principale': True}}
    assert M[J1['uid']]['releve_le'] == '2026-12-17T07:06:00Z'
    assert X0['uid'] in D['sans_fixture'] and DEJA['uid'] not in D['traites']                    # commencé : jamais demandé
    assert r2.json(CS.CLE_QUOTA)['remaining'] == 9000
    # second passage le même jour : rien de nouveau, 0 requête
    assert _relever(r2, appels, J.append, quand=T + dt.timedelta(minutes=20))[0] == 'rien' and len(appels) == 1
    # journal : des comptes seulement (ni prix, ni book, ni joueur)
    tout = ' '.join(J).lower()
    for mot in ('pinnacle', 'unibet', 'bwin', 'ana', 'alba', 'coste', 'ernst', '1,87', '1.87', 'id1'):
        assert mot not in tout, mot
    assert '4 match(s) relevé(s)' in tout and '1 requête(s)' in tout


def test_match_nouveau_seul_redemande():
    sel = _sel()
    r2, appels = FauxR2({'prive/selection/2026-12-17.json': sel}), []
    _relever(r2, appels)
    # la correspondance d'Ivo–Jan apparaît plus tard : seul ce match est demandé
    MATCHES.append({'id': 'id9', 'commence_time': '2026-12-17T13:00:00Z', 'home_team': 'Ivo Inconnu', 'away_team': 'Jan Jarre'})
    try:
        st, n = _relever(r2, appels, rendu=lambda p: [{'fixtureId': 'id9', 'odds': {'pinnacle': {'a': _o(1243, 1243, 1.6)}}}])
    finally:
        MATCHES.pop()
    assert (st, n) == ('ok', 1) and len(appels) == 2 and appels[1][1]['fixtureIds'] == 'id9'
    D = r2.json('prive/selection/cotes/2026-12-17.json')
    assert X0['uid'] in D['matchs'] and X0['uid'] not in D['sans_fixture'] and len(D['releves']) == 2


def test_reserve_de_quota_et_sans_selection():
    maintenant = T
    q = {'remaining': 1200, 'limit': 50000, 'reset_s': 86400, 'le': '2026-12-17T06:00:00Z'}
    r2, appels, J = FauxR2({'prive/selection/2026-12-17.json': _sel(), CS.CLE_QUOTA_BASKET: q}), [], []
    assert _relever(r2, appels, J.append) == ('reserve', 0) and appels == []
    assert '::warning::' in J[-1] and 'sous la réserve de 1500' in J[-1]
    assert _relever(r2, appels, environ={'COTES_SELECTION_RESERVE': '1000'})[0] == 'ok' and len(appels) == 1   # réglable
    # quota gardé périmé (renouvelé depuis) : on demande
    r2 = FauxR2({'prive/selection/2026-12-17.json': _sel(),
                 CS.CLE_QUOTA_BASKET: dict(q, le='2026-12-10T06:00:00Z', reset_s=3600)})
    assert _relever(r2, appels)[0] == 'ok' and len(appels) == 2
    # le plus récent des deux quotas gardés fait foi
    r2 = FauxR2({CS.CLE_QUOTA_BASKET: dict(q, remaining=9000, le='2026-12-17T05:00:00Z'), CS.CLE_QUOTA: q})
    assert CS.quota_connu(r2, maintenant) == 1200
    assert CS.reserve({}) == 1500 and CS.reserve({'COTES_SELECTION_RESERVE': 'x'}) == 1500
    # pas de sélection figée (avant 8 h) : rien
    assert _relever(FauxR2(), appels) == ('sans_selection', 0) and len(appels) == 2


def test_liste_elargie_refusee_une_seule_autre_requete():
    r2, appels = FauxR2({'prive/selection/2026-12-17.json': _sel()}), []
    rendu = lambda p: [] if 'pmu' in p['bookmakers'] else _fixtures()  # noqa: E731
    assert _relever(r2, appels, rendu=rendu) == ('ok', 4)
    assert [a[1]['bookmakers'] for a in appels] == ['pinnacle,unibet,bwin,betsson,winamax.fr,unibet.fr,bet365.fr,pmu',
                                                   'pinnacle,unibet,bwin,betsson']
    r2, appels = FauxR2({'prive/selection/2026-12-17.json': _sel()}), []
    assert _relever(r2, appels, rendu=lambda p: []) == ('ok', 0) and len(appels) == 2           # jamais plus de 2
    D = r2.json('prive/selection/cotes/2026-12-17.json')
    assert len(D['non_servis']) == 4 and len(D['traites']) == 4                                # pas redemandés


def test_source_muette_retentee_bornee():
    r2, appels = FauxR2({'prive/selection/2026-12-17.json': _sel()}), []
    muette = lambda p: None  # noqa: E731
    for k in range(1, 4):                                    # 3 passages au plus (ECHECS_MAX), 2 requêtes chacun
        _relever(r2, appels, rendu=muette, quand=T + dt.timedelta(minutes=20 * k))
    assert len(appels) == 6
    D = r2.json('prive/selection/cotes/2026-12-17.json')
    assert len(D['traites']) == 4 and D['echecs'] == 2 and len(D['non_servis']) == 4
    assert _relever(r2, appels, rendu=muette, quand=T + dt.timedelta(hours=2))[0] == 'rien' and len(appels) == 6


# ------------------------------------------------------------------------------------------------ affichage (point 3)
def _releve_doc():
    r2, appels = FauxR2({'prive/selection/2026-12-17.json': _sel()}), []
    _relever(r2, appels)
    return r2.json('prive/selection/cotes/2026-12-17.json')


def _derives(tmp_path, lignes):
    (tmp_path / 'parts').mkdir(exist_ok=True)
    with gzip.open(tmp_path / 'parts' / 'hist_derives_2026-W51.jsonl.gz', 'wt', encoding='utf-8') as f:
        for l in lignes:
            f.write(json.dumps(l) + '\n')
    (tmp_path / 'parts' / 'hist_derives_2026-W40.jsonl').write_text(json.dumps(dict(lignes[0], uid='vieux')) + '\n',
                                                                    encoding='utf-8')
    return SD.charger_derives(str(tmp_path), [JOUR])


def test_ligne_exacte_du_releve_du_jour():
    rel = _releve_doc()
    S = _sel()
    V = SD.vue_site(S, {}, True, [S], {}, {}, T + dt.timedelta(hours=1), releves={JOUR: rel})
    vic, jeux, aces, comb = V['blocs']
    assert jeux['lignes'][0]['chips'][2] == 'cote 1,87 · relevée à 8 h 06'
    assert jeux['lignes'][0]['cote_reelle'] == {'valeur': 1.87, 'reference': 'pinnacle', 'releve_utc': '2026-12-17T07:06+00:00'}
    assert jeux['lignes'][1]['chips'][2] == 'cote non relevée'                     # Ivo–Jan : rien de relevé
    assert aces['lignes'][0]['chips'][2] == 'cote 1,99 · relevée à 8 h 06'          # moins de 6,5 → Under (sens indifférent)
    assert aces['lignes'][1]['chips'][2] == 'ligne non proposée'                    # 9,5 aces : Pinnacle relevé, pas cette ligne
    assert vic['lignes'][0]['chips'][2].startswith('cote 1,72')                     # victoire : la cote de la sélection (1055)
    assert comb['cote_reelle'] == round(1.72 * 1.87, 2) and comb['total']['prix'] == 'cote 3,22'
    assert V['image']['rubriques'][1]['lignes'][0]['prix'] == 'cote 1,87'
    assert V['image']['rubriques'][2]['lignes'][1]['prix'] == ''
    for b in V['blocs']:
        for l in b['lignes']:
            assert not any('pinnacle' in c.lower() for c in l['chips'])
    # victoire sans cote de la sélection : le relevé du jour, sens corrigé si la source inverse les joueurs
    x = dict(V1, cote_pinnacle=None)
    assert SD.cote_reelle(x, {}, JOUR, None, rel)['valeur'] == 1.70
    xi = dict(A1, rubrique='victoire', pari='Eva Ernst gagne')
    rel2 = json.loads(json.dumps(rel))
    rel2['matchs'][A1['uid']]['cotes']['pinnacle']['winner'] = {'1': {'prix': 1.5}, '2': {'prix': 2.6}}
    assert SD.cote_reelle(xi, {}, JOUR, None, rel2)['valeur'] == 2.6               # Eva est le « 2 » de la source
    assert SD.ligne_du_pari(J1) == ('total_jeux 22.5', 'Over') and SD.ligne_du_pari(A1) == ('total_aces 6.5', 'Under')
    assert SD.ligne_du_pari(V1) == ('winner', '1') and SD.ligne_du_pari(V1, inverse=True) == ('winner', '2')


def test_repli_sur_la_nuit_6h_2h_cloture(tmp_path):
    base = {'book': 'pinnacle', 'commence_time': '2026-12-17T13:00:00Z'}
    L = [dict(base, uid=J1['uid'], home='Cid Coste', away='Dan Durand',
              marches={'total_jeux 22.5': {'Over': {'a_6h': 1.91, 'a_2h': 1.88, 'cloture': 1.85}}}),
         dict(base, uid='autre_uid', home='Fox Fay', away='Ernst Eva',                       # par noms, ordre inversé
              marches={'total_aces 6.5': {'Under': {'a_6h': None, 'a_2h': 2.02, 'cloture': 2.0}}}),
         dict(base, uid=A2['uid'], home='Gus Grand', away='Hal Hart',
              marches={'total_aces 9.5': {'Over': {'a_6h': None, 'a_2h': None, 'cloture': 1.77}}}),
         dict(base, uid=X0['uid'], home='Ivo Inconnu', away='Jan Jarre', marches={'winner': {'1': {'cloture': 1.4}}}),
         dict(base, uid=V1['uid'], book='unibet', home='Ana Alba', away='Bea Bruno',
              marches={'winner': {'1': {'cloture': 9.9}}})]                                  # autre book : ignoré
    D = _derives(tmp_path, L)
    assert 'vieux' not in D['uid'] and V1['uid'] not in D['uid']
    S = _sel()
    V = SD.vue_site(S, {}, True, [S], {}, {}, T, releves={}, derives=D)
    _, jeux, aces, _ = V['blocs']
    assert jeux['lignes'][0]['chips'][2] == 'cote 1,91 · 6 h avant'
    assert jeux['lignes'][1]['chips'][2] == 'ligne non proposée'                    # Ivo–Jan : relevé, sans 18,5 jeux
    assert aces['lignes'][0]['chips'][2] == 'cote 2,02 · 2 h avant'
    assert aces['lignes'][1]['chips'][2] == 'cote 1,77 · clôture'
    # le relevé du jour passe AVANT la nuit
    V = SD.vue_site(S, {}, True, [S], {}, {}, T, releves={JOUR: _releve_doc()}, derives=D)
    assert V['blocs'][1]['lignes'][0]['chips'][2] == 'cote 1,87 · relevée à 8 h 06'
    # l'historique des 7 jours montre la cote de chaque choix quand elle est connue
    hier = dict(_sel(), jour='2026-12-16')
    V = SD.vue_site(dict(_sel(), jour='2026-12-18'), {}, True, [hier], {}, {}, T, releves={}, derives=D)
    h = {l['choix']: l['prix'] for l in V['historique'][0]['lignes']}
    assert h['plus de 22,5 jeux'] == 'cote 1,91 · 6 h avant' and h['Ana Alba gagne'].startswith('cote 1,72')
    assert SD.semaines(['2026-12-17']) == {'2026-W51'} and SD.semaines(['2026-12-20']) == {'2026-W51', '2026-W52'}


def test_figees_ignore_le_releve_et_main_le_lit():
    r2 = FauxR2({'prive/selection/2026-12-16.json': dict(_sel(), jour='2026-12-16'),
                 'prive/selection/cotes/2026-12-16.json': {'jour': '2026-12-16', 'matchs': {}},
                 'prive/selection/cotes/quota.json': {'remaining': 1}})
    F = SD.figees(r2)
    assert [f['jour'] for f in F] == ['2026-12-16']
    assert set(SD.releves_du_coffre(r2, ['2026-12-16', '2026-12-17'])) == {'2026-12-16'}
    src = open(os.path.join(R, 'simulateur', 'selection_du_jour.py'), encoding='utf-8').read()
    assert 'releves_du_coffre(r2, jours), charger_derives(racine, jours)' in src
    assert 'les totaux de\n#     jeux (games_markets.py' not in src and 'CORRECTION du commentaire du 1055' in src


def test_workflow_et_journal_public():
    w = open(os.path.join(R, '.github', 'workflows', 'pronostics_quotidien.yml'), encoding='utf-8').read()
    i_sel = w.index('python simulateur/selection_du_jour.py . --telegram')
    i_rel = w.index('python scripts/discret.py -- python scripts/cotes_selection.py . --drapeau /tmp/gsa_cotes_selection')
    i_pub = w.index('pronostics_prives.py public .')
    assert i_sel < i_rel < i_pub
    etape = w[w.rindex('- name:', 0, i_rel):i_rel]
    assert 'RAPIDAPI_KEY: ${{ secrets.RAPIDAPI_KEY }}' in etape and 'continue-on-error: true' in etape
    assert 'if [ -e /tmp/gsa_cotes_selection ]; then python simulateur/selection_du_jour.py .' in w   # vue réécrite
    for f in ('/scripts/cotes_selection.py', '/scripts/oddspapi_v5.py', '/scripts/marches_derives.py',
              '/scripts/discret.py', '/marches_oddspapi.json'):
        assert '            ' + f + '\n' in w, f
    # 1057 (17/12/2026, Lucas : « passe les en privé ») : les relevés ne sont plus dans git — les deux dernières semaines
    # viennent du coffre privé (scripts/derives_prives.py) au lieu d'un « git sparse-checkout add »
    j = w.index('python3 scripts/derives_prives.py tirer --semaines 2')
    assert j < i_sel and '            /scripts/derives_prives.py\n' in w
    for nom in re.findall(r'- name: (.*)', w):
        assert ': ' not in nom, nom
    # aucune trace de la clé dans les workflows du Lab ni dans pages.yml
    for wf in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        p = os.path.join(R, '.github', 'workflows', wf)
        if os.path.exists(p):
            assert 'rapidapi' not in open(p, encoding='utf-8').read().lower(), wf
    src = open(os.path.join(R, 'scripts', 'cotes_selection.py'), encoding='utf-8').read()
    for l in re.findall(r"journal\((f?'[^\n]*)", src):                        # le journal : des comptes seulement
        assert not re.search(r"\{[^}]*(home|away|prix|book|cotes|fid)\b", l), l
    assert 'COÛT : 1 requête par jour (2 au pire)' in src
