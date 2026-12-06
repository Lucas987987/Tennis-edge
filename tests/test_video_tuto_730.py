"""730 : la vidéo « Comment utiliser le site » sur l'accueil et sur « Comment ça marche »."""
import os, re
R = os.path.join(os.path.dirname(__file__), '..')
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()
ID, ID_EN = '3zk8tEEO6-A', 'n0DGvmrgyaQ'


def test_accueil():
    s = lire('algo/index.html')
    assert 'id="tuto"' in s and 'id="tuto-cadre"' in s and '/video_tuto.jpg' in s
    assert f"fr: '{ID}'" in s and f"en: '{ID_EN}'" in s and '/video_tuto_en.jpg' in s
    assert 'youtube-nocookie.com/embed/' in s and "strict-origin-when-cross-origin" in s
    assert "vd_titre:'Comment utiliser le site'" in s and "vd_titre:'How to use the site'" in s
    assert '"vd_titre":"How to use the site"' in s
    assert 'rendTuto();' in s
    assert '.tuto[hidden]' in s                      # display:flex écraserait l'attribut hidden


def test_methode():
    s = lire('algo/methode.html')
    assert f"vd_id: '{ID}'" in s and f"vd_id: '{ID_EN}'" in s and 'video_tuto_en.jpg' in s and 'video_tuto.jpg' in s
    assert 'youtube-nocookie.com/embed/' in s and 'strict-origin-when-cross-origin' in s
    assert 'Comment utiliser le site' in s


def test_csp_et_image():
    w = lire('workers/algo/worker.js')
    m = re.search(r"frame-src ([^;]+);", w)
    assert m and 'https://www.youtube-nocookie.com' in m.group(1) and 'https://challenges.cloudflare.com' in m.group(1)
    assert 'youtube.com ' not in m.group(1)          # seulement la version sans cookies
    for f in ('video_tuto.jpg', 'video_tuto_en.jpg'):
        assert os.path.getsize(os.path.join(R, 'algo', f)) < 60000


def test_aucun_mot_interdit():
    for p in ('algo/index.html', 'algo/methode.html'):
        s = lire(p)
        bloc = s[s.index('730'):s.index('730') + 1500]
        for mot in ('marché', 'cote', 'pari'):
            assert mot not in bloc.lower()


def test_images_servies_735():
    """735 : sans ces deux lignes, l'image ne sortait pas en ligne (le worker et Pages ne servent que des fichiers listés)."""
    w = lire('workers/algo/worker.js')
    assert "'/video_tuto.jpg': 'video_tuto.jpg'" in w and "'/video_tuto_en.jpg': 'video_tuto_en.jpg'" in w
    assert 'cp algo/video_tuto.jpg algo/video_tuto_en.jpg _site/algo/' in lire('.github/workflows/pages.yml')
