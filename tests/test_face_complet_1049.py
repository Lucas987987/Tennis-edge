"""1049 (16/12/2026, Lucas : « faire comme Tennis Explorer… ») — DES FACE-À-FACE PLUS COMPLETS : aux rencontres des
feuilles (ATP, WTA, Challenger) s'ajoutent les rencontres ITF (marquées « ITF ») et celles du grand circuit depuis 2010
(vainqueur, tournoi, surface, date ; pas de score, JAMAIS un prix). Le rattachement « Nom I. » → joueur reste sûr : au
moindre doute, la rencontre n'est pas comptée. Sans réseau, sans l'archive Sackmann."""
import csv
import gzip
import json
import os
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as PS  # noqa: E402
import rencontres_plus as RP  # noqa: E402
from test_face_a_face_550 import _doc  # noqa: E402
from test_face_a_face_618 import ecrire, feuille  # noqa: E402


def itf(i, jour, h, a, g=1, sh=(6, 6), sa=(3, 4), texte='Ended', tournoi='ITF M15 Testville 3 Men', tour='Round of 16'):
    return {'id': i, 'jour': jour, 'categorie': 'ITF Men', 'tournoi': tournoi, 'tour': tour, 'surface': 'Clay',
            'home': {'nom': h}, 'away': {'nom': a}, 'vainqueur': g, 'statut': {'texte': texte, 'type': 'finished'},
            'score_home': {'sets': list(sh)}, 'score_away': {'sets': list(sa)}}


def ecrire_itf(racine, mois, lignes, dossier='resultats_itf'):
    d = os.path.join(racine, dossier)
    os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, f'{mois}.jsonl.gz'), 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def ecrire_source(racine, lignes):
    """Le fichier a ses deux colonnes de prix (comme le vrai) : elles ne doivent jamais sortir."""
    d = os.path.join(racine, 'historique')
    os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, 'tennis_data.csv.gz'), 'wt', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['date', 'circuit', 'vainqueur', 'perdant', 'psw', 'psl', 'tournoi', 'surface'])
        for x in lignes:
            w.writerow(list(x[:4]) + ['7.77', '1.13'] + list(x[4:]))


def monde(tmp_path):
    r = str(tmp_path / 'racine')
    ecrire(os.path.join(r, 'feuilles'), '2026-11-15.jsonl.gz', [
        feuille(10, '2026-11-15', 'Jannik Sinner', 'Carlos Alcaraz', 2, [4, 4], [6, 6]),
        feuille(11, '2026-11-08', 'Carlos Alcaraz', 'Jannik Sinner', 1, [6, 6], [3, 4]),
        feuille(12, '2026-10-01', 'Marina Timova', 'Iga Solide', 2, [3, 3], [6, 6], cat='WTA'),
        feuille(13, '2026-10-05', 'Maria Timova', 'Iga Solide', 2, [3, 3], [6, 6], cat='WTA'),
        feuille(14, '2026-09-01', 'Pablo Unique', 'Carlos Alcaraz', 2, [3, 3], [6, 6])])
    ecrire_itf(r, '2026-11', [
        itf(1, '2026-11-02', 'Alex Roddick', 'Tom Jeune'),                       # un jeune « Roddick A. », jamais sur le grand circuit
        itf(2, '2026-11-03', 'Alex Roddick', 'Tom Jeune', g=2),
        itf(3, '2026-11-04', 'Zed Un', 'Yan Deux'), itf(4, '2026-11-12', 'Yan Deux', 'Zed Un'),
        itf(5, '2026-11-20', 'Zed Trois', 'Yan Quatre'), itf(6, '2026-11-21', 'Zed Trois', 'Yan Quatre', g=2),
        itf(7, '2026-11-25', 'Yan Quatre', 'Zed Trois', texte='Retired', sh=(6, 2), sa=(1, 0)),
        itf(8, '2026-11-26', 'Zed Trois', 'Yan Quatre', texte='Walkover', sh=(), sa=()),      # forfait : pas une rencontre
        itf(9, '2026-11-27', 'Pablo Unique', 'Carlos Alcaraz', tour='Final'),
        itf(9, '2026-11-27', 'Pablo Unique', 'Carlos Alcaraz', tour='Final')])               # même fiche : une fois
    ecrire_source(r, [
        ('2026-11-15', 'ATP', 'Alcaraz C.', 'Sinner J.', 'Finals', 'Hard'),      # déjà connue (feuille du même jour) → ancre les deux
        ('2026-11-09', 'ATP', 'Alcaraz C.', 'Sinner J.', 'Paris', 'Hard'),       # feuille du 08/11 : même paire à 1 jour → pas deux fois
        ('2015-06-07', 'ATP', 'Sinner J.', 'Alcaraz C.', 'French Open', 'Clay'),  # nouvelle
        ('2015-06-07', 'ATP', 'Sinner J.', 'Alcaraz C.', 'French Open', 'Clay'),  # ligne en double dans la source
        ('2014-01-20', 'ATP', 'Alcaraz C.', 'Sinner J.', 'Australian Open', 'Hard'),
        ('2012-07-01', 'ATP', 'Roddick A.', 'Alcaraz C.', 'Wimbledon', 'Grass'),  # homonyme d'une autre époque : jamais relié
        ('2026-09-02', 'ATP', 'Alcaraz C.', 'Unique P.', 'US Open', 'Hard'),      # feuille du 01/09 : ancre « Unique P. », déjà connue
        ('2016-05-05', 'ATP', 'Unique P.', 'Sinner J.', 'Madrid', 'Clay'),        # nouvelle
        ('2016-05-06', 'ATP', 'Inconnu Z.', 'Sinner J.', 'Madrid', 'Clay'),       # un seul joueur relié : pas comptée
        ('2026-10-05', 'WTA', 'Solide I.', 'Timova M.', 'Pekin', 'Hard'),         # deux « Timova M. » : départagée par nos résultats, déjà connue
        ('2017-03-03', 'WTA', 'Solide I.', 'Timova M.', 'Doha', 'Hard'),          # deux « Timova M. », rien pour départager : écartée
        ('2017-03-04', 'XXX', 'Sinner J.', 'Alcaraz C.', 'Ailleurs', 'Hard')])    # autre circuit : ignorée
    return r


