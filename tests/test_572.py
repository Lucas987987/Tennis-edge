"""572 : page de l'Open d'Australie enrichie (compte à rebours à la seconde, dates clés, heures en France, format,
tenants du titre, joueurs à suivre), le calcul de l'algo sur la page d'un match à venir pour les abonnés Plus, les liens
de l'Arena, et le bouton de retour au site dans les jeux."""
import os
import subprocess
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as P  # noqa: E402


def lire(*c):
    with open(os.path.join(R, *c), encoding='utf-8') as f:
        return f.read()


class _S:
    matchs, a_venir, slugs_j = [], [], {'Carlos Alcaraz': 'carlos-alcaraz'}

    def lien_j(self, n, L):
        return P.Site.lien_j(self, n, L)


def test_page_open_australie(monkeypatch):
    monkeypatch.setattr(P, 'JOUEURS_JEU', [{'n': 'Alexander Zverev', 'c': 'ATP', 'r': 1, 'm': 84, 'v': 66, 'ti': 2},
                                           {'n': 'Elena Rybakina', 'c': 'WTA', 'r': 1, 'm': 69, 'v': 54, 'ti': 4}])
    g = P.GRANDS_CHELEMS[0]
    h = P.page_grand_chelem(g, _S(), 'fr', '2026-11-29')
    for m in ('data-q="2027-01-11T00:00:00Z"', 'data-t="2027-01-17T00:00:00Z"', '<div><b>43</b><span>jours</span></div>',
              'Les dates clés', '30 janvier 2027', '31 janvier 2027', 'vers 1 h du matin', 'Rod Laver Arena',
              'Les tenants du titre', 'href="/joueur/carlos-alcaraz">Carlos Alcaraz</a>', 'bat Aryna Sabalenka en finale · 6-4 4-6 6-4',
              'Les joueurs à suivre', 'Alexander Zverev', '66-18 cette saison · 2 titres', "ne change pas le % de l'algo"):
        assert m in h, m
    en = P.page_grand_chelem(g, _S(), 'en', '2026-11-29')
    assert 'Qualifying starts in' in en and 'Defending champions' in en and '00:00 UTC' in en
    for mot in ('marché', 'pinnacle', 'cote ', 'bookmaker'):
        assert mot not in h.lower(), mot


def test_calcul_pour_les_abonnes_sur_la_page_a_venir():
    js = P.VENIR_PLUS_JS
    assert "fetch('/site.json',{credentials:'same-origin',cache:'no-store'})" in js and "if(x!=='plus'&&x!=='compte')throw 0" in js   # 697 : aussi les comptes
    src = lire('scripts', 'pages_seo.py')
    assert '<div class="panel venir" data-uid="{e(m[\'uid\'])}" data-cible="{e(cible)}">' in src
    assert "image=S.images.get((L, m['uid'])), script=VENIR_PLUS_JS)" in src
    with open('/tmp/_vp.js', 'w', encoding='utf-8') as f:
        f.write(js)
    r = subprocess.run(['node', '--check', '/tmp/_vp.js'], capture_output=True)
    assert r.returncode == 0, r.stderr


def test_retour_au_site_dans_les_jeux():
    for f in ('jeux.html', 'plus-ou-moins.html', 'algo-smash.html'):
        h = lire('algo', f)
        assert '<a class="btn" href="/" id="b-site">← Pronostics</a>' in h and "'← Predictions'" in h, f
