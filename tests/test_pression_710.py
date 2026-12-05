"""Paquet 710 — le profil pression (point par point) : page joueur, clés du match, top « nerfs », post X du mercredi."""
import collections
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pression as PR  # noqa: E402
import pages_seo as P  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_analyser_points_jeux_et_series():
    # home tient en passant par 30-30 puis égalité ; home breake ; away débreake ; home débreake à son tour
    jeux = [[1, 1, 1, 'HHAAHAHH'], [1, 2, 2, 'HHHH'], [1, 3, 1, 'AAAA'], [1, 4, 2, 'HHHH']]
    c = PR.analyser(jeux)
    assert c[0]['press_n'] == 2 and c[0]['press_w'] == 2          # le point à 30-30 et celui à égalité
    assert c[1]['debreak_n'] == 1 and c[1]['debreak_w'] == 1      # breakée au 2e jeu, débreak au 3e
    assert c[0]['debreak_n'] == 1 and c[0]['debreak_w'] == 1
    j = [[1, g, 1 if g % 2 else 2, 'HHHH' if g % 2 else 'AAAA'] for g in range(1, 10)] + [[1, 10, 2, 'AAAA']]
    c = PR.analyser(j)                                            # 5-4 home ; away sert pour rester → tient 5-5
    assert c[1]['rester_n'] == 1 and c[1]['rester_w'] == 1
    j2 = j[:9] + [[1, 10, 2, 'HHHH']]                             # home breake pour le set : away n'a pas tenu
    c = PR.analyser(j2)
    assert c[1]['rester_n'] == 1 and c[1]['rester_w'] == 0
    assert c[0]['serie'] >= 4


def test_accumuler_apres_premier_set_et_sets_decisifs():
    r = {'id': 1, 'categorie': 'ATP', 'tour': 'Final', 'vainqueur': 1, 'statut': {'texte': 'Ended'},
         'home': {'id': 10, 'nom': 'Jean Dupont'}, 'away': {'id': 20, 'nom': 'Paul Martin'},
         'score_home': {'sets': [4, 6, 6]}, 'score_away': {'sets': [6, 3, 4]}}
    J, noms = PR.accumuler([r], {}, {'ATP': 'ATP'}, lambda r: True)
    a, b = J['ATP'][10], J['ATP'][20]
    assert a['apres1_n'] == 1 and a['apres1_w'] == 1 and b['apres1_n'] == 0
    assert a['sd_n'] == b['sd_n'] == 1 and a['sd_w'] == 1 and b['sd_w'] == 0
    assert a['m'] == 0                                           # pas de point par point : seulement le score


def test_ecart_rappele_vers_zero_et_homonymes():
    a = {'press_n': 450, 'press_w': 315, 'srv_n': 4500, 'srv_w': 2970}        # 70 % contre 66 %
    brut, val = PR.ecart_press(a)
    assert round(brut, 1) == 4.0 and 0 < val < brut
    J = {'ATP': {1: collections.Counter(m=3, press_n=5), 2: collections.Counter(m=2)}}
    assert PR.par_joueur(J, {1: 'Jean Dupont', 2: 'Jean Dupont'}, P.PSA.cle) == {}


RANGS = {'saison': 2026, 'pression': {'k_press': 150, 'min': PR.MIN, 'moyennes': {'ATP': {'pour_set': 84.8, 'rester': 78.6,
         'debreak': 18.4, 'apres1': 20.5, 'sd': 50.0}}, 'joueurs': {
    'daniil medvedev': {'c': 'ATP', 'm': 74, 'srv_n': 5266, 'srv_w': 3504, 'press_n': 543, 'press_w': 378, 'pour_set_n': 92,
                        'pour_set_w': 78, 'rester_n': 87, 'rester_w': 71, 'debreak_n': 117, 'debreak_w': 35, 'apres1_n': 30,
                        'apres1_w': 10, 'sd_n': 20, 'sd_w': 13, 'serie': 12},
    'alex de minaur': {'c': 'ATP', 'm': 60, 'srv_n': 4463, 'srv_w': 2867, 'press_n': 538, 'press_w': 337, 'rester_n': 71,
                       'rester_w': 56, 'serie': 16}}}}


