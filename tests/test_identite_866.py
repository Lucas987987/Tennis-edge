# -*- coding: utf-8 -*-
"""866 (11/12/2026, Lucas : « Créer 1-2 … Ok pour le 5 ») — identité du joueur (pays, âge, main, taille, classement,
UTR), titres et finales, la salle à part, et le comparateur de deux joueurs (/comparer). Descriptif : jamais un %."""
import datetime as dt
import gzip
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'tests'))
import joueurs_tous as JT  # noqa: E402
import pages_seo as PS  # noqa: E402
import profils_saison as PSA  # noqa: E402
from test_joueurs_tous_863 import _donnees, _gz, _f  # noqa: E402


def _plus(tmp):
    _donnees(tmp)
    _gz(tmp / 'feuilles' / '2026-12-08.jsonl.gz', [dict(_f(40, '2026-12-08', 'Challenger', 'Kobe, Japan', 'Final', 'Zed Alpha', 'Yan Beta',
                                                          [6, 6], [2, 2], 1, surf='Hardcourt indoor'), home={'nom': 'Zed Alpha', 'pays': 'NLD'})])
    tete = 'tourney_id,tourney_name,surface,draw_size,tourney_level,tourney_date,match_num,winner_name,winner_hand,winner_ht,winner_ioc,winner_age,loser_name,loser_hand,loser_ht,loser_ioc,loser_age,score,round\n'
    (tmp / 'sack' / 'atp' / 'atp_matches_2024.csv').write_text(
        tete + 'x,United Cup,Hard,18,A,20240101,1,Zed Alpha,L,188,NED,24.3,Yan Beta,R,180,ESP,30.1,6-1 6-1,F\n'
             + 'x,Doha,Hard,32,A,20240219,2,Zed Alpha,L,188,NED,24.4,Yan Beta,R,180,ESP,30.2,6-1 6-1,R32\n', encoding='utf-8')
    _gz(tmp / 'historique' / 'stats_annee' / 'classements.jsonl.gz', [
        {'id': 1, 'nom': 'Zed Alpha', 'classements': [{'rankingClass': 'team', 'ranking': 120, 'bestRanking': 88, 'bestRankingDateTimestamp': 1717200000},
                                                       {'rankingClass': 'utr', 'ranking': 300, 'points': 14.237}]}])


def test_identite_titres_salle(tmp_path):
    _plus(tmp_path)
    T = JT.lire(str(tmp_path), str(tmp_path / 'sack'))
    k = PSA.cle('Zed Alpha')
    I = T.identite(k, dt.date(2026, 12, 11))
    assert I == {'pays': 'NLD', 'drapeau': '🇳🇱', 'age': 27, 'main': 'L', 'taille': 188, 'rang': 120, 'meilleur': 88,
                 'meilleur_le': '2024-06-01', 'utr': 14.24}
    lo, hi = T.bio[k]['nai']
    assert hi - lo < 40                                             # deux âges au dixième : naissance resserrée
    assert next(x for x in T.hist[k] if x[2] == 'Kobe')[4] == 'i'  # « Hardcourt indoor » → salle
    tf = JT.titres_finales(T.hist[k])
    assert ('2026', 'Kobe', 'C', 1) in tf and ('2026', 'M25 Vic', 'I', 1) in tf and not any(x[1] == 'United Cup' for x in tf)
    assert JT.drapeau('FRA') == '🇫🇷' and JT.drapeau('XYZ') == ''


def test_pages_identite_et_comparateur(tmp_path):
    _plus(tmp_path)
    doc = {'matchs': [{'uid': '2026-12-01_aa_cc', 'debut': '2026-12-01T10:00', 'home': 'Aaa Bbb', 'away': 'Ccc Ddd',
                       'tournoi': 'ATP Test', 'circuit': 'ATP', 'surface': 'Hard', 'premier': {'combinaison': {'p_home': 0.6}},
                       'reel': {'gagnant': 'home', 'score': '6-4 6-3', 'sets': '2-0'}}]}
    PS.TOUS[0] = JT.lire(str(tmp_path), str(tmp_path / 'sack'))
    try:
        PS.construire(doc, str(tmp_path / 'site'), maintenant='2026-12-11T12:00',
                      donnees={'matchs': [{'uid': 'x', 'home': 'Zed Alpha', 'away': 'Yan Beta', 'debut': '2026-12-11T10:00'}]})
    finally:
        PS.TOUS[0] = None
    S = tmp_path / 'site'
    j = (S / 'joueur' / 'zed-alpha.html').read_text(encoding='utf-8')
    assert '🇳🇱 NLD · 27 ans · gaucher · 1,88 m · 120e mondial (meilleur : 88e) · UTR 14,24' in j
    assert 'href="/comparer?a=zed-alpha"' in j and 'Titres et finales' in j and '🏆 Kobe' in j and '<th>Salle</th>' in j
    assert json.loads(re.search(r'id="fj-id">(.*?)</script>', j).group(1))['rang'] == 120
    en = (S / 'en' / 'joueur' / 'zed-alpha.html').read_text(encoding='utf-8')
    assert 'left-handed · 1.88 m · World No. 120 (best: 88) · UTR 14.24' in en and 'href="/en/comparer?a=zed-alpha"' in en
    c = (S / 'comparer.html').read_text(encoding='utf-8')
    c += ''.join((S / x).read_text(encoding='utf-8') for x in re.findall(r'<script src="/(js-[0-9a-f]{12}\.js)" defer>', c))   # 885 : script commun
    assert 'id="cmp-a"' in c and 'id="cmp-b"' in c and "lire('/joueurs_tous.json')" in c and (S / 'en' / 'comparer.html').exists()
    assert json.loads((S / 'joueurs_tous.json').read_text(encoding='utf-8'))['Zed Alpha'] == 'zed-alpha'
    assert json.loads((S / 'identites.json').read_text(encoding='utf-8'))['Zed Alpha']['main'] == 'L'
    for f in (j, c):
        txt = re.sub(r'(?is)<footer>.*?</footer>', '', f).lower()
        for mot in ('cote', 'odds', 'marché', 'pinnacle', 'value'):
            assert mot not in txt, mot
        for k, m in enumerate(re.finditer(r'<script>(.*?)</script>', f, re.S)):
            p = tmp_path / f'y{k}.js'
            p.write_text(m.group(1), encoding='utf-8')
            assert subprocess.run(['node', '--check', str(p)], capture_output=True).returncode == 0


def test_branchements_866():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'/joueurs_tous.json': 'joueurs_tous.json', '/identites.json': 'identites.json', '/moments.json': 'moments.json'" in w
    assert "'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w
    h = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert "fetch('identites.json'" in h and 'data-idn="${esc(k===' in h and 'chargerIdent();' in h
    assert "lire('/joueurs_tous.json','tennis')" in (R / 'algo' / 'recherche.html').read_text(encoding='utf-8')
