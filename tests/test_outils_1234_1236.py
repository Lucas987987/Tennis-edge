"""1234 : classements et calendrier gratuits, barre d'outils de l'accueil ; 1235 : onglet Stats du basket en direct ;
1236 : récap joueur et cartes « Saison » (des faits, jamais de cote ni de conseil)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))
import outils_tennis as OT  # noqa: E402

# (jour, niveau, tournoi, tour, surface, adversaire, clé adversaire, gagné, score)
H = [('2026-11-10', 'A', 'Paris', 'F', 'i', 'B', 'b b', 1, '4-6 6-3 6-4'),
     ('2026-11-08', 'A', 'Paris', 'SF', 'i', 'C', 'c c', 1, '6-4 6-4'),
     ('2026-10-01', 'A', 'Shanghai', 'R32', 'd', 'D', 'd d', 0, '6-7(5) 4-6'),
     ('2026-09-01', 'A', 'US Open', 'R16', 'd', 'E', 'e e', 1, '6-3 3-6 6-4 4-6 7-5'),
     ('2026-07-01', 'A', 'Wimbledon', 'R64', 'g', 'F', 'f f', 0, '7-5 4-6 3-6'),
     ('2026-02-01', 'A', 'United Cup', 'RR', 'd', 'G', 'g g', 1, '6-1 6-1'),
     ('2025-12-01', 'A', 'Vieux', 'R32', 'd', 'H', 'h h', 1, '6-1 6-1')]


def test_saison():
    S = OT.saison(H, 2026, {'b b': 5, 'c c': 30, 'd d': 80, 'e e': 200})
    assert (S['v'], S['d']) == (3, 2) and S['pct'] == 60                     # United Cup et 2025 exclus
    assert S['salle'] == [2, 0] and S['exterieur'] == [1, 2]
    assert S['apres_set1_gagne'] == [2, 1] and S['apres_set1_perdu'] == [1, 1]
    assert S['sets_decisifs'] == [2, 1]                                       # Paris F, US Open (5 sets), Wimbledon
    assert S['contre']['1-10'] == [1, 0] and S['contre']['11-50'] == [1, 0] and S['contre']['51-100'] == [0, 1]
    assert S['titres'] == 1 and S['tournois_gagnes'] == ['Paris']


def test_recap():
    P = OT.recap('Joueur', H, {'armes': [['Gros serveur', '12,3 aces par match', 91]], 'coince': []},
                 {'adv': 'Z', 'tournoi': 'Brisbane'}, 'fr', annee=2026)
    assert P[0].startswith('Joueur reste sur 4 victoires en 6 matchs')         # United Cup exclue de la forme aussi
    assert any(p.startswith('Saison 2026 : 3 victoires pour 2 défaites (60 %), 1 titre (Paris)') for p in P)
    assert 'Son arme : Gros serveur — 12,3 aces par match.' in P
    assert P[-1].startswith('Prochain match : contre Z (Brisbane)') and len(P) <= 5
    assert not any('%' in p and 'algo' in p and 'Prochain' not in p for p in P)
    assert OT.recap('X', [], None) == []
    E = OT.recap('Player', H, None, None, 'en', annee=2026)
    assert E[0].startswith('Player has won 4 of his last 6 matches')


def test_classements_et_calendrier(tmp_path):
    d = tmp_path / 'feuilles' / 'classements'
    d.mkdir(parents=True)
    (d / '2026-12-30.json').write_text(json.dumps({'ATP': {'a': [2, 900, 'B Deux'], 'b': [1, 1000, 'A Un']}, 'WTA': {}}))
    (d / '2026-12-31.json').write_text('{pas du json')
    C = OT.classements_officiels(str(tmp_path))
    assert C['jour'] == '2026-12-30' and C['ATP'] == [(1, 'A Un', 1000), (2, 'B Deux', 900)] and C['WTA'] == []
    assert OT.rangs_de(C, str.lower) == {'a un': 1, 'b deux': 2}
    assert OT.classements_officiels(str(tmp_path / 'rien')) is None
    A = [{'tournoi': 'Brisbane', 'circuit': 'ATP', 'debut': '2027-01-02T01:00:00Z'}, {'tournoi': 'Brisbane', 'circuit': 'ATP', 'debut': '2027-01-04'},
         {'tournoi': 'Auckland', 'circuit': 'WTA', 'debut': '2027-01-01'}, {'tournoi': 'Loin', 'circuit': 'CH', 'debut': '2027-03-01'}]
    K = OT.calendrier(A, '2026-12-31')
    assert [(t['tournoi'], t['du'], t['au'], t['n']) for t in K] == [('Auckland', '2027-01-01', '2027-01-01', 1), ('Brisbane', '2027-01-02', '2027-01-04', 2)]


def test_carte_saison_lignes_sans_pil():
    import carte_saison as CS
    S = OT.saison(H, 2026, {'b b': 5})
    L = CS.lignes(S, 'fr')
    assert ('EN SALLE', '2–0') in L and ('TITRES', '1') in L and ('CONTRE LE TOP 10', '1–0') in L
    assert all('ROI' not in a and 'cote' not in a.lower() for a, _ in L)
    assert 'conseil' in CS.TX['fr']['pied']


def test_pages_et_routes():
    import pages_seo as P
    src = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "_ecrire(d, 'classements.html', page_classements(S, L))" in src and "_ecrire(d, 'calendrier.html', page_calendrier(S, L))" in src
    assert '{bloc_recap(PSA.cle(nom), nom, S, L)}{bloc_courbe_elo(PSA.cle(nom), nom, L)}{bloc_adn(PSA.cle(nom), L)}' in src and '{bloc_recap(k, nom, S, L)}{bloc_courbe_elo(k, nom, L)}{bloc_adn(k, L)}' in src   # 1245 : + la courbe
    assert P.annee_saison('2027-01-05') == 2026 and P.annee_saison('2027-03-01') == 2027
    assert all(c in [x[2] for x in P.OUTILS_T['fr']['outils']] for c in ('/classements', '/calendrier', '/comparer'))
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "['classements', 'calendrier'].map(n =>" in w and 'bad|saison|basket|nba|foot)' in w
    idx = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert '<nav class="outils34"' in idx and 'href="/classements"' in idx and "o34_c:'Rankings'" in idx
    b = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()
    assert 'function carteStats1235(' in b and 'data-o="stats"' in b and "E.onglet === 'stats'" in b
