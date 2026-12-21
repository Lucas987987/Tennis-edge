# -*- coding: utf-8 -*-
"""1104 (21/12/2026, Lucas : « suivre cette piste en privé ») — hypothèse gelée H21 (scripts/polymarket_favori_track.py,
règle et empreinte : Tennis_Edge_Lab/registry/gel_h21.json). Données SYNTHÉTIQUES : tranche 60–70 % par la moyenne des
trois sources, matchs antérieurs au gel exclus, premier dépassement ≥ 1 pt, CLV contre Pinnacle et contre Polymarket,
fermeture < 0,25 pt, n < 30 → pas de conclusion, IC bootstrap par match, paliers figés, journal sans nom ni cote,
workflow (étape après l'étude, sans téléchargement en plus). Pas de réseau, tout dans tmp_path, rien d'écrit dans le
dépôt, pas de yaml."""
import datetime as dt
import gzip
import json
import os
import re
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import etude_kalshi_pinnacle_complete as E  # noqa: E402
import polymarket_common as pc  # noqa: E402
import polymarket_favori_track as H  # noqa: E402

_EPOCH = dt.datetime(1970, 1, 1)
PAS = 300.0


def t_(s):
    return E.epoch(s)


def iso(t):
    return (_EPOCH + dt.timedelta(seconds=t)).strftime('%Y-%m-%dT%H:%M:%S')


def serie(ct, valeurs, debut_h=10.0, fin_s=60.0):
    """Série {'t', 'p'} : un point toutes les 5 min de ct − debut_h à ct − fin_s ; `valeurs(h)` = probabilité du home à
    h heures du début."""
    ts, ps = [], []
    t = ct - debut_h * 3600
    while t <= ct - fin_s:
        ts.append(t)
        ps.append(valeurs((ct - t) / 3600.0))
        t += PAS
    return {'t': ts, 'p': ps}


def courbe(ct, valeurs, **k):
    s = serie(ct, valeurs, **k)
    s['ct'] = ct
    return s


CT = t_('2026-12-23T12:00:00')


@pytest.fixture
def boot_court(monkeypatch):
    monkeypatch.setattr(H, 'N_BOOT', 300)


@pytest.fixture
def sans_secrets(monkeypatch):
    for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT', 'R2_PRIMARY', 'R2_HIST_MATERIALIZE',
              'TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'PM_TICKS_GLOB', 'KX_TICKS_GLOB', 'MARKET_TYPE'):
        monkeypatch.delenv(n, raising=False)


# ════════════════════════════════════════════════════════════════════════════ gel
def test_gel_empreinte_verifiee_et_registre_coherent(tmp_path):
    regle, emp = H.lire_gel()
    assert emp == H.EMPREINTE_GELEE == json.load(open(H.GEL, encoding='utf-8'))['sha256']
    assert regle['code'] == 'H21' and regle['gele_le'] == '2026-12-21' and regle['seuil_declenchement_pts'] == 1.0
    assert regle['paliers'] == [30, 100, 300] and regle['n_min'] == 30 and regle['fermeture_pts'] == 0.25
    assert regle['horizons'] == ['> 6 h', '1–6 h', '< 1 h', 'dernier relevé avant le début']
    assert '2026-12-22 00:00 UTC' in regle['juge_sur'] and 'ITF' not in regle['circuits']
    s = open(os.path.join(R, 'scripts', 'polymarket_favori_track.py'), encoding='utf-8').read()
    assert H.EMPREINTE_GELEE in s[:s.index('"""', s.index('"""') + 3)] and 'Gelée le 2026-12-21' in s
    # une règle retouchée (même avec une empreinte recalculée dans le fichier) : aucun calcul
    doc = json.load(open(H.GEL, encoding='utf-8'))
    doc['regle']['seuil_declenchement_pts'] = 1.5
    doc['sha256'] = H.empreinte(doc['regle'])
    faux = tmp_path / 'gel.json'
    faux.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(SystemExit):
        H.lire_gel(str(faux))
    assert H.empreinte({'b': 1, 'a': 2}) == H.empreinte({'a': 2, 'b': 1})


