"""1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site ; garder
et pousser les pages utiles ; plus aucune nouvelle vague de pages »).

scripts/seo_qualite.py porte les règles (R1 à R7) et la fonction unique indexable(type, infos), lue par chaque
générateur (balise robots) et par chaque plan du site. Vérifié ici, sans réseau, dans tmp_path :
  — les règles elles-mêmes, famille par famille ;
  — tennis (scripts/pages_seo.py, scripts/pages_itf.py) : aucune page noindex dans sitemap.xml, aucune page du plan en
    noindex, les pages retirées identiques pour le visiteur (seule la balise robots en plus), canonical inchangé ;
  — tennis de table et badminton : matchs terminés jugés sur les faits de leur page (R4 réécrite par 1111), à venir
    gardés, pages déjà publiées refaites par lots ;
  — basket Europe, NBA, foot : plan = exactement les pages sans noindex ;
  — « plus de vague » : plafonds figés ici, nombre d'adresses indexables des données d'essai relevé ici ;
  — chaque workflow qui construit ces pages a scripts/seo_qualite.py dans son sparse-checkout.
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('scripts', 'tennis_de_table', 'badminton', 'basket', 'basket/nba', 'foot', 'tests'):
    sys.path.insert(0, str(R / d))
import seo_qualite as SQ  # noqa: E402
import pages_seo as PS  # noqa: E402

BALISE = '<meta name="robots" content="noindex, follow">'


# ------------------------------------------------------------------ les règles
def test_regles_ecrites_en_tete_avant_le_code():
    src = (R / 'scripts' / 'seo_qualite.py').read_text(encoding='utf-8')
    tete = src.split('\ndef ', 1)[0]
    for r in ('R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'GARDÉES', 'PLUS DE VAGUE', 'noindex, follow', 'SEUIL_TEXTE'):
        assert r in tete, r
    assert '1065 (17/12/2026, Lucas' in tete


def test_indexable_famille_par_famille():
    I = SQ.indexable
    # R1 : joueur « résultats seulement »
    assert not I('tennis_joueur_resultats', {'principal': False, 'profil': 80})                     # seulement ITF
    assert not I('tennis_joueur_resultats', {'principal': True, 'profil': 200, 'texte': 2000})     # 1125 (R8 c) : plus gardé
    assert I('tennis_joueur_resultats', {'tete': True, 'texte': 2000})                              # sauf la tête du classement
    assert I('tennis_joueur_resultats', {'a_venir': True, 'profil': 0, 'texte': 2000})              # pronostic à venir
    # R2 : face-à-face
    assert not I('tennis_face', {'n': 9, 'texte': 5000}) and I('tennis_face', {'n': 10, 'texte': 5000})      # 1125 (R8 b)
    # R3 : ITF
    for t in ('itf_tournoi', 'itf_jour', 'itf_joueur'):
        assert not I(t, {'texte': 10 ** 5}), t
    assert I('itf_index') and I('itf_resultats', {'texte': 10})
    # R4 : ping et badminton terminés ; à venir gardés, même courts. 1111 (22/12/2026) : R4 réécrite — sans faits (ancien
    # appel), retirés ; avec score détaillé + % + un bloc de faits + corps utile suffisant, gardés
    assert not I('tt_match_fini') and not I('bad_match_fini')
    ok = {'manches': 3, 'pct': True, 'blocs': 1, 'texte': SQ.SEUIL_TEXTE}
    assert I('tt_match_fini', ok) and I('bad_match_fini', ok)
    for k, v in (('manches', 1), ('pct', False), ('blocs', 0), ('texte', SQ.SEUIL_TEXTE - 1)):
        assert not I('tt_match_fini', {**ok, k: v}), k
    assert I('tt_match_a_venir', {'texte': 100}) and I('bad_match_a_venir', {'texte': 100}) and I('tennis_match_a_venir', {'texte': 10})
    # R5 : tennis terminé
    for t in ('tennis_match_fini', 'basket_match_joue', 'nba_match_joue', 'foot_match'):               # 1125 (R8 a)
        assert I(t, {'jours': 14, 'texte': 1500}) and not I(t, {'jours': 15, 'stats': True, 'texte': 1500}), t
        assert I(t, {'jours': -3, 'texte': 1500}) and I(t, {'jours': None, 'texte': 1500}), t
    # R6 : corps utile trop court (pas pour les pages fixes)
    assert not I('tennis_tournoi', {'texte': SQ.SEUIL_TEXTE - 1}) and I('tennis_tournoi', {'texte': SQ.SEUIL_TEXTE})
    assert I('fixe', {'texte': 10}) and I('competition', {'texte': 10})
    # R7 : seuils déjà en place
    assert not I('basket_joueur', {'n': SQ.BASKET_JOUEUR_MIN - 1}) and I('nba_joueur', {'n': SQ.BASKET_JOUEUR_MIN, 'texte': 900})
    assert not I('tennis_joueur', {'n': 4}) and I('tennis_joueur', {'n': 5}) and I('tennis_joueur', {'n': 2, 'tete': True}) and I('tennis_joueur', {'n': 2, 'a_venir': True}) and not I('doublon')
    assert SQ.TENNIS_JOUEUR_MIN == PS.MIN_MATCHS_JOUEUR
    with pytest.raises(ValueError):
        I('nouvelle_famille')                                       # aucune famille sans règle écrite


def test_longueur_utile_et_balise():
    p = ('<html><head><title>x</title><link rel="canonical" href="https://gamesetalgo.com/a"></head><body><header>Menu menu</header>'
         '<h1>Titre</h1><script>var a="beaucoup de texte"</script><style>.a{}</style><p>Un &amp; deux</p><button>Partager</button>'
         '<footer>Pied</footer></body></html>')
    assert SQ.texte_utile(p) == 'Titre Un & deux' and SQ.longueur_utile(p) == len('Titre Un & deux')
    m = SQ.marquer_noindex(p)
    assert m == p.replace('/a">', '/a">' + BALISE, 1) and SQ.est_noindex(m) and not SQ.est_noindex(p)
    assert SQ.marquer_noindex(m) == m                                     # jamais deux fois
    assert SQ.adresses_du_plan('<loc>https://gamesetalgo.com/</loc><loc>https://gamesetalgo.com/en/x</loc>') == ['/', '/en/x']


# ------------------------------------------------------------------ tennis : pages_seo et pages_itf
def _m(uid, debut, h, a, p, g='home', stats=False):
    reel = {'gagnant': g, 'score': '6-4 6-3', 'sets': '2-0'}
    if stats:
        reel['feuille'] = [{'premiere_pct': 61, 'aces': 5}, {'premiere_pct': 58, 'aces': 2}]
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'tournoi': 'ATP Challenger Test', 'circuit': 'CH', 'surface': 'Clay',
            'premier': {'combinaison': {'p_home': p}}, 'reel': reel}


def _doc():
    return {'matchs': [
        _m('2026-10-20_vieux_sans', '2026-10-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.62),                   # > 30 jours, sans stats
        _m('2026-10-21_vieux_avec', '2026-10-21T10:00', 'Aaa Bbb', 'Eee Fff', 0.58, stats=True),       # > 30 jours, avec stats
        _m('2026-12-10_aa_cc', '2026-12-10T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.66),                         # récent
        _m('2026-12-11_aa_gg', '2026-12-11T10:00', 'Aaa Bbb', 'Ggg Hhh', 0.55, g='away'),
        _m('2026-12-12_aa_gg', '2026-12-12T10:00', 'Ggg Hhh', 'Aaa Bbb', 0.51),
        _m('2026-12-13_aa_gg', '2026-12-13T10:00', 'Aaa Bbb', 'Ggg Hhh', 0.71),
    ]}


def _construire(dossier, toujours=False, monkeypatch=None):
    if toujours:
        monkeypatch.setattr(SQ, 'indexable', lambda t, i=None: True)
    PS.construire(_doc(), str(dossier), maintenant='2026-12-17T12:00')
    return dict(PS.construire.dernier)


def _pages(d):
    out = {}
    for p in d.rglob('*.html'):
        rel = p.relative_to(d).as_posix()[:-5]
        out['/' + ('' if rel == 'index' else rel)] = p.read_text(encoding='utf-8')
    return out


def test_tennis_plan_sans_noindex_et_pages_retirees_inchangees(tmp_path, monkeypatch):
    s = tmp_path / 'site'
    x = _construire(s)
    P = _pages(s)
    plan = set(SQ.adresses_du_plan((s / 'sitemap.xml').read_text(encoding='utf-8')))
    retirees = {c for c, h in P.items() if SQ.est_noindex(h)}
    assert retirees and not retirees & plan                                       # jamais une page noindex dans le plan
    assert all(c in P for c in plan if c not in ('/', '/methode.html', '/apropos.html', '/tennis-de-table', '/badminton', '/basket',
                                                 '/top', '/en/top', '/joueurs-algo', '/en/joueurs-algo', '/es') + PS.APPLI_PLAN)   # 1112 : + l'appli en anglais ; 1247 : /es (es/index.html)
    for c in ('/match/2026-10-20_vieux_sans', '/en/match/2026-10-20_vieux_sans', '/match/2026-10-21_vieux_avec',      # 1125 : R8 a
              '/face-a-face/aaa-bbb-vs-ggg-hhh', '/en/joueur/ggg-hhh',                             # 1125 : R8 b, c
              '/face-a-face/aaa-bbb-vs-ccc-ddd', '/en/face-a-face/aaa-bbb-vs-ccc-ddd'):           # R2 : 2 matchs
        assert c in retirees and P[c].count(BALISE) == 1, c
        assert f'<link rel="canonical" href="https://gamesetalgo.com{c}">' in P[c]            # canonical inchangé
    for c in ('/match/2026-12-10_aa_cc', '/en/match/2026-12-11_aa_gg',
              '/joueur/aaa-bbb', '/itf', '/resultats-itf', '/en/itf', '/tennis-predictions-today', '/matchs'):
        assert c in plan and c not in retirees, c
    assert any(c.startswith('/itf/jour/') for c in retirees) and not any(c.startswith(('/itf/', '/en/itf/')) for c in plan)   # R3
    assert x['retirees'] == len(PS.RETIREES) and x['familles']['tennis_face'] == [0, 4]
    # le visiteur voit la même page : sans la règle, seule la balise robots change
    t = tmp_path / 'sans_regle'
    _construire(t, True, monkeypatch)
    Q = _pages(t)
    for c in retirees:
        if BALISE in Q[c]:
            continue                                                               # déjà noindex avant (jour ITF vide, joueur à 1 match)
        assert P[c].replace(BALISE, '', 1) == Q[c], c
    # liens internes : toujours suivis (« follow »), jamais nofollow
    assert not any('nofollow' in h for h in P.values())


def test_tennis_pages_publiques_sans_mots_interdits(tmp_path):
    s = tmp_path / 'site'
    _construire(s)
    for c, h in _pages(s).items():
        if not SQ.est_noindex(h) or c.startswith(('/itf', '/en/itf')):
            continue
        corps = h.split('</header>', 1)[-1].split('<footer>', 1)[0]
        corps = re.sub(r'(?is)<script.*?</script>', '', corps)
        for mot in ('marché', 'Pinnacle', 'parier', ' value'):
            assert mot not in corps, (c, mot)


# ------------------------------------------------------------------ tennis de table, badminton
class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, data, content_type=None):
        self.d[k] = data


def _x(i, h, a, t, g=1):
    return {'id': i, 'ligue': 'Poland', 't': t, 'tournoi': 'Liga Pro, MS', 'h': h, 'a': a, 'g': g, 'p_h': 0.62,
            'bon': g == 1, 'manches': [[11, 5], [11, 7], [11, 9]], 'juge': True, 'statut': 'termine'}


@pytest.mark.parametrize('sport', ['tt', 'bad'])
def test_ping_badminton_termines_selon_les_faits_a_venir_gardes(sport):   # 1111 : R4 réécrite (avant : tous retirés)
    import pages_tt
    import pages_badminton
    P = pages_tt if sport == 'tt' else pages_badminton
    base = P.BASE
    t0 = int(dt.datetime(2026, 12, 16, 10, tzinfo=dt.timezone.utc).timestamp())
    maintenant = dt.datetime(2026, 12, 16, 15, tzinfo=dt.timezone.utc)
    cf = Coffre()
    L = [_x(100 + k, 'Jan Kowalski', f'Adam Nowak{k % 2}', t0 + 600 * k) for k in range(6)]
    venir = [{'id': 900, 'ligue': 'Poland', 't': t0 + 86400, 'tournoi': 'Liga Pro, MS', 'tour': 'R1', 'epreuve': 'MS',
              'h': 'Jan Kowalski', 'a': 'Zed Q'}]
    P.publier(cf, L, maintenant, None, journal=lambda *_: None, a_venir=venir)
    plan = cf.d[P.CLE_SITEMAP].decode()
    for k in range(6):
        for L_ in ('fr', 'en'):
            h = cf.d[f"{P.prefixe(L_)}match/{100 + k}.html"].decode()
            assert h.count(BALISE) == 0 and 'data-fait="bloc"' in h            # 1111 : faits suffisants → indexé
        assert f'{base}/match/{100 + k}<' in plan
    # 1111 : un match sans aucun fait de plus (deux joueurs inconnus, aucun face-à-face) reste retiré, hors du plan
    P.publier(cf, [_x(150, 'Nouveau Un', 'Nouveau Deux', t0 + 7200)], maintenant, None, journal=lambda *_: None)
    h = cf.d[f"{P.PREFIXE}match/150.html"].decode()
    assert h.count(BALISE) == 1 and 'data-fait="bloc"' not in h
    assert f'{base}/match/150<' not in cf.d[P.CLE_SITEMAP].decode()
    plan = cf.d[P.CLE_SITEMAP].decode()
    assert f'<loc>https://gamesetalgo.com{base}/match/900</loc>' in plan                     # à venir : gardé
    assert not SQ.est_noindex(cf.d[f"{P.PREFIXE}match/900.html"].decode())
    assert f'<loc>https://gamesetalgo.com{base}/joueur/jan-kowalski</loc>' not in plan          # 1125 (R8 d) : 6 matchs jugés, moins de 10
    for u in SQ.adresses_du_plan(plan):                                          # aucune page noindex dans le plan
        cle = ('site/algo' + u + '.html')
        if cle in cf.d:
            assert not SQ.est_noindex(cf.d[cle].decode()), u


@pytest.mark.parametrize('sport', ['tt', 'bad'])
def test_ping_badminton_pages_deja_publiees_refaites_par_lots(sport, monkeypatch):
    """1111 (22/12/2026) : les pages déjà publiées (marquées « noindex » par 1065) sont refaites par lots depuis l'archive,
    avec le bloc de faits et la règle R4 réécrite ; l'ancien marquage par lots (1065) ne tourne plus."""
    import pages_tt
    import pages_badminton
    P = pages_tt if sport == 'tt' else pages_badminton
    t0 = int(dt.datetime(2026, 12, 10, 10, tzinfo=dt.timezone.utc).timestamp())
    maintenant = dt.datetime(2026, 12, 16, 15, tzinfo=dt.timezone.utc)
    cf = Coffre()
    cle = 'prive/x/archive/{mois}.jsonl'
    L = [_x(200 + k, f'Joueur {k % 2}', f'Autre {k % 2}', t0 + 900 * k, 1 + k % 2) for k in range(7)]
    cf.put(cle.format(mois='2026-12'), b''.join(json.dumps(x).encode() + b'\n' for x in L))
    P.publier(cf, L, maintenant, None, journal=lambda *_: None)
    # l'état d'avant le paquet 1111 : pages marquées noindex (1065), rattrapage de l'archive fini, pas de décision notée
    for k, v in list(cf.d.items()):
        if '/match/' in k and k.endswith('.html'):
            cf.d[k] = SQ.marquer_noindex(v.decode().replace('data-fait="bloc"', '')).encode()
    E = json.loads(cf.d[P.CLE_ETAT])
    for c in ('reindex_1111_ok', 'rattrapage_1111'):
        E.pop(c, None)
    for m in E['matchs']:
        m.pop('ix', None)
    E.update({'rattrapage_fini': True, 'noindex_1065_ok': False})
    cf.d[P.CLE_ETAT] = json.dumps(E).encode()
    monkeypatch.setattr(P, 'LOT_REINDEX', 3)
    journal = []
    plus_tard = maintenant + dt.timedelta(hours=1)
    P.publier(cf, [], plus_tard, cle, journal=journal.append)
    libres = [m['id'] for m in json.loads(cf.d[P.CLE_ETAT])['matchs'] if m.get('ix')]
    assert len(libres) == 3 and any('refaites (1111), 3 réindexées' in l for l in journal)
    for i in libres:
        for L_ in ('fr', 'en'):
            assert not SQ.est_noindex(cf.d[f"{P.prefixe(L_)}match/{i}.html"].decode())
    for _ in range(4):
        P.publier(cf, [], plus_tard, cle, journal=lambda *_: None)
    E = json.loads(cf.d[P.CLE_ETAT])
    assert E['reindex_1111_ok'] and E['noindex_1065_ok'] and all(m.get('ix') for m in E['matchs'])
    plan = cf.d[P.CLE_SITEMAP].decode()
    for x in L:
        assert f"{P.BASE}/match/{x['id']}<" in plan
    for u in SQ.adresses_du_plan(plan):                                          # aucune page noindex dans le plan
        c = 'site/algo' + u + '.html'
        if c in cf.d:
            assert not SQ.est_noindex(cf.d[c].decode()), u


