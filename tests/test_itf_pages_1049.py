"""1049 (16/12/2026, Lucas : « faire comme Tennis Explorer pour l'audience et le référencement, sans cotes ») —
ITF : RÉSULTATS ET CALENDRIER, SANS AUCUN %. Une page par tournoi ITF et par semaine, une page par jour, les résultats
du jour, les tournois de la semaine, et le programme des prochains jours (scripts/calendrier_itf.py, sans réseau ici)."""
import datetime as dt
import gzip
import json
import os
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import calendrier_itf as CI  # noqa: E402
import pages_itf as PI  # noqa: E402
import pages_seo as PS  # noqa: E402
from test_pages_seo import _m  # noqa: E402

AUJ = dt.date(2026, 12, 16)
MAINTENANT = dt.datetime(2026, 12, 16, 12, 0, tzinfo=dt.timezone.utc)


def ts(jour, h=10, mn=0):
    return int(dt.datetime.fromisoformat(f'{jour}T{h:02d}:{mn:02d}:00+00:00').timestamp())


def fiche(i, jour, h, a, g=1, sh=(6, 6), sa=(3, 4), tour='Round of 32', tournoi='ITF M15 Testville 3 Men', cat='ITF Men',
          texte='Ended', typ='finished', surface='Clay', heure=10):
    return {'id': i, 'jour': jour, 'debut': ts(jour, heure), 'categorie': cat, 'tournoi': tournoi, 'tournoi_id': 1, 'tour': tour,
            'surface': surface, 'home': {'id': 1, 'nom': h}, 'away': {'id': 2, 'nom': a}, 'vainqueur': g,
            'statut': {'code': 100, 'texte': texte, 'type': typ},
            'score_home': {'sets': list(sh), 'tb': [None] * len(sh)}, 'score_away': {'sets': list(sa), 'tb': [None] * len(sa)}}


def a_venir(i, jour, h, a, heure=14, typ='notstarted', **k):
    f = fiche(i, jour, h, a, g=None, sh=(), sa=(), texte='Not started', typ=typ, heure=heure, **k)
    return f


def ecrire(d, mois, lignes):
    os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, f'{mois}.jsonl.gz'), 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def racine(tmp_path, programme=True, maj=None):
    """Un tournoi hommes fini (finale le 13/12), un tournoi femmes en cours, un vieux tournoi (hors fenêtre), et le
    programme du jour et du lendemain."""
    r = tmp_path / 'racine'
    ecrire(str(r / 'resultats_itf'), '2026-12', [
        fiche(1, '2026-12-08', 'Jannik Sinner', 'Paul Perdant', tour='Qualifications'),
        fiche(2, '2026-12-09', 'Jannik Sinner', 'Marc Battu', tour='Round of 16'),
        fiche(3, '2026-12-11', 'Jannik Sinner', 'Luc Retire', tour='Semifinals', texte='Retired', sh=(6, 2), sa=(3, 0)),
        fiche(4, '2026-12-12', 'Omar Forfait', 'Yan Absent', tour='Semifinals', texte='Walkover', sh=(), sa=()),
        fiche(5, '2026-12-13', 'Omar Forfait', 'Jannik Sinner', g=2, tour='Final', sh=(4, 6, 5), sa=(6, 3, 7)),
        fiche(5, '2026-12-13', 'Omar Forfait', 'Jannik Sinner', g=2, tour='Final', sh=(4, 6, 5), sa=(6, 3, 7)),      # même fiche : une fois
        fiche(6, '2026-12-15', 'Ali Premier', 'Bob Second', tournoi='ITF M25 Autreville Men', surface='Hardcourt indoor')])
    ecrire(str(r / 'resultats_itf'), '2026-09', [
        fiche(7, '2026-09-10', 'Vieux Un', 'Vieux Deux', tournoi='ITF M15 Ancien Men')])                              # trop ancien : pas de page
    ecrire(str(r / 'resultats_itf_femmes'), '2026-12', [
        fiche(20, '2026-12-15', 'Anna Gagne', 'Bea Perd', tournoi='ITF W35 Villefemme Women', cat='ITF Women', surface='Hardcourt outdoor')])
    if programme:
        doc = {'maj': (maj or MAINTENANT - dt.timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ'), 'jours': ['2026-12-16'], 'matchs': [
            a_venir(30, '2026-12-16', 'Anna Gagne', 'Cleo Suite', heure=14, tournoi='ITF W35 Villefemme Women', cat='ITF Women', surface='Hardcourt outdoor', tour='Quarterfinals'),
            a_venir(31, '2026-12-17', 'Dora Demain', 'Eva Demain', heure=9, tournoi='ITF W35 Villefemme Women', cat='ITF Women', surface='Hardcourt outdoor', tour='Semifinals'),
            a_venir(32, '2026-12-16', 'Fay Encours', 'Gil Encours', heure=11, typ='inprogress', tournoi='ITF W35 Villefemme Women', cat='ITF Women', surface='Hardcourt outdoor'),
            a_venir(33, '2026-12-16', 'Hugo Oublie', 'Ivan Oublie', heure=2),                                      # « à venir » depuis 10 h : fiche périmée
            a_venir(34, '2026-12-16', 'Duo Un/Duo Deux', 'Duo Trois/Duo Quatre', heure=15),                        # double : jamais
            a_venir(35, '2026-12-16', 'Jo Annule', 'Kim Annule', typ='canceled'),
            fiche(36, '2026-12-16', 'Ali Premier', 'Leo Matin', tournoi='ITF M25 Autreville Men', tour='Round of 16', heure=8),   # fini ce matin
            fiche(6, '2026-12-15', 'Ali Premier', 'Bob Second', tournoi='ITF M25 Autreville Men')]}                # déjà dans les résultats
        (r / 'itf_a_venir.json').write_text(json.dumps(doc), encoding='utf-8')
    return str(r)


