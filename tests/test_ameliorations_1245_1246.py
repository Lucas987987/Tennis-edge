"""1245 : agenda des favoris (page du compte) et courbe de niveau des joueurs ; 1246 : 4 championnats de foot en rodage."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('foot', 'scripts', 'simulateur'):
    sys.path.insert(0, str(R / d))


def test_1245_agenda_page_compte():
    s = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert '${blocMatin()}${blocAgenda()}' in s and "apiCompte('agenda'" in s and 'calendar.google.com/calendar/r?cid=' in s
    assert "replace(/^https:/, 'webcal:')" in s and 'data-agenda-copie' in s and 'onclick="' not in s
    assert "'agenda_lien'" in (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_1245_courbe_elo():
    import pages_seo as P
    mois = [f'2025-{m:02d}' for m in range(1, 13)] + [f'2026-{m:02d}' for m in range(1, 13)]
    v = [0, 1500, 1510, 1530, 1520, 1560, 1580, 0, 1600, 1610, 1640, 1650, 1630, 1660, 1700, 1690, 1720, 1710, 1750, 1760, 0, 1780, 1790, 1800]
    assert P.charger_historique_elo({'mois': mois, 'j': {'Jean Dupont': v, 'Court': [0] * 20 + [1500] * 4, 'Mauvais': [1]}}) == 2
    h = P.bloc_courbe_elo(P.PSA.cle('Jean Dupont'), 'Jean Dupont', 'fr')
    assert '<svg' in h and '+150 en un an' in h and 'meilleur : 1800 (déc. 2026)' in h and '<script' not in h
    assert P.bloc_courbe_elo(P.PSA.cle('Court'), 'Court', 'fr') == '' and P.bloc_courbe_elo('inconnu', 'x', 'en') == ''
    assert 'in a year' in P.bloc_courbe_elo(P.PSA.cle('Jean Dupont'), 'Jean Dupont', 'en')
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert src.count('{bloc_courbe_elo(') == 2
    assert 'simulateur/elo_historique.json' in (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'simulateur/elo_historique.json' in (R / '.github' / 'workflows' / 'pronostic.yml').read_text(encoding='utf-8')
    json.loads((R / 'simulateur' / 'elo_historique.json').read_text(encoding='utf-8'))


def test_1245_historique_dans_le_rejeu():
    import backtest_pronostic as BP
    names = [f'p{i}' for i in range(12)]
    M, d = [], dt.date(2020, 11, 1)
    for k in range(2400):
        d = d + dt.timedelta(days=1 if k % 4 == 0 else 0)
        M.append({'nom_g': names[k % 12], 'nom_p': names[(k * 7 + 3) % 12 if (k * 7 + 3) % 12 != k % 12 else (k + 1) % 12],
                  'circuit': 'ATP', 'surface': 'Hard', 'date': d, 'sets': []})
    W = BP.rejouer(M, [], [], lambda n: n, {}, False)
    H = BP.historique_elo(W)
    assert H['mois'][0] == '2021-01' and H['mois'] == sorted(H['mois']) and len(H['j']) == 12
    assert all(len(v) == len(H['mois']) for v in H['j'].values())
    assert abs(H['j']['p0'][-1] - round(W['elo']._g('p0'))) <= 1                     # le dernier mois = l'Elo final


def test_1246_championnats_en_rodage():
    import collecte_foot as CO
    import chaine_foot as CF
    import pages_foot as PG
    import previsions_foot as PV
    assert set(CO.DIVS_RODAGE) == {'N1', 'P1', 'B1', 'T1'} and set(CO.DIVS_RODAGE) <= set(CO.DIVS_DONNEES)
    assert set(CO.DIVS_RODAGE).isdisjoint(CO.DIVS) and list(CO.publies())[:7] == list(CO.DIVS)
    regs = CF.reglages()
    assert set(regs) == set(CO.publies()) and 'SC0' not in regs                  # l'Écosse : aucun publiable, reste une donnée
    e8 = json.loads((R / 'foot' / 'etude_calibration_foot.json').read_text(encoding='utf-8'))['championnats']
    assert e8['SC0']['publiables_945_946'] == []
    for d in CO.DIVS_RODAGE:
        assert '1n2' in regs[d]['publiables'] and PV.SLUGS[d] and regs[d]['publiables'] == e8[d]['publiables_945_946']
    assert 'N1' not in PG.SLUGS                                                    # pas de pages Google (décision du 17/12)
    p = PG.construire({'matchs': [{'id': 'N1:2027-01-17:A:B', 'div': 'N1', 'date': '2027-01-17', 'debut': '2027-01-17T13:30Z', 'dom': 'Ajax', 'ext': 'PSV'}],
                       'championnats': {}}, dt.date(2027, 1, 10))
    assert not any('ajax' in k for k in p)
    src = (R / 'foot' / 'collecte_foot.py').read_text(encoding='utf-8')
    assert 'lire_calendrier(telecharger(URL_CALENDRIER), publies())' in src


def test_1247_pages_espagnol():
    import types
    import pages_seo as P
    import pages_es as ES
    S = types.SimpleNamespace(donnees={'matchs': [
        {'uid': '1234567', 'circuit': 'ATP', 'home': 'Carlos Alcaraz', 'away': 'Jannik Sinner', 'debut_utc': '2027-01-02T09:00:00Z', 'p_home': 0.46, 'tournoi': 'Brisbane'},
        {'uid': '1234568', 'circuit': 'WTA', 'home': 'Paula Badosa', 'away': 'Iga Swiatek', 'debut_utc': '2027-01-02T11:00:00Z', 'tournoi': 'Brisbane', 'verrou': True},
        {'uid': '1234569', 'circuit': 'ITF', 'home': 'X', 'away': 'Y', 'debut_utc': '2027-01-02T11:00:00Z', 'p_home': 0.7}],
        'match_du_jour': {'uid': '1234567', 'jour': '2027-01-02'}})
    pg = dict(ES.pages(P, S, '2027-01-02T08:00'))
    h = pg['es/pronosticos-tenis-hoy.html']
    assert '<html lang="es">' in h and 'sábado 2 de enero de 2027' in h and 'Carlos Alcaraz</b> 46 % – 54 %' in h and 'Cuota justa: 2,17 – 1,85' in h
    assert '10:00' in h and '🔒 % antes del partido' in h and 'X – Y' not in h                     # heure de Madrid ; jamais l'ITF
    assert 'hreflang="fr" href="https://gamesetalgo.com/tennis-predictions-today"' in h
    for x in pg.values():
        assert not __import__('re').search(r'(?i)bookmaker|pinnacle|apuesta segura|value', x.replace('casas de apuestas', ''))
    assert ES.CHEMINS[:2] == ('/es', '/es/pronosticos-tenis-hoy')   # 1254 : + /es/clasificaciones-atp-wta
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "INDEX_SEO['/es'] = 'es/index.html'" in w
    assert 'scripts/pages_es.py' in (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
