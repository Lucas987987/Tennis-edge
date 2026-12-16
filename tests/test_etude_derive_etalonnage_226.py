"""Tâche 226 — étude « l'étalonnage dérive-t-il dans le temps ? » (simulateur/etude_derive_etalonnage_226.py).
Règle écrite avant, circuits jamais mélangés, rien en production, rapport public sans nom ni prix.
Tests isolés (tmp_path) : aucun fichier du dépôt n'est écrit."""
import csv
import datetime as dt
import gzip
import json
import math
import pathlib
import random
import re
import shutil
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))

import etude_derive_etalonnage_226 as ED  # noqa: E402

SCRIPT = R / 'simulateur' / 'etude_derive_etalonnage_226.py'
RAPPORT = R / 'simulateur' / 'rapport_derive_etalonnage_226.json'
INTERDITS = ('marché', 'marche', 'pinnacle', 'value', 'clv', 'closing', 'clôture', 'cote', 'oddspapi', 'psw', 'psl')


def lignes_synthetiques(pente_du_jour, graine, par_mois=260, debut=2015, fin=2026):
    """[(date, z du vainqueur)] : le % annoncé σ(s) se réalise comme σ(k·s), k = pente_du_jour(date)."""
    rnd = random.Random(graine)
    out = []
    for an in range(debut, fin + 1):
        for mois in range(1, 13):
            for i in range(par_mois):
                d = dt.date(an, mois, 1 + i % 28)
                s = rnd.gauss(0, 1.0)
                gagne = rnd.random() < 1 / (1 + math.exp(-pente_du_jour(d) * s))
                out.append((d, s if gagne else -s))
    out.sort(key=lambda x: x[0])
    return out


def test_regle_ecrite_dans_l_en_tete_avant_le_code():
    src = SCRIPT.read_text(encoding='utf-8')
    tete = src[:src.index('\nimport ')]
    for mot in ('RÈGLE ÉCRITE LE 16/12/2026, AVANT DE REGARDER LE MOINDRE RÉSULTAT', '2018–2022', '2023 → juin 2026',
                'AU MOINS 1 000', 'AU MOINS 0,001', 'même sens sur les deux', 'INDÉPENDAMMENT', 'non retenu',
                'F = 6, 12, 24, 36 mois'):
        assert mot in tete, mot
    assert ED.MIN_JUGES == 1000 and ED.MARGE == 0.001 and ED.FENETRES_MOIS == (6, 12, 24, 36)
    assert ED.PERIODES_ARCHIVE == (('apprentissage', dt.date(2018, 1, 1), dt.date(2023, 1, 1)),
                                   ('jugement', dt.date(2023, 1, 1), dt.date(2026, 6, 1)))


def test_rien_en_production_et_journal_jamais_ecrit():
    src = SCRIPT.read_text(encoding='utf-8')
    assert 'journal_changements' not in src            # le texte de l'entrée est seulement proposé
    assert "'psw'" not in src and "'psl'" not in src   # les colonnes de prix ne sont jamais lues
    for nom in ('pronostics_du_jour.py', 'modele.py', 'elo.py', 'algo_branche.py', 'fiabilite.py', 'pente_cases.py'):
        f = R / 'simulateur' / nom
        if f.exists():
            assert 'etude_derive_etalonnage_226' not in f.read_text(encoding='utf-8'), nom
    assert json.loads((R / 'algo' / 'tableau_journal.json').read_text(encoding='utf-8')) == {}


def test_pente_retrouve_la_vraie_pente():
    Z = [z for _, z in lignes_synthetiques(lambda d: 0.8, 1, par_mois=400, debut=2018, fin=2022)]
    a, et = ED.pente(Z)
    assert abs(a - 0.8) < 3 * et and et < 0.03
    assert ED.pente([])[0] == 1.0
    assert ED.mois_plus(dt.date(2023, 1, 17), -2) == dt.date(2022, 11, 1)


def test_fenetre_glissante_ne_voit_jamais_l_avenir():
    L = lignes_synthetiques(lambda d: 0.8, 2, par_mois=60, debut=2020, fin=2022)
    dates, Z = [d for d, _ in L], [z for _, z in L]
    debut, fin = dt.date(2021, 6, 1), dt.date(2021, 7, 1)
    A = ED.pentes_glissantes(dates, Z, 6, debut, fin)
    assert A and len(set(A.values())) == 1 and all(debut <= dates[i] < fin for i in A)
    # tout ce qui est daté à moins de 15 jours du 1er du mois (ou après) est sans effet sur la pente du mois
    limite = debut - dt.timedelta(days=ED.MARGE_JOURS)
    Z2 = [z if d < limite else -5 * z for d, z in L]
    assert ED.pentes_glissantes(dates, Z2, 6, debut, fin) == A
    # un match daté juste avant la limite, lui, compte
    Z3 = [(-5 * z if dt.date(2021, 3, 1) <= d < limite else z) for d, z in L]
    assert ED.pentes_glissantes(dates, Z3, 6, debut, fin) != A
    # fenêtre trop courte : pas de correction
    vide = ED.pentes_glissantes(dates, Z, 6, dt.date(2020, 1, 1), dt.date(2020, 2, 1))
    assert set(vide.values()) == {1.0}