def lire(tmp_path, **k):
    return PI.lire(racine(tmp_path, **k), PS.PSA.cle, PS.slug, AUJ, MAINTENANT)


def corps(html_):
    return html_.split('</header>', 1)[1].split('<footer>', 1)[0]


# ------------------------------------------------------------------ lecture : éditions, programme, doublons
def test_editions_et_programme(tmp_path):
    D = lire(tmp_path)
    assert sorted(D.editions) == ['m15-testville-3-2026', 'm25-autreville-2026', 'w35-villefemme-2026']       # l'ancien tournoi : aucune page
    ed = D.editions['m15-testville-3-2026']
    assert (ed['nom'], ed['debut'], ed['fin'], ed['fem'], ed['n_finis'], ed['n_venir']) == ('M15 Testville 3', '2026-12-08', '2026-12-13', False, 5, 0)
    assert ed['finale']['g'] == 2 and ed['finale']['score'] == '6-4 3-6 7-5'                                # score vu du vainqueur
    f = D.editions['w35-villefemme-2026']
    assert (f['n_finis'], f['n_venir'], f['fem']) == (1, 3, True)
    etats = {m['id']: m['etat'] for m in D.matchs}
    assert etats[30] == 'a_venir' and etats[32] == 'en_cours' and etats[36] == 'fini'
    assert 33 not in etats and 34 not in etats and 35 not in etats                                          # périmé, double, annulé
    assert [m['id'] for m in D.matchs].count(6) == 1 and [m['id'] for m in D.matchs].count(5) == 1          # jamais deux fois
    assert D.lien[('M15 Testville 3', '2026-12-13')] == 'm15-testville-3-2026'
    assert D.par_joueur['jannik sinner'] == ['m15-testville-3-2026']
    assert len(D.jours_pages()) == PI.JOURS_AVANT + PI.JOURS_APRES + 1 and D.jours_pages()[-1] == '2026-12-19'


