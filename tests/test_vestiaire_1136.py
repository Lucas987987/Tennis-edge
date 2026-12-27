# -*- coding: utf-8 -*-
"""1136 (27/12/2026, Lucas) : « Le vestiaire de l'algo », le Telegram public t.me/VestiaireAlgo."""
import datetime as dt
import json
import os
import re
import sys

R = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for d in ('scripts', 'basket'):
    sys.path.insert(0, os.path.join(R, d))
import vestiaire as V  # noqa: E402

N = dt.datetime(2026, 12, 28, 10, 20, tzinfo=dt.timezone.utc)


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def h(n):
    return (N + dt.timedelta(hours=n)).isoformat().replace('+00:00', 'Z')


def nba(i, a, b, p, n, **k):
    return dict({'id': i, 'comp': 'N', 'debut': h(n), 'offert': True, 'statut': 'a_venir', 'p_dom': p, 'dom': {'nom': a}, 'ext': {'nom': b},
                 'score_dom': 110, 'score_ext': 104, 'joueurs': {'dom': [], 'ext': []}}, **k)


SITE = {'match_du_jour': {'uid': 't1'}, 'match_offert': {'uid': 't2'}, 'matchs': [
    {'uid': u, 'circuit': 'ATP', 'tournoi': 'ATP Brisbane', 'home': a, 'away': b, 'p_home': p, 'debut_utc': h(9)}
    for u, a, b, p in (('t1', 'Holger Rune', 'Grigor Dimitrov', .56), ('t2', 'A. Davidovich', 'G. Mpetshi', .42), ('t3', 'Reserve Plus', 'Autre', .8))]}
DOCS = {'foot': {}, 'basket': {}, 'nba': {'genere_le': h(-3), 'matchs': [nba('N1', 'Los Angeles Lakers', 'Utah Jazz', 43, 14), nba('N2', 'Boston Celtics', 'Miami Heat', 71, 15),
                                                                        nba('N9', 'Orlando Magic', 'Chicago Bulls', 60, 15, offert=False)]}}


class Coffre:
    def __init__(s):
        s.d = {'site/algo/nba.json': json.dumps(DOCS['nba']).encode()}

    def get(s, k):
        return s.d.get(k)

    def put(s, k, v, **_):
        s.d[k] = v


def test_seulement_les_matchs_offerts():
    ids = {x['id'] for x in V.offerts(SITE, DOCS, N)}
    assert ids == {'t1', 't2', 'N1', 'N2'}                     # ni t3 (Plus) ni N9 (pas offert)


def test_hier_total_et_erreur_toujours_montres():
    J = [{'circuit': 'ATP', 'debut': '2026-12-27T%02d:00' % i, 'home': 'H%d' % i, 'away': 'A%d' % i, 'p_home': .6 + i / 100, 'gagnant': 'home' if i % 3 else 'away'} for i in range(9)]
    B0 = {'global': {'n': 2594, 'vainqueurs': 1783}, 'top_confiance': {'part_pct': 30, 'haut': {'n': 779, 'vainqueurs': 660}}}
    docs = {'foot': {'championnats': {'F1': {'direct': {'n_1n2': 90, 'favori_ok': 50}}, 'E1': {'direct': {'n': 0, 'rodage': True}}}},
            'nba': {'bilan_direct': {'depuis': '2026-12-01', 'N': {'n': 150, 'ok': 96}}}}
    plus, hier = {'bilan': dict(B0, derniers=J)}, dt.date(2026, 12, 27)
    T = V.total(SITE, plus, docs)
    assert T == {'n': 2834, 'ok': 1929, 'top': {'part': 30, 'n': 779, 'ok': 660},
                 'sports': {'tennis': [1783, 2594], 'basket': [96, 150], 'foot': [50, 90]}}     # 70 % ou plus : tennis
    B = V.bilan_hier(V.hier(SITE, plus, {}, hier), T)
    t = V.texte_hier(B).replace('\u00a0', ' ')
    assert 'Tous les matchs depuis le lancement : 1 929 bons résultats sur 2 834 matchs' in t and 'Foot : 56 % (50 sur 90), avec 3 issues possibles' in t and '85 % de réussite' in t and '660 vainqueurs trouvés sur 779, les 30 % de matchs' in t
    assert 'H6' in t and '❌' in t                               # H6 (66 %), l'erreur au plus haut % : toujours montrée
    h, _ = V.page('hier', B, R)
    assert '660 sur 779' in h and 'Les 30&nbsp;% de matchs' in h and '✗ H6' in h and h.count('2 issues possibles') == 2 and h.count('3 issues possibles') == 1
    T['sports']['foot'] = [12, 20]
    assert [x[0] for x in V.par_sport(T)] == ['tennis', 'basket']     # moins de 30 matchs : pas de %
    assert '929' in V.page('hier', dict(B, total=dict(T, top=None)), R)[0]       # sans ce chiffre : le total tous sports
    assert not V.bilan_hier(V.hier(SITE, {'bilan': {'derniers': J[:4]}}, {}, hier), T)      # moins de 5 matchs jugés hier : rien
    assert not V.bilan_hier(V.hier(SITE, plus, {}, hier), dict(T, n=60))                # moins de 100 au total : rien