# ════════════════════════════════════════════════════════════════════════════ un match
def test_declenchement_clv_et_fermeture():
    pin = courbe(CT, lambda h: 0.66)
    pm = serie(CT, lambda h: 0.645 if h > 0.5 else 0.659)          # 1,5 pt sous Pinnacle, puis se referme
    kx = serie(CT, lambda h: 0.66)
    r = H.analyser_match(pm, pin, kx)
    assert r['cote_favori'] == 'home' and r['trois_sources'] is True and r['declenche'] is True
    assert r['t_declenchement'] == '2026-12-23T02:00:00' and r['heures_avant'] == 10.0    # premier instant de la grille
    assert r['p_entree'] == pytest.approx(0.645) and r['p_pinnacle_cloture'] == pytest.approx(0.66)
    assert r['clv_pinnacle_pct'] == pytest.approx(100 * (0.66 / 0.645 - 1), abs=1e-3)
    assert r['clv_polymarket_pct'] == pytest.approx(100 * (0.659 / 0.645 - 1), abs=1e-3)
    assert r['ecart_dernier'] == pytest.approx(0.1, abs=1e-6) and r['ferme'] is True
    assert r['ecart_horizon']['> 6 h'] == pytest.approx(1.5) and r['ecart_horizon']['1–6 h'] == pytest.approx(1.5)
    # écart qui reste ouvert : pas de fermeture
    r2 = H.analyser_match(serie(CT, lambda h: 0.645), pin, kx)
    assert r2['ecart_dernier'] == pytest.approx(1.5) and r2['ferme'] is False
    assert r2['clv_polymarket_pct'] == pytest.approx(0.0)


def test_premier_depassement_seulement():
    pin = courbe(CT, lambda h: 0.65)
    pm = serie(CT, lambda h: 0.645 if h > 3 else (0.638 if h > 2 else 0.63))     # 0,5 pt, puis 1,2 pt, puis 2 pts
    r = H.analyser_match(pm, pin, serie(CT, lambda h: 0.65))
    assert r['declenche'] and r['heures_avant'] == 3.0 and r['ecart_declenchement'] == pytest.approx(1.2)
    assert r['p_entree'] == pytest.approx(0.638)                                   # pas le meilleur prix, le premier
    # Polymarket au-dessus de Pinnacle : jamais déclenché, pas de CLV
    r3 = H.analyser_match(serie(CT, lambda h: 0.665), pin, None)
    assert r3['declenche'] is False and 'clv_pinnacle_pct' not in r3 and r3['ecart_dernier'] == pytest.approx(-1.5)


def test_tranche_par_la_moyenne_des_trois_sources():
    pin = courbe(CT, lambda h: 0.71)
    pm = serie(CT, lambda h: 0.695)
    # Pinnacle + Polymarket seuls : 0,7025 → hors tranche ; avec Kalshi à 0,68 : 0,695 → dans la tranche
    assert H.analyser_match(pm, pin, None) is None
    r = H.analyser_match(pm, pin, serie(CT, lambda h: 0.68))
    assert r is not None and r['trois_sources'] and r['declenche'] and r['ecart_horizon']['> 6 h'] == pytest.approx(1.5)
    # Kalshi absent au début (aucun relevé) : moyenne des deux, puis des trois dès son premier relevé
    kx_tard = serie(CT, lambda h: 0.68, debut_h=4.0)
    r = H.analyser_match(pm, pin, kx_tard)
    assert r['t_declenchement'] == iso(CT - 4 * 3600) and r['trois_sources'] is True
    # favori « away » : côté du favori fixé, écart signé côté favori
    r = H.analyser_match(serie(CT, lambda h: 0.365), courbe(CT, lambda h: 0.35), serie(CT, lambda h: 0.35))
    assert r['cote_favori'] == 'away' and r['ecart_horizon']['> 6 h'] == pytest.approx(1.5)
    assert r['p_entree'] == pytest.approx(0.635) and r['clv_pinnacle_pct'] == pytest.approx(100 * (0.65 / 0.635 - 1),
                                                                                            abs=1e-3)
    # gros favori (80 %) : jamais dans la tranche
    assert H.analyser_match(serie(CT, lambda h: 0.79), courbe(CT, lambda h: 0.80), serie(CT, lambda h: 0.80)) is None
    assert H.dans_tranche(0.60) and not H.dans_tranche(0.70) and not H.dans_tranche(0.5999)