def test_meme_nom_deux_editions_et_programme_perime(tmp_path):
    r = tmp_path / 'r2'
    ecrire(str(r / 'resultats_itf'), '2026-11', [fiche(1, '2026-11-03', 'A Un', 'B Deux', tournoi='ITF M15 Double Men'),
                                                fiche(2, '2026-11-25', 'A Un', 'C Trois', tournoi='ITF M15 Double Men')])
    D = PI.lire(str(r), PS.PSA.cle, PS.slug, AUJ, MAINTENANT)
    assert sorted(D.editions) == ['m15-double-2026-11-03', 'm15-double-2026-11-25']                         # plus de 9 jours d'écart : deux éditions
    # un programme relevé il y a plus de PERIME_H heures ne montre plus ses matchs à venir (ses matchs finis restent)
    D = lire(tmp_path, maj=MAINTENANT - dt.timedelta(hours=PI.PERIME_H + 1))
    assert all(m['etat'] == 'fini' for m in D.matchs) and 36 in {m['id'] for m in D.matchs}
    D = lire(tmp_path / 'sans', programme=False)                                                             # pas de fichier : résultats seulement
    assert D.maj is None and all(m['etat'] == 'fini' for m in D.matchs) and len(D.editions) == 3


# ------------------------------------------------------------------ pages
def construire(tmp_path, D):
    doc = {'matchs': [_m('2026-11-20_js_xx', '2026-11-20T10:00', 'Jannik Sinner', 'Carlos Alcaraz', 0.7),
                      _m('2026-11-21_js_yy', '2026-11-21T10:00', 'Jannik Sinner', 'Daniil D', 0.6)]}
    avant = PS.ITF_PAGES[0]
    PS.ITF_PAGES[0] = D
    try:
        PS.construire(doc, str(tmp_path / 'site'), maintenant='2026-12-16T12:00')
    finally:
        PS.ITF_PAGES[0] = avant
    return tmp_path / 'site'


