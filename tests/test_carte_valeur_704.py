# -*- coding: utf-8 -*-
"""Paquet 704 — carte de la valeur (privée) : histoire, journal × Winamax, dérivés des books français."""
import csv
import json
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.join(ICI, '..')
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))
import carte_valeur as cv  # noqa: E402


def lire(p):
    with open(os.path.join(RACINE, p), encoding='utf-8') as f:
        return f.read()


def test_tranches():
    assert cv.tranche(1.20, cv.COTES) == '1,15–1,25'
    assert cv.tranche(2.3, cv.COTES) == '2,25–2,50'
    assert cv.tranche(7.0, cv.COTES) == '≥ 4,00'
    assert cv.tranche(0.47, cv.PCTS, pct=True) == '45–50 %'
    assert cv.tranche(0.52, cv.PCTS, pct=True) == '50–55 %'
    assert cv.tranche(0.2, cv.PCTS, pct=True) == '< 35 %'
    assert cv.tranche(0.9, cv.PCTS, pct=True) == '≥ 75 %'


def test_prix_au_pronostic():
    c = [('2026-11-01T10:00:00', 2.0), ('2026-11-01T12:00:00', 2.2), ('2026-11-01T15:00:00', 2.4)]
    assert cv.prix(c, '2026-11-01T13:00:00', '2026-11-01T16:00') == 2.2
    assert cv.prix(c, '2026-11-01T09:00:00', '2026-11-01T16:00') == 2.0        # ouvre après le pronostic
    assert cv.prix(c, '9999', '2026-11-01T14:00') == 2.2                         # clôture : avant le début
    assert cv.prix(c, '9999', '2026-11-01T09:00') is None


def _rec(home, h, a, debut='2026-11-01T16:00:00'):
    return {'home': home, 'debut': debut, 'h': [('2026-11-01T10:00:00', h)], 'a': [('2026-11-01T10:00:00', a)]}


def test_journal_oriente_et_clv():
    m = {'uid': 'u1', 'home': 'Jean Dupont', 'away': 'Paul Martin', 'circuit': 'WTA', 'p_affiche': 0.47,
         'pronostique_le': '2026-11-01T11:00:00Z', 'debut': '2026-11-01T16:00',
         'reel': {'gagnant': 'home'}, 'fiabilite': {'niveau': 'fragile'}}
    C = {'u1': {'pinnacle': _rec('Paul Martin', 1.8, 2.2),          # orientation inversée
                'winamax.fr': _rec('Jean Dupont', 2.3, 1.6)}}
    rows = cv.lignes_journal({'u1': m}, C)
    h, a = rows
    pj = cv.juste(2.2, 1.8)
    assert abs(h['p_ref'] - pj) < 1e-9 and abs(h['val'] - (2.3 * pj - 1)) < 1e-9
    assert h['won'] == 1 and a['won'] == 0 and abs(h['roi'] - 1.3) < 1e-9
    assert h['dims']['pct'] == '45–50 %' and h['dims']['fiab'] == 'fragile' and h['dims']['cote'] == '2,00–2,50'
    assert h['dims']['ecart'] == 'au-dessus de la cote juste'
    # nom introuvable : pas de prix plutôt qu'un prix à l'envers
    C['u1']['winamax.fr']['home'] = 'Quelqu un'
    assert cv.lignes_journal({'u1': m}, C)[0]['val'] is None


def test_regle_n_min_et_ic():
    def rows(n, v, moitie):
        return [{'val': v + (0.01 if i % 2 else -0.01), 'moitie': moitie, 'dims': {'circuit': 'ATP'}} for i in range(n)]
    acc = cv.agreger(rows(30, 0.05, 'a') + rows(30, 0.05, 'j'), (('circuit',),))
    c = cv.juger(acc, 30, 0, 1.96)[0]
    assert c['candidate'] and c['tient']
    acc = cv.agreger(rows(29, 0.05, 'a') + rows(30, 0.05, 'j'), (('circuit',),))
    assert not cv.juger(acc, 30, 0, 1.96)[0]['candidate']                       # moins de 30 : rien
    acc = cv.agreger(rows(30, 0.05, 'a') + rows(30, -0.05, 'j'), (('circuit',),))
    c = cv.juger(acc, 30, 0, 1.96)[0]
    assert c['candidate'] and not c['tient']                                    # le jugement décide


