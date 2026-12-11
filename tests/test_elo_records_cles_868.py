# -*- coding: utf-8 -*-
"""868-870 (11/12/2026, Lucas) — le classement de l'algo (Elo par surface), les records et palmarès, les clés du match
et les face-à-face complétés par tous les matchs connus, les clés mises en avant dans la fiche de l'appli."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'tests'))
import joueurs_tous as JT  # noqa: E402
import pages_seo as PS  # noqa: E402
import profils_saison as PSA  # noqa: E402
from test_joueurs_tous_863 import _f, _gz  # noqa: E402


def _base(tmp):
    L = []
    for i in range(12):                                     # Zed Alpha bat Yan Beta 12 fois (dont une finale), sur dur
        L.append(_f(100 + i, f'2026-0{1 + i % 9}-1{i % 9}', 'ATP', 'Doha, Qatar', 'Final' if i == 0 else 'Round of 32',
                    'Zed Alpha', 'Yan Beta', [6, 6], [3, 4], 1))
    L.append(_f(200, '2026-10-01', 'ATP', 'Doha, Qatar', 'Round of 16', 'Yan Beta', 'Zed Alpha', [6, 6], [4, 4], 1))
    _gz(tmp / 'feuilles' / '2026-10-01.jsonl.gz', L)
    T = JT.lire(str(tmp), None)
    return T


def test_doublon_archive_par_le_score(tmp_path):
    T = _base(tmp_path)
    T.indexer()
    n = len(T.hist[PSA.cle('Zed Alpha')])
    T.ajouter_archive('2026-01-05', 'A', 'Doha', 'F', 'd', 'Zed Alpha', 'Yan Beta Gamma', '6-3 6-4')   # adversaire écrit autrement
    T.ajouter_archive('2025-01-06', 'A', 'Doha', 'F', 'd', 'Zed Alpha', 'Yan Beta Gamma', '6-3 6-4')   # une autre année : gardé
    assert len(T.hist[PSA.cle('Zed Alpha')]) == n + 1


def test_classement_records_cles(tmp_path):
    T = _base(tmp_path)
    PS.TOUS[0] = T
    PS.ELO[0] = {'options': {'poids_surface': 0.3}, 'dernier_match': '2026-10-01', 'joueurs': {
        'za': {'nom': 'Zed Alpha', 'elo': 2000.0, 'matchs': 300, 'surfaces': {'Hard': 2100.0, 'Clay': 1900.0, 'Grass': 1800.0}},
        'yb': {'nom': 'Yan Beta', 'elo': 1800.0, 'matchs': 30, 'surfaces': {'Hard': 1700.0}},
        'xx': {'nom': 'Inconnu', 'elo': 2500.0, 'matchs': 300, 'surfaces': {}}}}
    try:
        S = PS.Site([])
        S.jour, S.slug_k = '2026-10-02', {PSA.cle('Zed Alpha'): 'zed-alpha'}
        C = PS.classement_algo(S, dt.date(2026, 10, 2))
        assert [(x['nom'], x['elo'], x['d'], x['t'], x['g'], x['rang']) for x in C['ATP']] == [
            ('Zed Alpha', 2000, 2030, 1970, 1940, 1), ('Yan Beta', 1800, 1770, 1800, 1800, 2)]      # 0,7 × général + 0,3 × surface
        S.classement = C
        assert "Elo de l'algo : 2000 (1er ATP) · dur 2030 · terre 1970 · gazon 1940" in PS.bloc_identite(PSA.cle('Zed Alpha'), S, 'fr')
        h = PS.page_classement_algo(S, 'fr')
        assert 'data-elo="2000"' in h and '/joueur/zed-alpha' in h and 'Inconnu' not in h
        RC = PS.records(S, dt.date(2026, 10, 2))
        A = RC['ATP']['saison']
        assert A['titres'][0][:2] == (PSA.cle('Zed Alpha'), 1) and A['victoires'][0][1] == 12
        assert A['serie'][0][1] == 12 and A['serie'][0][2][2] is False            # série interrompue par la défaite
        assert RC['ATP']['tout']['rivalites'][0][1:] == (13, (1, 12))          # Yan Beta (clé la plus petite) 1 – 12
        S.records = RC
        r = PS.page_records(S, 'fr')
        assert 'Le plus de titres' in r and '12 victoires de suite' in r and 'data-rec-t="WTA"' in r
        m = {'uid': 'u1', 'home': 'Zed Alpha', 'away': 'Yan Beta', 'tournoi': 'ATP Doha', 'circuit': 'ATP', 'surface': 'Hard', 'debut': '2026-10-05T10:00'}
        ph, cmp_, intro = PS.cles_tous('Zed Alpha', 'Yan Beta', m, 'fr')
        txt = ' '.join(re.sub('<[^>]+>', '', p) for p, _ in ph)
        assert 'Zed Alpha 12 – 1 Yan Beta, le dernier en 2026 (Doha)' in intro
        assert 'Sur dur. Zed Alpha : 12–1 (92 %)' in txt and 'Dans ce tournoi. Zed Alpha : 12–1' in txt and 'meilleur résultat : titre' in txt
        assert any(c[0] == 'Titres connus' for c in cmp_)
        f = PS.bloc_face_tous('Yan Beta', 'Zed Alpha', S, 'fr')
        assert 'Leurs carrières côte à côte' in f and 'Saison 2026' in f
        S.a_venir = [m]
        cj = PS.cles_json(S)
        assert cj['u1']['u'] == '/match/u1' and cj['u1']['fr'][0].startswith('<b class="a">Zed Alpha</b>')
    finally:
        PS.TOUS[0] = PS.ELO[0] = None


def test_branchements_868_870():
    s = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "_ecrire(d, 'classement-algo.html', page_classement_algo(S, L))" in s and "_ecrire(d, 'records.html', page_records(S, L))" in s
    assert "_ecrire(dossier, 'cles.json', json.dumps(cles_json(S)" in s and "{bloc_face_tous(a, b, S, L)}" in s
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w and "'/cles.json': 'cles.json'" in w
    h = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'data-cles="${esc(m.uid)}"' in h and "fetch('cles.json'" in h and 'chargerCles();' in h