def completer(tmp_path):
    r = monde(tmp_path)
    Rn = PS.lire_rencontres(r)
    return r, Rn, RP.completer(Rn, r, PS.PSA.cle, PS.PSA.surface_site)


def test_lecture_de_la_source_sans_aucun_prix(tmp_path):
    r = monde(tmp_path)
    L = RP.lire_source(os.path.join(r, 'historique', 'tennis_data.csv.gz'))
    assert len(L) == 11 and L[0][1:] == ('ATP', 'Alcaraz C.', 'Sinner J.', 'Finals', 'Hard')        # le circuit inconnu est ignoré
    assert all(len(x) == 6 for x in L) and '7.77' not in repr(L) and '1.13' not in repr(L)
    assert RP.lire_source(os.path.join(r, 'absent.csv.gz')) == []
    src = (R / 'scripts' / 'rencontres_plus.py').read_text(encoding='utf-8')
    assert 'psw' not in src and 'psl' not in src and 'sackmann' not in src.lower().replace("l'archive jeff sackmann", '').replace("l'archive sackmann", '')
    assert "COLONNES = ('date', 'circuit', 'vainqueur', 'perdant', 'tournoi', 'surface')" in src
    for f in ('bilan_cotes.cle_source', 'cles_site', 'BC.associer(', 'BC.candidats(', 'BC.departager('):     # le rattachement du paquet 1045, réutilisé
        assert f.replace('bilan_cotes.', 'BC.') in src, f


