"""996 (14/12/2026) — PRÉPARER L'OPEN D'AUSTRALIE 2027. Ce qui a été corrigé après l'audit, sur des données fabriquées :
  1. le défi de l'Arena pendant le concours : la journée ouvre la veille à midi (les matchs de Melbourne se jouent la
     nuit en France), les deux matchs offerts du lendemain restent hors du défi, et un match du défi ne devient jamais
     le match du jour ; hors concours, rien ne change ;
  2. qualifications sans tour connu : 2 sets gagnants (garde-fou de calendrier), jamais 5 sets ;
  3. page du tournoi et actus : chaque match rangé dans SA journée à Melbourne (les qualifications commencent à 23 h
     UTC la veille), l'heure de Paris en français, le concours annoncé, aucun mot interdit ;
  4. tableau simulé : une rencontre que la chaîne de l'algo ne rend pas ne laisse plus le tableau « partiel » pour
     toujours ; un nom rendu avec une autre écriture est rangé sous le nom du tableau ;
  5. mêmes dates partout (page, concours, tableau, actus, bouton de l'accueil), toutes en 2027.
Aucune donnée réelle, aucun réseau ; pas de yaml / PIL / sklearn / scipy."""
import datetime as dt
import importlib.util
import json
import os
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, os.path.join(R, d))
import actus_gc as AG  # noqa: E402
import pages_seo as PS  # noqa: E402
import pronostics_du_jour as PJ  # noqa: E402
import tableau_tournoi as TT  # noqa: E402
import vitrine as V  # noqa: E402

G = next(g for g in PS.GRANDS_CHELEMS if g['slug'] == 'open-australie-2027')
INTERDITS = ('marché', 'pinnacle', 'value', 'bookmaker', 'parie ', 'pariez', 'mise sur', 'bet on')


def _lire(*chemin):
    with open(os.path.join(R, *chemin), encoding='utf-8') as f:
        return f.read()


def _utc(s):
    return dt.datetime.fromisoformat(s + ':00+00:00')


# ------------------------------------------------------------------ 1. le défi pendant le concours (heure de Melbourne)
@pytest.mark.parametrize('instant, attendu', [
    ('2027-01-15T15:00', '2027-01-15'),      # avant le concours : la journée de Paris
    ('2027-01-16T10:59', '2027-01-16'),      # 11 h 59 à Paris, la veille du premier jour
    ('2027-01-16T11:00', '2027-01-17'),      # midi à Paris : la première journée du concours ouvre
    ('2027-01-16T23:30', '2027-01-17'),
    ('2027-01-17T10:59', '2027-01-17'),      # la journée dure jusqu'au lendemain midi
    ('2027-01-17T11:00', '2027-01-18'),
    ('2027-01-31T10:59', '2027-01-31'),
    ('2027-01-31T11:00', '2027-01-31'),      # dernier jour : jusqu'à minuit, jamais de retour en arrière
    ('2027-01-31T22:59', '2027-01-31'),
    ('2027-01-31T23:00', '2027-02-01'),      # minuit à Paris : la journée redevient celle de Paris
    ('2027-02-01T15:00', '2027-02-01'),
])
def test_jour_du_defi(instant, attendu):
    assert V.jour_defi(_utc(instant)) == attendu


def test_jour_du_defi_ne_recule_jamais():
    t, avant = _utc('2027-01-15T00:00'), ''
    while t < _utc('2027-02-03T00:00'):
        j = V.jour_defi(t)
        assert j >= avant, t
        avant = j
        t += dt.timedelta(minutes=30)


def _m(uid, tournoi, h, a, debut, circuit='ATP'):
    return {'uid': uid, 'home': h, 'away': a, 'tournoi': tournoi, 'circuit': circuit, 'debut': debut, 'cles': [h, a],
            'combinaison': {'p_home': 0.6}}


