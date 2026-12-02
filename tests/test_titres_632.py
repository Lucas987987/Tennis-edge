"""632 (Lucas, 02/12/2026, Search Console) : les recherches sont « X vs Y prediction » / « pronostic X Y » ; le titre
d'une page de match garde ce mot après le match (même adresse avant et après)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import pages_seo as PS  # noqa: E402


def test_titres_avant_et_apres():
    assert PS.T['fr']['titre_match'].startswith('Pronostic {h} – {a} : résultat')
    assert PS.T['en']['titre_match'].startswith('{h} vs {a} prediction and result')
    assert PS.T['fr']['venir']['titre'].startswith('Pronostic {h} – {a}') and PS.T['en']['venir']['titre'].startswith('{h} vs {a} prediction')
    for L in ('fr', 'en'):
        assert len(PS.T[L]['titre_match'].format(h='Jannik Sinner', a='Carlos Alcaraz', t='ATP Finals', y='2026')) < 110
