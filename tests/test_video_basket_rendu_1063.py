"""1063 (17/12/2026, Lucas : « pour la vidéo basket, le même niveau de rendu que la nouvelle vidéo foot ») :
le nouveau rendu de « L'algo rejoue le match » au basket (basket/video_basket.py, basket/film_basket.py,
basket/video_scene.html), l'accroche de la première seconde, la version 4:5 pour X, les sons synthétisés.

Règles vérifiées : le match type ne change pas (scores, quart-temps, marqueurs) ; le montage suit sa règle (ouverture,
temps forts, série, fin du match avec ralenti) ; le tableau reste cohérent (chaque possession passe au tableau, dans
l'ordre ; à chaque fin de quart-temps il montre le score du match type) ; l'accroche suit sa règle (≤ 45 caractères,
déterministe, aucun mot de pari) ; l'écran de fin garde les mêmes chiffres ; deux formats ; aucun son téléchargé.
Pas de réseau, aucun rendu (ni navigateur ni ffmpeg), rien n'est écrit dans le dépôt."""
import datetime as dt
import math
import os
import re
import sys

import numpy as np
import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('basket', 'scripts'):
    sys.path.insert(0, os.path.join(RACINE, d))
import film_basket as FB  # noqa: E402
import textes_x_video as TX  # noqa: E402
import video_basket as V  # noqa: E402
import youtube_basket as Y  # noqa: E402

SCENE = open(os.path.join(RACINE, 'basket', 'video_scene.html'), encoding='utf-8').read()
SRC = open(os.path.join(RACINE, 'basket', 'video_basket.py'), encoding='utf-8').read()
SRC_F = open(os.path.join(RACINE, 'basket', 'film_basket.py'), encoding='utf-8').read()
WF = open(os.path.join(RACINE, '.github', 'workflows', 'basket_video.yml'), encoding='utf-8').read()
NB = '\u00a0'


def joueur(nom, t3, t2, lf):
    return {'nom': nom, 's': {'t3_reussis': [t3, 0, 0, 0], 't2_reussis': [t2, 0, 0, 0], 'lf_reussis': [lf, 0, 0, 0],
                              'points': [3 * t3 + 2 * t2 + lf, 0, 0, 0], 't3_tentes': [t3 * 2.7, 0, 0, 0], 't2_tentes': [t2 * 1.9, 0, 0, 0]}}


def match(p=44.5, sd=85.0, se=87.0, comp='E', mid='E2026_142', dom='ANADOLU EFES ISTANBUL', ext='VALENCIA BASKET'):
    return {'id': mid, 'comp': comp, 'statut': 'a_venir', 'debut': '2026-12-18T17:30Z', 'p_dom': p, 'score_dom': sd, 'score_ext': se,
            'offert': True, 'dom': {'code': 'IST', 'nom': dom}, 'ext': {'code': 'PAM', 'nom': ext},
            'joueurs': {'dom': [joueur('PAYNE, CAMERON', 1.8, 3.0, 2.2), joueur('STRAZEL, MATTHEW', 1.2, 3.1, 2.1),
                                joueur('LARKIN, SHANE', 2.0, 2.0, 2.5), joueur('PONITKA, MATEUSZ', 0.8, 2.4, 1.5),
                                joueur('CORDINIER, ISAIA', 0.9, 1.8, 1.0)],
                        'ext': [joueur('SHORTS, TJ', 1.0, 5.0, 3.4), joueur('BROOKS, ARMONI', 2.8, 1.5, 3.0),
                                joueur('MONTERO, JEAN', 1.5, 2.0, 1.8), joueur('COSTELLO, MATT', 0.4, 3.2, 1.6),
                                joueur('REUVERS, NATE', 0.7, 2.6, 1.2)]}}


@pytest.fixture(scope='module')
def S():
    return V.scenario(match(), 'fr', n_sim=4000)


def score_a(S, t):
    s = [0, 0]
    for x in S['ev']:
        if x['t'] <= t:
            s = x['s']
    return s


