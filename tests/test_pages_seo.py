# -*- coding: utf-8 -*-
"""24/11/2026 (paquets 418-419) — une page par match terminé, par joueur, par tournoi et par semaine, en français et en anglais :
passé seulement, jamais de cote ni d'ITF."""
import json
import os
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as PS  # noqa: E402


def _m(uid, debut, h, a, p, g='home', circ='CH', score='6-4 6-3', reel=True):
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'tournoi': 'ATP Challenger Test', 'circuit': circ, 'surface': 'Clay',
            'premier': {'combinaison': {'p_home': p}}, 'reel': ({'gagnant': g, 'score': score, 'sets': '2-0'} if reel else {}),
            'pin_cotes': [7.77, 1.13]}


def test_pages_passe_seulement(tmp_path):
    doc = {'matchs': [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.7),
                      _m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Aaa Bbb', 'Eee Fff', 0.4, g='away', score='4-6 5-7'),
                      _m('2026-11-22_itf', '2026-11-22T10:00', 'Aaa Bbb', 'Ggg', 0.5, circ='ITF'),
                      _m('2026-11-23_pas_fini', '2026-11-23T10:00', 'Aaa Bbb', 'Hhh', 0.5, reel=False),
                      _m('2099-01-01_futur', '2099-01-01T10:00', 'Aaa Bbb', 'Iii', 0.6)]}
    nm, nj = PS.construire(doc, str(tmp_path), maintenant='2026-11-24T12:00')
    assert nm == 2 and nj == 1                                         # Aaa Bbb seul a 2 matchs
    assert sorted(os.listdir(tmp_path / 'match')) == ['2026-11-20_aa_bb.html', '2026-11-21_aa_cc.html']
    j = (tmp_path / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')
    assert '1 victoire – 1 défaite' in j and '4-6 5-7' in j
    assert PS.score_vu_par('6-4 3-6 7-6', False) == '4-6 6-3 6-7' and PS.score_vu_par('6-4', True) == '6-4'
    tout = re.sub(r'(?i)cote juste|fair odds', '', ''.join(p.read_text(encoding='utf-8') for p in tmp_path.rglob('*.html')))  # 845 : seule la cote juste de l'algo (« cote juste », « fair odds ») est permise
    for mot in ('cote', 'marché', 'Pinnacle', 'odds', '7.77', 'futur', 'pas_fini'):
        assert mot not in tout, mot
    # 862 : la page « alternative à TennisExplorer » parle de l'ITF (résultats, jamais de pronostic) ; aucune autre
    # 1049 (16/12/2026, Lucas : « ITF : résultats et calendrier, sans aucun % ») : l'ITF a désormais ses pages (/itf,
    # /resultats-itf, /itf/…), un lien en pied de page et un lien sous la liste des tournois ; toujours aucun MATCH ITF ailleurs
    sans_lien = lambda t: re.sub(r'<a href="(?:/en)?/itf">[^<]*</a>', '', t)  # noqa: E731
    assert 'ITF' not in ''.join(sans_lien(p.read_text(encoding='utf-8')) for p in tmp_path.rglob('*.html')
                                if p.name not in ('alternative-tennisexplorer.html', 'resultats-tennis.html', 'comparer.html', 'itf.html',
                                                  'resultats-itf.html', 'tournois.html') and 'itf' not in p.parts)
    for p in list(tmp_path.rglob('itf*.html')) + list(tmp_path.rglob('itf/**/*.html')) + list(tmp_path.rglob('resultats-itf.html')):
        corps = p.read_text(encoding='utf-8').split('</header>', 1)[1].split('<footer>', 1)[0]
        assert '%' not in corps and 'aucun pronostic ITF' in corps.replace('no ITF predictions', 'aucun pronostic ITF'), p   # 1049 : jamais de % sur une page ITF
    m = (tmp_path / 'match' / '2026-11-20_aa_bb.html').read_text(encoding='utf-8')
    assert '<link rel="canonical" href="https://gamesetalgo.com/match/2026-11-20_aa_bb">' in m
    assert '70 %' in m and 'Le favori de l\'algorithme a gagné' in m and 'href="/joueur/aaa-bbb"' in m
    sm = (tmp_path / 'sitemap.xml').read_text(encoding='utf-8')
    # 4 pages fixes (499 : + tennis de table) + 2 × (4 index + 2 matchs + 1 joueur + 1 tournoi + 1 semaine)
    # 540 : + 2 × la page de l'Open d'Australie 2027 (en ligne depuis le 12/11/2026)
    # 639 : + 2 × chaque tableau simulé déjà en ligne au 24/11/2026 (Doha, Dubaï : TABLEAU_AVANT jours avant)
    # 642 : + 2 × (pronostics du jour, justesse des %)
    # 1001 : + 2 × les 5 pages de l'Open d'Australie (cette nuit, réveil, Français, qualifications, mon tableau)
    # 1049 : + 2 × (ITF : les tournois de la semaine, les résultats du jour) — les jours ITF sans match restent hors plan
    # 1112 : + les adresses de l'appli ajoutées au plan (PS.APPLI_PLAN : l'anglais, /foot, /arena) — COMPORTEMENT VOULU CHANGÉ
    # 1234 : + 2 × (classements, calendrier : outils gratuits) ; 1247 : + 2 pages en espagnol (/es, /es/pronosticos-tenis-hoy)
    assert len(re.findall('<url>', sm)) == 6 + len(PS.APPLI_PLAN) + 2 * (4 + 2 + 1 + 1 + 1 + 1 + 2 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 1 + 5 + 2 + 2 + len(PS.tableaux_ouverts('2026-11-24'))) + 2 and '/match/2026-11-21_aa_cc' in sm and '/joueur/aaa-bbb' in sm   # 520 : + /badminton ; 679 : + /joueurs-algo ; 729 : + /bilan-saison ; 761 : + /basket ; 881 : + /tranches-favoris


def test_branche_dans_pages_et_le_worker():
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'python3 scripts/pages_seo.py . _site/algo' in y and 'scripts/pages_seo.py\n' in y
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert 'PAGES_SEO' in w and "['matchs', 'joueurs', 'tournois', 'bilans', 'face-a-face', 'tennis-predictions-today', 'accuracy', 'bilan-saison', 'actus', 'alternative-tennisexplorer', 'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris']" in w and 'tournoi' in w and "depuisR2(env, 'site/algo/sitemap.xml')" in w
    p = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'href="/matchs" data-t="lg_matchs"' in p and p.count('lg_joueurs') >= 3
    assert 'href="/tournois" data-t="lg_tournois"' in p and 'href="/bilans" data-t="lg_bilans"' in p


def test_tournoi_semaine_et_anglais(tmp_path):
    doc = {'matchs': [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.8, g='away', score='4-6 4-6'),
                      _m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Aaa Bbb', 'Eee Fff', 0.6),
                      _m('2026-11-27_aa_dd', '2026-11-27T10:00', 'Aaa Bbb', 'Ggg Hhh', 0.55)]}
    PS.construire(doc, str(tmp_path), maintenant='2026-11-28T12:00')
    assert sorted(os.listdir(tmp_path / 'bilan')) == ['2026-s47.html', '2026-s48.html']
    b = (tmp_path / 'bilan' / '2026-s47.html').read_text(encoding='utf-8')
    assert '1 vainqueurs trouvés sur 2 matchs' in b and 'Les plus grosses surprises' in b and 'Aaa Bbb' in b
    assert os.listdir(tmp_path / 'tournoi') == ['atp-challenger-test-2026.html']
    t = (tmp_path / 'tournoi' / 'atp-challenger-test-2026.html').read_text(encoding='utf-8')
    assert t.count('href="/match/') == 3
    en = (tmp_path / 'en' / 'match' / '2026-11-21_aa_cc.html').read_text(encoding='utf-8')
    assert '<html lang="en">' in en and 'hreflang="fr" href="https://gamesetalgo.com/match/2026-11-21_aa_cc"' in en
    assert 'href="/en/tournoi/atp-challenger-test-2026"' in en and 'href="/en/bilan/2026-s47"' in en
    fr = (tmp_path / 'match' / '2026-11-21_aa_cc.html').read_text(encoding='utf-8')
    assert 'hreflang="en" href="https://gamesetalgo.com/en/match/2026-11-21_aa_cc"' in fr
    tout = re.sub(r'(?i)cote juste|fair odds', '', ''.join(p.read_text(encoding='utf-8') for p in tmp_path.rglob('*.html')))  # 845 : seule la cote juste de l'algo (« cote juste », « fair odds ») est permise
    for mot in ('cote', 'marché', 'Pinnacle', 'odds', '7.77', 'calibr', 'value'):
        assert mot not in tout, mot
    # 868 (Lucas : « Très bonnes idées ») : l'Elo de l'algo a sa page (classement) et sa ligne dans le comparateur ;
    # aucune autre page n'en parle
    assert 'Elo' not in ''.join(p.read_text(encoding='utf-8') for p in tmp_path.rglob('*.html')
                                if p.name not in ('classement-algo.html', 'comparer.html'))


