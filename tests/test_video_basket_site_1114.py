"""1114 : lien vers la vidéo qui explique le basket sur le site."""
import pathlib


def test_lien_video_basket_site():
    s = (pathlib.Path(__file__).resolve().parents[1] / 'algo/basket.html').read_text(encoding='utf-8')
    assert "const VIDEO_BASKET_SITE = 'bVnGvANupGA';" in s
    assert 'youtube.com/shorts/${VIDEO_BASKET_SITE}' in s