def test_rencontres_itf_et_source(tmp_path):
    r, Rn, bilan = completer(tmp_path)
    sa = frozenset(('carlos alcaraz', 'jannik sinner'))
    assert [(x['jour'], x['tournoi'], x.get('sans_score', False)) for x in Rn[sa]] == [
        ('2026-11-15', 'Paris, France', False), ('2026-11-08', 'Paris, France', False),
        ('2015-06-07', 'French Open', True), ('2014-01-20', 'Australian Open', True)]                        # ± 2 jours : pas deux fois
    x = Rn[sa][2]
    assert (x['g'], x['gn'], x['pn'], x['score'], x['surface'], x['circuit']) == ('jannik sinner', 'Jannik Sinner', 'Carlos Alcaraz', '', 'Clay', 'ATP')
    assert not any(k in x for k in ('psw', 'psl', 'cote')) and '7.77' not in json.dumps(Rn[sa], default=str)
    # « Roddick A. » de 2012 n'est PAS le jeune Alex Roddick des ITF : jamais relié (aucune ligne confirmée par nos résultats)
    assert frozenset(('alex roddick', 'carlos alcaraz')) not in Rn
    # « Unique P. » : un seul joueur, confirmé par la feuille du 01/09/2026 → sa rencontre de 2016 compte
    pu = frozenset(('pablo unique', 'jannik sinner'))
    assert [(x['jour'], x['tournoi']) for x in Rn[pu]] == [('2016-05-05', 'Madrid')]
    assert not any('inconnu' in k for p in Rn for k in p)
    # deux « Timova M. » : la ligne de 2017 n'est comptée pour aucune ; celle de 2026, départagée, était déjà connue
    assert [x['jour'] for x in Rn[frozenset(('maria timova', 'iga solide'))]] == ['2026-10-05']
    assert [x['jour'] for x in Rn[frozenset(('marina timova', 'iga solide'))]] == ['2026-10-01']
    # ITF : marquées, forfait exclu, abandon gardé, une fiche une seule fois
    z = Rn[frozenset(('zed trois', 'yan quatre'))]
    assert len(z) == 3 and all(x['itf'] and x['circuit'] == 'ITF' and x['tournoi'] == 'M15 Testville 3' for x in z) and z[0]['score'] == '6-1 2-0 ab.'
    pa = Rn[frozenset(('pablo unique', 'carlos alcaraz'))]
    assert [(x['jour'], bool(x.get('itf'))) for x in pa] == [('2026-11-27', True), ('2026-09-01', False)]
    assert bilan['itf'] == 8 and bilan['source'] == 3 and bilan['debut_source'] == '2014-01-20' and bilan['debut_itf'] == '2026-11-02'
    assert bilan['deja'] == 5 and bilan['ancres'] == 4                                                      # déjà connues : 3 ATP, 1 doublon, 1 WTA ; ancrés : Alcaraz, Sinner, Unique, Solide


def test_seuil_des_pages(tmp_path):
    """Une page dès 2 rencontres dont au moins une hors ITF ; entre deux joueurs croisés seulement en ITF : 3 au moins."""
    r, Rn, _ = completer(tmp_path)
    S = PS.Site(PS.matchs_publiables(_doc(), '2026-11-24T12:00'))
    S.ajouter_rencontres(Rn)
    assert PS.MIN_RENCONTRES == 2 and PS.MIN_RENCONTRES_ITF == 3
    assert 'yan-deux-vs-zed-un' not in S.faces and 'alex-roddick-vs-tom-jeune' not in S.faces                # 2 rencontres, ITF seulement : pas de page
    assert 'yan-quatre-vs-zed-trois' in S.faces                                                              # 3 rencontres ITF : une page
    assert 'carlos-alcaraz-vs-pablo-unique' in S.faces                                                       # 1 ITF + 1 hors ITF : une page
    assert 'jannik-sinner-vs-pablo-unique' not in S.faces                                                    # une seule rencontre : rien
    assert PS.n_face(S.faces['yan-quatre-vs-zed-trois']) == 3


