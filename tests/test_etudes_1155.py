"""1155 : fourchettes selon la régularité, fins de saison NBA, force des joueurs en Europe (règles écrites avant ; rien de
retenu, rien de branché)."""
import json
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]


def lire(p):
    return json.loads((R / p).read_text(encoding='utf-8'))


def test_1155_fourchettes():
    d = lire('basket/nba/etude_fourchettes_nba.json')
    assert d['paquet'] == 1155 and d['regle'].startswith('RÈGLE') and d['retenus'] == []
    for v in d['stats'].values():
        ok = v['gain_pct'] >= 2.0 and v['z'] > 2 and 78 <= v['couverture80'][1] <= 82 and 47 <= v['couverture50'][1] <= 53
        assert v['retenu'] is bool(ok) is False


def test_1155_fin_de_saison():
    d = lire('basket/nba/etude_fin_saison_nba.json')
    h, t = d['minutes_fin_de_saison'], d['minutes_tout']
    assert d['retenu'] is bool(h['n'] >= 2000 and h['gain_pct'] >= 2.0 and h['z'] > 2 and t['gain_pct'] >= 0) is False
    assert 'JUGER UNE SEULE FOIS sur 2024-25 et 2025-26' in d['regle']


def test_1155_europe():
    d = lire('basket/etude_force_joueurs_europe.json')
    assert d['paquet'] == 1155 and set(d['competitions']) == {'E', 'U'}
    assert not any(v['retenu'] for v in d['competitions'].values())


def test_1155_rien_de_branche():
    for p, mots in (('basket/nba/previsions_nba.py', ('etude_fourchettes_nba', 'etude_fin_saison_nba')),
                    ('basket/previsions.py', ('etude_force_joueurs_europe',))):
        s = (R / p).read_text(encoding='utf-8')
        assert not any(m in s for m in mots)
