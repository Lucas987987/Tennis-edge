"""841 (10/12/2026, Lucas) : logo double face tennis ↔ basket dans les en-têtes, et passages NBA toutes les 30 min le soir."""
import os
import re
import sys
import xml.etree.ElementTree as ET

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import mascotte  # noqa: E402


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


def test_basket_meme_tete_autre_balle():
    t, b = lire('algo', 'mascotte', 'logo.svg'), lire('algo', 'mascotte', 'logo-basket.svg')
    assert '#A6CC14' in t and '#A6CC14' not in b and '#C8561A' in b
    assert t.split('<path d="M90 142 Q200 104 310 142', 1)[1] == b.split('<path d="M90 142 Q200 104 310 142', 1)[1]


def test_duo_anime_sans_script_et_mouvement_reduit():
    d = lire('algo', 'mascotte', 'logo-duo.svg')
    ET.fromstring(d)
    assert '<script' not in d and 'href=' not in d and len(d) < 20000
    assert d.count('<g class="t">') == 1 and d.count('<g class="b">') == 1 and d.count('<g class="f">') == 1   # 1032 : + foot
    assert '@keyframes ft' in d and '@keyframes fb' in d and '@keyframes ff' in d and 'animation:ft 15s infinite' in d
    assert '@media (prefers-reduced-motion:reduce){.t,.b,.f{animation:none}.b,.f{transform:scaleX(0)}}' in d


def test_en_tetes():
    for f in ('index.html', 'arena.html', 'recherche.html',   # 1032 : jeux supprimés
              'tennis-de-table.html', 'badminton.html', 'top.html', 'algo_joueurs.html'):
        s = lire('algo', f)
        assert '/mascotte/logo-duo.svg' in s, f
        assert not re.search(r'class="marque"[^>]*><img src="/mascotte/logo\.svg"', s), f
    for c in (('scripts', 'pages_seo.py'), ('tennis_de_table', 'pages_tt.py'), ('badminton', 'pages_badminton.py'),
              ('basket', 'pages_basket.py'), ('basket', 'nba', 'pages_nba.py')):
        assert '/mascotte/logo-duo.svg' in lire(*c), c


def test_passages_du_soir_nba():
    w = lire('.github', 'workflows', 'basket_nba_collecte.yml')
    assert "cron: '5 22,23,0,1,2,3 * * *'" not in w and 'nbaSoir' in w                   # 842 : lancés par Cloudflare
    assert 'workflow_dispatch:' in w and "default: normal" in w
    js = lire('workers', 'algo', 'worker.js')
    assert 'basket_nba_collecte.yml/dispatches' in js and "inputs: { mode: 'normal' }" in js
    assert "nbaSoir(env, (event && event.scheduledTime) || Date.now())" in js
    assert 'cancel-in-progress: false' in w
    assert not any(': ' in l.split('name:', 1)[1] for l in w.splitlines() if l.startswith('name:'))