# ------------------------------------------------------------------------------------------------- le match type intact
def test_le_match_type_ne_change_pas(S):
    mt = V.match_type(match(), 4000)
    assert [x['pts'] for x in S['ev'] if x['e'] == 0] == mt['dom'] and [x['pts'] for x in S['ev'] if x['e'] == 1] == mt['ext']
    assert S['final'] == [sum(mt['dom']), sum(mt['ext'])] and S['final'][1] > S['final'][0]     # le favori (Valence) gagne
    sans = V.scenario(match(), 'fr', n_sim=4000, film_on=False)
    for a, b in zip(S['ev'], sans['ev']):
        assert (a['pts'], a['type'], a['qui'], a['s'], a['p'], a['g']) == (b['pts'], b['type'], b['qui'], b['s'], b['p'], b['g'])
    assert S['quarts'][3] == S['final'] and S['p_dom'] == 44.5 and S['score_attendu'] == [85, 87]


def test_meme_film_a_chaque_lancement(S):
    S2 = V.scenario(match(), 'fr', n_sim=4000)
    assert S2['film'] == S['film'] and S2['sons'] == S['sons'] and S2['accroche'] == S['accroche']


# ------------------------------------------------------------------------------------------------- le montage
def test_regle_du_montage(S):
    ev, X = S['ev'], S['extraits']
    assert X[0]['role'] == 'ouverture' and X[-1]['role'] == 'fin'
    premier = next(i for i, x in enumerate(ev) if x['pts'] > 0)
    assert premier in X[0]['ev']
    assert X[-1]['ev'] == [len(ev) - 3, len(ev) - 2, len(ev) - 1]                       # les trois dernières possessions
    der = [i for i in X[-1]['ev'] if ev[i]['pts'] > 0]
    assert der and [r[2] for r in S['ralentis']][-1] == der[-1]                         # le dernier panier au ralenti
    debuts = [x['ev'][0] for x in X]
    assert debuts == sorted(debuts) and all(a['t1'] <= b['t0'] for a, b in zip(X, X[1:]))
    for x in X:                                                                          # une possession jouée change le tableau pendant son extrait
        for i in x['ev']:
            assert x['t0'] < ev[i]['t'] <= x['t1']


def test_le_tableau_reste_coherent(S):
    T = [x['t'] for x in S['ev']]
    assert T == sorted(T) and T[0] >= S['intro'] and T[-1] <= S['fin_jeu']
    segs = S['segs']
    assert segs[0][0] == S['intro'] and all(abs(a[1] - b[0]) < 2e-3 for a, b in zip(segs, segs[1:]))
    assert all(a[2] <= a[3] + 1e-9 for a in segs) and all(a[3] <= b[2] + 1e-6 for a, b in zip(segs, segs[1:]))   # le chrono ne recule jamais
    assert abs(segs[-1][3] - S['G']) < 1e-6
    for t0, d, i in S['pauses']:                                                         # FIN DU 1er QT, MI-TEMPS, FIN DU 3e QT
        assert score_a(S, t0 + d / 2) == S['quarts'][i]
        assert any(abs(a[0] - t0) < 1e-3 and a[2] == a[3] == (i + 1) * S['periode'] for a in segs)
    assert [p[2] for p in S['pauses']] == [0, 1, 2]
    assert score_a(S, S['fin_jeu'] + 0.01) == S['final']
    # une possession passée au tableau pendant un volet : son chrono est dans le volet
    for x in S['ev']:
        seg = next(a for a in segs if a[0] - 1e-6 <= x['t'] <= a[1] + 1e-6)
        assert seg[2] - 1e-6 <= x['g'] <= seg[3] + 1e-6 or seg[2] == seg[3]


def test_duree_et_formats(S):
    assert 28 <= S['duree'] <= 36 and S['intro'] == FB.INTRO
    assert V.FORMATS == {'vertical': (1080, 1920), 'x': (1080, 1350)}
    n = int(math.ceil(S['duree'] * V.IPS))
    F = S['film']
    assert len(F['j']) == len(F['b']) == len(F['cam']) == len(F['sig']) == len(F['rate']) == n
    assert all(len(j) == 20 for j in F['j']) and all(0.5 <= c[2] <= 2.6 for c in F['cam'])


