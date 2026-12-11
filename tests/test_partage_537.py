"""537 : image de partage par match (jamais de % pour un match à venir) et bouton « Partager »."""
import os
import sys
import tempfile

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import images_partage as IP  # noqa: E402
import pages_seo as PS  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_carte_png_1200x630_et_identique_a_l_identique():
    if not IP.disponible():
        return
    from PIL import Image
    d = tempfile.mkdtemp()
    a = IP.carte(os.path.join(d, 'a.png'), R, 'A B', 'C D', 'Tournoi · 1 janvier 2027', 'fr', 0.64, 'away')
    b = IP.carte(os.path.join(d, 'b.png'), R, 'A B', 'C D', 'Tournoi · 1 janvier 2027', 'fr', 0.64, 'away')
    assert Image.open(a).size == (1200, 630)
    assert open(a, 'rb').read() == open(b, 'rb').read()          # même entrée, même image : rien de renvoyé à R2
    assert os.path.getsize(a) < 40000


def test_a_venir_jamais_de_pourcentage():
    t = lire('scripts/pages_seo.py')
    assert "p_home=p_annonce(m) if fini else None" in t
    assert "(m, False) for m in S.a_venir" in t


def test_pages_avec_image_et_bouton():
    t = lire('scripts/pages_seo.py')
    assert 'content="{SITE}{e(image or \'/partage.png\')}"' in t and 'summary_large_image' in t
    assert t.count('{bouton_partage(L)}') == 15            # + tranches des favoris (881) ; + la page Grand Chelem (540) ; + face-à-face (550) ; + tableaux simulés (639) ; + du jour, justesse (642) ; + bilan de la saison (729) ; + actus (742) ; + alternative (862) ; + résultats (863) ; + classement de l'algo (868) ; + records (869) and '{PARTAGE_JS}' in t
    assert "image=S.images.get((L, m['uid']))" in t
    assert 'scripts/images_partage.py' in lire('.github/workflows/pages.yml')


def test_bouton_partager_de_la_fiche():
    i = lire('algo/index.html')
    assert 'id="b-partager"' in i and 'function partagerMatch(m, b)' in i and "stat('partage')" in i
    assert "['ATP', 'WTA', 'CH'].includes(m.circuit)" in i
    v = lire('workers/algo/ventes.js')
    assert "'partage', 'page_grand-chelem', 'page_actu', 'suivre', 'suivre_ok', 'recherche'" in v   # 546 ; 549 ; 742
    w = lire('workers/algo/worker.js')
    assert 'export const PARTAGE_IMG' in w and "if (carte) return publique(req, '/partage.png', env);" in w
