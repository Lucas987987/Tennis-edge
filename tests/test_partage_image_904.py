"""904 (12/12/2026, Lucas : « 5 » — une image à partager) — Arena : l'image carrée de ma journée (mon score, celui de
l'algo, le verdict, la grille sans les choix, « Et toi, tu fais mieux ? », l'adresse de l'Arena), partagée par le
téléphone ou téléchargée. 903 : le widget et sa page d'intégration, reliés depuis le pied de page."""
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent
A = (R / 'algo/arena.html').read_text(encoding='utf-8')
I = (R / 'algo/index.html').read_text(encoding='utf-8')
V = (R / 'workers/algo/ventes.js').read_text(encoding='utf-8')
W = (R / 'workers/algo/widget.js').read_text(encoding='utf-8')
K = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')


def test_image_de_la_journee():
    assert 'id="b-jr-img"' in A and "stat('arena_image');imageJournee(A,d,tx,url);" in A
    assert "return A.bons>A.algo?'imgG':A.bons===A.algo?'imgE':'imgP';" in A
    assert A.count("imgQ:") == 2 and "'gamesetalgo.com/arena'" in A
    assert "navigator.canShare({files:[f]})" in A and "'arena_image'" in V
    bloc = A[A.index('// 12/12/2026 (paquet 904'):A.index('function rendRecu(){')]
    code = '\n'.join(l for l in bloc.splitlines() if not l.lstrip().startswith('//'))
    assert 'choix' not in code                                       # jamais les choix, seulement la grille


def test_widget_branche():
    assert "import { widget, WIDGET, INTEGRER } from './widget.js';" in K
    assert 'if (WIDGET.includes(chemin) || INTEGRER.includes(chemin)) return widget(req, chemin, env);' in K
    assert "frame-ancestors *" in W and "<script" not in W[W.index('export function pageWidget'):W.index('export function pageIntegrer')]
    assert '<a href="/integrer" data-t="lg_integrer" id="lien-integrer">' in I and '"lg_integrer":"Embed the algo on your site"' in I
    code = '\n'.join(l for l in W.splitlines() if not l.lstrip().startswith('//')).lower()
    for mot in ('cote', 'odds', 'marché', 'pari '):
        assert mot not in code, mot
