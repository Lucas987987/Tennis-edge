# -*- coding: utf-8 -*-
"""863 (11/12/2026, Lucas : « Fais 1-2-3-4 ») — une page pour chaque joueur actif (même sans match analysé), la page
« Résultats tennis » (ITF compris), l'historique complet filtrable, et la case « Que te manque-t-il de TennisExplorer ? ».
Résultats seulement : jamais de %, de pronostic ITF ni de cote sur ces pages."""
import gzip
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'simulateur'))
import joueurs_tous as JT  # noqa: E402
import pages_seo as PS  # noqa: E402


def _f(i, jour, cat, tn, tour, h, a, sh, sa, g, txt='Ended', surf='Hardcourt outdoor'):
    return {'id': i, 'jour': jour, 'categorie': cat, 'tournoi': tn, 'tour': tour, 'surface': surf, 'vainqueur': g,
            'home': {'nom': h}, 'away': {'nom': a}, 'score_home': {'sets': sh}, 'score_away': {'sets': sa},
            'statut': {'texte': txt, 'type': 'finished'}}


def _gz(p, lignes):
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        f.write(''.join(json.dumps(x) + '\n' for x in lignes))


def _donnees(tmp):
    _gz(tmp / 'feuilles' / '2026-12-09.jsonl.gz', [
        _f(1, '2026-12-09', 'Challenger', 'Nonthaburi 3, Thailand', 'Round of 16', 'Zed Alpha', 'Yan Beta', [6, 6], [4, 3], 1),
        _f(2, '2026-12-09', 'Challenger', 'Nonthaburi 3, Thailand', 'Round of 16', 'Zed Alpha', 'Xu Gamma', [6], [0], 2, 'Walkover'),
        _f(3, '2026-12-09', 'ATP', 'Next Gen Finals', 'Final', 'Aaa Bbb', 'Ccc Ddd', [4, 4, 4], [2, 1, 3], 1)])
    _gz(tmp / 'resultats_itf' / '2026-12.jsonl.gz', [
        _f(10 + i, f'2026-12-0{i + 1}', 'ITF Men', 'ITF M15 Monastir Men', 'Round of 32', 'Zed Alpha', f'Adv {i}', [6, 3, 10], [4, 6, 8], 1, surf='Red clay')
        for i in range(4)])
    _gz(tmp / 'resultats_itf' / '2026-11.jsonl.gz', [
        _f(20, '2026-11-20', 'ITF Men', 'ITF M25 Vic Men', 'Final', 'Zed Alpha', 'Wim Delta', [6, 6], [1, 2], 1, surf='Red clay')])
    (tmp / 'sack' / 'atp').mkdir(parents=True)
    tete = 'tourney_id,tourney_name,surface,draw_size,tourney_level,tourney_date,match_num,winner_name,loser_name,score,round\n'
    (tmp / 'sack' / 'atp' / 'atp_matches_qual_chall_2026.csv').write_text(
        tete + 'x,Nonthaburi 3 CH,Hard,32,C,20261207,1,Zed Alpha,Yan Beta,6-4 6-3,R16\n'      # déjà connu : écarté
             + 'x,Monastir CH,Hard,32,C,20250303,2,Yan Beta,Zed Alpha,7-6(4) 3-1 RET,QF\n'     # plus ancien : gardé
             + 'x,Davis,Hard,4,D,20250303,3,Zed Alpha,Yan Beta,6-0 6-0,RR\n', encoding='utf-8')   # équipes : écarté


def test_lecture_toutes_sources(tmp_path):
    _donnees(tmp_path)
    T = JT.lire(str(tmp_path), str(tmp_path / 'sack'))
    import profils_saison as PSA
    H = T.hist[PSA.cle('Zed Alpha')]
    assert [x[0] for x in H] == ['2026-12-09', '2026-12-04', '2026-12-03', '2026-12-02', '2026-12-01', '2026-11-20', '2025-03-03']
    assert H[0][1:5] == ('C', 'Nonthaburi 3', 'R16', 'd') and H[0][7:] == (1, '6-4 6-3')
    assert H[1][1:5] == ('I', 'M15 Monastir', 'R32', 't') and H[1][8] == '6-4 3-6 10-8'
    assert H[-1][7:] == (0, '6-7 1-3 ab.') and H[-1][3] == 'QF'                  # vu par lui, abandon noté
    assert JT.bilan_saisons(H)['2026'] == {'A': [0, 0], 'C': [1, 0], 'I': [5, 0], 'titres': 1}
    assert PSA.cle('Zed Alpha') in T.actifs(__import__('datetime').date(2026, 12, 10))
    assert T.derniers_jours(3, __import__('datetime').date(2026, 12, 10))[0] == '2026-12-09'
    assert all(r['id'] != 2 for r in T.jours['2026-12-09'])                        # forfait exclu
    assert JT.tour_code('Qualification Round 2') == 'Q' and JT.nom_tournoi('ITF W15 Monastir Women') == 'W15 Monastir'


