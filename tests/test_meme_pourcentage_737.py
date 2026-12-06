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
