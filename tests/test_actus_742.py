"""742 : actus des Grands Chelems — histoire (avant tournoi), préparation, qualifications, tirage, journal du jour.
Écrites à partir de nos données ; rien de réservé (ni % d'un match à venir, ni tableau au-delà du top 3), aucune cote."""
import datetime as dt
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, os.path.join(R, d))
import actus_gc as AG  # noqa: E402
import pages_seo as PS  # noqa: E402
import tableau_tournoi as TT  # noqa: E402

G = next(g for g in PS.GRANDS_CHELEMS if g['slug'] == 'open-australie-2027')
D = AG.lire(R)


def _m(uid, jour, h, a, p, gagnant='home', circuit='ATP', tournoi='Australian Open Men Singles', score='6-4 6-4 6-4'):
    return {'uid': uid, 'debut': f'{jour}T02:00', 'home': h, 'away': a, 'circuit': circuit, 'tournoi': tournoi,
            'p_affiche': p, 'reel': {'gagnant': gagnant, 'score': score}}


def _actus(matchs, jour, a_venir=(), journal=None):
    d = {'histoire': D['histoire'], 'journal': journal or {}}
    return AG.actus([G], matchs, list(a_venir), d, PS.p_annonce, PS.pc, {}, jour)


def _texte(a, L):
    return json.dumps(a['blocs'][L], ensure_ascii=False) + a['titre'][L] + a['desc'][L]


def test_histoire_calculee_et_publiee_a_sa_date():
    assert 'ao' in D['histoire'] and D['histoire']['ao']['circuits']['ATP']['editions'] == 20
    assert [a['slug'] for a in _actus([], '2026-12-07')] == ['open-australie-2027-favoris-histoire']
    assert len(_actus([], '2026-12-22')) == 3 and _actus([], '2026-12-06') == []


def test_aucun_mot_interdit_et_deux_langues():
    for a in _actus([], '2026-12-22'):
        for L in ('fr', 'en'):
            t = _texte(a, L).lower()
            for mot in ('cote', 'pari ', 'paris ', 'marché', 'pinnacle', 'value', 'bet'):
                assert mot not in t, (a['slug'], L, mot)
            html = PS.page_actu(a, L)
            assert '<h1>' in html and 'NewsArticle' in html and f"/actu/{a['slug']}" in html


def test_preparation_semaine_ecoulee():
    ms = [_m(f'2027-01-0{4 + i % 6}_a{i}_b{i}', f'2027-01-0{4 + i % 6}', f'A{i}', f'B{i}', .7, 'home' if i % 4 else 'away',
             'ATP' if i % 2 else 'WTA', 'Brisbane') for i in range(12)]
    a = [x for x in _actus(ms, '2027-01-11') if x['type'] == 'preparation']
    assert len(a) == 1 and a[0]['date'] == '2027-01-11' and '12 matchs' in a[0]['desc']['fr']
    assert 'Brisbane' in _texte(a[0], 'fr')


def test_journal_du_jour_top3_et_demain_sans_pourcentage():
    jour = '2027-01-18'
    ms = [_m(f'{jour}_h{i}_a{i}', jour, f'H{i}', f'A{i}', .8 if i else .9, 'home' if i else 'away') for i in range(5)]
    demain = [{'uid': '2027-01-19_x_y', 'debut': '2027-01-19T02:00', 'home': 'X', 'away': 'Y', 'tournoi': 'Australian Open Men Singles', 'circuit': 'ATP'}]
    J = {'ao-2027': {'2027-01-17': {'ATP': {'top': [['Jannik Sinner', 1, 30.0], ['Carlos Alcaraz', 2, 28.0], ['Novak Djokovic', 4, 12.0]]}},
                     '2027-01-18': {'ATP': {'top': [['Jannik Sinner', 1, 33.5], ['Carlos Alcaraz', 2, 27.0], ['Alexander Zverev', 3, 9.0]]}}}}
    A = _actus(ms, jour, demain, J)
    j = next(a for a in A if a['type'] == 'journal')
    assert j['slug'] == 'open-australie-2027-jour-2' and j['date'] == jour
    t = _texte(j, 'fr')
    assert '+3,5 points depuis la veille' in t and 'entre dans le top 3' in t and '4 matchs sur 5' in t
    assert 'Plus grosse surprise : A0 bat H0' in j['desc']['fr']
    i = t.index('Demain')
    assert 'X – Y' in t[i:] and not re.search(r'\d+ ?%', t[i:t.index('Le % de')])      # aucune % pour les matchs à venir
    tir = next(a for a in A if a['type'] == 'tirage')
    assert tir['date'] == '2027-01-17' and 'Novak Djokovic' in _texte(tir, 'fr')


def test_qualifications():
    ms = [_m(f'2027-01-12_q{i}_r{i}', '2027-01-12', f'Q{i}', f'R{i}', .6) for i in range(4)]
    q = [a for a in _actus(ms, '2027-01-12') if a['type'] == 'qualifications']
    assert len(q) == 1 and q[0]['slug'] == 'open-australie-2027-qualifications-2'


def test_noter_journal_top3_seulement(tmp_path):
    lib = TT.libre({'circuits': {'ATP': {'statut': 'pret', 'tour': 'R128', 'joueurs': [
        {'n': f'J{i}', 't': i + 1, 'p': [90 - i, 50 - i, 30 - i, 20 - i, 10 - i, 5 - i, 2.0 - i / 10]} for i in range(10)]}}})
    assert TT.noter_journal(str(tmp_path), 'ao-2027', lib, dt.datetime(2027, 1, 17, 5))
    J = json.load(open(tmp_path / 'algo' / 'tableau_journal.json'))
    assert J['ao-2027']['2027-01-17']['ATP']['top'] == [['J0', 1, 2.0], ['J1', 2, 1.9], ['J2', 3, 1.8]]
    assert not TT.noter_journal(str(tmp_path), 'ao-2027', {'circuits': {}}, dt.datetime(2027, 1, 18))


def test_routes_et_workflow():
    w = open(os.path.join(R, 'workers/algo/worker.js'), encoding='utf-8').read()
    assert 'actu\\/[a-z0-9-]{3,120}' in w and "'bilan-saison', 'actus', 'alternative-tennisexplorer', 'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w
    y = open(os.path.join(R, '.github/workflows/pronostics_quotidien.yml'), encoding='utf-8').read()
    assert 'git add -- algo/tableau_journal.json' in y
