"""745 : résultats ITF dans les repères de la fiche, bloc « Ses tournois ITF », bilan ITF sur la page joueur.
Résultats seulement : jamais de pronostic ITF, le % ne change pas."""
import datetime as dt
import os
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'scripts'))
import infos_avant_match as I  # noqa: E402


def m_itf(d, g, p, sets, tour='Round of 32', ab=False, id_=None):
    return {'date': d, 'fin': d, 'circuit': 'ITFH', 'surface': 'Hard', 'nom_g': g, 'nom_p': p, 'sets': sets, 'complet': not ab,
            'niveau': '', 'tour': 0, 'num': 0, 'id': id_, 'source': 'itf', 'tournoi': 'M25 Test', 'tour_itf': tour}


def test_nom_tournoi():
    assert I.nom_tournoi_itf('ITF M15 Yanagawa City Men') == 'M15 Yanagawa City'
    assert I.nom_tournoi_itf('ITF W35 Kunshan Women') == 'W35 Kunshan'


def test_itf_dans_series_et_bloc():
    d0 = dt.date(2026, 11, 1)
    L = [m_itf(d0 + dt.timedelta(days=k), 'Alpha One', f'Adv {k}', [(6, 3), (6, 4)], tour=t)
         for k, t in enumerate(('Round of 32', 'Round of 16', 'Quarterfinals', 'Semifinals', 'Final'))]
    L.append(m_itf(d0 + dt.timedelta(days=10), 'Beta Two', 'Alpha One', [(7, 5), (6, 2)]))
    itf = {}
    H, F, k = I.rejouer(L, itf=itf)
    a = I.fiche_joueur(H, k('Alpha One'), dt.date(2026, 12, 1))
    assert a['serie'] == {'type': 'defaites', 'n': 1, 'sets': 'perdus', 'sets_n': 2}      # la série compte l'ITF
    assert len(H[k('Alpha One')]) == 6
    b = I.bloc_itf(itf[k('Alpha One')], dt.date(2026, 12, 1))
    assert (b['m'], b['v'], b['titres'], b['finales']) == (6, 5, 1, 1)
    assert b['derniers'][0] == {'date': '2026-11-11', 'tournoi': 'M25 Test', 'tour': 'Round of 32', 'adv': 'Beta Two',
                                'g': 0, 'score': '5-7 2-6'}                       # score vu par le joueur
    assert len(b['derniers']) == 5
    assert I.bloc_itf(itf[k('Alpha One')], dt.date(2028, 1, 1)) is None         # plus de 12 mois : rien


def test_construire_et_affichage():
    d0 = dt.date(2026, 11, 1)
    itf = {}
    H, F, k = I.rejouer([m_itf(d0, 'Alpha One', 'Beta Two', [(6, 1), (6, 1)])], itf=itf)
    doc = I.construire([{'uid': 'u1', 'home': 'Alpha One', 'away': 'Gamma Three', 'circuit': 'CH'}], H, F, k,
                       dt.date(2026, 12, 1), itf)
    assert doc['u1']['itf']['home']['v'] == 1 and doc['u1']['itf']['away'] is None
    rows = []
    I.ajouter_itf_affichage(itf, [m_itf(d0, 'Gamma Three', 'Delta Four', [(6, 0), (6, 0)])], k)
    assert I.bloc_itf(itf[k('Gamma Three')], dt.date(2026, 12, 1))['v'] == 1
    assert rows == []


def test_main_lit_l_itf():
    s = (R / 'simulateur/infos_avant_match.py').read_text(encoding='utf-8')
    assert 'I = matchs_itf(racine, Fe, fin_sack, deja)' in s and 'tout = sorted(M + Fe + I' in s
    assert 'construire(matchs, H, F, k, dt.datetime.now(dt.timezone.utc).date(), itf, der)' in s


def test_fiche_bloc_itf():
    s = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert '${h2h}${ici}${itf}' in s and "am_nv_titre:'Niveaux et derniers matchs · 12 mois'" in s   # 746 : remplace la liste ITF


def test_page_joueur_bilan_itf(tmp_path):
    import gzip
    import json
    import pages_seo as P
    d = tmp_path / 'resultats_itf'
    d.mkdir()
    r = {'id': 1, 'jour': '2026-11-20', 'vainqueur': 1, 'home': {'nom': 'Alpha One'}, 'away': {'nom': 'Beta Two'},
         'score_home': {'sets': [6, 6]}, 'score_away': {'sets': [3, 4]}, 'statut': {'texte': 'Ended'},
         'tournoi': 'ITF M25 Test Men', 'tour': 'Final'}
    with gzip.open(d / '2026-11.jsonl.gz', 'wt', encoding='utf-8') as f:
        f.write(json.dumps(r) + '\n')
    P.ITF_J.clear()
    P.ITF_J.update(P.lire_itf(str(tmp_path), dt.date(2026, 12, 1)))
    h = P.bloc_itf_joueur('Alpha One', 'fr')
    assert '1 V – 0 D · 1 titre' in h and 'M25 Test · finale' in h and '6-3 6-4' in h and 'aucun pronostic ITF' in h
    assert '0 V – 1 D' in P.bloc_itf_joueur('Beta Two', 'fr') and '3-6 4-6' in P.bloc_itf_joueur('Beta Two', 'fr')
    assert P.bloc_itf_joueur('Inconnu Total', 'fr') == ''
    assert '{bloc_itf_joueur(nom, L)}' in (R / 'scripts/pages_seo.py').read_text(encoding='utf-8')
    wf = (R / '.github/workflows/pages.yml').read_text(encoding='utf-8')
    assert 'resultats_itf/' in wf and 'resultats_itf_femmes/' in wf
    P.ITF_J.clear()
