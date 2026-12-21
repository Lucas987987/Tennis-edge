# -*- coding: utf-8 -*-
"""1108 (21/12/2026, Lucas : « le tennis face aux cotes de clôture ») : scripts/etude_tennis_face_cloture.py.
Données synthétiques seulement : pas de réseau, tout dans tmp_path, rien d'écrit dans le dépôt, pas de matplotlib
(images non rendues ici), ni yaml, PIL, sklearn ou scipy."""
import datetime as dt
import gzip
import json
import math
import os
import re
import sys
import types

import pytest

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'simulateur'))

import etude_tennis_face_cloture as TF  # noqa: E402

LIVRES = re.compile(r'pinnacle|bet365|365|betfair|winamax|unibet|oddspapi|rapidapi', re.I)


# ─────────────────────────────────────────────────────────── retrait de la marge à deux issues
def test_marge_proportionnelle_deux_issues():
    p = TF.sans_marge_prop(1.80, 2.10)
    q = TF.sans_marge_prop(2.10, 1.80)
    assert abs(p + q - 1) < 1e-12
    assert abs(p - (1 / 1.80) / (1 / 1.80 + 1 / 2.10)) < 1e-12


def test_shin_deux_issues():
    p, z = TF.sans_marge_shin(1.90, 1.90)                       # cotes égales : 50 % pile, avec une marge
    assert abs(p - 0.5) < 1e-9 and z > 0
    pp, ps = TF.sans_marge_prop(1.30, 3.40), TF.sans_marge_shin(1.30, 3.40)[0]
    assert ps > pp                                               # Shin charge l'outsider de la marge (favori plus haut)
    assert abs(ps - pp) < 0.02
    p0, z0 = TF.sans_marge_shin(2.0, 2.0)                        # sans marge : retombe sur la proportionnelle
    assert z0 == 0.0 and abs(p0 - 0.5) < 1e-12
    q, _ = TF.sans_marge_shin(3.40, 1.30)                        # symétrie
    assert abs(q + ps - 1) < 1e-9


def test_cote_illisible():
    assert TF.cote('1,85') == 1.85 and TF.cote('1.0') is None and TF.cote(None) is None and TF.cote('x') is None


# ─────────────────────────────────────────────────────────── mesures
def test_brier_et_log_loss():
    assert abs(TF.brier([0.8, 0.3], [1, 0]) - ((0.2 ** 2 + 0.3 ** 2) / 2)) < 1e-12
    assert abs(TF.log_loss([0.8, 0.3], [1, 0]) - (-(math.log(0.8) + math.log(0.7)) / 2)) < 1e-12
    assert TF.log_loss([1.0], [0]) < 40                          # borné, jamais infini
    assert TF.reussite_match(0.5, 1) == 0.5 and TF.reussite_match(0.7, 1) == 1.0 and TF.reussite_match(0.7, 0) == 0.0


def _cols(n=200):
    import random
    rng = random.Random(3)
    y = [rng.random() < 0.6 for _ in range(n)]
    pa = [min(0.95, max(0.05, (0.62 if v else 0.55) + rng.uniform(-0.2, 0.2))) for v in y]
    pc = [min(0.95, max(0.05, (0.70 if v else 0.45) + rng.uniform(-0.1, 0.1))) for v in y]
    return pa, pc, y


def test_bootstrap_apparie_identique_et_reproductible():
    pa, pc, y = _cols()
    d = {'x': [(a - b) ** 2 - (c - b) ** 2 for a, c, b in zip(pa, pc, y)]}
    b1, b2 = TF.bootstrap_apparie(d, 500, 1108), TF.bootstrap_apparie(d, 500, 1108)
    assert b1 == b2                                              # graine fixe
    assert b1['x']['ic95'][0] <= b1['x']['diff'] <= b1['x']['ic95'][1]
    zero = TF.bootstrap_apparie({'x': [0.0] * 50}, 200, 1108)['x']
    assert zero['diff'] == 0 and zero['ic95'] == [0.0, 0.0]      # mêmes prévisions → écart nul, sans bruit