def _nuit_de_melbourne():
    """La journée du 20 janvier à Melbourne : de 0 h à 9 h UTC le 20 (1 h → 10 h à Paris). j0 est le plus fort."""
    etat = {'joueurs': {f'j{i}': {'elo': 2000 - 10 * i} for i in range(40)}}
    ms = [_m(f'aoh{i}', 'Australian Open Men Singles', f'j{2 * i}', f'j{2 * i + 20}', f'2027-01-20T0{i}:00') for i in range(5)]
    ms += [_m(f'aof{i}', 'Australian Open Women Singles', f'j{2 * i + 1}', f'j{2 * i + 21}', f'2027-01-20T0{i + 1}:30', 'WTA')
           for i in range(4)]
    ms += [_m('ch0', 'ATP Challenger X', 'j10', 'j11', '2027-01-20T14:00', 'CH')]
    return etat, ms


def test_defi_ouvert_la_veille_a_midi():
    etat, ms = _nuit_de_melbourne()
    # le 19 à 10 h (Paris) : la journée du 20 n'est pas ouverte, et aucun de ces matchs n'est « du 19 »
    d0 = V.choisir_defi(ms, etat, _utc('2027-01-19T09:00'), None, {}, {})
    assert d0['jour'] == '2027-01-19' and d0['matchs'] == []
    # le 19 à 14 h (Paris) : la journée du 20 est ouverte, 5 matchs du tournoi, bien avant leur début (la nuit)
    d = V.choisir_defi(ms, etat, _utc('2027-01-19T13:00'), None, d0, {})
    uids = [x['uid'] for x in d['matchs']]
    assert d['jour'] == '2027-01-20' and len(uids) == 5 and all(u.startswith('ao') for u in uids)
    assert all(V.jour_paris(x['debut']) == '2027-01-20' for x in d['matchs'])
    assert all(d['passes'][u]['jour'] == '2027-01-20' for u in uids)       # le jour noté reste dans les dates du concours
    # les deux matchs qui seront offerts le 20 (plus belle affiche, puis celle de l'autre circuit) restent hors du défi
    prevus = V.offerts_prevus(ms, etat, '2027-01-20')
    assert prevus == {'aoh0', 'aof0'} and not prevus & set(uids)
    # le soir et la nuit, la liste ne bouge plus ; le lendemain matin elle est toujours celle du 20
    d2 = V.choisir_defi(ms, etat, _utc('2027-01-19T22:00'), None, d, {})
    d3 = V.choisir_defi(ms, etat, _utc('2027-01-20T07:00'), None, d2, {})
    assert [x['uid'] for x in d2['matchs']] == uids == [x['uid'] for x in d3['matchs']] and d3['jour'] == '2027-01-20'


def test_match_du_jour_jamais_dans_le_defi_ouvert_la_veille():
    etat, ms = _nuit_de_melbourne()
    minuit = _utc('2027-01-19T23:23')                       # 0 h 23 le 20, à Paris
    assert V.choisir_match_du_jour(ms, etat, minuit)['uid'] == 'aoh0'                     # règle habituelle
    assert V.choisir_match_du_jour(ms, etat, minuit, None, ['aoh0', 'aof0'])['uid'] == 'aoh1'   # déjà au défi : le suivant
    # hors concours, le choix du match du jour est appelé sans rien écarter : rien ne change
    src = _lire('simulateur', 'vitrine.py')
    assert "veille_ouverte = bool((concours_du_jour(aujourdhui) or {}).get('ouvre_veille_h'))" in src
    assert 'if veille_ouverte else (),' in src and 'jour=jour_defi(maintenant))' in src


def test_hors_concours_le_defi_ne_change_pas():
    etat = {'joueurs': {f'j{i}': {'elo': 2000 - 10 * i} for i in range(20)}}
    ms = [_m(f'm{i}', 'Doha Men Singles', f'j{i}', f'j{i + 10}', '2027-02-10T15:00') for i in range(6)]
    d = V.choisir_defi(ms, etat, _utc('2027-02-10T13:00'), None, {}, {})
    assert d['jour'] == '2027-02-10' and [x['uid'] for x in d['matchs']] == ['m0', 'm1', 'm2', 'm3', 'm4']
    demain = V.choisir_defi(ms, etat, _utc('2027-02-09T13:00'), None, {}, {})
    assert demain['jour'] == '2027-02-09' and demain['matchs'] == []        # jamais ouvert la veille hors concours