def test_horizons_et_dernier_releve():
    pin = courbe(CT, lambda h: 0.65)
    pm = serie(CT, lambda h: 0.63 if h >= 6 else (0.64 if h >= 1 else 0.647))
    r = H.analyser_match(pm, pin, None)
    e = r['ecart_horizon']
    assert e['> 6 h'] == pytest.approx(2.0) and e['1–6 h'] == pytest.approx(1.0) and e['< 1 h'] == pytest.approx(0.3)
    assert r['ecart_dernier'] == pytest.approx(0.3) and r['ferme'] is False
    assert H.horizon(6.0) == '> 6 h' and H.horizon(5.99) == '1–6 h' and H.horizon(0.5) == '< 1 h'


# ════════════════════════════════════════════════════════════════════════════ quels matchs
def _monde_series(cts, circuit='ATP'):
    pin, spm, skx = {}, {}, {}
    for i, ct in enumerate(cts):
        u = f'm{i}'
        pin[u] = dict(courbe(ct, lambda h: 0.66), tournoi='ATP Brisbane')
        spm[f'p{i}'] = dict(serie(ct, lambda h: 0.645), pin=u, circuit=circuit)
        skx[f'k{i}'] = dict(serie(ct, lambda h: 0.66), pin=u, circuit=circuit)
    return spm, skx, pin


def test_matchs_avant_le_gel_exclus_marge_itf_et_deja_vus():
    debut, coupure = t_(H.DEBUT_JUGE), t_('2026-12-27T00:00:00')
    cts = [t_('2026-12-20T15:00:00'), t_('2026-12-21T23:30:00'), t_('2026-12-22T00:00:00'),
           t_('2026-12-24T10:00:00'), t_('2026-12-27T10:00:00')]
    spm, skx, pin = _monde_series(cts)
    neufs, cpt = H.suivre(spm, skx, pin, debut, coupure)
    assert set(neufs) == {'m2', 'm3'} and cpt['examines'] == 2                  # 20/12 et 21/12 exclus, 27/12 trop tôt
    neufs2, cpt2 = H.suivre(spm, skx, pin, debut, coupure, deja=neufs)
    assert neufs2 == {} and cpt2['deja_enregistres'] == 2
    assert H.suivre(spm, skx, pin, debut, coupure, depuis=cts[2])[0].keys() == {'m3'}
    spm_itf, skx_itf, pin_itf = _monde_series(cts[2:4], circuit='ITF')
    neufs3, cpt3 = H.suivre(spm_itf, skx_itf, pin_itf, debut, coupure)
    assert neufs3 == {} and cpt3['itf_exclus'] == 2
    # circuit d'après le tournoi de la courbe (Polymarket ne le porte pas) : ITF exclu aussi
    for s in spm_itf.values():
        s['circuit'] = None
    for e in pin_itf.values():
        e['tournoi'] = 'ITF M25 Monastir'
    assert H.suivre(spm_itf, skx_itf, pin_itf, debut, coupure)[1]['itf_exclus'] == 2


# ════════════════════════════════════════════════════════════════════════════ statistiques et décision
def _rec(i, clv, ferme=False, declenche=True, ecart=1.0):
    r = {'ct': f'2026-12-{22 + i // 40:02d}T{(i % 24):02d}:{(i % 60):02d}:00', 'cote_favori': 'home',
         'trois_sources': True, 'instants_tranche': 10, 'circuit': 'ATP', 'declenche': declenche,
         'ecart_horizon': {'> 6 h': ecart, '1–6 h': ecart, '< 1 h': ecart}, 'ecart_dernier': 0.1 if ferme else 1.0}
    if declenche:
        r.update({'heures_avant': 5.0, 'clv_pinnacle_pct': clv, 'clv_polymarket_pct': clv / 2, 'ferme': ferme})
    return r


