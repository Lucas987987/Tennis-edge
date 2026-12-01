"""607 : étude privée « algo au-dessus de Pinnacle » — règle écrite avant, groupes A/B, conditions de la sélection,
journal sans taux ni rendement, détail au Telegram privé et au coffre."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_algo_sous_pinnacle as E  # noqa: E402


def _r(c, d, pe, psw, psl):
    return {'c': c, 'd': d, 'pe': pe, 'psw': psw, 'psl': psl}


def test_groupes_et_conditions():
    P = E.paris([_r('ATP', dt.date(2022, 5, 1), 0.66, 1.60, 2.40),      # favori gagne, algo 66 > Pinnacle 60 : A
                 _r('ATP', dt.date(2024, 5, 1), 0.40, 2.40, 1.60),      # favori (perdant) 60 % ≤ Pinnacle : B, perdu
                 _r('WTA', dt.date(2024, 5, 1), 0.90, 1.10, 7.0)])      # prix 1,10 : hors sélection
    a, b, c = P
    assert (a['groupe'], a['per'], a['gagne'], a['selection'], a['prix']) == ('A', 'P1', True, True, 1.60)
    assert (b['groupe'], b['per'], b['gagne'], b['selection'], b['prix']) == ('B', 'P2', False, True, 1.60)
    assert not c['selection']
    m = E.mesure([a, b])
    assert m['n'] == 2 and m['reel_pct'] == 50.0 and m['rendement_pct'] == round(100 * (0.6 - 1) / 2, 2)


def test_verdict_exige_chaque_case():
    import random
    rnd, rows = random.Random(1), []
    for c in ('ATP', 'WTA'):
        for d in (dt.date(2022, 6, 1), dt.date(2024, 6, 1)):
            for i in range(800):
                rows.append(_r(c, d, 0.5 + rnd.random() * 0.2, 1.5 + rnd.random() * 0.5, 2.2))
    R_ = E.analyser(E.paris(rows))
    assert set(R_['cases']) == {'ATP P1', 'ATP P2', 'WTA P1', 'WTA P2'}
    assert R_['verdict'] in ('retirer les cas A', 'ne rien changer')
    assert ('✅' in E.texte(R_) or '❌' in E.texte(R_)) and 'Verdict' in E.texte(R_)


def test_regle_ecrite_et_journal_discret():
    src = open(os.path.join(R, 'simulateur', 'etude_algo_sous_pinnacle.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE AVANT TOUT CALCUL (01/12/2026)' in src and "N_MIN = (1.50, 2.00), 0.08, 300" in src.replace('BANDE, ECART, ', '')
    i = src.index('# journal public')
    bloc = src[i - 200:i + 400]
    assert 'reel_pct' not in bloc and 'rendement' not in bloc
    w = open(os.path.join(R, '.github', 'workflows', 'etude_algo_sous_pinnacle.yml'), encoding='utf-8').read()
    assert 'workflow_dispatch' in w and 'git push' not in w and 'GITHUB_STEP_SUMMARY' not in w and 'contents: read' in w
