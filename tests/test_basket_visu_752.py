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
    assert "'/basket': 'basket.html'" in w and "'/basket.json': 'basket_plus.json'" in w     # 942     # 761 : lancé
    assert "'/basket.json': 'basket_libre.json'" in w and "chemin === '/basket.json' && !admin" not in w
    assert P.CLE_R2 == 'site/algo/basket.json' and P.CLE_LIBRE == 'site/algo/basket_libre.json'
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert 'noindex' not in h and "fetch('/basket.json'" in h and 'code === 503' in h
    s = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert 'odds' not in s.lower() and 'pinnacle' not in s.lower()
    y = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    assert 'basket/previsions.py' in y and 'secrets.R2_ACCESS_KEY_ID' in y


def test_refonte_757():
    import numpy as np
    assert P.debut_utc(dt.date(2026, 12, 10), '20:45') == '2026-12-10T19:45Z'          # heure de Paris → UTC (hiver)
    assert P.debut_utc(dt.date(2026, 5, 10), '20:45') == '2026-05-10T18:45Z'           # été
    regle = {s: {'retenu': s == 'minutes', 'fourchettes': [[0, 100, -5, 5]]} for s in P.EJ.NOMS}
    t = np.arange(P.EJ.NS, dtype=float)
    st = P.stats_ligne(regle, {'temoin': t, 'minutes': 25.0}, [t, t + 2])
    assert st['minutes'] == [25.0, 20.0, 30.0, 1] and st['points'][3] == 0 and st['points'][0] == 1.0
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    for x in ('data-f="${k}"', "['live', tx('● En direct', '● Live')]", 'class="nav-bas"', 'id="theme"', "localStorage.setItem('te_theme'", 'function vueJoueur()', 'function vueClassement()'):
        assert x in h, x