@pytest.mark.parametrize('p,comp,mid', [(44.5, 'E', 'E2026_142'), (82.1, 'E', 'E2026_910'), (10.1, 'U', 'U2026_7'), (61.0, 'N', 'N2026_401937107')])
def test_le_ballon_entre_dans_le_cercle(p, comp, mid):
    S = V.scenario(match(p=p, comp=comp, mid=mid, sd=112 if comp == 'N' else 85, se=108 if comp == 'N' else 83), 'fr', n_sim=3000)
    F, ecarts = S['film'], 0
    for x in S['extraits']:
        for i in x['ev']:
            v = S['ev'][i]
            if v['pts']:
                b = F['b'][min(len(F['b']) - 1, round(v['t'] * V.IPS))]
                R = FB.RIMS[v['e']]
                if math.hypot(b[0] - R[0], b[1] - R[1]) > 0.45 or not (2.2 < b[2] < 3.5):
                    ecarts += 1
    assert ecarts == 0
    assert any(s[1] == 'filet' for s in S['sons']) and any(s[1] == 'rebond' for s in S['sons'])


def test_la_serie_a_son_ralenti():
    S = V.scenario(match(p=82.1, mid='E2026_910'), 'fr', n_sim=2000)
    for x in S['extraits']:
        if x['serie']:
            assert x['serie']['pts'] >= 8 and x['ev'] == [x['serie']['fin']]
            assert x['serie']['fin'] in [r[2] for r in S['ralentis']]


# ------------------------------------------------------------------------------------------------- l'accroche
def test_regle_de_l_accroche():
    assert V.accroche(match(p=80.0), 'fr') == f'Qui peut arrêter Anadolu Efes{NB}?'
    assert V.accroche(match(p=25.0), 'fr') == f'Qui peut arrêter Valence{NB}?'
    assert V.accroche(match(p=62.4), 'fr') == f'62{NB}% pour Anadolu Efes{NB}: ça tient{NB}?'
    assert V.accroche(match(p=44.5), 'fr') == f'Anadolu Efes ou Valence{NB}: qui craque{NB}?'
    assert V.accroche(match(p=80.0), 'en') == 'Can anyone stop Anadolu Efes?'
    assert V.accroche(match(p=35.5), 'en') == '65% for Valencia: will it hold?'
    long_ = match(p=55.0, dom='PARTIZAN MOZZART BET BELGRADE', ext='ZALGIRIS KAUNAS')
    a = V.accroche(long_, 'fr', ['Partizan Belgrade Mozzart', 'Zalgiris Kaunas Arena'])
    assert a == f'Qui craque dans le dernier quart{NB}?'                  # trop long avec les noms : le repli
    assert V.pct_affiche(55.5) == 56 and V.pct_affiche(44.5) == 45 and V.pct_affiche(70.49) == 70


def test_accroche_courte_deterministe_et_propre():
    for p in (5, 30, 41.9, 50, 50.1, 57.9, 58, 69.9, 70, 95):
        for lang in ('fr', 'en'):
            a = V.accroche(match(p=float(p)), lang)
            assert a and len(a) <= V.ACCROCHE_MAX and a == V.accroche(match(p=float(p)), lang)
            assert not V.MOTS_INTERDITS.search(a) and not re.search(r'[€$£]|\b(odds|cote|value)\b', a, re.I)
            assert a.endswith('?')
    S = V.scenario(match(p=62.4), 'fr', n_sim=1500, film_on=False)
    assert S['accroche'] == V.accroche(match(p=62.4), 'fr') and S['accroche'] in V.textes(S)