# ------------------------------------------------------------------ basket Europe, NBA, foot
def _plan_exact(G, plan_cle):
    plan = set(SQ.adresses_du_plan(G[plan_cle]))
    html = {'/' + k[:-5]: v for k, v in G.items() if k.endswith('.html')}
    assert {c for c, h in html.items() if not SQ.est_noindex(h)} == plan
    return {c for c, h in html.items() if SQ.est_noindex(h)}


def test_basket_europe_nba_foot_plan_exactement_les_pages_indexables(tmp_path):
    import test_basket_pages_766 as TB
    import test_basket_nba_pages_806 as TN
    import test_foot_949_951 as TF
    _plan_exact(TB.pages(tmp_path / 'eu'), 'sitemap-basket.xml')
    ret = _plan_exact(TN.pages(tmp_path / 'nba'), 'sitemap-nba.xml')
    assert ret and all('/nba/joueur/' in c or '/nba/match/' in c for c in ret)       # 1125 (R8 a, d) : joueurs peu vus, vieux matchs
    regs, hist, ms = TF._matchs()
    suivi = TF.PV.suivre({}, ms, "2000-01-01T00:00Z", {})
    V = TF.PV.versions(ms, [], regs, {}, hist, {}, TF.PV.offerts_du_jour(ms, suivi, TF.DEMAIN), "x")
    import pages_foot
    _plan_exact(pages_foot.construire(V["libre"]), 'sitemap-foot.xml')