def test_bootstrap_apparie_memes_matchs_pour_toutes_les_colonnes(monkeypatch):
    """Apparié : deux colonnes identiques reçoivent EXACTEMENT les mêmes tirages (moteur numpy ou Python pur)."""
    pa, pc, y = _cols(120)
    c = [(a - b) ** 2 - (q - b) ** 2 for a, q, b in zip(pa, pc, y)]
    for moteur in ('auto', 'pur'):
        if moteur == 'pur':
            monkeypatch.setitem(sys.modules, 'numpy', None)      # force le chemin Python pur
        b = TF.bootstrap_apparie({'a': c, 'b': list(c)}, 300, 1108)
        assert b['a']['ic95'] == b['b']['ic95'] and b['a']['n'] == 120


def test_percentile_comme_numpy():
    v = sorted([0.1, 0.4, 0.2, 0.9, 0.5])
    assert abs(TF._percentile(v, 50) - 0.4) < 1e-12
    assert abs(TF._percentile(v, 2.5) - (0.1 + (0.2 - 0.1) * 0.1)) < 1e-12


def test_verdict_regle_1103_et_seuil_30():
    assert TF.verdict([-0.01, -0.001], 500) == 'meilleur'
    assert TF.verdict([0.001, 0.02], 500) == 'dessous'
    assert TF.verdict([-0.01, 0.01], 500) == 'niveau'
    assert TF.verdict([-0.01, -0.001], 29) == 'insuffisant'      # rien n'est conclu sous 30 matchs
    assert TF.verdict([None, None], 100) == 'insuffisant'
    assert set(TF.VERDICTS) == {'meilleur', 'niveau', 'dessous', 'insuffisant'}


def test_calibration_vue_du_favori():
    cal = TF.calibration_favori([0.55, 0.45, 0.85], [1, 1, 0])
    t = {c['tranche']: c for c in cal}
    assert t['50-60']['n'] == 2 and t['50-60']['prevu'] == 55.0 and t['50-60']['observe'] == 50.0
    assert t['80-90']['observe'] == 0.0
    assert TF.ecart_calibration(cal) == round((2 * 5 + 85) / 3, 2)
    assert TF.tranche(0.31) == '60-70 %' and TF.tranche(0.995) == '90-100 %' and TF.tranche(0.5) == '50-60 %'


def test_mesurer_et_verdict_de_la_case():
    pa, pc, y = _cols(400)
    L = [TF.ligne('rejeu', '2026-11-01', 'ATP', a, v, (1 / c * 0.97, 1 / (1 - c) * 0.97)) for a, c, v in zip(pa, pc, y)]
    m = TF.mesurer(L, 400, 1108)
    assert m['n'] == 400 and m['verdict'] == 'dessous'           # la « clôture » synthétique est bien plus informée
    assert m['brier']['algo'] > m['brier']['cloture_prop']
    e = m['ecarts']['brier_algo_moins_prop']
    assert abs(e['diff'] - (m['brier']['algo'] - m['brier']['cloture_prop'])) < 2e-4
    assert TF.mesurer(L[:10], 100, 1108)['verdict'] == 'insuffisant'
    assert TF.mesurer([], 100, 1108) == {'n': 0, 'verdict': 'insuffisant'}


# ─────────────────────────────────────────────────────────── clôture : jamais un relevé d'après le début
def test_prix_avant_le_debut_seulement():
    courbe = [['2026-11-01T08:00:00', 1.90], ['2026-11-01T09:59:00', 1.80], ['2026-11-01T10:30:00', 1.20]]
    t, c = TF.prix_avant(courbe, '2026-11-01T10:00:00Z')
    assert c == 1.80 and t.hour == 9                             # le relevé en direct (10 h 30) n'est jamais lu
    assert TF.prix_avant(courbe, '2026-11-01T07:00:00Z') is None
    assert TF.prix_avant(courbe, None) is None


# ─────────────────────────────────────────────────────────── un petit dépôt synthétique
JOUEURS = [('Alpha One', 'Beta Two'), ('Gamma Three', 'Delta Four'), ('Epsi Five', 'Zeta Six'),
           ('Eta Seven', 'Theta Eight')]