def test_n_moins_de_30_pas_de_conclusion(boot_court):
    m = {f'u{i}': _rec(i, 2.0) for i in range(29)}
    s = H.statistiques(m)
    assert s['n_declenches'] == 29 and s['verdict']['code'] == 'trop_peu'
    texte = H.resume_telegram(s, {'paliers': {}}, '28/12/2026')
    assert "rien n'est conclu avant 30 matchs déclenchés" in texte and 'n = 29' in texte
    assert 'Règle gelée' not in texte


def test_verdicts_apres_30(boot_court):
    assert H.statistiques({f'u{i}': _rec(i, 1.0 + (i % 3) * 0.1) for i in range(30)})['verdict']['code'] == 'interessante'
    assert H.statistiques({f'u{i}': _rec(i, -0.5 + (i % 2) * 0.4) for i in range(30)})['verdict']['code'] == 'sans_avantage'
    assert H.statistiques({f'u{i}': _rec(i, (3.0 if i % 2 else -2.8)) for i in range(30)})['verdict']['code'] == \
        'non_concluant'
    # les matchs non déclenchés comptent dans la tranche, pas dans la CLV
    m = {f'u{i}': _rec(i, 1.0) for i in range(30)}
    m.update({f'v{i}': _rec(100 + i, None, declenche=False) for i in range(5)})
    s = H.statistiques(m)
    assert s['n_tranche'] == 35 and s['n_declenches'] == 30 and s['clv_pinnacle']['n'] == 30
    assert s['fermeture']['n'] == 30 and s['fermeture']['moyen'] == 0.0


def test_ic_bootstrap_par_match(boot_court):
    # un match à 100 instants (écart 2 pts) et un match à 3 instants (0 pt) : la moyenne est celle des MATCHS (1 pt)
    pin_a = courbe(CT, lambda h: 0.66, debut_h=100 * PAS / 3600)
    a = H.analyser_match(serie(CT, lambda h: 0.64, debut_h=100 * PAS / 3600), pin_a, None)
    ct_b = CT + 86400
    b = H.analyser_match(serie(ct_b, lambda h: 0.66, debut_h=3 * PAS / 3600), courbe(ct_b, lambda h: 0.66,
                                                                                    debut_h=3 * PAS / 3600), None)
    assert a['instants_tranche'] > 90 and b['instants_tranche'] <= 4
    s = H.statistiques({'a': a, 'b': b})
    tous = [x for x in s['ecart_par_horizon'].values() if x['n']]
    assert all(x['n'] <= 2 for x in tous)
    assert s['ecart_par_horizon']['dernier relevé']['moyen'] == pytest.approx(1.0)
    # IC = E.bootstrap sur UNE valeur par match, graine fixe par mesure
    v = [1.0 + 0.1 * i for i in range(40)]
    m = {f'u{i}': _rec(i, x) for i, x in enumerate(v)}
    ic = H.statistiques(m)['clv_pinnacle']['ic95']
    v_ordre = [r['clv_pinnacle_pct'] for _, r in H.ordre(m)]                       # ordre du début prévu
    attendu = E.bootstrap(v_ordre, H.N_BOOT, E.GRAINE + __import__('zlib').crc32(b'H21:b:pinnacle'))
    assert ic == [round(attendu[0], 3), round(attendu[1], 3)]


def test_paliers_figes_sur_les_premiers_matchs(boot_court):
    etat = H.etat_neuf(H.EMPREINTE_GELEE)
    etat['matchs'] = {f'u{i:03d}': _rec(i, 1.0) for i in range(35)}
    assert H.paliers_atteints(etat, '04/01/2027') == [30]
    p30 = etat['paliers']['30']
    assert p30['statistiques']['n_declenches'] == 30 and p30['statistiques']['clv_pinnacle']['moyen'] == 1.0
    etat['matchs'].update({f'w{i:03d}': _rec(200 + i, -5.0) for i in range(70)})        # plus tard, pires
    assert H.paliers_atteints(etat, '25/01/2027') == [100]
    assert etat['paliers']['30'] == p30                                                # jamais réécrit
    assert etat['paliers']['100']['statistiques']['n_declenches'] == 100
    s = H.statistiques(etat['matchs'])
    texte = H.resume_telegram(s, etat, '25/01/2027', [100])
    assert 'Palier n = 100' in texte and 'Règle gelée' in texte


