# 1253 : les points à défendre ICI, dans la fiche du match (vitrine.py → site.json → algo/index.html)
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'simulateur'))
import vitrine as V  # noqa: E402


def test_vitrine():
    d = {'joueurs': {'jannik sinner': [['2026-02-01', 'Australian Open', 'SF', 800]], 'aryna sabalenka': [['2026-01-11', 'Brisbane', 'W', 500]]}}
    L = [{'circuit': 'ATP', 'tournoi': 'Australian Open', 'home': 'Jannik Sinner', 'away': 'Inconnu'},
         {'circuit': 'WTA', 'tournoi': 'Adelaide', 'home': 'Aryna Sabalenka', 'away': 'X'},
         {'circuit': 'CH', 'tournoi': 'Australian Open', 'home': 'Jannik Sinner', 'away': 'X'}]
    V.ajouter_points_defendre(L, d)
    assert L[0]['points_defendre'] == [[800, 'SF', '2026'], None]
    assert 'points_defendre' not in L[1] and 'points_defendre' not in L[2]      # autre tournoi ; Challenger : rien


def test_page():
    s = (RACINE / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'function pointsDefendreTexte(m){' in s and "const pd_ = pointsDefendreTexte(m); if (pd_) L_.push(pd_);" in s
    assert s.count('pd_l:') == 2 and s.count('"pd_l":') == 1