def test_une_seule_video_par_lancement(monkeypatch):
    env = []
    monkeypatch.setattr(V, 'rendre', lambda g, x, r, s: None)
    monkeypatch.setattr(V, 'envoyer_video', lambda c, t: env.append(t) or True)
    monkeypatch.setattr(V, 'youtube', lambda c, g, x: 'id')
    import publier_instagram as PI
    ig = []
    monkeypatch.setattr(PI, 'main', lambda a, **k: ig.append(a) or 0)
    c, n = Coffre(), 0
    while V.passage(R, c, maintenant=N + dt.timedelta(hours=1), journal=lambda *_: None, donnees=(SITE, {})) == 'envoye':
        n += 1
        assert n < 9
    faits = json.loads(c.d[V.CLE_ETAT])['faits']
    assert n == len(env) == len(faits) == len(set(faits)) >= 3 and faits[0] == 'infos' and len(ig) == 1
    for t in env:
        assert not V.MOTS_INTERDITS(t) and 'Reserve Plus' not in t


def test_envoi_rate_reessaye_trois_fois(monkeypatch):
    monkeypatch.setattr(V, 'rendre', lambda g, x, r, s: None)
    monkeypatch.setattr(V, 'envoyer_video', lambda c, t: False)
    monkeypatch.setattr(V, 'youtube', lambda c, g, x: None)
    import publier_instagram as PI
    monkeypatch.setattr(PI, 'main', lambda a, **k: 0)
    c = Coffre()
    r = [V.passage(R, c, maintenant=N, journal=lambda *_: None, donnees=(SITE, {})) for _ in range(3)]
    assert r[:2] == ['rate', 'rate'] and r[2] == 'envoye'       # la 3e fois, on passe à la suite


def test_alertes_de_cotes_en_prive():
    for f in ('capture_closing.yml', 'steam_pipeline.yml', 'courbes_alertes.yml'):
        t = lire('.github', 'workflows', f)
        assert 'secrets.TELEGRAM_PUBLIC_CHAT_ID' not in t and 'TELEGRAM_PUBLIC_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}' in t, f


def test_fichiers_presents_dans_chaque_workflow():
    for f in ('vestiaire', 'basket_video', 'video_simulation', 'foot_video', 'video_question'):
        t = lire('.github', 'workflows', f + '.yml')
        for x in ('/scripts/vestiaire.py', '/scripts/video_question.py', '/basket/post_offerts.py'):
            assert x in t, (f, x)


def test_lien_sur_le_site_et_dans_les_textes():
    A = lire('algo', 'index.html')
    assert A.count('href="https://t.me/VestiaireAlgo"') == 4 and 'data-ve="menu"' in A and 'data-ve="accueil"' in A
    for p in (('algo', 'apropos.html'), ('algo', 'methode.html'), ('algo', 'pourquoi-plus.html'), ('scripts', 'pages_seo.py')):
        assert 'https://t.me/VestiaireAlgo' in lire(*p), p
    import post_offerts as PO
    assert not PO.mots_interdits(PO.VESTIAIRE_X) and 't.me/VestiaireAlgo' in PO.VESTIAIRE_X
    assert re.search(r"'vestiaire'", lire('workers', 'algo', 'ventes.js'))
