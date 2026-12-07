"""743 : un lien (logo YouTube) par rubrique vers la vidéo « L'algo expliqué », sans lecteur intégré."""
import pathlib, re, sys
R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))


def test_index_lien_calibration():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    sec = s[s.index('id="calib-h"'):s.index('id="calib"')]
    assert 'class="yt-ep" data-yt="1"' in sec and 'target="_blank"' in sec and 'rel="noopener"' in sec
    assert "const VIDEOS_YT = { 1: { fr: 'nAXRxEbmiHQ', en: 'iqAYRYipDvQ' }," in s
    assert 'rendLiensYT()' in s and "yt1:'1-min video: what does 70% mean?'" in s
    assert 'youtube-nocookie.com/embed/nAXRxEbmiHQ' not in s          # pas de lecteur : un simple lien


def test_methode_lien_fiables():
    s = (R / 'algo/methode.html').read_text(encoding='utf-8')
    assert "yt1_id: 'nAXRxEbmiHQ'" in s and "yt1_id: 'iqAYRYipDvQ'" in s
    i = s.index('<h3 id="fiables">')
    assert 'class="yt-ep"' in s[i:i + 600]


def test_accuracy_lien_par_langue():
    import pages_seo as P
    assert 'nAXRxEbmiHQ' in P.lien_yt(1, 'fr') and 'iqAYRYipDvQ' in P.lien_yt(1, 'en')
    assert '70 %' in P.lien_yt(1, 'fr') and 'what does 70% mean' in P.lien_yt(1, 'en')
    assert P.lien_yt(99, 'fr') == ''
    src = (R / 'scripts/pages_seo.py').read_text(encoding='utf-8')
    corps = src[src.index('def page_calibration'):src.index('def page_calibration') + 900]
    assert 'lien_yt(1, L)' in corps
    assert '.yt-ep{' in P.CSS


def test_episodes_2_a_4_744():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    for fr_, en_ in (('RuPFxvr6A6Y', 'zoBlnTOAnmY'), ('fwqHRzlp--w', 'EELYDsMZmts'), ('arHQdd3u1Xg', '0s5MyuJyeUM')):
        assert fr_ in s and en_ in s
    assert '${lienYT(2)}${feuilleMiroir(f, m)}' in s                    # #2 : feuille de match prévue (20 000 simulations)
    assert "<h3>${esc(fr?'Scénarios du match':'Match scenarios')}</h3>${lienYT(3)}" in s   # #3 : scénarios
    assert '${barreLive(m, r, fini, true)}${lienYT(4)}${corps}' in s     # #4 : le match en direct
    for k in ('yt2', 'yt3', 'yt4'):
        assert s.count(f"{k}:'") == 2                                    # FR et EN
    m = (R / 'algo/methode.html').read_text(encoding='utf-8')
    assert "yt2_id: 'RuPFxvr6A6Y'" in m and "yt2_id: 'zoBlnTOAnmY'" in m