def test_accroche_dans_le_brouillon_x_et_le_titre():
    acc = f'Anadolu Efes ou Valence{NB}: qui craque{NB}?'
    post, rep = TX.textes_basket('E2026_142', 'Anadolu Efes – Valence', 'EuroLeague', acc)
    assert post.split('\n')[0] == acc and len(post) <= 280 and not re.search(r'https?://', post)
    assert rep.endswith('/basket/match/e2026-142?source=x')
    assert TX.textes_basket('E2026_142', 'A – B', 'EuroLeague')[0].startswith('🏀 A – B')          # sans accroche : comme avant
    assert TX.textes_basket('E2026_142', 'A – B', 'EuroLeague', 'Une co' + 'te folle ?')[0].startswith('🏀')   # mot interdit : ignorée
    p, _ = TX.textes_basket('E2026_142', 'A' * 118 + ' – ' + 'B' * 30, 'EuroLeague', acc)     # trop long : la compétition saute d'abord
    assert len(p) <= 280 and p.startswith(acc) and 'EuroLeague' not in p
    p, _ = TX.textes_basket('E2026_142', 'A' * 130 + ' – ' + 'B' * 40, 'EuroLeague', acc)     # encore trop long : l'accroche aussi
    assert len(p) <= 280 and p.startswith('🏀')
    assert Y.titre('Anadolu Efes – Valence', acc) == f'{acc} · Anadolu Efes – Valence 🏀 #Shorts'
    assert len(Y.titre('A' * 70 + ' – ' + 'B' * 10, acc)) <= 100
    assert Y.titre('Anadolu Efes – Valence') == "Anadolu Efes – Valence : l'algo rejoue le match 🏀 #Shorts"
    assert Y.metadonnees('E2026_142', 'A – B', 'EuroLeague', acc)['snippet']['title'].startswith(acc)


# ------------------------------------------------------------------------------------------------- l'écran de fin, la scène
def test_ecran_de_fin_memes_chiffres(S):
    assert S['fav'] == 1 and S['pct_fav'] == 56                           # 44,5 % pour le domicile : Valence 55,5 → 56 %
    carte = SCENE[SCENE.index('function carte(u)'):SCENE.index('function dessine(t)')]
    assert '${pf} %' in carte and 'S.pct_fav' in carte                     # le % publié, tel quel
    assert 'lerp(50' not in carte and 'Math.round(lerp' not in carte       # aucun compteur qui montre de faux nombres
    for k in ('S.txt.match_type', 'S.txt.avant', 'S.txt.attendu', 'S.score_attendu', 'S.txt.suivre', 'S.top', 'S.txt.rodage',
              'S.txt.publie', 'gamesetalgo.com/basket'):
        assert k in carte, k
    assert S['txt']['fin_qt'] == ['FIN DU 1er QT', 'MI-TEMPS', 'FIN DU 3e QT'] and S['txt']['termine'] == 'TERMINÉ'


def test_scene_autonome_et_sans_marque():
    visibles = re.sub(r'<!--.*?-->', '', SCENE, flags=re.S)
    assert 'window.charger' in SCENE and 'window.image' in SCENE and 'Math.random' not in SCENE
    assert not re.search(r'https?://', visibles) and '<img' not in visibles
    assert re.findall(r'url\(([^)]*)\)', visibles) == ['../algo/polices/${n}.woff2']                # seulement les polices locales
    assert not V.MOTS_INTERDITS.search(visibles)
    assert 'S.taille' in SCENE and 'function dessineJ' in SCENE and "S.mode === 'joueur'" in SCENE   # 4:5 ; carte joueur intacte
    for k in ('function faireMonde', 'function dessinerJoueur', 'function anneau', 'function filetDe', 'function tableau',
              'function bandeau', 'function volet', 'function ralentiDeco', 'S.accroche'):
        assert k in SCENE, k


def test_aucun_mot_interdit(S):
    for t in V.textes(S) + V.textes(V.scenario(match(), 'en', n_sim=1500, film_on=False)):
        assert not V.MOTS_INTERDITS.search(t), t