def test_437_page_pour_chaque_joueur_et_index_nom_adresse(tmp_path):
    """Paquet 437 : un joueur d'un seul match a sa page (cliquable depuis la fiche), hors des moteurs de recherche."""
    doc = {'matchs': [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.7),
                      _m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Aaa Bbb', 'Eee Fff', 0.4, g='away', score='4-6 5-7')]}
    PS.construire(doc, str(tmp_path), maintenant='2026-11-24T12:00')
    J = json.loads((tmp_path / 'joueurs_pages.json').read_text(encoding='utf-8'))
    assert J == {'Aaa Bbb': 'aaa-bbb', 'Ccc Ddd': 'ccc-ddd', 'Eee Fff': 'eee-fff'}
    mince = (tmp_path / 'joueur' / 'ccc-ddd.html').read_text(encoding='utf-8')
    assert '<meta name="robots" content="noindex, follow">' in mince
    assert 'noindex' not in (tmp_path / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')
    sm = (tmp_path / 'sitemap.xml').read_text(encoding='utf-8')
    assert '/joueur/aaa-bbb' in sm and '/joueur/ccc-ddd' not in sm
    assert '/joueur/ccc-ddd' not in (tmp_path / 'joueurs.html').read_text(encoding='utf-8')
    assert (tmp_path / 'en' / 'joueur' / 'ccc-ddd.html').exists()


def test_437_fiche_relie_les_joueurs():
    P = (pathlib.Path(__file__).resolve().parent.parent / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert '<span class="nm" data-joueur="${esc(m.home)}">' in P and '<span class="nm" data-joueur="${esc(m.away)}">' in P
    assert "lierJoueurs(zone);" in P and "lireJson('joueurs_pages.json')" in P
    assert "/joueur/${encodeURIComponent(s)}" in P
    W = (pathlib.Path(__file__).resolve().parent.parent / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'/joueurs_pages.json': 'joueurs_pages.json'" in W


def test_445_pages_des_matchs_a_venir(tmp_path):
    """Paquet 445 : une page par match à venir, sans rien de réservé (ni %, ni scénario, ni fiabilité du match)."""
    passes = [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.7),
              _m('2026-11-21_aa_cc', '2026-11-21T10:00', 'Aaa Bbb', 'Eee Fff', 0.4, g='away', score='4-6 5-7')]
    venir = {'uid': '2026-11-26_aa_cc', 'debut': '2026-11-26T12:00', 'home': 'Aaa Bbb', 'away': 'Ccc Ddd', 'tournoi': 'ATP Challenger Test',
             'circuit': 'CH', 'surface': 'Clay', 'meilleur_des': 3, 'p_home': 0.8123, 'fiabilite': {'note': 77},
             'simulation': {'scenario': {'score': '6-1 6-1'}}, 'cotes_justes': [1.23, 5.32]}
    itf = dict(venir, uid='2026-11-26_itf_x', circuit='ITF')
    PS.construire({'matchs': passes}, str(tmp_path), maintenant='2026-11-24T12:00', bilans={}, donnees={'matchs': [venir, itf]})
    h = (tmp_path / 'match' / '2026-11-26_aa_cc.html').read_text(encoding='utf-8')
    assert 'Pronostic Aaa Bbb – Ccc Ddd' in h and 'Voir le scénario complet' in h and '#match=2026-11-26_aa_cc' in h
    # 697 (Lucas : « que les personnes créent des comptes pour avoir les % ») : le panneau du pronostic est verrouillé,
    # rempli par la page pour un compte confirmé ; jamais le % dans le HTML
    corps = h.split('<body>')[1]
    assert "Le pronostic de l'algo" in corps and 'gratuit avec un compte' in corps and 'compte=inscription' in corps
    assert '81 %' not in h and '81%' not in h
    for fuite in ('0.8123', '0.81', '77', '6-1 6-1', '1.23', '5.32'):            # ni le %, ni le détail
        assert fuite not in corps.replace('2026-11-26', ''), fuite
    assert '"eventStatus": "https://schema.org/EventScheduled"' in h and '"BreadcrumbList"' in h
    assert not (tmp_path / 'match' / '2026-11-26_itf_x.html').exists()
    assert (tmp_path / 'en' / 'match' / '2026-11-26_aa_cc.html').exists()
    assert '/match/2026-11-26_aa_cc' in (tmp_path / 'sitemap.xml').read_text(encoding='utf-8')
    j = (tmp_path / 'joueur' / 'aaa-bbb.html').read_text(encoding='utf-8')
    assert 'Prochain match' in j and '/match/2026-11-26_aa_cc' in j and '"BreadcrumbList"' in j
    assert 'Matchs à venir' in (tmp_path / 'matchs.html').read_text(encoding='utf-8')
    assert PS.construire.dernier['a_venir'] == 1
