"""752 : visuel basket privé (matchs et joueurs), données au coffre R2, servies à l'administrateur seul."""
import datetime as dt
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import previsions as P  # noqa: E402


def test_calendrier():
    x = ('<schedule><item><gameday>16</gameday><round>RS</round><date>Dec 10, 2026</date><startime>20:45</startime>'
         '<hometeam>PARIS BASKETBALL</hometeam><homecode>PAR</homecode><awayteam>VIRTUS BOLOGNA</awayteam><awaycode>VIR</awaycode>'
         '<gamecode>E2026_151</gamecode><played>false</played></item></schedule>')
    L = P.lire_calendrier(x, 'E', 2026)
    assert L == [{'comp': 'E', 'saison': 2026, 'num': 151, 'date': dt.date(2026, 12, 10), 'heure': '20:45', 'dom': 'PAR',
                  'ext': 'VIR', 'nom_dom': 'PARIS BASKETBALL', 'nom_ext': 'VIRTUS BOLOGNA', 'tour': 'RS', 'joue': False}]
    assert P.lire_calendrier('pas du xml', 'E', 2026) == []


def test_fourchette():
    Q = [(0, 10, -2, 3), (10, 40, -5, 6)]
    assert P.fourchette(Q, 5) == (3, 8) and P.fourchette(Q, 1) == (0.0, 4)
    assert P.fourchette(Q, 1, negatif=True) == (-1, 4)


def test_prive():
    w = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert "'/basket': 'basket.html'" in w and "'/basket.json': 'basket_admin.json'" in w
    assert "if (chemin === '/basket.json' && !admin) return new Response('Page introuvable.'" in w
    assert P.CLE_R2 == 'site/algo/basket_admin.json'
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert 'noindex' in h and "fetch('/basket.json'" in h and 'code === 503' in h
    s = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert 'odds' not in s.lower() and 'pinnacle' not in s.lower()
    y = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    assert 'basket/previsions.py' in y and 'secrets.R2_ACCESS_KEY_ID' in y
