# 1254 : la vidéo hebdomadaire « Ceux qui font mentir l'algo » et la page /es/clasificaciones-atp-wta
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'scripts'))


def test_video_legende_et_workflow():
    sys.argv = ['x']
    import video_ecarts_nba as V
    t = V.legende({'haut': ('Dallas Mavericks', (20, 13.8, 30), 6.2), 'bas': ('LA Clippers', (6, 13.9, 30), -7.9)})
    assert 'Dallas Mavericks : 20 victoires alors que l\'algo en attendait 13,8 (+6,2).' in t and '(−7,9)' in t
    assert 'recalculés avec les seules données connues avant chaque match' in t and 'NBA en rodage' in t
    w = (RACINE / '.github' / 'workflows' / 'basket_video_ecarts.yml').read_text(encoding='utf-8')
    assert 'secrets.TELEGRAM_SITE_CHAT_ID || secrets.TELEGRAM_CHAT_ID' in w and "cron: '37 8 * * 1'" in w
    assert 'python scripts/video_ecarts_nba.py .' in w


def test_page_clasificaciones():
    import pages_seo as PS
    import pages_es as PES
    PS.CLASSEMENTS_OFF[0] = {'jour': '2026-12-31', 'ATP': [(1, 'Jannik Sinner', 10000)], 'WTA': []}
    PS.charger_points_defendre({'jour': '2026-12-31', 'fenetre_j': 35, 'joueurs': {'jannik sinner': [['2026-02-01', 'Australian Open', 'SF', 800]]}})
    h = PES.clasificaciones(PS)
    assert '<h1>Rankings ATP y WTA</h1>' in h and 'Jannik Sinner' in h and '<td title="Australian Open (semifinal)">800</td>' in h
    assert 'Por defender' in h and '/es/clasificaciones-atp-wta' in PES.CHEMINS
    assert "INDEX_SEO['/es/clasificaciones-atp-wta']" in (RACINE / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    PS.CLASSEMENTS_OFF[0] = None
    PS.PTS_DEF[0] = None