# ------------------------------------------------------------------ plus de vague
# Les plafonds décidés le 17/12/2026 (par famille et par langue). Les relever est une DÉCISION : on change ici ET dans
# scripts/seo_qualite.py, exprès.
PLAFONDS_DECIDES = {         # 1125 (26/12/2026) : le grand tri (R8 e)
    'tennis_match_fini': 400, 'tennis_match_a_venir': 400, 'tennis_joueur': 500, 'tennis_joueur_resultats': 150,
    'tennis_face': 200, 'tennis_tournoi': 80,
    'tt_match_a_venir': 80, 'tt_joueur': 50, 'tt_tournoi': 15, 'tt_match_fini': 30,
    'bad_match_a_venir': 80, 'bad_joueur': 50, 'bad_tournoi': 15, 'bad_match_fini': 30,
    'basket_match_joue': 80, 'basket_match_a_venir': 60, 'basket_equipe': 60, 'basket_joueur': 120,
    'nba_match_joue': 130, 'nba_match_a_venir': 80, 'nba_equipe': 40, 'nba_joueur': 200,
    'foot_match': 300, 'foot_equipe': 200, 'foot_club': 60,
}
# Adresses indexables (deux langues) des données d'essai ci-dessus, relevées le 17/12/2026 : une hausse = une vague.
REFERENCE_ESSAI = {'tennis_match_fini': 8, 'tennis_joueur': 2, 'tennis_tournoi': 4, 'itf_index': 2, 'itf_resultats': 2}


