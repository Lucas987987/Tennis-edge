"""928 : recalage du % EuroLeague (retenu) / EuroCup (non) ; 929 : tables de saison NBA (règle écrite, jugée le 17/01/2027) ;
934 : minutes en match plié (non retenu)."""
import json
import math
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))


def lire(p):
    return json.loads((R / p).read_text(encoding='utf-8'))


def test_928_verdicts_coherents():
    d = lire('basket/etude_recalage_pct_europe.json')
    for c, x in d['competitions'].items():
        J = x['juge']
        ok = (J['n'] >= 1000 and round(J['avant'] - J['apres'], 5) >= 0.001 and all(m['gain'] > 0 for m in x['moities'])
              and J['pire_tranche_apres'] <= J['pire_tranche_avant'])
        assert x['retenu'] is ok, c
    assert d['competitions']['E']['retenu'] is True and d['competitions']['U']['retenu'] is False


def test_928_branche_sur_les_matchs_a_venir_seulement():
    import previsions as PV
    d = lire('basket/etude_recalage_pct_europe.json')
    a, c = d['competitions']['E']['production']['a'], d['competitions']['E']['production']['c']
    p = 0.6
    attendu = 1 / (1 + math.exp(-(a + c * math.log(p / (1 - p)))))
    assert abs(PV.pct_a_venir(p, 'E') - attendu) < 1e-12
    assert PV.pct_a_venir(p, 'U') == p
    src = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert "            if not fini:\n                p0, p = p, pct_a_venir(p, m['comp'])" in src and "if m['date'].isoformat() >= DEPUIS_928:" in src


def test_929_rien_de_branche_avant_jugement():
    d = lire('basket/nba/etude_tables_saison_nba.json')
    assert d['juge'] is False and 'points' in d['stats'] and 'beta_a_ce_jour' in d['stats']['points']
    assert 'etude_tables_saison_nba' not in (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    src = (R / 'basket/nba/etude_tables_saison_nba.py').read_text(encoding='utf-8')
    assert 'RÈGLE' in src and '20 000' in src and '--juger' in src


def test_934_non_retenu():
    d = lire('basket/nba/etude_minutes_ecart_nba.json')
    g = d['juge']
    assert d['retenu'] is False and not (g['gain_pct'] >= 1.0 and g['z'] > 3.0)
    assert 'etude_minutes_ecart_nba' not in (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')


def test_928_score_dans_le_meme_sens_que_le_pct():
    import previsions as PV
    assert PV.marge_coherente(-1.0, 0.48, 0.52) > 0                            # 48 % → 52 % : l'écart change de signe
    assert abs(PV.marge_coherente(6.0, 0.7, 0.75) - 6.0 * math.log(3) / math.log(0.7 / 0.3)) < 1e-9
    assert PV.marge_coherente(6.0, 0.7, 0.7) == 6.0