def test_meme_regle_des_deux_cotes():
    c = V.CONCOURS_DEFI[0]
    conc, arena = _lire('workers', 'algo', 'concours.js'), _lire('workers', 'algo', 'arena.js')
    assert f"du: '{c['du']}', au: '{c['au']}'" in conc and f"ouvre_veille_h: {c['ouvre_veille_h']}," in conc
    assert 'export function jourDefi(' in conc and 'const aujourdhui = jourDefi(maintenant);' in arena
    assert 'const CJ = concoursDuJour(aujourdhui);' in arena             # les matchs du tournoi avant basket et foot
    page = _lire('algo', 'arena.html')
    assert 'ouvre la veille à midi' in page and 'open at noon (Paris time) the day before' in page
    assert 'function jourIci()' in page


# ------------------------------------------------------------------ 2. qualifications sans tour connu
H, F = 'Australian Open Men Singles', 'Australian Open Women Singles'


@pytest.mark.parametrize('tournoi, tour, debut, attendu, sets', [
    (H, None, '2027-01-10T23:00', 'Qualification', 2),            # 1er match des qualifications (10 h à Melbourne)
    (H, None, '2027-01-14T05:00', 'Qualification', 2),
    (H, '', '2027-01-12T02:00', 'Qualification', 2),
    (H, None, '2027-01-17T00:00', None, 3),                       # tableau final : 3 sets gagnants, comme avant
    (H, None, '2027-01-25T08:00', None, 3),
    (H, 'Round of 128', '2027-01-12T02:00', 'Round of 128', 3),   # un tour connu n'est jamais remplacé
    (H, 'Qualification round 2', '2027-01-12T02:00', 'Qualification round 2', 2),
    (H + ' Qualifying', None, '2027-06-01T10:00', 'Qualification', 2),   # le nom du tournoi le dit
    (F, None, '2027-01-12T02:00', 'Qualification', 2),
    (F, None, '2027-01-18T02:00', None, 2),
    ('Brisbane Men Singles', None, '2027-01-12T02:00', None, 2),  # pas un Grand Chelem : rien
    ('Wimbledon Men Singles', None, '2027-06-22T10:00', None, 3),  # pas de dates connues : comme avant
])
def test_qualifications_par_calendrier(tournoi, tour, debut, attendu, sets):
    t = PJ.tour_par_calendrier(tournoi, tour, dt.datetime.fromisoformat(debut))
    assert t == attendu
    assert PJ.sets_gagnants(tournoi, t) == sets
    assert PJ.qualification_gc(tournoi, t) == (attendu is not None and 'qualif' in attendu.lower())


def test_calendrier_des_qualifications_dans_les_dates_de_la_page():
    motif, du, au = PJ.QUALIFS_GC_DATES[0]
    assert motif.search(H) and du[:10] <= G['qualifs'] and au[:10] < G['debut'] and au > G['qualifs']
    assert 'tour_par_calendrier(x[\'tournoi\'], tour_du_match(h, a, x[\'debut\']), x[\'debut\'])' in _lire('simulateur', 'pronostics_du_jour.py')
    # une date mal écrite ne casse rien
    assert PJ.tour_par_calendrier(H, None, 'pas une date') is None and PJ.tour_par_calendrier(H, None, None) is None


def test_score_des_qualifications_accepte_en_deux_sets():
    import nos_resultats as NR
    assert NR.gagnant_score('6-4 6-4', 2 * PJ.sets_gagnants(H, 'Qualification') - 1) == 'home'
    assert NR.gagnant_score('6-4 6-4', 5) is None            # ce qui arrivait : score refusé au meilleur des 5


# ------------------------------------------------------------------ 3. page du tournoi et actus
def _av(uid, debut, tournoi=H, circuit='ATP'):
    return {'uid': uid, 'home': 'Alpha Un', 'away': 'Beta Deux', 'tournoi': tournoi, 'circuit': circuit, 'debut': debut, 'p_home': 0.71}