def test_pages_tournoi_jour_liste(tmp_path):
    D = lire(tmp_path)
    s = construire(tmp_path, D)
    t = (s / 'itf' / 'tournoi' / 'm15-testville-3-2026.html').read_text(encoding='utf-8')
    en = (s / 'en' / 'itf' / 'tournoi' / 'm15-testville-3-2026.html').read_text(encoding='utf-8')
    assert '<title>ITF M15 Testville 3 2026 : résultats, scores et programme | Game Set Algo</title>' in t
    assert '<link rel="canonical" href="https://gamesetalgo.com/itf/tournoi/m15-testville-3-2026">' in t
    assert 'hreflang="en" href="https://gamesetalgo.com/en/itf/tournoi/m15-testville-3-2026"' in t
    assert '<meta name="description" content="ITF M15 Testville 3 2026 (ITF hommes, terre battue)' in t and 'le titre pour Jannik Sinner' in t
    c = corps(t)
    assert 'Résultats seulement : l’algo ne publie aucun pronostic ITF.' in c and 'Results only: the algo publishes no ITF predictions.' in corps(en)
    assert c.index('>Finale ') < c.index('>Demi-finales ') < c.index('>Huitièmes de finale ') < c.index('>Qualifications ')   # tour par tour, finale d'abord
    assert '<a href="/joueur/jannik-sinner">Jannik Sinner</a> bat Omar Forfait</span><span class="sc">6-4 3-6 7-5</span>' in c   # lien vers la page joueur existante
    assert '6-3 2-0 ab.' in c and '<span class="sc">forfait</span>' in c and 'Titre : ' in c
    assert 'du 8 décembre 2026 au 13 décembre 2026' in c and '"@type": "SportsEvent"' in t
    assert 'def.' in corps(en) and 'Semi-finals' in corps(en) and 'href="/en/joueur/jannik-sinner"' in corps(en)
    # le programme : heure (Paris en français, UTC en anglais), tour, joueurs — sans aucun %
    f = corps((s / 'itf' / 'tournoi' / 'w35-villefemme-2026.html').read_text(encoding='utf-8'))
    fe = corps((s / 'en' / 'itf' / 'tournoi' / 'w35-villefemme-2026.html').read_text(encoding='utf-8'))
    assert '>Programme</h2>' in f and '<span class="sc">15:00</span><small>Quarts de finale</small>' in f and 'Heures de Paris.' in f
    assert '<span class="sc">14:00</span><small>Quarter-finals</small>' in fe and 'Times in UTC.' in fe
    assert '<span class="sc">en cours</span>' in f and 'dur · ' in f and 'Programme relevé le 16 décembre 2026 à 12:30' in f
    assert f.index('>Programme</h2>') < f.index('>Résultats</h2>') and 'href="/itf/jour/2026-12-17"' in f
    assert 'dur (salle)' in corps((s / 'itf' / 'tournoi' / 'm25-autreville-2026.html').read_text(encoding='utf-8'))
    # un jour : résultats et programme, tournoi par tournoi ; le jour sans match existe mais reste hors des moteurs
    j = (s / 'itf' / 'jour' / '2026-12-16.html').read_text(encoding='utf-8')
    assert '<title>Résultats ITF du 16 décembre 2026 : scores hommes et femmes | Game Set Algo</title>' in j
    assert '1 résultats · 2 matchs au programme · 2 tournois' in corps(j) and 'href="/itf/tournoi/w35-villefemme-2026"' in corps(j)
    assert 'href="/itf/jour/2026-12-15"' in corps(j) and 'href="/itf/jour/2026-12-17"' in corps(j)
    d = (s / 'itf' / 'jour' / '2026-12-17.html').read_text(encoding='utf-8')
    assert '<title>Programme ITF du 17 décembre 2026' in d and 'Dora Demain' in d
    vide = (s / 'itf' / 'jour' / '2026-12-10.html').read_text(encoding='utf-8')
    assert 'Aucun match ITF connu pour ce jour.' in vide and 'content="noindex, follow"' in vide
    # les résultats du jour et les tournois de la semaine
    r = (s / 'resultats-itf.html').read_text(encoding='utf-8')
    assert '<link rel="canonical" href="https://gamesetalgo.com/resultats-itf">' in r and 'Leo Matin' in r and 'Bob Second' in r and 'Cleo Suite' in r
    li = (s / 'itf.html').read_text(encoding='utf-8')
    assert '<h2>Cette semaine</h2>' in li and '<h2>Semaine du 7 décembre 2026</h2>' in li
    assert 'href="/itf/tournoi/m15-testville-3-2026">M15 Testville 3</a>' in li and 'titre : Jannik Sinner' in li and 'en cours' in li
    assert 'href="/en/itf/tournoi/w35-villefemme-2026"' in (s / 'en' / 'itf.html').read_text(encoding='utf-8')
    # PAS une page par match : trois tournois, les jours, deux pages d'accueil — par langue
    n = PI.JOURS_AVANT + PI.JOURS_APRES + 1
    assert len(list((s / 'itf').rglob('*.html'))) == 3 + n and len(list((s / 'en' / 'itf').rglob('*.html'))) == 3 + n
    # jamais de %, de cote ni de pronostic sur une page ITF ; la mention sur chacune
    for p in [s / 'itf.html', s / 'resultats-itf.html', s / 'en' / 'itf.html', s / 'en' / 'resultats-itf.html'] + list((s / 'itf').rglob('*.html')) + list((s / 'en' / 'itf').rglob('*.html')):
        x = corps(p.read_text(encoding='utf-8'))
        assert '%' not in x, p
        assert ('aucun pronostic ITF' in x) or ('no ITF predictions' in x), p
        for mot in ('cote', 'odds', 'Pinnacle', 'marché', 'pari ', 'value', ' bet'):
            assert mot not in x, (mot, p)