# ════════════════════════════════════════════════════════════════════════════ bout en bout (fichiers au vrai format)
JOUEURS = ['Albert Rocheval', 'Bruno Dacquin', 'Carla Neyrat', 'Dina Folquet', 'Emile Sarrazin', 'Fanny Lhuillier',
           'Gaston Pujade', 'Hugo Merville', 'Ines Calvet', 'Jules Barrachin', 'Kevin Ortolan', 'Lea Vasseur']


def cotes(p, marge=0.04):
    return round(1.0 / (p * (1 + marge)), 3), round(1.0 / ((1 - p) * (1 + marge)), 3)


def ecrire_monde(tmp, matchs):
    """matchs : [(début ISO, tournoi, probabilité home, biais Polymarket en points sur le favori)]."""
    parts = tmp / 'parts'
    parts.mkdir(parents=True, exist_ok=True)
    courbes, pm, kx = [], {}, {}
    for i, (debut, tournoi, p, biais) in enumerate(matchs):
        ct = t_(debut)
        home, away = JOUEURS[2 * i % 12] + f' {i}', JOUEURS[(2 * i + 1) % 12] + f' {i}'
        uid = f'{debut[:10]}_{E.uid_nom(home)}_{E.uid_nom(away)}'
        oh, oa = cotes(p)
        sh = pc.shin_ph(oh, oa)
        hc, ac = [], []
        t = ct - 8 * 3600
        while t < ct:
            hc.append([iso(t) + 'Z', oh])
            ac.append([iso(t) + 'Z', oa])
            v_pm = sh - biais / 100.0 if sh >= 0.5 else sh + biais / 100.0
            for side, mid in (('home', v_pm), ('away', 1 - v_pm)):
                pm.setdefault(iso(t)[:10], []).append(
                    {'ts': iso(t) + '.000Z', 'event_type': 'book', 'market_id': f'9{i}', 'outcome_index': 0,
                     'market_type': 'match', 'local_side': side, 'local_uid': uid, 'bid': round(mid - 0.01, 4),
                     'ask': round(mid + 0.01, 4), 'mid': round(mid, 4), 'spread': 0.02})
            for side, mid in (('home', sh), ('away', 1 - sh)):
                kx.setdefault(iso(t)[:10], []).append(
                    {'ts': iso(t) + 'Z', 'event_ticker': f'KXATPMATCH-26DEC{i:03d}', 'local_uid': uid,
                     'local_side': side, 'mid': round(mid, 4), 'spread': 0.02, 'status': 'active'})
            t += 600
        courbes.append({'uid': uid, 'book': 'pinnacle', 'commence_time': debut + 'Z', 'home': home, 'away': away,
                        'tournament': tournoi, 'home_curve': hc, 'away_curve': ac})
    with gzip.open(parts / 'hist_book_2026-W52.jsonl.gz', 'wt', encoding='utf-8') as f:
        f.write(''.join(json.dumps(x) + '\n' for x in courbes))
    for nom, d in (('pm', pm), ('kx', kx)):
        for jour, lignes in d.items():
            with gzip.open(parts / f'{nom}_ticks_{jour}.jsonl.gz', 'wt', encoding='utf-8') as f:
                f.write(''.join(json.dumps(x, separators=(',', ':')) + '\n' for x in lignes))


