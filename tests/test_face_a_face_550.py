"""550 : une page par face-à-face au tennis (« Sinner – Alcaraz ») : leurs matchs analysés, le % de l'algo et le verdict
de chacun ; le prochain match entre eux sans aucun % ; reliée depuis les pages match."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402
from test_pages_seo import _m  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def _doc():
    return {'matchs': [_m('2026-11-01_js_ca', '2026-11-01T10:00', 'Jannik Sinner', 'Carlos Alcaraz', 0.62),
                       _m('2026-11-08_ca_js', '2026-11-08T10:00', 'Carlos Alcaraz', 'Jannik Sinner', 0.55, g='home'),
                       _m('2026-11-15_js_ca', '2026-11-15T10:00', 'Jannik Sinner', 'Carlos Alcaraz', 0.58, g='away', score='4-6 4-6'),
                       _m('2026-11-16_js_dd', '2026-11-16T10:00', 'Jannik Sinner', 'Daniil D', 0.7)]}


def test_page_face_a_face(tmp_path):
    PS.construire(_doc(), str(tmp_path), maintenant='2026-11-24T12:00')
    s = 'carlos-alcaraz-vs-jannik-sinner'
    f = (tmp_path / 'face-a-face' / f'{s}.html').read_text(encoding='utf-8')
    en = (tmp_path / 'en' / 'face-a-face' / f'{s}.html').read_text(encoding='utf-8')
    assert '<h1>Carlos Alcaraz – Jannik Sinner : face-à-face</h1>' in f
    assert '3 matchs analysés par l\'algo · Carlos Alcaraz 2 – 1 Jannik Sinner' in f.replace('&#x27;', "'")
    assert 'L\'algo a trouvé le vainqueur de' in f.replace('&#x27;', "'") and 'pas un bilan' in f
    assert f.count('href="/match/2026-11-') == 3 and '62 %' in f
    assert '<h1>Carlos Alcaraz vs Jannik Sinner: head-to-head</h1>' in en
    assert not (tmp_path / 'face-a-face' / 'daniil-d-vs-jannik-sinner.html').exists()     # un seul match : pas de page
    m = (tmp_path / 'match' / '2026-11-15_js_ca.html').read_text(encoding='utf-8')
    assert f'href="/face-a-face/{s}"' in m
    assert f'href="/face-a-face/{s}"' in (tmp_path / 'face-a-face.html').read_text(encoding='utf-8')
    sm = (tmp_path / 'sitemap.xml').read_text(encoding='utf-8')
    assert f'<loc>https://gamesetalgo.com/en/face-a-face/{s}</loc>' in sm and '<loc>https://gamesetalgo.com/face-a-face</loc>' in sm
    for mot in ('cote', 'marché', 'Pinnacle', 'odds', '7.77'):
        assert mot not in f + en, mot


def test_prochain_match_sans_pourcentage(tmp_path):
    S = PS.Site(PS.matchs_publiables(_doc(), '2026-11-24T12:00'))
    S.a_venir = [{'uid': '2026-11-30_js_ca', 'home': 'Jannik Sinner', 'away': 'Carlos Alcaraz', 'tournoi': 'Finals',
                  'debut': '2026-11-30T19:00', 'circuit': 'ATP', 'surface': 'Hard'}]
    h = PS.page_face('carlos-alcaraz-vs-jannik-sinner', S, 'fr')
    bloc = h[h.index('Leur prochain match'):h.index('</div>', h.index('Leur prochain match'))]   # 618 : le bloc seul
    assert 'href="/match/2026-11-30_js_ca"' in bloc and not re.search(r'\d ?%', bloc.replace("Le % de l'algo", ''))


def test_worker_sert_les_pages():
    w = lire('workers/algo/worker.js')
    assert 'face-a-face\\/[a-z0-9-]{3,200}' in w
    assert "'page_face-a-face'" in lire('workers/algo/ventes.js')