def test_plafonds_figes():
    assert SQ.PLAFONDS == PLAFONDS_DECIDES
    assert set(SQ.PLAFONDS) <= SQ.TYPES and not set(SQ.PLAFONDS) & (SQ.TYPES_FIXES | SQ.TYPES_RETIRES)
    assert 2 * sum(v for k, v in SQ.PLAFONDS.items() if k.startswith('tennis_')) < PS.SITEMAP_MAX   # le plan tennis tient


def test_pas_de_vague_sur_les_donnees_d_essai(tmp_path):
    x = _construire(tmp_path / 'site')
    indexees = {k: v[0] for k, v in x['familles'].items() if v[0]}
    assert set(indexees) <= set(REFERENCE_ESSAI), set(indexees) - set(REFERENCE_ESSAI)   # nouvelle famille dans Google
    for k, n in indexees.items():
        assert n <= REFERENCE_ESSAI[k], (k, n, REFERENCE_ESSAI[k])
    plan = SQ.adresses_du_plan((tmp_path / 'site' / 'sitemap.xml').read_text(encoding='utf-8'))
    assert len(plan) <= 103, len(plan)                                           # relevé : 90 adresses ; 1247 : + 2 pages espagnoles fixes ; 1254 : + 1


def test_plafond_atteint_retire_le_reste(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(SQ.PLAFONDS, 'tennis_match_fini', 2)
    x = _construire(tmp_path / 'site')
    assert x['familles']['tennis_match_fini'][0] == 4                             # 2 par langue
    plan = SQ.adresses_du_plan((tmp_path / 'site' / 'sitemap.xml').read_text(encoding='utf-8'))
    assert len([c for c in plan if '/match/' in c]) == 4
    assert 'plafond tennis_match_fini atteint' in capsys.readouterr().out
    for c in plan:
        p = tmp_path / 'site' / (c.strip('/') + '.html')
        if p.exists():
            assert not SQ.est_noindex(p.read_text(encoding='utf-8')), c


def test_chaque_famille_des_generateurs_a_sa_regle():
    vus = set()
    for f in ('scripts/pages_seo.py', 'scripts/pages_itf.py', 'tennis_de_table/pages_tt.py', 'badminton/pages_badminton.py',
              'basket/pages_basket.py', 'basket/nba/pages_nba.py', 'foot/pages_foot.py'):
        src = (R / f).read_text(encoding='utf-8')
        assert 'seo_qualite' in src or 'SQ.' in src, f
        vus |= set(re.findall(r"['\"]((?:tennis|itf|basket|nba|foot)_(?:match_fini|match_a_venir|match_joue|match|joueur_resultats|joueur"
                              r"|face|tournoi|equipe|club|index|resultats|jour))['\"]", src))
        vus |= {s_ + x for x in re.findall(r"'\{sport\}_([a-z_]+)'", src) for s_ in ('tt_', 'bad_')}
    assert {'tennis_match_fini', 'tennis_face', 'itf_tournoi', 'itf_jour', 'basket_joueur', 'nba_joueur', 'foot_match'} <= vus, vus
    assert vus <= SQ.TYPES, vus - SQ.TYPES


def test_sparse_checkout_des_workflows():
    for w in sorted((R / '.github' / 'workflows').glob('*.yml')):
        y = w.read_text(encoding='utf-8')
        if 'sparse-checkout' not in y:
            continue
        construit = re.search(r'pages_seo\.py|pages_basket\.py|pages_nba\.py|pages_foot\.py|pronostics_tt\.py|pronostics_badminton\.py'
                              r'|discover -s (?:tennis_de_table|badminton)/tests', y)
        if construit and re.search(r'^\s+/?(?:basket|foot|tennis_de_table|badminton|scripts/pages_seo\.py)', y, re.M):
            assert 'scripts/seo_qualite.py' in y, w.name