def test_bloc_page_joueur():
    b = P.bloc_pression('Daniil Medvedev', 'fr', RANGS)
    t = re.sub('<[^>]+>', ' ', b)
    assert 'Sous pression · 2026' in t and "D'après 74 matchs suivis point par point" in t
    assert 'À 30-30 et à égalité sur son service' in t and '+2,4 pts' in t and 'il sert mieux quand ça compte' in t
    assert 'Servir pour rester dans le set' in t and '(71 sur 87)' in t and 'Moyenne ATP : 79 %' in t
    assert 'Plus longue série : 12 points' in t
    assert 'Under pressure · 2026' in P.bloc_pression('Daniil Medvedev', 'en', RANGS)
    peu = {'saison': 2026, 'pression': dict(RANGS['pression'], joueurs={'daniil medvedev': {'c': 'ATP', 'm': 3,
                                                                                         'press_n': 20, 'rester_n': 3}})}
    assert P.bloc_pression('Daniil Medvedev', 'fr', peu) == ''                # sous les minimums : rien
    for mot in ('cote', 'pari', 'marché'):
        assert mot not in b.lower()


def test_phrase_cles_du_match():
    S = type('S', (), {})()
    S.duels, S.par_joueur = collections.defaultdict(list), collections.defaultdict(list)
    prof = {P.PSA.cle('Daniil Medvedev'): {'tout': {'m': 70, 'ps': 66.5, 'p1': 75.0, 'bs': 65.0, 'bc': 40.0}},
            P.PSA.cle('Alex de Minaur'): {'tout': {'m': 60, 'ps': 64.2, 'p1': 71.0, 'bs': 66.0, 'bc': 44.0}}}
    ph, cmp_ = P.cles_du_match('Daniil Medvedev', 'Alex de Minaur', S, 'fr', prof, 'ATP', RANGS)
    t = [re.sub('<[^>]+>', '', p) for p, _ in ph]
    s = [x for x in t if x.startswith('Sous pression')]
    assert len(s) == 1 and 'avantage Daniil Medvedev' in s[0] and '2,4 points de plus' in s[0]
    assert '1,3 point de moins' in s[0] and 'Pour rester dans le set : 82 % contre 79 %' in s[0]
    assert 'Nerfs à 30-30 et égalité' in [c[0] for c in cmp_]


def test_post_x_du_mercredi(tmp_path):
    import json
    import post_x_tennis as X
    (tmp_path / 'algo').mkdir()
    top = [{'nom': n, 'val': v} for n, v in (('Stefanos Tsitsipas', 4.0), ('Luca Van Assche', 3.6), ('Terence Atmane', 3.2))]
    (tmp_path / 'algo' / 'tops.json').write_text(json.dumps({'saison': 2026, 'circuits': {c: {'tops': {'nerfs': top}}
                                                                                         for c in ('ATP', 'WTA', 'CH')}}))
    t = X.post_nerfs(str(tmp_path), '2026-12-16')
    assert t and X.longueur_x(t) <= 280 and 'Stefanos Tsitsipas gagne 4,0 points de plus' in t and '/top#ATP-nerfs' in t
    for mot in ('pari', 'pronostic', 'marché', 'cote'):
        assert mot not in t.lower()
    assert X.post_nerfs(str(tmp_path), '2026-12-17') is None                   # jeudi : rien


def test_branchements():
    assert "import pression as PRS" in lire('scripts/tops.py') and "'pression': PR," in lire('scripts/tops.py')
    w = lire('.github/workflows/tops.yml')
    assert '/scripts/pression.py' in w and '/historique/feuilles_points/' in w
    assert '/algo/tops.json' in lire('.github/workflows/post_x_tennis.yml')
    assert "'nerfs'" in lire('algo/top.html') and "nerfs:'🧠'" in lire('algo/index.html')
    assert '{bloc_profil_saison(nom, L)}{bloc_pression(nom, L)}' in lire('scripts/pages_seo.py')