def test_bout_en_bout_etat_resume_et_journal_sans_nom_ni_cote(tmp_path, sans_secrets, monkeypatch, capsys, boot_court):
    ecrire_monde(tmp_path, [
        ('2026-12-20T14:00:00', 'ATP Brisbane', 0.65, 1.5),          # avant le gel : exclu
        ('2026-12-21T14:00:00', 'ATP Brisbane', 0.65, 1.5),          # jour du gel : exclu
        ('2026-12-22T14:00:00', 'ATP Brisbane', 0.65, 1.5),          # compté, déclenché
        ('2026-12-23T10:00:00', 'WTA Auckland', 0.36, 1.2),          # favori away, compté, déclenché
        ('2026-12-23T16:00:00', 'ATP Brisbane', 0.66, 0.0),          # dans la tranche, pas d'écart
        ('2026-12-24T09:00:00', 'ATP Brisbane', 0.85, 1.5),          # hors tranche
        ('2026-12-24T12:00:00', 'ITF M25 Monastir', 0.65, 1.5),      # ITF : jamais
        ('2026-12-27T18:00:00', 'ATP Brisbane', 0.65, 1.5),          # commencé depuis moins de 24 h : plus tard
    ])
    etat_f = tmp_path / 'etat_h21.json'
    sortie = tmp_path / 'out'
    monkeypatch.chdir(tmp_path)
    args = ['--racine', str(tmp_path), '--sortie', str(sortie), '--etat', str(etat_f), '--date', '28/12/2026']
    assert H.main(args + ['--maintenant', '2026-12-28T06:00:00']) == 0
    etat = json.load(open(etat_f, encoding='utf-8'))
    m = etat['matchs']
    assert len(m) == 3 and sum(1 for r in m.values() if r['declenche']) == 2
    assert {r['ct'][:10] for r in m.values()} == {'2026-12-22', '2026-12-23'}
    assert etat['compteurs']['itf_exclus'] == 1 and etat['compteurs']['hors_tranche'] == 1
    assert etat['empreinte'] == H.EMPREINTE_GELEE and etat['enregistre_jusqu_au'] == '2026-12-27T06:00:00'
    away = next(r for r in m.values() if r['cote_favori'] == 'away')
    assert away['ecart_horizon']['> 6 h'] == pytest.approx(1.2, abs=0.01) and away['clv_pinnacle_pct'] > 0
    assert all(r['trois_sources'] for r in m.values())
    resume = (sortie / 'resume_h21.txt').read_text(encoding='utf-8')
    assert "rien n'est conclu avant 30 matchs déclenchés" in resume and 'H21' in resume
    assert not any(j.split()[0].lower() in resume.lower() for j in JOUEURS)               # aucun nom de joueur
    journal = capsys.readouterr()
    sortie_txt = journal.out + journal.err
    for interdit in ('pinnacle', 'polymarket', 'kalshi', 'cote', 'clv') + tuple(j.split()[0].lower() for j in JOUEURS):
        assert interdit not in sortie_txt.lower(), interdit
    assert not re.search(r'\d[.,]\d', sortie_txt)                                        # aucun prix, aucune cote
    assert 'bilan : 3 nouveau(x) · 3 dans la tranche · 2 déclenché(s)' in sortie_txt
    # relancé : rien en double ; une semaine plus tard : le match du 27/12 s'ajoute, rien d'autre ne bouge
    avant = json.dumps(m, sort_keys=True)
    assert H.main(args + ['--maintenant', '2026-12-28T07:00:00']) == 0
    e2 = json.load(open(etat_f, encoding='utf-8'))
    assert json.dumps({k: v for k, v in e2['matchs'].items()}, sort_keys=True) == avant
    assert H.main(args + ['--maintenant', '2027-01-04T06:00:00', '--date', '04/01/2027']) == 0
    e3 = json.load(open(etat_f, encoding='utf-8'))
    assert len(e3['matchs']) == 4 and all(e3['matchs'][k] == v for k, v in m.items())
    assert [x['date'] for x in e3['editions']][-1] == '04/01/2027'
    # aucun fichier écrit hors de tmp_path
    assert not os.path.exists(os.path.join(R, 'resume_h21.txt'))