def _gz(p, lignes):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def _depot(tmp_path, n_jours=40):
    """Un dépôt minimal : pronostics figés, pronostics rejoués, feuilles, courbes de clôture (avec des relevés en
    direct après le début, qui ne doivent jamais être lus), un match ITF, un pronostic figé APRÈS le début."""
    racine = tmp_path / 'depot'
    (racine / 'Tennis_Edge_Lab' / 'live').mkdir(parents=True)
    (racine / 'clv_history').mkdir()
    matchs, hors, feuilles, clv = [], [], {}, []
    k = 0
    for j in range(n_jours):
        jour = (dt.date(2026, 10, 1) + dt.timedelta(days=j)).isoformat()
        for i, (h, a) in enumerate(JOUEURS):
            k += 1
            circuit = ('ATP', 'WTA', 'CH', 'CH')[i]
            gagnant = 'home' if (j + i) % 3 else 'away'
            p_algo = 0.62 if i % 2 == 0 else 0.48
            debut = f"{jour}T12:00"
            matchs.append({'uid': f"{jour}_{k}", 'debut': debut, 'home': h, 'away': a, 'tournoi': 'Synthèse Open',
                           'circuit': circuit, 'surface': 'Hard', 'pronostique_le': f"{jour}T06:00:00Z",
                           'p_affiche': p_algo, 'premier': {}, 'dernier': {'combinaison': {'p_home': p_algo + 0.01}},
                           'dernier_passage': f"{jour}T11:00:00Z", 'reel': {'gagnant': gagnant}})
            hors.append({'id': k, 't': 0, 'jour': jour, 'circuit': circuit, 'gagnant': gagnant, 'p_sim': 0.5,
                         'p_elo': 0.5, 'p_algo': p_algo - 0.02})
            feuilles.setdefault(jour, []).append({
                'id': k, 'jour': jour, 'home': {'nom': h}, 'away': {'nom': a}, 'statut': {'texte': 'Ended'},
                'categorie': {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger'}[circuit], 'points_tournoi': 250,
                'surface': 'Hardcourt outdoor', 'tour': 'Round of 32', 'tournoi': 'Synthèse'})
            ch = 1.70 if gagnant == 'home' else 2.30
            ca = 2.25 if gagnant == 'home' else 1.68
            clv.append({'uid': f"u{k}", 'commence_time': f"{jour}T12:00:00Z", 'home': h, 'away': a,
                        'tournament': 'Synthèse',
                        'home_curve': [[f"{jour}T08:00:00", 1.95], [f"{jour}T11:50:00", ch], [f"{jour}T12:30:00", 1.01]],
                        'away_curve': [[f"{jour}T08:00:00", 1.95], [f"{jour}T11:50:00", ca], [f"{jour}T12:30:00", 30.0]]})
    # un match ITF (jamais retenu) et un pronostic figé APRÈS le début (jamais retenu)
    matchs.append({'uid': 'itf', 'debut': '2026-10-02T12:00', 'home': 'Iota Nine', 'away': 'Kappa Ten',
                   'tournoi': 'ITF M25 Synthèse', 'circuit': 'ITF', 'surface': 'Clay',
                   'pronostique_le': '2026-10-02T06:00:00Z', 'p_affiche': 0.6, 'reel': {'gagnant': 'home'}})
    matchs.append({'uid': 'tard', 'debut': '2026-10-03T12:00', 'home': 'Lambda Eleven', 'away': 'Mu Twelve',
                   'tournoi': 'Synthèse Open', 'circuit': 'ATP', 'surface': 'Hard',
                   'pronostique_le': '2026-10-03T12:30:00Z', 'p_affiche': 0.99, 'reel': {'gagnant': 'home'}})
    hors.append({'id': 99999, 't': 0, 'jour': '2026-10-02', 'circuit': 'CH', 'gagnant': 'home', 'p_sim': 0.5,
                 'p_elo': 0.5, 'p_algo': 0.7})
    feuilles['2026-10-02'].append({'id': 99999, 'jour': '2026-10-02', 'home': {'nom': 'Iota Nine'},
                                   'away': {'nom': 'Kappa Ten'}, 'statut': {'texte': 'Ended'}, 'categorie': 'ITF Men',
                                   'tournoi': 'M25 Synthèse', 'surface': 'Red clay', 'tour': 'Final'})
    for nom in ('Iota Nine', 'Lambda Eleven'):
        autre = 'Kappa Ten' if nom == 'Iota Nine' else 'Mu Twelve'
        jour = '2026-10-02' if nom == 'Iota Nine' else '2026-10-03'
        clv.append({'uid': nom, 'commence_time': f"{jour}T12:00:00Z", 'home': nom, 'away': autre, 'tournament': 'x',
                    'home_curve': [[f"{jour}T11:00:00", 1.5]], 'away_curve': [[f"{jour}T11:00:00", 2.6]]})
    with open(racine / 'Tennis_Edge_Lab' / 'live' / 'pronostics_resultats.json', 'w', encoding='utf-8') as f:
        json.dump({'matchs': matchs}, f)
    _gz(str(racine / 'simulateur' / 'pronostics_hors_echantillon.jsonl.gz'), hors)
    for jour, L in feuilles.items():
        _gz(str(racine / 'feuilles' / f"{jour}.jsonl.gz"), L)
    with open(racine / 'clv_history' / 'clv_history_2026-10.jsonl', 'w', encoding='utf-8') as f:
        for x in clv:
            f.write(json.dumps(x) + '\n')
    return racine


def test_fige_et_rejeu_separes_itf_exclu_sans_fuite(tmp_path):
    racine = _depot(tmp_path)
    ech, cpt = TF.charger_echantillons(str(racine))
    assert set(ech) == {'figes', 'figes_dernier', 'rejeu'}                  # (c) seulement avec l'archive
    n = 40 * len(JOUEURS)
    assert len(ech['figes']) == n and len(ech['rejeu']) == n
    assert cpt['figes']['fige_apres_debut'] == 1                           # le pronostic d'après le début est écarté
    assert cpt['figes']['itf_ecartes'] == 1 and cpt['rejeu']['itf_ecartes'] == 1
    for nom, L in ech.items():
        assert all(l['echantillon'] == nom for l in L)                     # jamais de mélange
        assert all(l['circuit'] in ('ATP', 'WTA', 'CH') for l in L)
        assert all(l['source_cloture'] == 'clv_history' for l in L)
    # (a) = le % publié au premier pronostic ; (b) = le p_algo rejoué ; (a') = le dernier % figé
    assert {round(l['p_algo'], 2) for l in ech['figes']} == {0.62, 0.48}
    assert {round(l['p_algo'], 2) for l in ech['rejeu']} == {0.60, 0.46}
    assert {round(l['p_algo'], 2) for l in ech['figes_dernier']} == {0.63, 0.49}
    # la clôture est le dernier relevé AVANT le début (jamais 1,01 / 30 relevés en direct)
    for l in ech['figes']:
        assert 0.35 < l['p_prop'] < 0.65
    assert all(l['avance_h'] == 6.0 for l in ech['figes'])
    assert {l['tour'] for l in ech['rejeu']} == {'1ers tours'}
    assert {l['importance'] for l in ech['figes'] if l['circuit'] != 'CH'} == {'250'}
    assert {l['importance'] for l in ech['figes'] if l['circuit'] == 'CH'} == {'Challenger 250'}


def test_etude_par_circuit_et_axes(tmp_path):
    racine = _depot(tmp_path)
    ech, _ = TF.charger_echantillons(str(racine))
    doc = TF.etudier(ech, n_boot=200)
    for nom in ('figes', 'rejeu'):
        for c in ('ATP', 'WTA', 'CH'):
            r = TF.case(doc, nom, c)
            assert r['n'] == (80 if c == 'CH' else 40) and r['verdict'] in TF.VERDICTS
        assert TF.case(doc, nom, TF.TOUS)['n'] == 160
        assert TF.case(doc, nom, 'ATP', axe='surface', valeur='Dur')['n'] == 40
    assert not [r for r in doc['cases'] if r['circuit'] == 'ITF']
    t = TF.texte(doc)
    assert '(a) prévisions FIGÉES' in t and '(b) REJEU sans fuite' in t and 'Aucun conseil de pari' in t
    assert not LIVRES.search(t) and not LIVRES.search(TF.resume_telegram(doc))


def test_trop_peu_de_matchs_le_dit(tmp_path):
    racine = _depot(tmp_path, n_jours=5)                                 # 5 ATP, 5 WTA, 10 CH
    ech, _ = TF.charger_echantillons(str(racine))
    doc = TF.etudier(ech, n_boot=100)
    assert TF.case(doc, 'figes', 'ATP')['verdict'] == 'insuffisant'
    assert 'trop peu de matchs (n < 30)' in TF.texte(doc)


def test_capture_en_secours_sans_courbe(tmp_path):
    racine = _depot(tmp_path, n_jours=2)
    os.remove(racine / 'clv_history' / 'clv_history_2026-10.jsonl')
    with open(racine / 'closing_lines.json', 'w', encoding='utf-8') as f:
        json.dump({'x': {'date': '2026-10-01', 'commence_time': '2026-10-01T12:00:00Z', 'home': 'Beta Two',
                         'away': 'Alpha One', 'history': [{'t': '2026-10-01T11:00:00', 'mins_before': 60, 'home': 2.2,
                                                            'away': 1.7},
                                                           {'t': '2026-10-01T12:20:00', 'mins_before': -20,
                                                            'home': 9.0, 'away': 1.05}]}}, f)
    ech, _ = TF.charger_echantillons(str(racine))
    L = [l for l in ech['figes'] if l['jour'] == '2026-10-01' and l['circuit'] == 'ATP']
    assert len(L) == 1 and L[0]['source_cloture'] == 'capture'
    assert abs(L[0]['p_prop'] - TF.sans_marge_prop(1.7, 2.2)) < 1e-12   # orienté vers « Alpha One », avant le début


# ─────────────────────────────────────────────────────────── (c) rejeu archive : prédiction AVANT la mise à jour
def test_rejeu_archive_sans_fuite_et_orientation_neutre(monkeypatch, tmp_path):
    import backtest_pronostic as BP
    import donnees as DN
    import elo as E
    import etude_depart_itf as ED
    d1, d2 = dt.date(2025, 3, 1), dt.date(2025, 3, 2)
    M = [{'nom_g': 'Zed Zulu', 'nom_p': 'Abe Adams', 'circuit': 'ATP', 'surface': 'Hard', 'date': d1, 'tour': 6,
          'niveau': 'A', 'sets': [(6, 4), (6, 4)], 'complet': True},
         {'nom_g': 'Zed Zulu', 'nom_p': 'Abe Adams', 'circuit': 'ATP', 'surface': 'Hard', 'date': d2, 'tour': 9,
          'niveau': 'G', 'sets': [(6, 4), (6, 4)], 'complet': True}]
    vus = []

    class Faux:
        def __init__(self):
            self.n = 0

        def presenter(self, *a):
            pass

        def proba(self, g, p, s):
            vus.append(self.n)
            return 0.5 + 0.1 * self.n                          # dépend du nombre de mises à jour déjà faites

        def maj(self, *a, **k):
            self.n += 1

    monkeypatch.setattr(ED, 'matchs', lambda archive, racine: (M, 0))
    monkeypatch.setattr(DN, 'charger_td', lambda chemin, depuis: ['t1', 't2'])
    td = [{'date': d1, 'psw': 1.5, 'psl': 2.6}, {'date': d2, 'psw': 1.4, 'psl': 3.0}]
    monkeypatch.setattr(DN, 'joindre', lambda t, MM: list(zip(td, MM)))
    monkeypatch.setattr(E, 'de_production', lambda racine: (Faux(), None))
    monkeypatch.setattr(BP, 'BAS', ())
    L, cpt = TF.echantillon_archive(str(tmp_path), str(tmp_path))
    assert vus == [0, 1] and cpt['retenus'] == 2                          # chaque match prédit AVANT sa mise à jour
    # « home » = la première clé dans l'ordre alphabétique (abeadams), jamais le vainqueur
    assert [l['y'] for l in L] == [0, 0]
    assert abs(L[0]['p_algo'] - 0.5) < 1e-12 and abs(L[1]['p_algo'] - 0.4) < 1e-12
    assert abs(L[0]['p_prop'] - TF.sans_marge_prop(2.6, 1.5)) < 1e-12
    assert L[1]['importance'] == 'Grand Chelem' and L[1]['tour'] == 'Demies et finale'
    assert {l['echantillon'] for l in L} == {'rejeu_archive'}


# ─────────────────────────────────────────────────────────── lancement, sorties privées, journal
def test_main_sorties_hors_depot_et_journal_en_nombres(tmp_path, capsys):
    racine = _depot(tmp_path, n_jours=8)
    with pytest.raises(SystemExit):
        TF.main(['--racine', str(racine), '--sortie', str(racine / 'rapport')])    # jamais dans le dépôt
    sortie = tmp_path / 'prive'
    assert TF.main(['--racine', str(racine), '--sortie', str(sortie), '--date', '21/12/2026']) == 0
    out = capsys.readouterr().out
    assert not LIVRES.search(out) and 'Brier' not in out and 'cote' not in out.lower()
    assert not re.search(r'\d,\d{3}|0\.\d{3}', out)                    # aucun Brier ni écart dans le journal
    for nom in ('tennis_face_cloture.json', 'tennis_face_cloture.txt', 'resume.txt', 'legende.txt'):
        assert (sortie / nom).exists()
    doc = json.load(open(sortie / 'tennis_face_cloture.json', encoding='utf-8'))
    assert doc['paquet'] == 1108 and doc['tirages'] == 2000 and doc['graine'] == 1108
    assert not (racine / 'rapport').exists()
    leg = (sortie / 'legende.txt').read_text(encoding='utf-8')
    assert 'Aucun conseil de pari' in leg and not LIVRES.search(leg)


def test_images_sans_nom_de_book_dans_le_code():
    s = open(os.path.join(R, 'scripts', 'etude_tennis_face_cloture.py'), encoding='utf-8').read()
    assert 'NOM_CLOT = "Cotes de clôture (sans marge)"' in s and 'Aucun conseil de pari' in s
    i, j = s.index('def image_echantillon'), s.index('def rendre_images')
    assert not LIVRES.search(s[i:j])
    assert "PREFIXE_COFFRE = 'prive/etudes/tennis_face_cloture/'" in s
    assert 'RÈGLE ÉCRITE AVANT DE LANCER (21/12/2026)' in s
    assert TF.titre_image('rejeu', ['dessous', 'dessous']).endswith('en dessous des cotes de clôture')
    assert TF.titre_image('rejeu', ['dessous', 'niveau']).endswith("face aux cotes de clôture")
    assert TF.titre_image('rejeu', ['meilleur', 'insuffisant']).endswith("face aux cotes de clôture")


def test_workflow_manuel_discret_et_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'etude_tennis_face_cloture.yml'), encoding='utf-8').read()
    nom = w.split('\n')[0]
    assert nom.startswith('name: ') and ': ' not in nom[6:]
    assert 'workflow_dispatch' in w and 'schedule' not in w and 'cron' not in w
    assert 'rapidapi' not in w.lower() and 'git push' not in w and 'contents: read' in w
    assert 'scripts/discret.py --pouls 5 -- python scripts/etude_tennis_face_cloture.py' in w
    assert '--coffre' in w and 'cotes_privees.py pull' in w and '/clv_history/' in w
    assert 'sendPhoto' in w and '-o /dev/null' in w and 'telegram_envoi' in w
    assert 'scripts/etude_tennis_face_cloture.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'),
                                                          encoding='utf-8').read().split()
    for l in w.splitlines():                                             # aucun nom d'étape avec « : »
        m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', l)
        if m:
            assert ': ' not in m.group(1)