def test_plan_du_site_et_liens_internes(tmp_path):
    D = lire(tmp_path)
    s = construire(tmp_path, D)
    sm = (s / 'sitemap.xml').read_text(encoding='utf-8')
    for c in ('/itf', '/en/itf', '/resultats-itf', '/en/resultats-itf'):
        assert f'<loc>https://gamesetalgo.com{c}</loc>' in sm, c
    # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : seules /itf et /resultats-itf restent dans
    # Google ; les pages d'un tournoi et d'un jour restent en ligne, en « noindex, follow », hors du plan (seo_qualite, R3)
    for c in ('/itf/tournoi/m15-testville-3-2026', '/en/itf/tournoi/w35-villefemme-2026', '/itf/jour/2026-12-16', '/itf/jour/2026-12-17',
              '/itf/jour/2026-12-10'):
        assert f'{c}<' not in sm, c
    for p in list((s / 'itf').rglob('*.html')) + list((s / 'en' / 'itf').rglob('*.html')):
        assert p.read_text(encoding='utf-8').count('<meta name="robots" content="noindex, follow">') == 1, p
    for p in (s / 'itf.html', s / 'resultats-itf.html', s / 'en' / 'itf.html'):
        assert 'noindex' not in p.read_text(encoding='utf-8'), p
    assert PS.construire.dernier['pages_itf'] == 2 + 8 + 3                                                   # 2 accueils, 8 jours avec matchs, 3 tournois
    assert PS.construire.dernier['pages_itf_plan'] == 2                                                      # 1065 : les deux accueils
    # pied de page de toutes les pages, liste des tournois, page des résultats
    m = (s / 'match' / '2026-11-20_js_xx.html').read_text(encoding='utf-8')
    assert '<a href="/itf">Résultats ITF</a>' in m.split('<footer>', 1)[1]
    assert '<a href="/en/itf">ITF results</a>' in (s / 'en' / 'matchs.html').read_text(encoding='utf-8')
    assert 'href="/itf">Tous les tournois ITF →</a>' in (s / 'tournois.html').read_text(encoding='utf-8')
    assert 'href="/resultats-itf">Résultats ITF du jour →</a>' in (s / 'resultats-tennis.html').read_text(encoding='utf-8')


