"""851 : la carte joueur animée (basket/video_basket.py --joueur) et le bouton 🎬 du site (administrateur).

Règle : rien que des chiffres réels de la saison (moyennes, 10 derniers matchs, adresse au tir), un rang seulement dans
les 10 premiers, la fourchette du site pour le prochain match ; aucun mot interdit ; le bouton n'existe que pour
l'administrateur et passe par le worker (POST /video/basket)."""
import datetime as dt
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import video_basket as V  # noqa: E402

PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
SCENE = open(os.path.join(RACINE, 'basket', 'video_scene.html'), encoding='utf-8').read()
WF = open(os.path.join(RACINE, '.github', 'workflows', 'basket_video.yml'), encoding='utf-8').read()
STATS = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off', 'rebonds_def',
         'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation']


def ligne(date, adv, pts, reb=5.0, pas=2.0, ev=15.0):
    v = dict.fromkeys(STATS, 1.0)
    v.update(minutes=28.0, points=pts, t2_reussis=5.0, t2_tentes=8.0, t3_reussis=2.0, t3_tentes=5.0, lf_reussis=3.0, lf_tentes=4.0,
             rebonds=reb, passes=pas, evaluation=ev)
    return [date, adv, 'D', *[v[k] for k in STATS]]


def doc():
    J = {f'E:P{i}': {'nom': f'JOUEUR{i}, PRENOM', 'comp': 'E', 'equipe': 'ULK', 'equipe_nom': 'FENERBAHCE TARFIN ISTANBUL',
                     'jeux': [ligne(f'2026-11-{10 + k:02d}', 'MAD', 5.0 + i) for k in range(8)]} for i in range(12)}
    J['E:PX'] = {'nom': 'VEZENKOV, SASHA', 'comp': 'E', 'equipe': 'OLY', 'equipe_nom': 'OLYMPIACOS PIRAEUS', 'profil': 'leader offensif',
                 'jeux': [ligne(f'2026-11-{28 - k:02d}', a, p) for k, (a, p) in enumerate(zip(['ZAL', 'MAD', 'BAR', 'ULK', 'PAN', 'IST', 'ASV', 'PRS', 'MIL', 'TEL', 'RED', 'PAR'],
                                                                                         [21, 14, 37, 20, 27, 23, 16, 17, 25, 14, 30, 12]))]}
    m = {'id': 'E2026_150', 'comp': 'E', 'statut': 'a_venir', 'debut': '2026-12-18T19:15Z', 'dom': {'code': 'OLY', 'nom': 'OLYMPIACOS PIRAEUS'},
         'ext': {'code': 'ASV', 'nom': 'LDLC ASVEL VILLEURBANNE'}, 'p_dom': 80.0, 'score_dom': 90.0, 'score_ext': 80.0,
         'joueurs': {'dom': [{'id': 'E:PX', 'nom': 'VEZENKOV, SASHA', 's': {'points': [20.2, 10.0, 26.8, 0]}}], 'ext': []}}
    return {'stats': [{'cle': k} for k in STATS], 'joueurs': J, 'matchs': [m]}


def test_carte_joueur():
    S = V.scenario_joueur([doc(), {'joueurs': {}}], 'E:PX', 'fr', dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc))
    assert S['nom'] == 'Sasha Vezenkov' and S['equipe'] == 'Olympiacos' and S['profil'] == 'Leader offensif'
    assert S['moy']['points'] == round(sum([21, 14, 37, 20, 27, 23, 16, 17, 25, 14, 30, 12]) / 12, 1)
    assert S['rangs']['points'] == "1er de l'EuroLeague"                       # 21,3 de moyenne : devant les 12 autres
    assert [x[3] for x in S['der']] == [14, 25, 17, 16, 23, 27, 20, 37, 14, 21]
    assert S['der'][-1][1] == 'ZAL' and len(S['der']) == 10                   # du plus ancien au plus récent
    assert S['adresse'][1][1] == 40 and S['adresse'][2][1] == 75               # 2/5 à 3 points, 3/4 aux lancers
    assert S['prochain'] == {'adv': 'ASVEL', 'lieu': 'dom', 'quand': 'vendredi 18 décembre · 20h15', 'moy': 20.2, 'bas': 10.0, 'haut': 26.8,
                             'incertain': False}
    assert [p[0] for p in S['parts']] == ['intro', 'saison', 'der', 'adresse', 'prochain', 'fin'] and 17 <= S['duree'] <= 21
    for t in V.textes_joueur(S):
        assert not V.MOTS_INTERDITS.search(t), t


def test_carte_joueur_anglais_sans_match_a_venir():
    S = V.scenario_joueur([doc()], 'E:PX', 'en', dt.datetime(2026, 12, 25, tzinfo=dt.timezone.utc))
    assert S['prochain'] is None and S['profil'] == 'go-to scorer' and S['rangs']['points'] == '1st in the EuroLeague'
    assert [p[0] for p in S['parts']] == ['intro', 'saison', 'der', 'adresse', 'fin']
    assert V.scenario_joueur([doc()], 'E:INCONNU', 'fr') is None


def test_scene_et_son():
    assert "S.mode === 'joueur'" in SCENE and 'function dessineJ' in SCENE and 'Math.random' not in SCENE
    S = V.scenario_joueur([doc()], 'E:PX', 'fr', dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc))
    a = V.bande_son(S)
    assert a.shape[0] >= int(S['duree'] * V.SR) and float(abs(a).max()) <= 0.951


def test_bouton_video_admin():
    bloc = PAGE[PAGE.index('const VID = {'):PAGE.index('function pxBoutonsMatch(m) {')]
    assert "if (!ADMIN || !id) return '';" in bloc and "fetch('/video/basket'" in bloc and "credentials: 'same-origin'" in bloc
    assert "vidBouton('match', m.id)" in PAGE and "vidBouton('joueur', E.joueur)" in PAGE
    assert "langue: EN ? 'en' : 'fr'" in bloc


def test_workflow_joueur():
    assert 'joueur:' in WF and '--joueur "$JOUEUR"' in WF and '/algo/basket.html' in WF
    assert 'group: basket-video-${{ inputs.match }}${{ inputs.joueur }}-${{ inputs.langue }}' in WF
    assert not re.search(r'^name:.*: ', WF, re.M)
