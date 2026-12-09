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


def test_episodes_5_et_6_821():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert "5: { fr: '7ByJ6hgD6PU', en: 'hgun2y60WYU' }, 6: { fr: 'DFgUPgkkZHs', en: 'wIYbujbJ9AA' }" in s
    assert "fmt((R0||{}).matchs||0)))}</p>${lienYT(5)}" in s                 # #5 : bilan par niveau de fiabilité
    assert "${esc(t('sc_sous'))}</p>${lienYT(6)}" in s                       # #6 : les sceaux
    for k in ('yt5', 'yt6'):
        assert s.count(f"{k}:'") == 2                                    # FR et EN
    m = (R / 'algo/methode.html').read_text(encoding='utf-8')
    for x in ('7ByJ6hgD6PU', 'hgun2y60WYU', 'DFgUPgkkZHs', 'wIYbujbJ9AA'):
        assert x in m
    assert '${T.yt5_id ?' in m and '${T.yt6_id ?' in m


def test_episode_7_arena_823():
    a = (R / 'algo/arena.html').read_text(encoding='utf-8')
    assert 'id="l-yt"' in a and "'ywjfbhQ7sJQ':'yuh29tQXAto'" in a and '.yt-ep{' in a
    assert "7: { fr: 'ywjfbhQ7sJQ', en: 'yuh29tQXAto' }" in (R / 'algo/index.html').read_text(encoding='utf-8')


def test_episodes_8_9_824():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert "8: { fr: 'omabHI0GaqE', en: 'mlvVeFlJ79Y' }" in s and '${lienYT(8)}${qaRapides(Q)}' in s and s.count("yt8:'") == 2
    b = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert "const VIDEO_BASKET_EP9 = { fr: 'l8302rnvoxk', en: '92BuNv7tqUQ' };" in b and '${VIDEO_BASKET_EP9[L]}' in b and '.yt-ep{' in b


def test_episodes_10_a_12_825():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert "10: { fr: '-wB8BGfJWtM', en: 'BxowmfDtm_s' }, 11: { fr: 'nZGbrjWIi-w', en: 'k1x1-Uzeh3w' }, 12: { fr: 'rzUrRkmW_fY', en: 'bihHPWXyoGA' }" in s
    assert '${lienYT(11)}` }; });' in s and 'data-yt="12"' in s and s.count("yt12:'") == 2 and '"yt12":"Video: how to read the record"' in s
    b = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert "const VIDEO_BASKET_EP10 = { fr: '-wB8BGfJWtM', en: 'BxowmfDtm_s' };" in b and '${VIDEO_BASKET_EP10[L]}' in b


def test_episodes_13_14_828():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert "13: { fr: '4eGkWcmjV-M', en: 'F22offkQxps' }, 14: { fr: 'b1Y7-lzrRG8', en: 'I873r7u2yK0' }" in s
    assert "${pageMatch(m) ? lienYT(13) : ''}" in s and s.count("yt13:'") == 2
    p = (R / 'scripts/pages_seo.py').read_text(encoding='utf-8')
    assert "13: {'fr': '4eGkWcmjV-M', 'en': 'F22offkQxps'}, 14: {'fr': 'b1Y7-lzrRG8', 'en': 'I873r7u2yK0'}" in p
    assert '{lien_yt(13, L)}</div>' in p and p.count('{lien_yt(14, L)}') == 2
    import pages_seo as P
    for L in ('fr', 'en'):
        assert 'youtube.com/shorts/' in P.lien_yt(13, L) and 'youtube.com/shorts/' in P.lien_yt(14, L)
    assert 'pour les abonnés Plus.' not in P.T['fr']['cta_joueur'] if hasattr(P, 'T') else True
    assert "gratuit avec un compte ; le scénario complet est réservé à l'accès Plus." in p


def test_episode_15_basket_829():
    b = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert "const VIDEO_BASKET_EP15 = { fr: 'DETs4LzcH9k', en: 'z819I0owVmU' };" in b
    assert '${tete}${ytEp15()}${puceStats(compJ)}' in b and "Tap a player for his profile.</p>`) + ytEp15();" in b


def test_episode_16_tt_badminton_831():
    for f in ('tennis-de-table', 'badminton'):
        s = (R / f'algo/{f}.html').read_text(encoding='utf-8')
        assert 'id="yt16" href="https://youtube.com/shorts/SJnrkaimRDo"' in s and "(lang==='en'?'Gl797kFqZvM':'SJnrkaimRDo')" in s
        assert '.yt-ep{' in s


def test_episode_17_methode_832():
    s = (R / 'algo/methode.html').read_text(encoding='utf-8')
    assert "yt17_id: 'ZjD7qyhIejU'" in s and "yt17_id: '2MSz_S9zS6Q'" in s
    assert '<h3>${T.non_t}</h3>${T.yt17_id ?' in s
