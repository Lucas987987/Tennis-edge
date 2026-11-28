"""538 : brouillons X du jour (tennis) au Telegram privé — ≤ 280 caractères, une fois par jour chacun, jamais de cote."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import post_x_tennis as P  # noqa: E402

UTC = dt.timezone.utc


def site(jour='2026-11-29'):
    hier = [{'uid': f'2026-11-28_a{i}_b{i}', 'debut': f'2026-11-28T{10 + i % 10:02d}:00', 'home': f'A{i}', 'away': f'B{i}',
             'p_home': 0.7, 'gagnant': 'home' if i % 3 else 'away', 'circuit': 'CH'} for i in range(12)]
    return {'simulations': 20000, 'match_du_jour': {'jour': jour, 'uid': '2026-11-29_x_y'},
            'match_du_jour_veille': {'uid': '2026-11-28_a1_b1'},
            'matchs': [{'uid': '2026-11-29_x_y', 'home': 'Xavier Un', 'away': 'Yann Deux', 'p_home': 0.62, 'circuit': 'ATP',
                        'tournoi': 'ATP Finals'}],
            'bilan': {'derniers': hier}}


class CF:
    def __init__(self):
        self.m = {}

    def get(self, k):
        return self.m.get(k)

    def put(self, k, v):
        self.m[k] = v


def test_textes():
    s = site()
    p = P.post_pronostic(s, '2026-11-29')
    assert 'Xavier Un 62 % – 38 % Yann Deux' in p and 'https://gamesetalgo.com/match/2026-11-29_x_y' in p
    assert '20 000 fois' in p and P.longueur_x(p) <= 280
    b = P.post_bilan(s, s, '2026-11-28')
    assert 'vainqueur de 8 matchs sur 12 (67 %)' in b and 'Match offert : A1 favori à 70 %, gagné ✅.' in b
    assert P.longueur_x(b) <= 280
    for t in (p, b):
        assert not any(m in t.lower() for m in ('cote', 'pari', 'mise', 'value', 'pinnacle', 'marché'))
    assert P.post_pronostic(s, '2026-11-30') is None                     # pas de match offert ce jour-là
    s['bilan']['derniers'] = s['bilan']['derniers'][:5]
    assert P.post_bilan(s, s, '2026-11-28') is None                      # moins de 10 matchs jugés


def test_une_fois_par_jour_et_pas_avant_8h():
    s = site()
    P.donnees = lambda r: (s, s)
    cf, envois = CF(), []
    env = lambda t: envois.append(t) or True  # noqa: E731
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 6, 0, tzinfo=UTC), envoyer=env) == 'tot'      # 7 h à Paris
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 7, 30, tzinfo=UTC), envoyer=env) == 'envoye'
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 9, 30, tzinfo=UTC), envoyer=env) == 'deja'
    assert len(envois) == 1 and '— — —' in envois[0]


def test_le_bilan_puis_le_prono_quand_il_arrive():
    s = site()
    s['match_du_jour'] = {'jour': '2026-11-28', 'uid': 'vieux'}
    P.donnees = lambda r: (s, s)
    cf, envois = CF(), []
    env = lambda t: envois.append(t) or True  # noqa: E731
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 7, 30, tzinfo=UTC), envoyer=env) == 'envoye'
    assert 'Bilan' in envois[-1] and 'offert du jour' not in envois[-1]
    s['match_du_jour'] = {'jour': '2026-11-29', 'uid': '2026-11-29_x_y'}
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 8, 30, tzinfo=UTC), envoyer=env) == 'envoye'
    assert 'offert du jour' in envois[-1] and 'Bilan' not in envois[-1]
    assert P.passage(R, cf, dt.datetime(2026, 11, 29, 9, 30, tzinfo=UTC), envoyer=env) == 'deja'


def test_workflow():
    w = open(os.path.join(R, '.github', 'workflows', 'post_x_tennis.yml'), encoding='utf-8').read()
    assert "cron: '23 7-11 * * *'" in w and 'contents: read' in w and 'TELEGRAM_CHAT_ID' in w