def test_jour_du_tournoi_a_melbourne():
    assert PS.jour_tournoi(G, {'debut': '2027-01-10T23:00'}) == '2027-01-11'     # 10 h le 11 à Melbourne
    assert PS.jour_tournoi(G, {'debut': '2027-01-17T00:00'}) == '2027-01-17'     # 11 h le 17
    assert PS.jour_tournoi(G, {'debut': '2027-01-31T08:30'}) == '2027-01-31'     # finale messieurs, 19 h 30
    assert PS.jour_tournoi({}, {'debut': '2027-01-10T23:00'}) == '2027-01-10'    # sans décalage : le jour UTC
    assert PS.jour_tournoi(G, {'debut': None}) == ''
    assert PS._du_gc(G, _av('a', '2027-01-10T23:00')) and not PS._du_gc(G, _av('a', '2027-01-10T12:00'))
    assert PS._du_gc(G, _av('a', '2027-01-31T08:30')) and not PS._du_gc(G, _av('a', '2027-01-31T14:00'))
    assert not PS._du_gc(G, _av('a', '2027-01-12T02:00', 'Adelaide Men Singles'))


def test_page_du_tournoi_qualifications_heure_de_paris_et_concours():
    S = PS.Site([])
    S.a_venir = [_av('2027-01-10_alpha_beta', '2027-01-10T23:00'), _av('2027-01-17_alpha_beta', '2027-01-17T00:00')]
    fr = PS.page_grand_chelem(G, S, 'fr', '2027-01-10')
    assert fr.count('Alpha Un – Beta Deux') == 2                              # le 1er match des qualifications y est
    assert '11 janvier 2027 · 00:00, heure de Paris' in fr and '17 janvier 2027 · 01:00, heure de Paris' in fr
    assert ' UTC</small>' not in fr and '71' not in fr                        # ni heure à convertir, ni % à venir
    assert 'href="/arena"' in fr and 'ouvre la veille à midi' in fr and 'Gratuit, sans mise' in fr
    en = PS.page_grand_chelem(G, S, 'en', '2027-01-10')
    assert 'January 10, 2027 · 23:00 UTC' in en and 'href="/en/arena"' in en and 'Free, no stake' in en
    for h in (fr, en):
        bas = h.lower()
        for mot in INTERDITS:
            assert mot not in bas, mot
    apres = PS.page_grand_chelem(G, PS.Site([]), 'fr', '2027-02-02')          # après la finale : plus de concours
    assert 'href="/arena"' not in apres and 'Le tournoi est terminé' in apres


def test_format_et_horaires_annonces():
    fr = PS.page_grand_chelem(G, PS.Site([]), 'fr', '2026-12-20')
    assert 'Messieurs : 3 sets gagnants' in fr and 'Dames : 2 sets gagnants' in fr and '128 joueurs et 128 joueuses' in fr
    assert "10 heures d&#x27;avance sur Paris" in fr or "10 heures d'avance sur Paris" in fr
    # Melbourne (UTC+11) contre Paris (UTC+1) en janvier : 11 h sur place = 0 h UTC = 1 h à Paris
    assert G['utc_h'] == 11 and G['heures'][:2] == ('1 h', '9 h') and G['tableau_utc'] == '2027-01-17T00:00:00Z'


def _joue(uid, debut, h, a, p=0.7, gagnant='home'):
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'circuit': 'ATP', 'tournoi': H, 'p_affiche': p,
            'reel': {'gagnant': gagnant, 'score': '6-4 6-4'}}


def test_actus_des_qualifications_par_journee_de_melbourne():
    # première journée des qualifications : un match à 23 h UTC le 10 (10 h le 11 à Melbourne) et deux le 11
    ms = [_joue('2027-01-10_a_b', '2027-01-10T23:00', 'A', 'B'), _joue('2027-01-11_c_d', '2027-01-11T02:00', 'C', 'D'),
          _joue('2027-01-11_e_f', '2027-01-11T05:00', 'E', 'F', gagnant='away')]
    A = AG.actus([G], ms, [], {'histoire': {}, 'journal': {}}, PS.p_annonce, PS.pc, {}, '2027-01-11')
    q = [a for a in A if a['type'] == 'qualifications']
    assert [a['slug'] for a in q] == ['open-australie-2027-qualifications-1'] and q[0]['date'] == '2027-01-11'
    assert '3 matchs' in q[0]['desc']['fr'] and '2 vainqueurs trouvés sur 3' in q[0]['desc']['fr']
    t = json.dumps(q[0]['blocs'], ensure_ascii=False).lower() + q[0]['titre']['fr'].lower()
    for mot in INTERDITS + ('cote',):
        assert mot not in t, mot
    assert AG._jour_gc({}, ms[0]) == '2027-01-10' and AG._jour_gc(G, ms[0]) == '2027-01-11'