# ------------------------------------------------------------------------------------------------- le son
def test_sons_synthetises(S):
    a = V.bande_son(S)
    assert a.shape == (int(S['duree'] * V.SR) + V.SR // 2, 2) and np.isfinite(a).all() and float(np.abs(a).max()) <= 0.951
    genres = {s[1] for s in S['sons']}
    assert {'rebond', 'filet', 'passe'} <= genres
    assert any(s[4] for s in S['sons'])                                    # au ralenti, les sons du geste reviennent
    for src in (SRC, SRC_F):                                               # aucun fichier son lu ni téléchargé
        assert not re.search(r'\.(mp3|ogg|flac|m4a)\b', src) and 'urlopen' not in src and 'requests' not in src
    assert SRC.count('wave.open(') == 1


# ------------------------------------------------------------------------------------------------- les deux formats
def test_main_rend_les_deux_formats(tmp_path, monkeypatch):
    import json
    src = tmp_path / 'basket.json'
    src.write_text(json.dumps({'matchs': [match()]}), encoding='utf-8')
    (tmp_path / 'nba.json').write_text('{}', encoding='utf-8')
    rendus = []

    def faux_rendre(S_, sortie, apercu=None, son=True, nom=None, **_):
        f = tmp_path / f'{nom}.mp4'
        f.write_bytes(b'0')
        rendus.append((nom, tuple(S_['taille']), S_['format']))
        return str(f)
    monkeypatch.setattr(V, 'rendre', faux_rendre)
    monkeypatch.setattr(V, 'N_SIM', 1500)
    sortie_gh = tmp_path / 'gh.txt'
    assert V.main(['--source', str(src), '--nba', str(tmp_path / 'nba.json'), '--match', 'E2026_142', '--sortie', str(tmp_path),
                   '--sortie-github', str(sortie_gh)]) == 0
    assert rendus == [('basket_E2026_142_fr', (1080, 1920), 'vertical'), ('basket_E2026_142_fr_x', (1080, 1350), 'x')]
    o = dict(l.split('=', 1) for l in sortie_gh.read_text(encoding='utf-8').splitlines())
    assert o['fichier'].endswith('basket_E2026_142_fr.mp4') and o['fichier_x'].endswith('basket_E2026_142_fr_x.mp4')
    assert o['accroche'] == f'Anadolu Efes ou Valence{NB}: qui craque{NB}?' and o['id'] == 'E2026_142'
    rendus.clear()
    V.main(['--source', str(src), '--nba', str(tmp_path / 'nba.json'), '--match', 'E2026_142', '--sortie', str(tmp_path),
            '--format', 'x', '--sortie-github', ''])
    assert [r[0] for r in rendus] == ['basket_E2026_142_fr_x']


def test_rendu_rapide_et_compatible():
    assert "'-preset', 'veryfast'" in SRC and "S.get('taille')" in SRC
    import inspect
    sig = inspect.signature(V.rendre)                                      # la vidéo foot et le tableau simulé s'en servent
    assert list(sig.parameters)[:3] == ['S', 'sortie', 'apercu'] and {'page', 'son_fn', 'nom'} <= set(sig.parameters)
    assert hasattr(V, 'Sons') and V.SR == 48000 and callable(V.graine)
    assert 'import film_basket' not in SRC.split('def scenario(')[0]        # importé seulement pour le match (foot, tableau : inutile)


def test_workflow_1063():
    nom = re.search(r'^name:\s*(.+)$', WF, re.M).group(1)
    assert ': ' not in nom
    assert '/basket/film_basket.py' in WF and '/basket/video_scene.html' in WF
    assert 'ACCROCHE: ${{ steps.vid.outputs.accroche }}' in WF
    assert 'python basket/youtube_basket.py "videos/basket_${ID}_fr.mp4" "$ID" "$TITRE" "$COMP" "$ACCROCHE"' in WF
    assert 'python scripts/textes_x_video.py basket "${ID}" "${TITRE}" "${COMP}" "${ACCROCHE}"' in WF
    assert '"basket_${ID}_fr_x"' in WF and 'format X (4:5)' in WF
    assert 'upload-artifact' not in WF and 'schedule' not in WF and 'echo "${ACCROCHE' not in WF
    _ = dt