def test_pages_resultats_seulement(tmp_path):
    _donnees(tmp_path)
    doc = {'matchs': [{'uid': '2026-12-01_aa_cc', 'debut': '2026-12-01T10:00', 'home': 'Aaa Bbb', 'away': 'Ccc Ddd',
                       'tournoi': 'ATP Test', 'circuit': 'ATP', 'surface': 'Hard', 'premier': {'combinaison': {'p_home': 0.6}},
                       'reel': {'gagnant': 'home', 'score': '6-4 6-3', 'sets': '2-0'}}]}
    PS.TOUS[0] = JT.lire(str(tmp_path), str(tmp_path / 'sack'))
    try:
        PS.construire(doc, str(tmp_path / 'site'), maintenant='2026-12-10T12:00')
    finally:
        PS.TOUS[0] = None
    S = tmp_path / 'site'
    j = (S / 'joueur' / 'zed-alpha.html').read_text(encoding='utf-8')
    assert "l'algo n'a encore analysé aucun de ses matchs" in j and 'Zed Alpha' in j
    d = json.loads(re.search(r'<script type="application/json" id="fh-d"[^>]*>(.*?)</script>', j, re.S).group(1))
    assert len(d) == 7 and d[0][:4] == ['2026-12-09', 'C', 'Nonthaburi 3', 'R16'] and d[0][6] == 1
    assert (S / 'en' / 'joueur' / 'zed-alpha.html').exists()
    a = (S / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')                 # page d'un joueur de l'algo
    assert 'id="fh-d"' in a and 'Tous ses matchs' in a
    # 865 (Jon @TidbitsTennis) : victoires–défaites par saison ET par surface
    assert 'Par saison et par surface' in j and '<th>Dur</th>' in j and '<th>Terre</th>' in j
    assert re.search(r'<tr><td>2026</td><td>1–0</td><td>5–0</td><td><b>6–0</b></td></tr>', j)
    r = (S / 'resultats-tennis.html').read_text(encoding='utf-8')
    assert 'ITF hommes' in r and 'M15 Monastir' in r and '/joueur/zed-alpha' in r and 'Nonthaburi 3' in r
    assert r.index('9 décembre 2026') < r.index('4 décembre 2026')
    sm = (S / 'sitemap.xml').read_text(encoding='utf-8')
    # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : 7 matchs connus, pas de profil substantiel
    # ni de pronostic à venir — la page reste en ligne, en « noindex, follow », hors du plan (scripts/seo_qualite.py, R1)
    assert '/joueur/zed-alpha<' not in sm and '/en/resultats-tennis' in sm
    assert '<meta name="robots" content="noindex, follow">' in j and 'noindex' not in r
    for f in (j, r, (S / 'en' / 'resultats-tennis.html').read_text(encoding='utf-8')):
        txt = re.sub(r'(?is)<footer>.*?</footer>', '', f).lower()
        for mot in ('cote', 'odds', 'marché', 'pinnacle', 'value', '%</b>'):
            assert mot not in txt, mot
    for f in (j, a):
        for k, m in enumerate(re.finditer(r'<script>(.*?)</script>', f, re.S)):
            p = tmp_path / f'x{k}.js'
            p.write_text(m.group(1), encoding='utf-8')
            assert subprocess.run(['node', '--check', str(p)], capture_output=True).returncode == 0


def test_branchements():
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'scripts/joueurs_tous.py\n' in y and 'simulateur/infos_avant_match.py\n' in y
    assert 'tennis-sackmann-archive' in y and 'actions/cache@v4' in y and 'sackmann-${{ steps.semaine_sackmann.outputs.s }}' in y
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w and "url.pathname === '/retour'" in w and "from './retours.js'" in w
    s = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "TOUS[0] = JT.lire(racine, os.environ.get('SACKMANN_DIR', '/tmp/sackmann'))" in s and 'SITEMAP_MAX = 49000' in s


def test_case_que_te_manque():
    class S:
        matchs = []
    for L in ('fr', 'en'):
        h = PS.page_alternative(S, L)
        assert 'id="rt-f"' in h and 'name="t"' in h and "fetch('/retour'" in h and 'name="site"' in h
        assert '/resultats-tennis' in h
    assert 'Que te manque-t-il de TennisExplorer ?' in PS.page_alternative(S, 'fr')
