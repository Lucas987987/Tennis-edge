# -*- coding: utf-8 -*-
"""Paquet 698 — brouillons X : la plus grosse surprise d'hier, la semaine Challenger (lundi), le fil de la semaine
(dimanche). Jamais de cote, ni de « marché », ni de conseil de pari ; chaque tweet tient dans 280 caractères."""
import datetime as dt
import json
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import fils_x as F  # noqa: E402
import post_x_tennis as P  # noqa: E402

BILAN = {'depuis': '2026-10-21', 'global': {'n': 2069, 'vainqueurs': 1395, 'pct': 67.4, 'brier': 0.2022},
         'top_confiance': {'seuil_pct': 72.3, 'haut': {'n': 621, 'pct': 84.7, 'brier': 0.1253}, 'reste': {'n': 1448, 'pct': 60.0}},
         'par_circuit': {'CH': {'n': 1651, 'pct': 67.3, 'brier': 0.2019, 'courbe': [
             {'jour': '2026-11-22', 'n': 1200, 'pct': 66.0, 'v': 792}, {'jour': '2026-11-29', 'n': 1515, 'pct': 66.7, 'v': 1010},
             {'jour': '2026-11-30', 'n': 1565, 'pct': 67.0, 'v': 1049}]}}}
INTERDITS = re.compile(r'\b(cotes?|marché|value|parie[rz]?|mise)\b', re.I)


def _m(u, p, g, h='Aa Bb', a='Cc Dd'):
    return {'uid': u, 'debut': '2026-12-03T12:00', 'home': h, 'away': a, 'p_home': p, 'gagnant': g}


def test_plus_grosse_surprise():
    J = [_m('1', .9, 'home'), _m('2', .7, 'away', 'Gros Favori', 'Petit Poucet'), _m('3', .2, 'home', 'Xx', 'Yy'), _m('4', .6, 'away')]
    assert P.plus_grosse_surprise(J) == 'Plus grosse surprise : Yy, annoncé à 80 %, battu par Xx ❌'
    assert P.plus_grosse_surprise([_m('5', .6, 'away')]) is None                      # sous 65 % : pas une surprise
    J = [_m(str(i), .8, 'home') for i in range(12)] + [J[1]]
    site = {'bilan': {'derniers': J}}
    t = P.post_bilan({}, site, '2026-12-03')
    assert 'Plus grosse surprise : Gros Favori, annoncé à 70 %, battu par Petit Poucet' in t and P.longueur_x(t) <= 280


def test_semaine_challenger_le_lundi():
    t = P.post_challenger({'bilan': BILAN}, {}, '2026-11-30')
    assert 'Semaine passée : 218 vainqueurs trouvés sur 315 matchs (69 %).' in t           # compte exact (v)
    assert 'Depuis le 21/10 : 1 651 matchs, 67,3 %, Brier 0,202' in t and P.longueur_x(t) <= 280
    assert P.post_challenger({'bilan': BILAN}, {}, '2026-12-01') is None                   # mardi : rien
    assert not INTERDITS.search(t)


def test_huit_fils_courts_et_propres():
    assert len(F.FILS) == 8
    for k in range(len(F.FILS) + 1):
        jour = F.DEBUT + dt.timedelta(days=7 * k)
        titre, tw = F.fil_de_la_semaine(BILAN, jour)
        assert titre == F.FILS[k % 8][0]
        for t in tw:
            assert P.longueur_x(t) <= 280, (titre, t)
            assert not INTERDITS.search(t), (titre, t)
            assert '{' not in t
    assert F.fil_de_la_semaine(BILAN, F.DEBUT + dt.timedelta(days=1)) is None              # pas dimanche
    assert F.fil_de_la_semaine({}, F.DEBUT) is None                                        # bilan absent


def test_passage_dimanche_et_lundi():
    class CF:
        def __init__(self):
            self.m = {}
        def get(self, k):
            return self.m.get(k)
        def put(self, k, v):
            self.m[k] = v
    envoyes = []
    site = {'bilan': BILAN, 'matchs': []}
    P.donnees = lambda racine: (site, site)
    cf = CF()
    dim = dt.datetime(2026, 12, 6, 9, 0, tzinfo=dt.timezone.utc)
    P.passage('.', cf, dim, envoyer=lambda t: envoyes.append(t) or True, journal=lambda *_: None)
    assert any(t.startswith('🧵 Fil X de la semaine — « Comment l’algo calcule un % »') for t in envoyes)
    assert json.loads(cf.m[P.CLE_ETAT])['fil'] is True
    n = len(envoyes)
    P.passage('.', cf, dim + dt.timedelta(hours=1), envoyer=lambda t: envoyes.append(t) or True, journal=lambda *_: None)
    assert len(envoyes) == n                                                                # une fois par dimanche
    lun = dt.datetime(2026, 11, 30, 9, 0, tzinfo=dt.timezone.utc)
    P.passage('.', CF(), lun, envoyer=lambda t: envoyes.append(t) or True, journal=lambda *_: None)
    assert "🎾 Challenger, le terrain de l'algo" in envoyes[-1]


def test_courbe_avec_compte_exact():
    src = (R / 'simulateur' / 'vitrine.py').read_text(encoding='utf-8')
    assert "out.append({'jour': j, 'n': mm['n'], 'pct': mm['pct'], 'v': mm['vainqueurs']})" in src


def test_workflow_recupere_les_fils():
    w = (R / '.github' / 'workflows' / 'post_x_tennis.yml').read_text(encoding='utf-8')
    assert '/scripts/fils_x.py' in w and '/scripts/post_x_tennis.py' in w
