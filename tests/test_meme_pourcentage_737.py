"""737 : un seul % par match — celui du bilan de l'accueil (dernier pronostic avant le match, sinon le premier) —
partout : défaites des favoris, pages publiques, joueurs et l'algo. Et « battue » pour une joueuse."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('simulateur', 'scripts'):
    sys.path.insert(0, os.path.join(R, d))
import defaites_favoris as DF  # noqa: E402
import vitrine as V  # noqa: E402
import pages_seo as PS  # noqa: E402
import algo_joueurs as AJ  # noqa: E402
import post_x_tennis as PX  # noqa: E402


def _m(p_premier, p_dernier, circuit='WTA'):
    """Falei – Burel : 53 % au premier pronostic, 50,3 % au dernier, Burel gagne."""
    bloc = lambda p: {'combinaison': {'p_home': p, 'vainqueur_juste': p < .5}}
    return {'uid': 'x', 'debut': '2026-12-06T10:00', 'circuit': circuit, 'home': 'Aliona Falei', 'away': 'Clara Burel',
            'p_affiche': p_premier, 'premier': bloc(p_premier), 'dernier': bloc(p_dernier),
            'reel': {'gagnant': 'away', 'score': '6-7 7-6 4-6'}}


def test_meme_pourcentage_partout():
    m = _m(0.53, 0.503)
    p_bilan = V._juge(m)[0]
    assert p_bilan == 0.503
    assert DF.favori(m) == ('home', 0.503) and DF.bloc_juge(m) == ('dernier', 0.503)
    assert PS.p_annonce(m) == 0.503 and AJ.p_juge(m) == 0.503
    assert DF.avant_match(m, 'home', 0.503)['annonce_serre'] == {'p': 0.503}


def test_sans_dernier_le_premier_puis_ancien_champ():
    m = _m(0.53, 0.503); m.pop('dernier')
    assert DF.favori(m) == ('home', 0.53) and PS.p_annonce(m) == 0.53 and AJ.p_juge(m) == 0.53
    vieux = {'p_affiche': 0.61}
    assert DF.favori(vieux) == ('home', 0.61) and PS.p_annonce(vieux) == 0.61 and AJ.p_juge(vieux) == 0.61


def test_feminin():
    assert PS.feminin({'circuit': 'WTA'}) and not PS.feminin({'circuit': 'ATP'})
    J = [{'home': 'A', 'away': 'B', 'p_home': 0.8, 'gagnant': 'away', 'circuit': 'WTA'}]
    assert PX.plus_grosse_surprise(J) == 'Plus grosse surprise : A, annoncée à 80 %, battue par B ❌'
    J[0]['circuit'] = 'ATP'
    assert PX.plus_grosse_surprise(J) == 'Plus grosse surprise : A, annoncé à 80 %, battu par B ❌'
    s = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()
    assert "battu${fe?'e':''} par" in s and "m.circuit==='WTA')" in s


def test_apres_match_suit_le_bilan_738():
    """738 : la carte « Prévu contre arrivé » et le bilan de la semaine donnent le même % que la ligne du bilan."""
    m = _m(0.53, 0.503)
    apres = {'x': {'prevu': {'p_home': 0.61}, 'reel': {'gagnant': 'away'}, 'ecarts': {'p_vainqueur': 0.39, 'vainqueur_juste': False}}}
    V.aligner_apres_match(apres, {'matchs': [m]})
    assert apres['x']['ecarts'] == {'p_vainqueur': 0.497, 'vainqueur_juste': False} and apres['x']['prevu']['p_home'] == 0.503
    import json, tempfile, bilan_semaine as BS
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'Tennis_Edge_Lab', 'live'))
        json.dump({'matchs': [m]}, open(os.path.join(d, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), 'w'))
        B = [{'uid': 'x', 'prevu': {'p_home': 0.45}, 'reel': {'gagnant': 'away'}, 'ecarts': {'vainqueur_juste': True}}]
        BS.aligner(d, B)
        assert B[0]['prevu']['p_home'] == 0.503 and B[0]['ecarts']['vainqueur_juste'] is False


def test_arrondis_738():
    """738 : Arena, tennis de table, badminton, posts du site : le même arrondi que l'accueil (720)."""
    for f in ('arena', 'tennis-de-table', 'badminton'):
        s = open(os.path.join(R, 'algo', f + '.html'), encoding='utf-8').read()
        assert 'function r100(p)' in s and 'Math.round(p*100)' not in s
    s = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()
    assert "function pxPct(v){ return r100(v) + ' %'; }" in s
    assert 'Math.round(100*Math.min(p,1-p))' not in s and 'Math.round(100 * (X.pLead' not in s
    assert 'const d = r100(p) - r100(m.p_home);' in s


def test_favorite_738():
    s = open(os.path.join(R, 'scripts/pages_seo.py'), encoding='utf-8').read()
    assert s.count('surprise_f=') == 2 and 'favorite à {p}' in s
    s = open(os.path.join(R, 'algo/index.html'), encoding='utf-8').read()
    assert s.count("favori${m.circuit === 'WTA' ? 'te' : ''}") == 4
