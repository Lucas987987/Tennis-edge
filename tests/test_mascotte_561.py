"""561 : la mascotte « Algo » (563 : version e-sport) — dessins, icônes de l'appli et place sur le site."""
import datetime as dt
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import mascotte  # noqa: E402
import pages_seo  # noqa: E402

POSES = ['analyse', 'badge', 'badminton', 'carre', 'hero', 'icone', 'logo', 'logo-basket', 'logo-duo', 'logo-foot', 'marque', 'masquable', 'pingpong', 'revanche', 'smash', 'victoire']   # 1032 : + logo-foot   # 571 : + badge   # 563 : version e-sport, + marque


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


def test_le_script_redonne_exactement_les_dessins_du_depot():
    with tempfile.TemporaryDirectory() as d:
        assert mascotte.ecrire(d) == POSES
        for n in POSES:
            with open(os.path.join(d, n + '.svg'), encoding='utf-8') as f:
                assert f.read() == lire('algo', 'mascotte', n + '.svg'), n


def test_dessins_valides_sans_script_ni_adresse_exterieure():
    for n in POSES:
        s = lire('algo', 'mascotte', n + '.svg')
        ET.fromstring(s)                                           # XML valide
        assert '<script' not in s and 'href=' not in s and 'onload' not in s, n
        assert s.count('http') == 1, n                             # l'espace de noms SVG seulement
        assert len(s) < 20000, n                                   # léger


def test_icones_de_l_appli():
    import struct                                              # sans Pillow (absent du runner des tests) : l'en-tête PNG
    for f, t in (('icone-192.png', 192), ('icone-512.png', 512), ('icone-maskable-512.png', 512), ('apple-touch-icon.png', 180)):
        with open(os.path.join(R, 'algo', f), 'rb') as x:
            h = x.read(24)
        assert h[:8] == b'\x89PNG\r\n\x1a\n' and h[12:16] == b'IHDR', f
        assert struct.unpack('>II', h[16:24]) == (t, t), f
    assert 'icone-maskable-512.png' in lire('algo', 'manifest.webmanifest')
    assert "const CACHE = 'gsa-v5';" in lire('algo', 'sw.js')   # 571 ; 860 : v5       # les anciennes icônes quittent le cache des appareils


def test_publication_et_route():
    assert 'cp algo/mascotte/*.svg _site/algo/mascotte/' in lire('.github', 'workflows', 'pages.yml')
    w = lire('workers', 'algo', 'worker.js')
    assert 'export const MASCOTTE = /^\\/mascotte\\/[a-z]{3,20}(?:-[a-z]{3,20})?\\.svg$/;' in w   # 847 : un tiret permis (logo-duo) and "svg: 'image/svg+xml'" in w


def test_place_sur_le_site():
    i = lire('algo', 'index.html')
    assert 'class="mascotte mas-hero" src="/mascotte/hero.svg"' in i
    assert i.count('class="hc-mas"') == 2 and '<span class="hc-ico"' not in i   # 568 : + la carte des jeux ; 789 : retirée
    a = lire('algo', 'arena.html')
    assert 'id="mas" src="/mascotte/hero.svg"' in a and 'class="banniere"' in a
    assert a.count("kicker:'Algo contre toi'") == 1 and a.count("kicker:'Algo vs you'") == 1
    assert "{attend:'hero',mene:'victoire',egal:'analyse',battu:'revanche'}" in a
    assert 'src="/mascotte/pingpong.svg"' in lire('algo', 'tennis-de-table.html')
    assert 'src="/mascotte/badminton.svg"' in lire('algo', 'badminton.html')
    for f in ('index.html', 'arena.html', 'tennis-de-table.html', 'badminton.html'):
        assert '@media (prefers-reduced-motion:reduce){.mascotte{animation:none}}' in lire('algo', f), f


def test_mots_interdits_sur_les_pages_tt_et_badminton():
    for f in ('tennis-de-table.html', 'badminton.html'):
        p = lire('algo', f).lower()
        for m in ('marché', 'pinnacle', 'bookmaker', 'leovegas', '4casters'):
            assert m not in p, (f, m)


class _S:
    matchs, a_venir = [], []


def test_page_grand_chelem_banniere_et_compte_a_rebours():
    g = pages_seo.GRANDS_CHELEMS[0]
    jour = (dt.date.fromisoformat(g['qualifs']) - dt.timedelta(days=12)).isoformat()
    for L in ('fr', 'en'):
        h = pages_seo.page_grand_chelem(g, _S(), L, jour)
        assert '<div class="gc-hero gc-hard"><img class="mascotte" src="/mascotte/victoire.svg"' in h
        assert '<div><b>12</b>' in h and ('Début des qualifications dans' if L == 'fr' else 'Qualifying starts in') in h   # 572
        assert "querySelector('.gc-cd')" in h and 'setInterval' in h
    h = pages_seo.page_grand_chelem(g, _S(), 'fr', g['debut'])
    assert 'Le tournoi est en cours' in h and '<div class="gc-cd-n" hidden>' in h   # pendant le tournoi : plus de décompte


def test_compile_en_python_311():
    r = subprocess.run([sys.executable, '-m', 'py_compile', os.path.join(R, 'scripts', 'mascotte.py')], capture_output=True)
    assert r.returncode == 0, r.stderr


def test_arena_bouton_retour_564():
    a = lire('algo', 'arena.html')
    assert '<a class="btn" href="/" id="b-ret"></a>' in a
    assert "retour:'← Pronostics'" in a and "retour:'← Predictions'" in a
    assert "$('b-ret').textContent=L.retour;" in a


def test_arena_lien_vers_le_match_565():
    a = lire('algo', 'arena.html')
    assert "voir:'Voir le match →'" in a and "voir:'See the match →'" in a
    assert "return (m.choix||m.commence||m.gagnant||m.annule)?" in a          # jamais avant le choix : pas de fuite du pronostic
    assert "return (m.gagnant||m.annule)?en+pg+'/match/'+id:pg+(lang==='en'?'?lang=en':'')+'#match='+id;" in a      # 572
    assert "return en+'/match/'+encodeURIComponent(u);" in a
    assert "+lienMatch(m)+'</div>';}" in a


def test_logo_et_notifications_571():
    import struct
    with open(os.path.join(R, 'algo', 'badge-96.png'), 'rb') as x:
        h = x.read(26)
    assert struct.unpack('>II', h[16:24]) == (96, 96) and h[25] == 6           # PNG 96 × 96 avec transparence (RGBA)
    sw = lire('algo', 'sw.js')
    assert "icon: 'icone-192.png?v=860', badge: 'badge-96.png?v=571'" in sw   # 860 : nouvelle icône
    m = lire('algo', 'manifest.webmanifest')
    assert m.count('?v=860') == 3   # 860
    for f in ('index.html', 'arena.html', 'recherche.html', 'tennis-de-table.html', 'badminton.html'):   # 1032 : jeux supprimés
        assert 'src="/mascotte/logo-duo.svg"' in lire('algo', f), f             # 841 : logo double face tennis / basket
    for f in (('scripts', 'pages_seo.py'), ('tennis_de_table', 'pages_tt.py'), ('badminton', 'pages_badminton.py')):
        assert '<header><img class="bm" src="/mascotte/logo-duo.svg"' in lire(*f), f
