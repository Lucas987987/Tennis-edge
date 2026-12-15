"""1030 (Lucas, 15/12/2026) — « Comment ça marche » suit le thème du site (clair par défaut, comme l'accueil), et l'Elo
est dit progressif, avec plus de repères (50 à 800 points, courbe 1 / (1 + 10^(−écart/400)))."""
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]
M = (R / 'algo' / 'methode.html').read_text(encoding='utf-8')


def test_theme_du_site():
    assert 'localStorage.getItem("te_theme")||"light"' in M and 'html[data-theme="light"]{--wv:30,20,80;' in M
    assert 'rgba(255,255,255,' not in M                       # tout passe par --wv


def test_elo_progressif_et_reperes_justes():
    assert 'C’est progressif : chaque point d’écart compte' in M and 'It is gradual: every point of gap counts' in M
    for d, pc in ((50, 57), (150, 70), (300, 85)):
        assert round(100 / (1 + 10 ** (-d / 400))) == pc
        assert re.search(rf"\['{d} points[^']*', '{pc} %'\]", M), d


def test_autres_pages_suivent_le_theme():
    for n in ('top.html', 'algo_joueurs.html'):   # 1032 : jeux supprimés
        h = (R / 'algo' / n).read_text(encoding='utf-8')
        assert 'localStorage.getItem("te_theme")||"light"' in h and 'html[data-theme="light"]{--wv:30,20,80;' in h, n
        styles = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', h, re.S))
        assert 'rgba(255,255,255,' not in styles, n                # les images à partager (dessinées en JS) restent sombres
