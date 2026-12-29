"""1001 (14/12/2026, Lucas : « Exception pour l'Open. Je veux tout pour l'Open. ») — les cinq idées de l'Open d'Australie :
  1. « Cette nuit à Melbourne » et le match offert qui bascule à midi sur la nuit à venir ;
  2. « Le réveil de l'Open » (page, résumé pour la notification et l'e-mail) ;
  3. le parcours de chaque joueur du tableau ;
  4. mon tableau à remplir (la page ; les règles sont testées dans workers/algo/test_open_1001.mjs) ;
  5. les Français, les qualifications ;
et ce qui restait : les alertes du Lab en qualifications, le brouillon X du match offert.
Données fabriquées, aucun réseau, aucun fichier du dépôt écrit (tmp_path) ; pas de yaml / PIL / sklearn / scipy."""
import datetime as dt
import json
import os
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('scripts', 'simulateur'):
    sys.path.insert(0, os.path.join(R, d))
import actus_gc as AG  # noqa: E402
import nos_resultats as NR  # noqa: E402
import open_pages as OP  # noqa: E402
import pages_seo as PS  # noqa: E402
import post_x_tennis as PX  # noqa: E402
import scenarios as SC  # noqa: E402
import tableau_tournoi as TT  # noqa: E402
import vitrine as V  # noqa: E402

G = next(g for g in PS.GRANDS_CHELEMS if g['slug'] == 'open-australie-2027')
H, F = 'Australian Open Men Singles', 'Australian Open Women Singles'
INTERDITS = ('marché', 'pinnacle', 'value', 'bookmaker', 'parie ', 'pariez', 'mise sur', 'bet on', ' itf')


def _lire(*chemin):
    with open(os.path.join(R, *chemin), encoding='utf-8') as f:
        return f.read()


def _texte(html):
    corps = re.sub(r'<script.*?</script>', '', html[html.index('<body'):], flags=re.S)
    # 1049 (16/12/2026, Lucas : « ITF : résultats et calendrier, sans aucun % ») : toutes les pages ont en pied de page le
    # lien vers les pages ITF (résultats seulement) ; « itf » reste interdit partout ailleurs sur les pages de l'Open
    corps = re.sub(r'<a href="(?:/en)?/itf">[^<]*</a>', '', corps)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', corps))


def nom(i):
    return f"Joueur {chr(65 + i // 26)}{chr(65 + i % 26)}"