def _csv(dossier, nom, lignes):
    with open(os.path.join(dossier, nom), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=['Date', 'Series', 'Surface', 'Winner', 'Loser', 'PSW', 'PSL', 'AvgW', 'AvgL',
                                          'MaxW', 'MaxL', 'Comment'])
        w.writeheader()
        for r in lignes:
            w.writerow(r)


def test_histoire_et_temoin(tmp_path):
    rng = random.Random(1)
    for an in range(2018, 2026):
        L = []
        for i in range(400):
            o_f, o_o = 1.5, 2.6                                   # favori réellement à 72 % (cote juste ~63 %)
            fav_gagne = rng.random() < 0.72
            w, l = (o_f, o_o) if fav_gagne else (o_o, o_f)
            L.append({'Date': f'{an}-03-0{1 + i % 9}', 'Series': 'ATP250', 'Surface': 'Hard', 'Winner': 'A',
                      'Loser': 'B', 'PSW': w, 'PSL': l, 'AvgW': w - 0.03, 'AvgL': l - 0.05, 'MaxW': w, 'MaxL': l,
                      'Comment': 'Completed'})
        L.append({'Date': f'{an}-04-01', 'Series': 'ATP250', 'Surface': 'Hard', 'PSW': 1.5, 'PSL': 2.6, 'AvgW': 1.5,
                  'AvgL': 2.6, 'Comment': 'Retired'})
        _csv(tmp_path, f'atp_{an}.csv', L)
    rows = cv.charger_histoire(str(tmp_path))
    assert len(rows) == 2 * 400 * 8 and {r['moitie'] for r in rows} == {'a', 'j'}
    A = cv.carte_histoire(rows, tirages=3)
    assert A['matchs'] == 3200
    t = {(c['case']['circuit'], c['case']['cote']) for c in A['tiennent'] if len(c['case']) == 2}
    assert ('ATP', '1,45–1,60') in t                                           # le favori sous-coté est trouvé
    assert A['temoin_tiennent'] == 0                                           # le hasard, lui, ne trouve rien
    b = [x for x in A['biais_par_tranche'] if x['cote'] == '1,45–1,60'][0]
    assert b['gagne_pct'] > b['pinnacle_pct']


def test_message_prive_sans_secret():
    doc = {'histoire': None,
           'journal': {'cotes': 10, 'avec_winamax': 4, 'coupe': '2026-11-07', 'clv_winamax_moy_pct': -11.0,
                       'clv_meilleur_fr_moy_pct': -10.0, 'calibration': [], 'cases': 0, 'candidates': 0,
                       'tiennent': [], 'temoin_tiennent': 0},
           'derives': {'books': [], 'paris_possibles': 0}}
    t = cv.message(doc)
    assert 'privé' in t and 'Winamax' in t
    for s in ('RAPIDAPI', 'TOKEN', 'CLE_PRIVEE', 'IBAN'):
        assert s not in t


def test_branchements():
    assert "'DERIVES_BOOKS', 'pinnacle,winamax.fr,unibet.fr,bet365.fr,pmu'" in lire('scripts/fetch_book_curves.py')
    assert 'DERIVES_BOOKS: "pinnacle,winamax.fr' in lire('.github/workflows/fetch_book_curves.yml')
    w = lire('.github/workflows/carte_valeur.yml')
    for x in ('simulateur/carte_valeur.py . --histoire', '--telegram', 'restore_curves.py', 'tennis-data.co.uk',
              'coffre.py push --groupe carte_valeur', 'contents: read'):
        assert x in w
    assert 'git push' not in w and 'git commit' not in w
    assert "GROUPES['carte_valeur'] = ['simulateur/carte_valeur.json']" in lire('scripts/coffre.py')
    assert '/simulateur/carte_valeur.json' in lire('.gitignore')
    s = lire('simulateur/carte_valeur.py')
    assert 'RÈGLE FIXÉE AVANT DE CALCULER' in s and 'journal_public' in s


def test_rien_sur_le_site():
    for p in ('algo/index.html', 'scripts/pages_seo.py', 'scripts/site_leger.py'):
        if os.path.exists(os.path.join(RACINE, p)):
            assert 'carte_valeur' not in lire(p)
