"""Paquet 712 — classements à jour au-delà du top 500 ; « en progrès, en baisse » critère par critère."""
import datetime as dt
import gzip
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import classements as CLS  # noqa: E402
import elo as E  # noqa: E402
import tendances as TD  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def _racine(tmp, fiches, photo):
    (tmp / 'historique' / 'stats_annee').mkdir(parents=True)
    with gzip.open(tmp / 'historique' / 'stats_annee' / 'classements.jsonl.gz', 'wt', encoding='utf-8') as f:
        for r in fiches:
            f.write(json.dumps(r) + '\n')
    (tmp / 'feuilles' / 'classements').mkdir(parents=True)
    (tmp / 'feuilles' / 'classements' / '2026-12-03.json').write_text(json.dumps(photo))
    (tmp / 'simulateur').mkdir()
    (tmp / 'simulateur' / 'classements_sackmann.json').write_text(json.dumps(
        {'date': '2026-06-08', 'rangs': {E.cle('Kai Wehnelt'): 754, E.cle('Jannik Sinner'): 1}, 'points': {}, 'courbe': {}}))


def test_fiche_joueur_au_dela_du_top_500(tmp_path):
    fiches = [{'id': 1, 'nom': 'Kai Wehnelt', 'le': '2026-11-26', 'classements': [
                  {'type': 7, 'ranking': 600, 'rankingClass': 'livetennis'},
                  {'type': 5, 'ranking': 621, 'points': 59, 'rankingClass': 'team'}]},
              {'id': 2, 'nom': 'Jannik Sinner', 'le': '2026-11-26', 'classements': [{'type': 5, 'ranking': 9, 'points': 1}]},
              {'id': 3, 'nom': 'Iga Swiatek', 'le': '2026-11-26', 'classements': [{'type': 6, 'ranking': 4, 'points': 6000}]}]
    photo = {'ATP': {E.cle('Jannik Sinner'): [2, 7950, 'Jannik Sinner']}, 'WTA': {}}
    _racine(tmp_path, fiches, photo)
    C = CLS.charger(None, str(tmp_path))
    quand = dt.datetime(2026, 12, 5)
    assert C.rang_au(E.cle('Kai Wehnelt'), quand) == 621 and C.points_au(E.cle('Kai Wehnelt'), quand) == 59
    assert C.rang_au(E.cle('Kai Wehnelt'), dt.datetime(2026, 11, 20)) == 754          # jamais d'information future
    assert C.rang_au(E.cle('Jannik Sinner'), quand) == 2                              # la photo du jour fait foi
    assert C.rang_au(E.cle('Iga Swiatek'), quand) == 4                                 # WTA : type 6


def test_collecte_rafraichit_les_actifs():
    s = lire('scripts/collecte_stats_annee.py')
    assert 'RAFRAICHIR_CLASSEMENT_ACTIF_J = 7' in s and 'ids = sorted(J, key=lambda i: (i not in A, i))' in s
    assert 'jours=RAFRAICHIR_CLASSEMENT_ACTIF_J if i in A else RAFRAICHIR_J' in s


def _m(n_pr, jour, surf='Hard'):
    return {'pr': (n_pr, 100), 'p1': (45, 60), 'p2': (20, 40), 'ac': (5, 100), 'df': (3, 100), 'r1': (20, 60),
            'r2': (20, 40), 'bs': (3, 5)}


def test_tendance_au_dela_du_hasard_meme_surface():
    auj = dt.date(2026, 12, 5)
    M = []
    for i in range(20):                                       # avant : 51 % de 1res balles (±3), récent : 60 % (±3)
        M.append(('x', 'Jean Dupont', auj - dt.timedelta(days=60 + i), _m(51 + (i % 3) - 1, None), 'Hard'))
    for i in range(8):
        M.append(('x', 'Jean Dupont', auj - dt.timedelta(days=1 + i), _m(60 + (i % 3) - 1, None), 'Hard'))
    for i in range(10):                                       # sur terre (autre surface) : ignoré
        M.append(('x', 'Jean Dupont', auj - dt.timedelta(days=90 + i), _m(90, None), 'Clay'))
    T = TD.tendances(TD.accumuler(M, auj))
    ev = T['x']['ev']
    assert list(ev) == ['pr'] and abs(ev['pr'][0] - 60) < 0.5 and abs(ev['pr'][1] - 51) < 0.5 and T['x']['surface'] == 'Hard'
    assert TD.meilleur('pr', 9) and not TD.meilleur('df', 1)
    peu = [x for x in M if x[2] > auj - dt.timedelta(days=4)] + M[:20]               # 3 matchs récents : rien
    assert TD.tendances(TD.accumuler(peu, auj)) == {}


def test_pages_et_plus():
    import pages_seo as P
    rangs = {'tendances': {P.PSA.cle('Cameron Norrie'): {'nom': 'Cameron Norrie', 'mr': 6, 'ma': 29, 'surface': 'Hard',
                                                          'ev': {'pr': [72.4, 62.9, 9.5, 4.6], 'df': [0.7, 3.2, -2.5, -4.4]}}}}
    b = P.bloc_tendances('Cameron Norrie', 'fr', rangs)
    assert 'En progrès, en baisse' in b and 'Sur dur, ses 6 derniers matchs' in b and '▲ 72 %' in b and 'class="ok"' in b
    assert '▼ 0,7 %' in b and 'avant : 3,2 %' in b
    pl = P.bloc_tendances_plus('Cameron Norrie', 'Jean Dupont', 'fr', rangs)
    assert 'class="panel plus-seul" hidden' in pl and 'Jean Dupont : rien qui dépasse le hasard' in pl and 'plus-teaser' in pl
    s = lire('scripts/pages_seo.py')
    assert "querySelectorAll('.plus-seul')" in s and s.index("if(R[0]!=='plus')return;") < s.index("querySelectorAll('.plus-seul')")
    assert '{bloc_cles(m, S, L)}{bloc_tendances_plus(h, a, L)}' in s and '{bloc_tendances(nom, L)}' in s
    for mot in ('cote', 'pari', 'marché'):
        assert mot not in (b + pl).lower()


def test_branchements():
    assert "'tendances': TND" in lire('scripts/tops.py')
    assert '/scripts/tendances.py' in lire('.github/workflows/tops.yml')
    assert 'scripts/tendances.py' in lire('.github/workflows/pages.yml')