# ------------------------------------------------------------------ 4. tableau simulé
def _fabrique():
    spec = importlib.util.spec_from_file_location('t573', os.path.join(R, 'tests', 'test_tableau_tournoi_573.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_rencontre_sans_reponse_de_l_algo_ne_bloque_plus_le_tableau():
    T5 = _fabrique()
    force = {T5.nom(i): 1.06 ** (128 - i) for i in range(128)}
    inconnu = T5.nom(9)                                       # un joueur que la chaîne ne rapproche d'aucun autre
    appels = []

    def algo(racine, demandes, tournoi, maintenant):
        appels.append(len(demandes))
        return {(a, b): force[a] / (force[a] + force[b]) for a, b, r, t in demandes if inconnu not in (a, b)}

    p_elo = lambda a, b: force[a] / (force[a] + force[b])  # noqa: E731
    cache, t0 = {}, dt.datetime(2027, 1, 15, 10)
    bloc, n = TT.un_circuit(R, 'ATP', {'tournoi': H}, T5.wikitext(), cache, t0, 10_000, p_elo=p_elo, algo=algo)
    assert bloc['statut'] == 'pret'                           # avant : « partiel » pour toujours
    k = bloc['calcul']
    assert k['sans_algo'] > 0 and k['manquantes'] == 0 and k['repli'] >= k['sans_algo']
    assert len(bloc['joueurs']) == 128 and abs(sum(j['p'][-1] for j in bloc['joueurs']) - 100) < 0.5
    moi = next(j for j in bloc['joueurs'] if j['n'] == inconnu)
    assert 0 < moi['p'][0] < 100                              # il garde un % (repli), ni 0 ni 100
    essais = [x for x in cache.values() if x.get('p') is None]
    assert len(essais) == k['sans_algo'] and all(x['essais'] == 1 for x in essais)
    assert TT.p_lu(cache, inconnu, T5.nom(8)) is None
    # passage suivant, une heure après : rien n'est redemandé ; après FRAIS_H, un nouvel essai
    _, n2 = TT.un_circuit(R, 'ATP', {'tournoi': H}, T5.wikitext(), cache, t0 + dt.timedelta(hours=1), 10_000, p_elo=p_elo, algo=algo)
    assert n2 == 0 and len(appels) == 1
    TT.un_circuit(R, 'ATP', {'tournoi': H}, T5.wikitext(), cache, t0 + dt.timedelta(hours=TT.FRAIS_H + 2), 10_000, p_elo=p_elo, algo=algo)
    assert max(x.get('essais', 0) for x in cache.values()) == 2
    # la version publique ne dit rien de plus qu'avant
    lib = TT.libre({'circuits': {'ATP': bloc}})
    assert set(lib['circuits']['ATP']) <= {'statut', 'tour', 'tours', 'taille', 'joueurs', 'total', 'places', 'avance'}


def test_nom_rendu_autrement_range_sous_le_nom_du_tableau():
    assert TT._cle_nom('Félix Auger-Aliassime') == TT._cle_nom('Auger Aliassime Felix')
    T5 = _fabrique()
    force = {T5.nom(i): 1.06 ** (128 - i) for i in range(128)}
    autre = lambda n: 'Evrard Felix' if n == 'Félix Évrard' else n  # noqa: E731 — la chaîne rend un nom sans accents, inversé

    def algo(racine, demandes, tournoi, maintenant):
        return {(autre(a), autre(b)): force[a] / (force[a] + force[b]) for a, b, r, t in demandes}

    cache = {}
    bloc, _ = TT.un_circuit(R, 'ATP', {'tournoi': H}, T5.wikitext(), cache, dt.datetime(2027, 1, 15, 10), 10_000,
                            p_elo=lambda a, b: .5, algo=algo)
    assert bloc['statut'] == 'pret' and bloc['calcul']['sans_algo'] == 0
    q = TT.p_lu(cache, 'Félix Évrard', T5.nom(4))             # place 5 contre place 4 au 1er tour
    assert q == pytest.approx(force['Félix Évrard'] / (force['Félix Évrard'] + force[T5.nom(4)]), abs=1e-4)
    assert not any('Evrard Felix' in k for k in cache)


def test_tableau_a_128_cinq_sets_et_periode():
    t = next(x for x in TT.TOURNOIS if x['cle'] == 'ao-2027')
    for c in ('ATP', 'WTA'):
        conf = TT.conf_circuit(t, c)
        assert conf['taille'] == 128 and TT.places(conf['taille']) == 128 and conf['cinq_sets'] == (c == 'ATP')
        assert conf['page'].startswith('2027 Australian Open – ') and PJ.NR.grand_chelem(conf['tournoi'])
    assert PJ.sets_gagnants(t['circuits']['ATP']['tournoi'], 'Round of 128') == 3
    assert PJ.sets_gagnants(t['circuits']['WTA']['tournoi'], 'Round of 128') == 2
    assert TT.tours_de(128)[0] == TT.TOURS and len(TT.tours_de(128)[1]) == 7
    assert t['du'] <= '2027-01-14' and t['au'] >= G['fin']    # calcul actif du tirage à la finale
    assert not TT.actif(t, dt.datetime(2027, 1, 8)) and TT.actif(t, dt.datetime(2027, 1, 14, 6)) and TT.actif(t, dt.datetime(2027, 1, 31, 12))


# ------------------------------------------------------------------ 5. mêmes dates partout, en 2027
def test_memes_dates_partout():
    c, conc = V.CONCOURS_DEFI[0], _lire('workers', 'algo', 'concours.js')
    assert (G['qualifs'], G['debut'], G['fin']) == ('2027-01-11', '2027-01-17', '2027-01-31')
    assert (c['du'], c['au']) == (G['debut'], G['fin'])
    assert f"limite_champion: '{G['tableau_utc']}'" in conc and "tableau: 'site/algo/tableau_ao.json'" in conc
    assert G['tableau'] == '/tableau_ao.json' and "'/tableau_ao.json': 'tableau_ao.json'" in _lire('workers', 'algo', 'worker.js')
    a = AG.ACTUS[G['slug']]
    assert a['tableau'] == 'ao-2027' == c['cle'] and all(d < G['debut'] for d in a['preparation'] + a['dates_histoire'])
    assert dt.date.fromisoformat(G['debut']).weekday() == 6 and dt.date.fromisoformat(G['qualifs']).weekday() == 0   # dimanche, lundi
    assert dt.date.fromisoformat(G['finale_f']).weekday() == 5 and G['finale_h'] == G['fin']
    for f in (('scripts', 'actus_gc.py'), ('workers', 'algo', 'concours.js'), ('workers', 'algo', 'annonces.js')):
        assert 'open-australie-2026' not in _lire(*f) and 'ao-2026' not in _lire(*f)


def test_bouton_de_l_accueil_visible_pendant_tout_le_tournoi():
    i = _lire('algo', 'index.html')
    m = re.search(r"d >= '(\d{4}-\d\d-\d\d)' && d <= '(\d{4}-\d\d-\d\d)'\) \{ g\.hidden = false;", i)
    assert m and m.group(1) <= '2026-12-14' and m.group(1) < G['qualifs'] and m.group(2) > G['fin']
    assert 'id="b-gc" href="/grand-chelem/open-australie-2027"' in i and 'id="gc-lien" hidden' in i
    assert i.count('/grand-chelem/open-australie-2027') >= 4 and 'open-australie-2026' not in i
    assert PS.grands_chelems_ouverts('2026-12-14') == [G] and PS.grands_chelems_ouverts('2027-03-01') == [G]   # page gardée ensuite


def test_video_du_matin_et_annonce():
    w = _lire('workers', 'algo', 'worker.js')
    assert 'export function choixVideoMatin(site, maintenant = Date.now())' in w and "return 'commence';" in w
    an = _lire('workers', 'algo', 'annonces.js')
    assert 'chaque journée ouvre la veille à midi' in an
    for mot in ('cote', 'odds', 'marché', 'Pinnacle'):
        assert mot not in an.split('export function mailConcoursAO')[1].split('const MAILS')[0], mot


# ------------------------------------------------------------------ 6. le journal du tableau simulé (actu « le tableau est connu »)
def test_journal_du_depot_sans_faux_tirage():
    """Les tests écrivaient un faux top 3 (« Joueur AA ») dans algo/tableau_journal.json, commité avec chaque paquet :
    l'actu « le tableau est connu » sortait dès décembre. Le fichier du dépôt ne contient rien d'avant le tournoi."""
    J = json.loads(_lire('algo', 'tableau_journal.json'))
    t = next(x for x in TT.TOURNOIS if x['cle'] == 'ao-2027')
    for cle, jours in J.items():
        if cle.startswith('_'):                               # 1001 : « _tableaux », le tirage officiel
            continue
        for d, lignes in jours.items():
            assert cle != 'ao-2027' or t['du'] <= d <= t['au'], (cle, d)
            assert 'Joueur A' not in json.dumps(lignes, ensure_ascii=False), (cle, d)
    A = AG.actus([G], [], [], AG.lire(R), PS.p_annonce, PS.pc, {}, '2026-12-14')
    assert not [a for a in A if a['type'] == 'tirage']


def test_journal_seulement_pendant_le_tournoi(tmp_path):
    lib = TT.libre({'circuits': {'ATP': {'statut': 'pret', 'tour': 'Round of 128', 'joueurs': [
        {'n': f'J{i}', 't': i + 1, 'p': [90, 50, 30, 20, 10, 5, 2.0 - i / 10]} for i in range(5)]}}})
    periode = ('2027-01-09', '2027-02-01')
    assert not TT.noter_journal(str(tmp_path), 'ao-2027', lib, dt.datetime(2026, 12, 14, 9), periode)     # essai forcé en décembre
    assert not (tmp_path / 'algo' / 'tableau_journal.json').exists()
    assert TT.noter_journal(str(tmp_path), 'ao-2027', lib, dt.datetime(2027, 1, 14, 9), periode)
    assert list(json.load(open(tmp_path / 'algo' / 'tableau_journal.json'))['ao-2027']) == ['2027-01-14']
    assert "noter_journal(racine, t['cle'], libre(doc), maintenant, (t['du'], t['au']))" in _lire('simulateur', 'tableau_tournoi.py')
    assert "TT.JOURNAL = os.path.join(d, 'tableau_journal.json')" in _lire('tests', 'test_tableau_tournoi_573.py')


def test_actu_du_tirage_ignore_un_jour_d_avant_le_tournoi():
    top = lambda n: {'tour': 'Round of 128', 'statut': 'pret', 'top': [[n, '1', 20.0], ['B', '2', 15.0], ['C', '3', 10.0]]}  # noqa: E731
    faux = {'ao-2027': {'2026-12-07': {'ATP': top('Joueur AA'), 'WTA': top('Joueur AA')}}}
    D = {'histoire': {}, 'journal': faux}
    assert AG.actus([G], [], [], D, PS.p_annonce, PS.pc, {}, '2027-01-20') == []
    vrai = {'ao-2027': {**faux['ao-2027'], '2027-01-14': {'ATP': top('Vrai Favori'), 'WTA': top('Vraie Favorite')}}}
    A = AG.actus([G], [], [], {'histoire': {}, 'journal': vrai}, PS.p_annonce, PS.pc, {}, '2027-01-20')
    assert [(a['type'], a['date']) for a in A] == [('tirage', '2027-01-14')]
    assert 'Vrai Favori et Vraie Favorite' in A[0]['desc']['fr'] and 'Joueur AA' not in json.dumps(A[0]['blocs'], ensure_ascii=False)
    assert AG.actus([G], [], [], {'histoire': {}, 'journal': vrai}, PS.p_annonce, PS.pc, {}, '2027-01-13') == []   # pas avant le jour du tirage
    assert AG.journal_du_tournoi({'x': 1}, 'ao-2027', {}) == {'x': 1}