def test_pages_joueurs_vers_leur_tournoi(tmp_path):
    D = lire(tmp_path)
    avant = dict(PS.ITF_J), PS.ITF_PAGES[0]
    try:
        PS.ITF_J.clear()
        PS.ITF_J.update(PS.lire_itf(racine(tmp_path / 'b', programme=False), AUJ))
        PS.ITF_PAGES[0] = D
        h = PS.bloc_itf_joueur('Jannik Sinner', 'fr')
        assert 'href="/itf/tournoi/m15-testville-3-2026"' in h and '>M15 Testville 3</a>' in h and 'href="/itf"' in h
        assert 'href="/en/itf/tournoi/m15-testville-3-2026"' in PS.bloc_itf_joueur('Jannik Sinner', 'en')
        PS.ITF_PAGES[0] = None                                                                              # sans pages ITF : le nom seul, comme avant
        assert '/itf/tournoi/' not in PS.bloc_itf_joueur('Jannik Sinner', 'fr') and 'M15 Testville 3' in PS.bloc_itf_joueur('Jannik Sinner', 'fr')
    finally:
        PS.ITF_J.clear(); PS.ITF_J.update(avant[0]); PS.ITF_PAGES[0] = avant[1]
    b = PI.bloc_tournois_joueur(PS, D, 'anna gagne', 'fr')
    assert 'Ses tournois ITF récents' in b and 'href="/itf/tournoi/w35-villefemme-2026"' in b and 'aucun pronostic ITF' in b
    assert PI.bloc_tournois_joueur(PS, D, 'inconnu total', 'fr') == '' and PI.bloc_tournois_joueur(PS, None, 'anna gagne', 'fr') == ''
    assert 'PI.bloc_tournois_joueur(' in (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')


def test_sans_donnees_les_accueils_existent(tmp_path):
    """Sans résultats ITF (essais, premier passage) : /itf et /resultats-itf existent quand même (le pied de page y mène)."""
    avant = PS.ITF_PAGES[0]
    PS.ITF_PAGES[0] = None
    try:
        PS.construire({'matchs': [_m('2026-11-20_aa_bb', '2026-11-20T10:00', 'Aaa Bbb', 'Ccc Ddd', 0.7)]}, str(tmp_path), maintenant='2026-11-24T12:00')
    finally:
        PS.ITF_PAGES[0] = avant
    assert 'Aucun tournoi ITF connu' in (tmp_path / 'itf.html').read_text(encoding='utf-8')
    assert (tmp_path / 'resultats-itf.html').exists() and (tmp_path / 'en' / 'itf.html').exists()
    assert not list((tmp_path / 'itf' / 'tournoi').glob('*.html')) if (tmp_path / 'itf' / 'tournoi').exists() else True


# ------------------------------------------------------------------ collecte du programme (sans réseau)
class FauxClient:
    def __init__(self, reponses):
        self.reponses, self.n, self.codes, self.restant, self.appels = reponses, 0, {}, None, []

    def get(self, chemin):
        self.n += 1
        self.appels.append(chemin)
        code, doc = self.reponses(chemin)
        self.codes[code] = self.codes.get(code, 0) + 1
        return code, doc


def evenement(i, jour, h, a, typ='notstarted', heure=14, double=False, tournoi='ITF M15 Testville 3 Men'):
    e = {'id': i, 'startTimestamp': ts(jour, heure), 'status': {'code': 0, 'description': 'Not started', 'type': typ},
         'homeTeam': {'id': 1, 'name': h}, 'awayTeam': {'id': 2, 'name': a}, 'roundInfo': {'name': 'Round of 16'},
         'tournament': {'name': tournoi, 'uniqueTournament': {'id': 9, 'groundType': 'Clay'}},
         'homeScore': {}, 'awayScore': {}, 'winnerCode': None}
    if double:
        e['homeTeam']['subTeams'] = [{'id': 5}, {'id': 6}]
    return e


def test_collecte_du_programme(tmp_path):
    def reponses(chemin):
        if chemin.endswith('/categories'):
            if '/17/12/2026/' in chemin:
                return 503, None                                                                             # un jour indisponible : les autres restent
            return 200, {'categories': [{'category': {'id': 785, 'name': 'ITF Men'}, 'totalEvents': 3},
                                        {'category': {'id': 213, 'name': 'ITF Women'}, 'totalEvents': 1},
                                        {'category': {'id': 3, 'name': 'ATP'}, 'totalEvents': 9}]}
        if '/category/785/' in chemin and '/16/12/2026' in chemin:
            return 200, {'events': [evenement(1, '2026-12-16', 'Alpha Un', 'Beta Deux'),
                                    evenement(2, '2026-12-16', 'A/B', 'C/D', double=True),
                                    evenement(3, '2026-12-15', 'Hier Un', 'Hier Deux'),                         # commence un autre jour
                                    evenement(1, '2026-12-16', 'Alpha Un', 'Beta Deux')]}
        if '/category/213/' in chemin and '/18/12/2026' in chemin:
            return 200, {'events': [evenement(7, '2026-12-18', 'Gina Sept', 'Hana Huit', heure=9, tournoi='ITF W15 Testville 3 Women')]}
        return 200, {'events': []}
    c = FauxClient(reponses)
    L, lus = CI.collecter(c, MAINTENANT, journal=lambda *a: None)
    assert lus == ['2026-12-16', '2026-12-18', '2026-12-19'] and [m['id'] for m in L] == [1, 7]
    assert c.n == 4 + 3 * 2 <= 12 and not any('/category/3/' in x for x in c.appels)                         # au plus 12 requêtes ; jamais l'ATP
    m = L[0]
    assert (m['home']['nom'], m['away']['nom'], m['tour'], m['categorie'], m['statut']['type'], m['jour']) == \
        ('Alpha Un', 'Beta Deux', 'Round of 16', 'ITF Men', 'notstarted', '2026-12-16')
    CI.ecrire(str(tmp_path), L, lus, MAINTENANT)
    doc = json.loads((tmp_path / 'itf_a_venir.json').read_text(encoding='utf-8'))
    assert doc['maj'] == '2026-12-16T12:00:00Z' and len(doc['matchs']) == 2 and not (tmp_path / 'itf_a_venir.json.tmp').exists()
    D = PI.lire(str(tmp_path), PS.PSA.cle, PS.slug, AUJ, MAINTENANT)                                        # relu tel quel par les pages
    assert [m['etat'] for m in D.matchs] == ['a_venir', 'a_venir'] and sorted(D.editions) == ['m15-testville-3-2026', 'w15-testville-3-2026']


def test_sans_cle_rien_n_est_ecrit(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('RAPIDAPI_KEY', raising=False)
    assert CI.main(['x', str(tmp_path)]) == 0 and not (tmp_path / 'itf_a_venir.json').exists()
    assert 'RAPIDAPI_KEY absente' in capsys.readouterr().out


def test_branchements():
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    for f in ('scripts/pages_itf.py', 'scripts/calendrier_itf.py', 'scripts/feuilles_match.py', 'scripts/resultats_itf.py', 'scripts/rencontres_plus.py'):
        assert f'            {f}\n' in y, f
    # 1051 (run rouge) : pages.yml RELIT le programme au coffre, sans clé d'API ; la collecte est dans programme_itf.yml
    assert 'python3 scripts/calendrier_itf.py tirer .' in y and not re.search(r'rapidapi|odds-api1', y, re.I)
    assert y.index('scripts/calendrier_itf.py tirer .') < y.index('python3 scripts/pages_seo.py . _site/algo')      # le programme avant les pages
    p_itf = (R / '.github' / 'workflows' / 'programme_itf.yml').read_text(encoding='utf-8')
    assert 'python scripts/calendrier_itf.py . --coffre' in p_itf and "cron: '17 */2 * * *'" in p_itf
    for f in ('/scripts/calendrier_itf.py', '/scripts/feuilles_match.py', '/scripts/resultats_itf.py', '/scripts/r2_io.py'):
        assert f'            {f}\n' in p_itf, f
    for l in y.splitlines():
        if l.strip().startswith('- name:') and 'ITF' in l:
            assert ': ' not in l.split('name:', 1)[1].strip(), l
    assert 'itf_a_venir.json' in (R / '.gitignore').read_text(encoding='utf-8').splitlines()
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert 'itf\\/tournoi\\/[a-z0-9-]{3,140}|itf\\/jour\\/20\\d\\d-\\d\\d-\\d\\d' in w and "['itf', 'resultats-itf']" in w
    s = (R / 'scripts' / 'calendrier_itf.py').read_text(encoding='utf-8')
    assert "CATEGORIES = ('itf men', 'itf women')" in s and 'JOURS = 4' in s
    # le journal du workflow est public : la collecte n'affiche que des nombres, jamais un nom de joueur
    assert not re.search(r"print\([^)]*\[['\"](?:home|away|nom)['\"]\]", s)
    p = (R / 'scripts' / 'pages_itf.py').read_text(encoding='utf-8')
    assert 'JOURS_PAGES = 56' in p and "'note': 'Résultats seulement : l’algo ne publie aucun pronostic ITF.'" in p


def test_coffre_aller_retour(tmp_path):
    """1051 : programme_itf.yml dépose le programme au coffre, pages.yml le relit (sans clé d'API)."""
    class R2:
        def __init__(self):
            self.d = {}
        def put(self, k, b, **kw):
            self.d[k] = bytes(b)
        def get(self, k):
            return self.d.get(k)
    r2 = R2()
    assert CI.tirer(str(tmp_path), r2=r2) is False and not (tmp_path / 'itf_a_venir.json').exists()
    (tmp_path / 'itf_a_venir.json').write_text(json.dumps({'maj': 'x', 'jours': ['2026-12-16'], 'matchs': [{'id': 1}]}), encoding='utf-8')
    assert CI.envoyer_coffre(str(tmp_path), r2=r2) is True and CI.CLE_COFFRE in r2.d
    autre = tmp_path / 'autre'
    autre.mkdir()
    assert CI.tirer(str(autre), r2=r2) is True
    assert json.loads((autre / 'itf_a_venir.json').read_text(encoding='utf-8'))['matchs'] == [{'id': 1}]