def test_sans_coffre_rien_n_est_ecrit(tmp_path, sans_secrets, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert H.main(['--racine', str(tmp_path), '--sortie', str(tmp_path / 'o'), '--coffre']) == 0
    assert not (tmp_path / 'o').exists()
    assert '::warning::coffre R2 absent' in capsys.readouterr().out


def test_etat_illisible_jamais_ecrase(tmp_path):
    class Coffre:
        def get_with_etag(self, k):
            raise IOError('réseau')

        def put(self, *a, **k):
            raise AssertionError('ne doit pas écrire')
    with pytest.raises(IOError):
        H.lire_etat(Coffre())

    class Coffre2:
        def __init__(self):
            self.o = {}

        def get_with_etag(self, k):
            return (self.o[k], 'e1') if k in self.o else None

        def put(self, k, data, create_only=False, if_match=None, content_type=None):
            self.o[k] = (data, create_only, if_match)
    c = Coffre2()
    assert H.lire_etat(c) == (None, None)
    H.ecrire_etat(H.etat_neuf(H.EMPREINTE_GELEE), c)
    assert c.o[H.CLE_ETAT][1] is True and H.CLE_ETAT == 'prive/etudes/h_polymarket_favori.json'
    H.ecrire_etat(H.etat_neuf(H.EMPREINTE_GELEE), c, etag='e1')
    assert c.o[H.CLE_ETAT][2] == 'e1'


# ════════════════════════════════════════════════════════════════════════════ workflow et garde-fous
def test_workflow_etape_apres_l_etude_sans_telechargement():
    w = open(os.path.join(R, '.github', 'workflows', 'etude_kalshi_complete.yml'), encoding='utf-8').read()
    for l in w.splitlines():
        m = re.match(r'\s*(?:- )?name: (.*)$', l)
        if m:
            assert ': ' not in m.group(1), l
    assert 'schedule' not in w and 'cron' not in w and 'rapidapi' not in w.lower() and 'git push' not in w
    i_etude = w.index('scripts/etude_kalshi_pinnacle_complete.py --racine .')
    i_tg = w.index('- name: Telegram privé')
    i_h21 = w.index('- name: Suivi privé H21')
    assert i_etude < i_tg < i_h21
    etape = w[i_h21:]
    assert 'if: ${{ !cancelled() }}' in etape
    assert ('python scripts/discret.py --pouls 5 -- python scripts/polymarket_favori_track.py --racine . --sortie '
            '/tmp/h21 --coffre') in etape
    for x in ('--rapatrier', 'gh release', 'r2_parts', 'sync_from_r2', 'curl', 'cat '):
        assert x not in etape, x
    assert 'resume_h21.txt' in etape and 'telegram_envoi' in etape
    for l in w.splitlines():
        if l.strip().startswith('echo '):
            assert 'cat ' not in l and 'resume' not in l
    assert '/Tennis_Edge_Lab/registry/gel_h21.json' in w and '/scripts/' in w
    minutes = [int(l.split(':')[1]) for l in w.splitlines() if l.strip().startswith('timeout-minutes:')]
    assert max(minutes) <= 180
    # sorties de l'étude inchangées (1099, 1100, 1103)
    assert '--rapatrier --coffre ${ARG_AUTO}' in w and w.count("AUTO_ETUDE: ${{ inputs.auto && 'true' || 'false' }}") == 2
    assert 'scripts/polymarket_favori_track.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'),
                                                        encoding='utf-8').read().split()


def test_script_prive_et_lecteurs_partages():
    s = open(os.path.join(R, 'scripts', 'polymarket_favori_track.py'), encoding='utf-8').read()
    assert 'import etude_kalshi_pinnacle_complete as E' in s
    # aucune recopie de la lecture des relevés ni du Shin
    assert 'def shin' not in s and 'json.loads(line)' not in s and 'gzip' not in s
    for x in ('E.charger_pinnacle', 'E.charger_releves', 'E.Apparieur', 'E.instants', 'E.bootstrap', 'E.lignes_courbes'):
        assert x in s, x
    assert "CLE_ETAT = 'prive/etudes/h_polymarket_favori.json'" in s
    # rien de public : ni site, ni rapport payant, ni journal public
    for f in ('workers/algo/etudes.js', 'workers/algo/ventes.js', 'algo/index.html', 'simulateur/journal_changements.json'):
        p = os.path.join(R, f)
        if os.path.exists(p):
            t = open(p, encoding='utf-8').read()
            assert 'h_polymarket_favori' not in t and 'polymarket_favori_track' not in t and 'gel_h21' not in t, f