def test_sans_derive_non_retenu():
    b = ED.juger_circuit(lignes_synthetiques(lambda d: 0.85, 3))
    assert b['statut'] == 'jugé' and b['retenu'] is False and b['raisons']
    assert abs(b['temoin_pente_fixe'] - 0.85) < 0.06
    assert b['jugement']['matchs'] >= 1000 and b['jugement']['gain_candidat_sur_temoin'] < ED.MARGE
    assert b['fenetre_choisie_mois'] in ED.FENETRES_MOIS
    t = b['tranches_jugement']['60–70 %']
    assert t['matchs'] >= 100 and abs(t['ecart_temoin_pts']) < abs(t['ecart_base_pts'])


def test_vraie_derive_retenue_selon_la_regle():
    def regime(d):                    # l'étalonnage change de régime tous les deux ans, sur les deux périodes
        return 0.55 if (d.year // 2) % 2 == 0 else 1.35
    b = ED.juger_circuit(lignes_synthetiques(regime, 4))
    j, a = b['jugement'], b['apprentissage']
    assert b['retenu'] is True and b['raisons'] == []
    assert j['matchs'] >= 1000 and j['gain_candidat_sur_temoin'] >= 0.001 and a['gain_candidat_sur_temoin'] > 0
    assert j['log_loss_candidat'] < j['log_loss_temoin'] and j['brier_candidat'] < j['brier_temoin']
    # le verdict est exactement la règle R3
    for bloc in (b, ED.juger_circuit(lignes_synthetiques(lambda d: 0.85, 3))):
        attendu = (bloc['jugement']['matchs'] >= 1000 and bloc['jugement']['gain_candidat_sur_temoin'] >= 0.001
                   and bloc['apprentissage']['gain_candidat_sur_temoin'] > 0)
        assert bloc['retenu'] is attendu


def test_rien_n_est_juge_sur_une_centaine_de_matchs():
    b = ED.juger_circuit(lignes_synthetiques(lambda d: 0.85, 5, par_mois=4))
    assert b['statut'] == 'non jugé' and b['retenu'] is False and 'moins de 1 000' in b['raisons'][0]
    assert ED.juger_circuit([])['statut'] == 'non jugé'


def test_circuits_jamais_melanges():
    atp = [('ATP', d, z) for d, z in lignes_synthetiques(lambda d: 0.85, 6, par_mois=120)]
    wta1 = [('WTA', d, z) for d, z in lignes_synthetiques(lambda d: 1.2, 7, par_mois=120)]
    wta2 = [('WTA', d, z) for d, z in lignes_synthetiques(lambda d: 0.6, 8, par_mois=120)]
    j1, j2 = ED.juger(atp + wta1, 'depot'), ED.juger(wta2 + atp, 'depot')
    assert j1['ATP'] == j2['ATP'] and j1['WTA'] != j2['WTA']
    assert j1['CH']['statut'] == 'non jugé' and 'archive' in j1['CH']['raisons'][0]


def _depot_miniature(tmp_path):
    """Un dépôt de poche : réglages de l'Elo copiés, deux fichiers de résultats inventés (noms fictifs)."""
    (tmp_path / 'simulateur').mkdir()
    shutil.copy(R / 'simulateur' / 'elo_etat.json', tmp_path / 'simulateur' / 'elo_etat.json')
    (tmp_path / 'historique').mkdir()
    rnd = random.Random(9)
    force = {f'Zzfictif{chr(97 + i // 26)}{chr(97 + i % 26)} X.': rnd.gauss(0, 1.2) for i in range(40)}
    noms = sorted(force)
    A, B = [], []
    for an in range(2016, 2027):
        for mois in range(1, 13):
            for circuit, n in (('ATP', 45), ('WTA', 45)):
                for i in range(n):
                    a, b = rnd.sample(noms, 2)
                    if rnd.random() > 1 / (1 + math.exp(-(force[a] - force[b]))):
                        a, b = b, a
                    d = dt.date(an, mois, 1 + i % 28)
                    ligne = {'date': d.isoformat(), 'circuit': circuit, 'vainqueur': a, 'perdant': b}
                    if d < dt.date(2026, 1, 15):
                        A.append(dict(ligne, psw='1.5', psl='2.6', tournoi='Wimbledon' if mois == 7 else 'Essai',
                                      surface='Grass' if mois == 7 else 'Hard'))
                    B.append(ligne)
    with gzip.open(tmp_path / 'historique' / 'tennis_data.csv.gz', 'wt', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['date', 'circuit', 'vainqueur', 'perdant', 'psw', 'psl', 'tournoi', 'surface'])
        w.writeheader()
        w.writerows(A)
    with gzip.open(tmp_path / 'historique' / 'tennis_data_resultats.csv.gz', 'wt', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['date', 'circuit', 'vainqueur', 'perdant'])
        w.writeheader()
        w.writerows(B)
    return len(A), len(B)


def test_lancement_isole_sur_un_depot_de_poche(tmp_path):
    avant = RAPPORT.read_bytes() if RAPPORT.exists() else None
    n_a, _ = _depot_miniature(tmp_path)
    sortie = tmp_path / 'rapport.json'
    assert ED.main(['x', '--depot', str(tmp_path)], sortie=str(sortie)) == 0
    assert (RAPPORT.read_bytes() if RAPPORT.exists() else None) == avant        # le rapport du dépôt n'est pas touché
    texte = sortie.read_text(encoding='utf-8')
    doc = json.loads(texte)
    src = doc['source_des_matchs']
    assert src['source'] == 'depot' and src['derniere_date_avec_surface'] == {'ATP': '2026-01-14', 'WTA': '2026-01-14'}
    # le second fichier ne sert qu'après la dernière date du premier : aucun match compté deux fois
    assert src['matchs_sans_surface_apres_le_premier_fichier'] == 2 * 45 * (11 * 12) - n_a
    assert doc['en_production'] is False and doc['tache'] == 226
    assert doc['jugement']['ATP']['statut'] == 'jugé' and doc['jugement']['WTA']['statut'] == 'jugé'
    assert doc['jugement']['CH']['statut'] == 'non jugé'
    assert doc['jugement']['ATP']['jugement']['matchs'] == 45 * 41            # 01/2023 → 05/2026, ATP seul
    assert src['noms_illisibles_ecartes'] == 0
    assert 'zzfictif' not in texte.lower() and not any(m in texte.lower() for m in INTERDITS)
    assert doc['circuits_retenus'] == [c for c in ED.CIRCUITS if doc['jugement'][c]['retenu']]


def test_sans_argument_rien_n_est_ecrit(tmp_path, capsys):
    sortie = tmp_path / 'rien.json'
    assert ED.main(['x'], sortie=str(sortie)) == 2
    assert not sortie.exists() and 'RÈGLE ÉCRITE' in capsys.readouterr().out


def test_rapport_publie_coherent_avec_la_regle_et_public():
    texte = RAPPORT.read_text(encoding='utf-8')
    doc = json.loads(texte)
    assert doc['tache'] == 226 and doc['en_production'] is False
    assert not any(m in texte.lower() for m in INTERDITS)
    assert not re.search(r'\b[A-Z][a-zé]+ [A-Z]\.', texte)                     # aucun nom « Nom P. »
    assert set(doc['jugement']) == {'ATP', 'WTA', 'CH'}
    for c, b in doc['jugement'].items():
        if b['statut'] != 'jugé':
            assert b['retenu'] is False and b['raisons'], c
            continue
        j, a = b['jugement'], b['apprentissage']
        attendu = j['matchs'] >= 1000 and j['gain_candidat_sur_temoin'] >= 0.001 and a['gain_candidat_sur_temoin'] > 0
        if c == 'CH' and 'controle_comme_en_production' in b:
            attendu = attendu and b['controle_comme_en_production']['retenu']
        assert b['retenu'] is attendu, c
        assert b['fenetre_choisie_mois'] == max(
            ED.FENETRES_MOIS, key=lambda f: b['autres_fenetres_pour_information'][f'{f} mois']['gain_apprentissage'])
        assert a['matchs'] >= 1000 and j['matchs'] >= 1000
        for periode in ('tranches_apprentissage', 'tranches_jugement'):
            assert set(b[periode]) == {'50–60 %', '60–70 %', '70–80 %', '80–90 %', '90–100 %'}
    assert doc['circuits_retenus'] == [c for c in ('ATP', 'WTA', 'CH') if doc['jugement'][c]['retenu']]
    phrase = doc['entree_journal_proposee'].lower()
    assert 'non retenu' in phrase or 'retenu' in phrase
    assert not any(m in phrase for m in INTERDITS)