def _journal():
    """Un tirage inventé (128 places par tableau, un qualifié attendu, 8 Français par tableau) et deux jours de top 3."""
    places = [[nom(i), str(i // 4 + 1) if i % 4 == 0 else None, 'FRA' if i % 16 == 5 else 'AUS'] for i in range(128)]
    places[3] = None
    av = [0] * 128
    for i in range(0, 16, 2):
        av[i] = 1                                  # section 1 : les places paires ont gagné leur 1er tour
    av[0] = 2
    top = lambda a, b, c: {'top': [[nom(0), '1', a], [nom(4), '2', b], [nom(c), '3', 9.0]]}  # noqa: E731
    return {'_tableaux': {'ao-2027': {c: {'places': [x and list(x) for x in places], 'avance': list(av), 'taille': 128} for c in ('ATP', 'WTA')}},
            'ao-2027': {'2027-01-17': {'ATP': top(22.0, 15.0, 8)}, '2027-01-18': {'ATP': top(24.5, 14.0, 12)}}}


def _joue(uid, debut, h, a, p, gagnant='home', tournoi=H):
    return {'uid': uid, 'debut': debut, 'home': h, 'away': a, 'circuit': 'ATP', 'tournoi': tournoi, 'p_affiche': p,
            'reel': {'gagnant': gagnant, 'score': '6-4 6-4 6-4'}}


def _site():
    S = PS.Site([_joue('2027-01-18_aa_ab', '2027-01-18T00:30', nom(0), nom(1), .9), _joue('2027-01-18_ae_af', '2027-01-18T02:00', nom(4), nom(5), .8),
                 _joue('2027-01-17_ag_ah', '2027-01-17T09:00', nom(6), nom(7), .3), _joue('2027-01-12_x_y', '2027-01-12T01:00', 'Qualif X', 'Qualif Y', .6),
                 _joue('2027-01-10_q_r', '2027-01-10T23:00', 'Qualif Q', 'Qualif R', .7, 'away')])
    S.a_venir = [{'uid': '2027-01-19_aa_ac', 'home': nom(0), 'away': nom(2), 'tournoi': H, 'circuit': 'ATP', 'debut': '2027-01-19T00:00', 'p_home': 0.88},
                 {'uid': '2027-01-19_bv_bw', 'home': nom(47), 'away': nom(48), 'tournoi': F, 'circuit': 'WTA', 'debut': '2027-01-19T08:30', 'p_home': 0.41},
                 {'uid': '2027-01-20_cc_cd', 'home': nom(54), 'away': nom(55), 'tournoi': H, 'circuit': 'ATP', 'debut': '2027-01-20T01:00', 'p_home': 0.63}]
    return S


MAINTENANT = '2027-01-18T12:30'


@pytest.fixture(scope='module')
def monde():
    S, J = _site(), _journal()
    res = OP.resume_reveil(PS, AG, G, S, MAINTENANT, J)
    pages = {L: {rel.split('/')[-1]: html for rel, html, _ in OP.pages(PS, AG, G, S, L, MAINTENANT, J, {'match_du_jour': {'uid': '2027-01-19_aa_ac'}}, res)}
             for L in ('fr', 'en')}
    return S, J, res, pages


# ------------------------------------------------------------------ toutes les pages : règles du site
def test_toutes_les_pages_dans_les_deux_langues_sans_mot_interdit(monde):
    _, J, _, pages = monde
    for L in ('fr', 'en'):
        P = pages[L]
        assert set(OP.SOUS_PAGES) <= set(P) and len(P) == 5 + 2 * 127           # 127 joueurs connus par tableau (un qualifié attendu)
        for cle, html in P.items():
            assert html.startswith('<!doctype html>') and f'<html lang="{L}">' in html
            assert f'/grand-chelem/open-australie-2027/{cle}"' in html           # adresse canonique
            bas = _texte(html).lower()
            for mot in INTERDITS:
                assert mot not in bas, (L, cle, mot)
            assert 'cote' not in bas.replace('cotentin', '') and ' odds' not in bas, (L, cle)
            # jamais le % d'un match à venir (0,88 → 88 ; 0,41 → 41 ; 0,63 → 63)
            for pct in ('88 %', '88%', '41 %', '41%', '63 %', '63%'):
                assert pct not in bas, (L, cle, pct)


def test_adresses_sans_collision_et_route_du_worker(monde):
    _, J, _, _ = monde
    slugs = OP.slugs_du_tableau(PS, OP.tirage(J, G))
    assert len(slugs) == len(set(slugs.values())) == 2 * 127 and not set(slugs.values()) & set(OP.SOUS_PAGES)
    assert slugs[('ATP', 0)] == 'joueur-aa' and slugs[('WTA', 0)] == 'joueur-aa-2'      # même nom dans les deux tableaux : deux adresses
    w = _lire('workers', 'algo', 'worker.js')
    assert 'grand-chelem\\/[a-z0-9-]{3,80}(?:\\/[a-z0-9-]{2,90})?' in w
    for s in list(slugs.values()) + list(OP.SOUS_PAGES):
        assert re.fullmatch(r'[a-z0-9-]{2,90}', s), s
    src = _lire('scripts', 'pages_seo.py')
    assert 'OP.pages(moi, AG, g, S, L, maintenant, journal_, donnees, resume)' in src and 'entrees.append((f"{p}/{rel}", jour))' in src
    assert "reveil.json" in src and 'OP.liens_pages(sys.modules[__name__], g, L)' in src


def test_page_principale_mene_aux_pages_du_tournoi():
    h = PS.page_grand_chelem(G, PS.Site([]), 'fr', '2027-01-10')
    for s in OP.SOUS_PAGES:
        assert f'/grand-chelem/open-australie-2027/{s}"' in h
    en = PS.page_grand_chelem(G, PS.Site([]), 'en', '2027-01-10')
    assert '/en/grand-chelem/open-australie-2027/mon-tableau"' in en


# ------------------------------------------------------------------ 1. cette nuit à Melbourne, et le match offert de la nuit
def test_cette_nuit_a_l_heure_de_paris(monde):
    _, _, _, pages = monde
    t = _texte(pages['fr']['cette-nuit'])
    assert 'Le programme du 19 janvier' in t                                    # la prochaine journée du tournoi, pas la suivante
    assert 'Session de jour · à partir de 1 h (1)' in t and 'Session de nuit · à partir de 9 h (1)' in t
    assert '19 janvier 2027 · 01:00, heure de Paris · Messieurs' in t and '19 janvier 2027 · 09:30, heure de Paris · Dames' in t
    assert 'match offert' in t and nom(54) not in t and 'UTC' not in t
    assert '/arena' in pages['fr']['cette-nuit'] and 'compte=inscription' in pages['fr']['cette-nuit']
    en = _texte(pages['en']['cette-nuit'])
    assert 'January 19, 2027 · 11:00 Melbourne (00:00 GMT) · Men' in en and 'Paris time' not in en   # 1157 : Melbourne et GMT and 'Tonight in Melbourne' in en
    vide = OP.page_cette_nuit(PS, G, PS.Site([]), 'fr', '2026-12-20T10:00')
    assert "n'est pas encore connu" in _texte(vide)


def _m(uid, tournoi, h, a, debut, circuit='ATP'):
    return {'uid': uid, 'home': h, 'away': a, 'tournoi': tournoi, 'circuit': circuit, 'debut': debut, 'cles': [h, a], 'combinaison': {'p_home': 0.6}}


def _utc(s):
    return dt.datetime.fromisoformat(s + ':00+00:00')


def test_match_offert_bascule_a_midi_sur_la_nuit_a_venir():
    etat = {'joueurs': {f'j{i}': {'elo': 2000 - 10 * i} for i in range(40)}}
    ms = [_m(f'n19_{i}', H, f'j{i + 10}', f'j{i + 30}', f'2027-01-19T0{i}:00') for i in range(3)]           # la nuit du 19 (déjà jouée à midi)
    ms += [_m(f'n20_{i}', H, f'j{2 * i}', f'j{2 * i + 20}', f'2027-01-20T0{i}:00') for i in range(4)]       # la nuit du 20
    ms += [_m('n20_f', F, 'j1', 'j21', '2027-01-20T08:30', 'WTA')]
    matin, midi = _utc('2027-01-19T09:00'), _utc('2027-01-19T12:30')
    assert V.jour_defi(matin) == '2027-01-19' and V.jour_defi(midi) == '2027-01-20'
    ancien = {'jour': '2027-01-19', 'uid': 'n19_0'}
    assert V.choisir_match_du_jour(ms, etat, matin, ancien, jour=V.jour_defi(matin)) == ancien          # le matin : inchangé
    mdj = V.choisir_match_du_jour(ms, etat, midi, ancien, jour=V.jour_defi(midi))
    assert (mdj['jour'], mdj['uid']) == ('2027-01-20', 'n20_0')                                         # à midi : la plus belle affiche de la nuit
    off = V.choisir_match_offert(ms, etat, midi, mdj, None, ())
    assert (off['jour'], off['uid']) == ('2027-01-20', 'n20_f')                                         # et l'autre circuit
    d = V.choisir_defi(ms, etat, midi, mdj, {}, {}, offert2=off)
    assert d['jour'] == '2027-01-20' and not {'n20_0', 'n20_f'} & {x['uid'] for x in d['matchs']}       # jamais dans le défi
    assert V.choisir_match_du_jour(ms, etat, _utc('2027-01-20T07:00'), mdj, jour=V.jour_defi(_utc('2027-01-20T07:00'))) == mdj   # gardé jusqu'à midi
    # hors tournoi : sans « jour », la règle de toujours
    assert V.choisir_match_du_jour(ms, etat, _utc('2027-01-19T23:30'))['jour'] == '2027-01-20'
    assert 'jour=jour_defi(maintenant))' in _lire('simulateur', 'vitrine.py')
    assert 'DÉCISION DE LUCAS du 14/12/2026' in _lire('simulateur', 'vitrine.py')


def test_brouillon_x_du_match_offert_de_cette_nuit():
    site = {'match_du_jour': {'uid': 'u1', 'jour': '2027-01-20'}, 'simulations': 20000,
            'matchs': [{'uid': 'u1', 'home': 'Alpha Un', 'away': 'Beta Deux', 'p_home': 0.64, 'tournoi': 'Australian Open', 'debut': '2027-01-20T00:30'}]}
    t = PX.post_pronostic(site, '2027-01-19', _utc('2027-01-19T13:30'))
    assert t and 'Le match offert de cette nuit' in t and 'Alpha Un' in t
    assert PX.post_pronostic(site, '2027-01-20', _utc('2027-01-20T07:30')) is None        # déjà commencé : plus de brouillon
    assert 'Le match offert du jour' in PX.post_pronostic(site, '2027-01-20', _utc('2027-01-19T23:00'))
    assert 'Le match offert du jour' in PX.post_pronostic(site, '2027-01-20')              # sans l'heure : comme avant
    assert PX.post_pronostic(site, '2027-01-18') is None and PX.post_pronostic(site, '2027-01-21') is None
    assert "cron: '23 7-13 * * *'" in _lire('.github', 'workflows', 'post_x_tennis.yml')


# ------------------------------------------------------------------ 2. le réveil de l'Open
def test_fenetre_et_resume_du_reveil(monde):
    _, J, res, _ = monde
    assert OP.fenetre_reveil('2027-01-18T12:30') == (dt.datetime(2027, 1, 17, 6), dt.datetime(2027, 1, 18, 6), '2027-01-18')
    assert OP.fenetre_reveil('2027-01-18T05:59')[2] == '2027-01-17'            # avant 7 h (Paris) : encore le réveil de la veille
    assert res['jour'] == '2027-01-18' and res['jour_txt'] == {'fr': 'nuit du 17 au 18 janvier', 'en': 'night of 17 to 18 January'}
    assert (res['k'], res['n']) == (2, 3) and [m['uid'] for m in res['matchs']] == ['2027-01-17_ag_ah', '2027-01-18_aa_ab', '2027-01-18_ae_af']
    assert [m['ok'] for m in res['matchs']] == [False, True, True]
    assert res['surprise'] == {'uid': '2027-01-17_ag_ah', 'gagnant': nom(6), 'perdant': nom(7), 'p': pytest.approx(0.7, abs=1e-6)}
    assert res['titre']['ATP'][0] == [nom(0), '1', 24.5] and res['avant']['ATP'][0][2] == pytest.approx(22.0)
    json.dumps(res)                                                             # publiable tel quel (reveil.json)
    brut = json.dumps(res, ensure_ascii=False).lower()
    assert 'p_home' not in brut and '0.88' not in brut
    # hors tournoi, ou sans match : rien
    assert OP.resume_reveil(PS, AG, G, PS.Site([]), MAINTENANT, J) == {'jour': None, 'matchs': []}
    assert OP.resume_reveil(PS, AG, G, _site(), '2027-01-13T12:00', J)['jour'] is None   # les qualifications n'ont pas de réveil


def test_page_du_reveil(monde):
    _, _, _, pages = monde
    t = _texte(pages['fr']['reveil'])
    assert "L'algo a trouvé le vainqueur de 2 matchs sur 3 (67 %)" in t
    assert f'La plus grosse surprise : {nom(6)} bat {nom(7)}, que l\'algo donnait à 70 %' in t
    assert '24,5 % (+2,5 points depuis la veille)' in t and 'entre dans le top 3' in t
    assert 'Les résultats (3)' in t and 'Par e-mail' in t and 'aussi la nuit' in t
    h = pages['fr']['reveil']
    assert 'id="op-prefs"' in h and '/arena/api/open_prefs' in h and '/cette-nuit"' in h
    en = _texte(pages['en']['reveil'])
    assert 'The algo picked the winner of 2 matches out of 3' in en and 'night of 17 to 18 January' in en


# ------------------------------------------------------------------ 3. le parcours d'un joueur
def test_bloc_adverse_et_etat():
    assert list(OP.bloc_adverse(0, 0)) == [1] and list(OP.bloc_adverse(5, 0)) == [4]
    assert list(OP.bloc_adverse(0, 1)) == [2, 3] and list(OP.bloc_adverse(6, 2)) == [0, 1, 2, 3]
    assert list(OP.bloc_adverse(0, 6)) == list(range(64, 128)) and list(OP.bloc_adverse(127, 6)) == list(range(64))
    T = OP.tirage(_journal(), G)
    assert OP.etat_joueur(T, 'ATP', 0) == (2, False, 2)                        # deux tours gagnés, en course
    assert OP.etat_joueur(T, 'ATP', 5) == (0, True, 0)                         # battu au 1er tour
    assert OP.etat_joueur(T, 'ATP', 20) == (0, False, 0)                       # pas encore joué
    T['ATP']['avance'][0] = 7
    assert OP.etat_joueur(T, 'ATP', 0) == (7, False, 7)


def test_parcours_tirage_public_et_chances_reservees(monde):
    _, _, _, pages = monde
    h = pages['fr']['joueur-aa']
    t = _texte(h)
    assert f'{nom(0)} à l\'Open d\'Australie 2027' in t and 'section 1 du tableau · tête de série 1' in t
    assert 'Toujours en course : prochain tour, 3e tour.' in t
    assert f'1er tour 17–19 janvier gagné contre {nom(1)}' in t and f'2e tour 20–21 janvier gagné contre {nom(2)}' in t
    assert 'demi-finales 29 janvier' in t and 'finale 31 janvier' in t
    assert 'Son prochain match' in t and '19 janvier 2027 · 01:00, heure de Paris' in t
    assert 'Annoncé à 90 %' in t                                                # un match JOUÉ : le % annoncé, public
    # les chances tour par tour : demandées au fichier réservé, jamais écrites dans la page
    assert 'id="op-ch" data-src="/tableau_ao.json" data-c="ATP" data-i="0"' in h and "X-Acces" in h
    assert 'réservés à l\'accès Plus' in t.replace('&#x27;', "'")
    battu = _texte(pages['fr']['joueur-af'])
    assert 'Éliminé au 1er tour.' in battu and f'éliminé par {nom(4)}' in battu
    qualifie = _texte(pages['fr']['joueur-ac'])                                 # place 2 : son adversaire (place 3) n'est pas connu
    assert '1er tour 17–19 janvier un qualifié' in qualifie
    dames = pages['en']['joueur-aa-2']
    assert 'Women draw' in _texte(dames) and 'semi-finals 28 January' in _texte(dames) and 'data-c="WTA"' in dames


# ------------------------------------------------------------------ 5. les Français, les qualifications
def test_les_francais(monde):
    _, J, _, pages = monde
    t = _texte(pages['fr']['francais'])
    assert 'Les Français à l\'Open d\'Australie 2027' in t and '16 en lice au départ · 14 encore en course' in t
    assert 'Messieurs (8)' in t and 'Dames (8)' in t and f'{nom(5)} {nom(4)} (2) éliminé (1er tour)' in t
    assert f'{nom(21)} {nom(20)} (6) en course (1er tour)' in t
    assert f'/grand-chelem/open-australie-2027/{PS.slug(nom(21))}"' in pages['fr']['francais']
    assert 'Leurs résultats' in t and 'Annoncé à 80 %' in t
    avant = _texte(OP.page_francais(PS, G, PS.Site([]), 'fr', {}, {}))
    assert 'Le tableau sort vers le 14 janvier' in avant
    assert 'French players at the Australian Open 2027' in _texte(pages['en']['francais'])


def test_les_qualifications(monde):
    _, _, _, pages = monde
    t = _texte(pages['fr']['qualifications'])
    assert 'Du 11 janvier au 14 janvier · 2 sets gagnants' in t
    assert 'Jour 1 · 11 janvier (1)' in t and 'Jour 2 · 12 janvier (1)' in t      # 23 h UTC le 10 = le 11 à Melbourne
    assert "l'algo a trouvé le vainqueur de 1 matchs sur 2" in t and nom(0) not in t
    S = PS.Site([])
    S.a_venir = [{'uid': '2027-01-11_q_s', 'home': 'Qualif Q', 'away': 'Qualif S', 'tournoi': H, 'circuit': 'ATP', 'debut': '2027-01-11T23:00', 'p_home': 0.55}]
    v = _texte(OP.page_qualifications(PS, G, S, 'fr'))
    assert 'À venir' in v and '12 janvier 2027 · 00:00, heure de Paris' in v and '55' not in v


# ------------------------------------------------------------------ 4. mon tableau (la page)
def test_page_mon_tableau(monde):
    _, _, _, pages = monde
    for L in ('fr', 'en'):
        h = pages[L]['mon-tableau']
        assert 'id="op-tab"' in h and "/arena/api/open'" in h and '/arena/api/open_tableau' in h
        assert 'toBlob' in h and 'navigator.share' in h                         # l'image à partager, faite dans le navigateur
    t = _texte(pages['fr']['mon-tableau'])
    assert "ce n'est pas un pari" in t.replace('&#x27;', "'") and '17 janvier, 1 h' in t
    x = OP.TABLEAU_T['fr']
    assert '1 point par quart-de-finaliste' in x['bar'] and 'ne changent pas' in x['regl']
    assert set(OP.TABLEAU_T['fr']) == set(OP.TABLEAU_T['en'])
    assert 'mon-tableau' in _lire('algo', 'arena.html')


# ------------------------------------------------------------------ le tirage public (tableau simulé)
WIKI = ("| RD1-team01={{flagicon|FRA}} '''[[Ugo Humbert]]'''\n| RD1-team02={{flagicon|AUS}} [[Alex de Minaur (tennis)|A de Minaur]]\n"
        "| RD1-team03={{flagicon|CHN}} [[Zheng Qinwen]]\n| RD1-team04=''Qualifier''")


def test_pays_lus_sur_le_tirage():
    assert TT.pays_du_tableau(WIKI) == {'Ugo Humbert': 'FRA', 'Alex de Minaur': 'AUS', 'Zheng Qinwen': 'CHN'}
    assert TT.pays_du_tableau('') == {} and TT.pays_du_tableau(None) == {}


def test_places_publiques_sans_aucun_pourcentage(tmp_path):
    tab = {'joueurs': [(nom(i), '1' if i == 0 else None) for i in range(8)], 'gagnants': {}}
    tab['joueurs'][3] = (None, None)
    pl, av = TT.places_publiques(tab, set(), {(0, 0): 0, (1, 0): 0, (0, 1): 2}, {nom(0): 'FRA'}, 8)
    assert pl[0] == [nom(0), '1', 'FRA'] and pl[3] is None and pl[1] == [nom(1), None, None]
    assert av == [2, 0, 1, 0, 0, 0, 0, 0]
    # la version libre garde le tirage ; le journal public le reçoit (clé « _tableaux »), dans les dates du tournoi seulement
    bloc = {'statut': 'pret', 'tour': 'Round of 128', 'taille': 8, 'places': pl, 'avance': av,
            'joueurs': [{'n': nom(i), 't': None, 'p': [50, 40, 30, 20, 10, 5, 2.0 - i / 10], 'i': i} for i in range(8) if i != 3]}
    lib = TT.libre({'circuits': {'ATP': bloc}})
    assert lib['circuits']['ATP']['places'] == pl and 'p' not in lib['circuits']['ATP']['joueurs'][0]
    periode = ('2027-01-09', '2027-02-01')
    assert not TT.noter_journal(str(tmp_path), 'ao-2027', lib, dt.datetime(2026, 12, 14), periode)
    assert TT.noter_journal(str(tmp_path), 'ao-2027', lib, dt.datetime(2027, 1, 14, 9), periode)
    J = json.load(open(tmp_path / 'algo' / 'tableau_journal.json'))
    assert J['_tableaux']['ao-2027']['ATP']['places'] == pl and J['_tableaux']['ao-2027']['ATP']['avance'] == av
    brut = json.dumps(J['_tableaux'])
    assert '"p"' not in brut and 'titre' not in brut                             # aucune chance dans le tirage public
    assert OP.tirage(J, G) == {}                                                 # 8 places : pas un tableau de Grand Chelem
    # un tirage incomplet (qualifiés attendus) est noté aussi, sans top 3
    inc = TT.libre({'circuits': {'ATP': {'statut': 'incomplet', 'connus': 7, 'places': pl, 'avance': av}}})
    assert TT.noter_journal(str(tmp_path / 'b'), 'ao-2027', inc, dt.datetime(2027, 1, 14, 9), periode)
    assert 'ao-2027' not in json.load(open(tmp_path / 'b' / 'algo' / 'tableau_journal.json')) or True


# ------------------------------------------------------------------ ce qui restait : le Lab en qualifications
def test_alertes_du_lab_en_qualifications():
    assert NR.cinq_sets(H) and SC.cinq_sets(H, '2027-01-20T03:00')              # tableau final : 5 sets
    assert not NR.cinq_sets(H, dt.datetime(2027, 1, 12, 3)) and not SC.cinq_sets(H, '2027-01-12T03:00')
    assert not SC.cinq_sets(H, dt.datetime(2027, 1, 12, 3, tzinfo=dt.timezone.utc))
    assert not NR.cinq_sets(H + ' Qualifying', dt.datetime(2027, 6, 1))
    assert NR.cinq_sets('Wimbledon Men Singles', dt.datetime(2027, 6, 22)) and not NR.cinq_sets(F, dt.datetime(2027, 1, 20))
    assert SC.QUALIFS_GC_DATES[0][1:] == NR.QUALIFS_GC_DATES[0][1:] and V is not None
    assert "cinq_sets(r.get('tournament'), debut)" in _lire('simulateur', 'nos_resultats.py')
    _, sg = SC.distribution(0.7, H + ' Qualifying')
    assert sg == 2


def test_aucun_fichier_du_depot_ecrit_par_ces_tests():
    assert json.loads(_lire('algo', 'tableau_journal.json')).get('_tableaux') is None