def test_page_face_complete(tmp_path):
    r, Rn, bilan = completer(tmp_path)
    avant = dict(PS.RENCONTRES), list(PS.RENCONTRES_DEPUIS), dict(PS.RENCONTRES_PLUS), PS.ITF_PAGES[0]
    try:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(Rn)
        PS.RENCONTRES_DEPUIS[0] = '2018-08-01'
        PS.RENCONTRES_PLUS.clear(); PS.RENCONTRES_PLUS.update(bilan)
        import datetime as dt
        import pages_itf as PI
        PS.ITF_PAGES[0] = PI.lire(r, PS.PSA.cle, PS.slug, dt.date(2026, 12, 1), dt.datetime(2026, 12, 1, 12, tzinfo=dt.timezone.utc))
        S = PS.Site(PS.matchs_publiables(_doc(), '2026-11-24T12:00'))
        S.ajouter_rencontres(PS.RENCONTRES)
        h = PS.page_face('carlos-alcaraz-vs-jannik-sinner', S, 'fr').replace('&#x27;', "'")
        en = PS.page_face('carlos-alcaraz-vs-jannik-sinner', S, 'en')
        z = PS.page_face('yan-quatre-vs-zed-trois', S, 'fr').replace('&#x27;', "'")
        p = PS.page_face('carlos-alcaraz-vs-pablo-unique', S, 'fr')
        liste = PS.page_faces('fr', S).replace('&#x27;', "'")
        PS.construire(_doc(), str(tmp_path / 'site'), maintenant='2026-11-24T12:00')
    finally:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(avant[0]); PS.RENCONTRES_DEPUIS[:] = avant[1]
        PS.RENCONTRES_PLUS.clear(); PS.RENCONTRES_PLUS.update(avant[2]); PS.ITF_PAGES[0] = avant[3]
    # 4 rencontres : 2 des feuilles (score), 2 du grand circuit d'avant (vainqueur, tournoi, surface, date, sans score)
    assert '<b>3 – 1</b>' in h and 'Carlos Alcaraz · toutes leurs rencontres connues' in h
    assert 'French Open · terre battue · 7 juin 2015 · score non relevé' in h and 'Australian Open · dur · 20 janvier 2014 · score non relevé' in h
    assert 'circuits ATP et WTA depuis 2014 (avant août 2018 : le vainqueur, sans le score), Challenger depuis août 2018, ITF depuis novembre 2026' in h
    assert 'ATP and WTA tours since 2014 (before August 2018: the winner, without the score)' in en and 'score not recorded' in en
    assert 'href="/match/2026-11-15_js_ca">✓ Carlos Alcaraz</a>' in h                                        # analysée par l'algo : le lien reste
    assert 'pronostics de l\'algo</title>' in h
    # paire croisée seulement en ITF : marquée ITF, reliée à la page du tournoi, jamais « pronostics »
    assert '<title>Yan Quatre – Zed Trois : face-à-face, tous leurs matchs et scores</title>' in z
    assert '<a href="/itf/tournoi/m15-testville-3-2026" style="font-weight:400">ITF M15 Testville 3</a> · 8e · terre battue · 25 novembre 2026' in z
    assert 'ITF : résultats seulement, l’algo ne publie aucun pronostic ITF.' in z and '🎾 ITF · Face-à-face' in z
    assert "pas l'ITF" in z and 'pronostic' not in z.replace('aucun pronostic ITF', '')
    assert '>ITF M15 Testville 3</a> · finale' in p and 'Paris, France · Final · dur · 1 septembre 2026' in p   # ITF et hors ITF dans la même liste
    assert "ITF depuis novembre 2026 (entre deux joueurs qui ne se sont croisés qu'en ITF : au moins 3 rencontres)" in liste
    for mot in ('7.77', '1.13', 'psw', 'psl', 'Pinnacle', 'marché', 'odds'):
        assert mot not in h + en + z + p + liste, mot
    for x in (h, z, p):
        assert 'cote' not in x.replace('cote juste', ''), 'cote'
    s = tmp_path / 'site'
    assert (s / 'face-a-face' / 'yan-quatre-vs-zed-trois.html').exists() and (s / 'en' / 'face-a-face' / 'carlos-alcaraz-vs-pablo-unique.html').exists()
    assert not (s / 'face-a-face' / 'yan-deux-vs-zed-un.html').exists()
    assert '/face-a-face/yan-quatre-vs-zed-trois</loc>' in (s / 'sitemap.xml').read_text(encoding='utf-8')


def test_sans_ajout_les_textes_d_avant(tmp_path):
    """Rien d'ajouté (pas de résultats ITF, pas de source) : la page garde « ATP, WTA et Challenger depuis … » (618)."""
    assert PS.RENCONTRES_PLUS == {} and PS.couverture_txt('toutes_s', 'fr') is None
    r = str(tmp_path / 'vide')
    os.makedirs(r)
    Rn = {}
    b = RP.completer(Rn, r, PS.PSA.cle, PS.PSA.surface_site)
    assert Rn == {} and b['itf'] == 0 and b['source'] == 0 and b['debut_source'] is None


def test_branchement():
    s = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert 'RP.completer(RENCONTRES, racine, PSA.cle, PSA.surface_site)' in s
    assert s.index('MOMENTS.update(lire_moments(RENCONTRES, PROFILS))') < s.index('RP.completer(RENCONTRES')   # les moments clés restent sur les feuilles
    assert 'MIN_RENCONTRES_ITF = 3' in s
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert '            scripts/rencontres_plus.py\n' in y and '            scripts/bilan_cotes.py\n' in y and '            historique/tennis_data.csv.gz\n' in y
