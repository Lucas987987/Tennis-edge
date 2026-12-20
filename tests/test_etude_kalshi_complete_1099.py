"""1099 (20/12/2026, Lucas : « On a des milliers de matchs. Refais l'étude complète. ») — étude complète Kalshi / book
sharp sur données SYNTHÉTIQUES : appariement (exact, date décalée, noms inversés), grille, Shin, bootstrap par match,
tranches, avance retrouvée (Kalshi en retard de 10 min), règle du titre, image PNG 1080 × 1080, workflow.
Pas de réseau, tout dans tmp_path, rien d'écrit dans le dépôt."""
import datetime as dt
import gzip
import json
import math
import os
import random
import struct
import sys
import zlib

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import etude_kalshi_pinnacle_complete as E  # noqa: E402
import polymarket_common as pc  # noqa: E402

SERIES = {'ATP': 'KXATPMATCH', 'WTA': 'KXWTAMATCH', 'Challenger': 'KXATPCHALLENGERMATCH'}
TOURNOIS = {'ATP': 'ATP Paris', 'WTA': 'WTA Tokyo', 'Challenger': 'ATP Challenger Lyon'}


def iso(t):
    return (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t)).strftime('%Y-%m-%dT%H:%M:%S.%f')


def cotes(p, marge=0.04):
    """Cotes home / away d'un book avec marge (proportionnelle), arrondies au millième."""
    return round(1.0 / (p * (1 + marge)), 3), round(1.0 / ((1 - p) * (1 + marge)), 3)


def monde(tmp, n=99, retard_min=0, biais=0.0, graine=7, pre_h=6, direct_h=2, bruit=0.002):
    """Écrit parts/hist_book_*.jsonl.gz et parts/kx_ticks_*.jsonl.gz ; renvoie les uid particuliers.
    Kalshi = Shin(book) au même instant (± bruit, 0,2 pt par défaut), ou à l'instant − retard_min ; biais (points) retiré du
    favori côté Kalshi. Trois circuits, deux mois, 3 matchs par jour qui se recouvrent."""
    rng = random.Random(graine)
    parts = tmp / 'parts'
    parts.mkdir(parents=True, exist_ok=True)
    courbes = {}            # partition -> lignes
    ticks = {}              # jour -> lignes
    speciaux = {}
    debut = dt.datetime(2026, 10, 20, 12, 0)
    for i in range(n + 3):
        circuit = ('ATP', 'WTA', 'Challenger')[i % 3]
        ct_dt = debut + dt.timedelta(days=i // 3, minutes=40 * (i % 3))
        ct = (ct_dt - dt.datetime(1970, 1, 1)).total_seconds()
        jour = ct_dt.strftime('%Y-%m-%d')
        home, away = f'Joueur A{i}', f'Joueur B{i}'
        uid = f'{jour}_{E.uid_nom(home)}_{E.uid_nom(away)}'
        # niveau de départ : favoris de toutes forces (tranches 50–60 % … 90 %+)
        p = (0.52, 0.65, 0.75, 0.85, 0.93)[i % 5]
        if i % 2:
            p = 1 - p
        lo = math.log(p / (1 - p))
        t0 = ct - pre_h * 3600
        t_fin = ct + direct_h * 3600
        chemin = []
        t = t0 - (retard_min + 5) * 60
        while t <= t_fin:
            lo += rng.gauss(0, 0.03)
            chemin.append((t, 1 / (1 + math.exp(-lo))))
            t += 60
        hc, ac = [], []
        shin_t = []
        for t, q in chemin:
            if t < t0:
                continue
            oh, oa = cotes(q)
            hc.append([iso(t), oh])
            ac.append([iso(t), oa])
            shin_t.append((t, pc.shin_ph(oh, oa)))
        special = None
        if i == n:
            special = 'sans_courbe'
        elif i == n + 1:
            special = 'date'
        elif i == n + 2:
            special = 'inverse'
        rec = {'uid': uid, 'fixture_id': f'id{i}', 'book': 'pinnacle', 'commence_time': ct_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
               'home': home, 'away': away, 'tournament': TOURNOIS[circuit], 'home_curve': hc, 'away_curve': ac}
        autre = dict(rec, book='bet365', home_curve=[[x[0], x[1] * 0.9] for x in hc])
        part = f"hist_book_{ct_dt.strftime('%Y')}-W{ct_dt.isocalendar()[1]:02d}.jsonl.gz"
        if i == 5:           # courbe connue SEULEMENT par le live (un point par ligne, deux copies d'un même jour)
            for (t1, oh), (_, oa) in zip(hc, ac):
                pt = {'uid': uid, 'book': 'pinnacle', 'commence_time': rec['commence_time'], 'home': home, 'away': away,
                      'tournament': rec['tournament'], 't': t1, 'ho': oh, 'ao': oa}
                courbes.setdefault(f'live_match_{jour}.jsonl.gz', []).append(pt)
                courbes.setdefault(f'live_ancien/live_match_{jour}.jsonl', []).append(pt)
                courbes.setdefault(f'live_match_{jour}.jsonl.gz', []).append(dict(pt, book='bwin'))
        elif special != 'sans_courbe':
            if i == 4:       # courbe coupée en deux enregistrements, dans deux partitions : fusionnée
                m = len(hc) // 2
                courbes.setdefault(part, []).append(dict(rec, home_curve=hc[:m], away_curve=ac[:m]))
                courbes.setdefault('hist_book_2026-12.jsonl.gz', []).append(dict(rec, home_curve=hc[m:], away_curve=ac[m:]))
            else:
                courbes.setdefault(part, []).append(rec)
            courbes.setdefault(part, []).append(autre)
        # Relevés Kalshi : toutes les 30 s, de ct − pre_h − 1 h à la fin
        kuid, kh, flip = uid, 'home', False
        if special == 'date':
            kuid = f"{(ct_dt + dt.timedelta(days=1)).strftime('%Y-%m-%d')}_{E.uid_nom(home)}_{E.uid_nom(away)}"
        elif special == 'inverse':
            kuid, flip = f'{jour}_{E.uid_nom(away)}_{E.uid_nom(home)}', True
        speciaux[special or uid] = kuid
        evt = f"{SERIES[circuit]}-26OCT{i:03d}"
        t = ct - (pre_h + 1) * 3600
        j = 0
        while t <= t_fin:
            v = E.valeur_avant([x[0] for x in shin_t], [x[1] for x in shin_t], t - retard_min * 60)[0]
            if v is None:
                v = shin_t[0][1]
            if biais:
                v = v - biais / 100.0 if v >= 0.5 else v + biais / 100.0
            v = min(max(v + rng.uniform(-bruit, bruit), 0.01), 0.99)
            vh, va = (1 - v, v) if flip else (v, 1 - v)
            for side, mid in (('home', vh), ('away', va)):
                sp = 0.02
                if j % 97 == 13:
                    sp = 0.15                    # fourchette trop large : écartée
                ticks.setdefault(iso(t)[:10], []).append(
                    {'ts': iso(t) + 'Z', 'ticker': f'{evt}-{side[:1].upper()}', 'event_ticker': evt, 'local_uid': kuid,
                     'local_side': side, 'yes_bid': mid - sp / 2, 'yes_ask': mid + sp / 2, 'mid': mid, 'spread': sp,
                     'status': 'active' if j % 211 != 50 else 'closed'})
            j += 1
            t += 30
    (parts / 'live_ancien').mkdir(exist_ok=True)
    for nom, lignes in courbes.items():
        with (gzip.open(parts / nom, 'wt', encoding='utf-8') if nom.endswith('.gz')
              else open(parts / nom, 'w', encoding='utf-8')) as f:
            f.write(''.join(json.dumps(x) + '\n' for x in lignes))
    fichiers = []
    for jour, lignes in sorted(ticks.items()):
        p = parts / f'kx_ticks_{jour}.jsonl.gz'
        with gzip.open(p, 'wt', encoding='utf-8') as f:
            f.write(''.join(json.dumps(x) + '\n' for x in lignes))
        fichiers.append(str(p))
    return fichiers, speciaux


def lignes_de(tmp):
    for p in sorted((tmp / 'parts').glob('hist_book_*')) + sorted((tmp / 'parts').glob('live_match_*')) + sorted(
            (tmp / 'parts' / 'live_ancien').glob('live_match_*')):
        with pc._open(str(p)) as f:
            yield from f


def png_taille(chemin):
    """(largeur, hauteur) lues dans l'en-tête PNG (sans Pillow), après contrôle de la signature et du CRC d'IHDR."""
    b = open(chemin, 'rb').read(33)
    assert b[:8] == b'\x89PNG\r\n\x1a\n' and b[12:16] == b'IHDR'
    assert struct.unpack('>I', b[29:33])[0] == zlib.crc32(b[12:29])
    return struct.unpack('>II', b[16:24])


@pytest.fixture
def sans_secrets(monkeypatch):
    for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT', 'R2_PRIMARY', 'R2_HIST_MATERIALIZE',
              'TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID'):
        monkeypatch.delenv(n, raising=False)


# ════════════════════════════════════════════════════════════════════════════ appariement, grille, Shin
def test_appariement_exact_date_inverse_et_taux(tmp_path, sans_secrets):
    fichiers, sp = monde(tmp_path, n=12)
    pin, st_pin, _ = E.charger_pinnacle(lignes_de(tmp_path))
    assert st_pin['matchs_avec_courbe'] == 14 and st_pin['matchs_fusionnes'] == 1      # bet365 ignoré, 1 fusion
    assert st_pin['matchs_avec_live'] == 1
    e5 = [v for k, v in pin.items() if 'a5_' in k][0]
    assert len(e5['t']) == 8 * 60 + 1                                                  # live : copies fusionnées
    # filtre mémoire : une courbe sans match Kalshi possible n'est pas gardée, mais comptée
    garder = E.garde_pour(E.uids_kalshi(fichiers))
    pin2, st2, tous = E.charger_pinnacle(lignes_de(tmp_path), garder=garder)
    assert set(pin2) == set(pin) and st2['matchs_ecartes_sans_kalshi'] == 0 and len(tous) == 14
    seul = E.garde_pour({'2026-10-21_joueur_a3_joueur_b3'})
    assert seul('2026-10-21_joueur_a3_joueur_b3', 'Joueur A3', 'Joueur B3')
    assert seul('2026-10-22_joueur_a3_joueur_b3', 'Joueur A3', 'Joueur B3')              # ±1 jour
    assert seul('2026-10-21_joueur_b3_joueur_a3', 'Joueur B3', 'Joueur A3')              # noms inversés
    assert not seul('2026-10-24_joueur_a3_joueur_b3', 'Joueur A3', 'Joueur B3')
    _, st3, tous3 = E.charger_pinnacle(lignes_de(tmp_path), garder=seul)
    assert st3['matchs_avec_courbe'] == 1 and st3['matchs_ecartes_sans_kalshi'] == 13 and len(tous3) == 14
    app = E.Apparieur(pin)
    series, inf = E.charger_kalshi(fichiers, app)
    assert inf['matchs_kalshi'] == 15 and inf['apparies'] == 14                         # celui sans courbe : non
    assert inf['modes'] == {'exact': 12, 'date': 1, 'inverse': 1}
    assert app(sp['sans_courbe']) is None
    assert app(sp['date'])[2] == 'date' and app(sp['inverse'])[1:] == (True, 'inverse')
    # noms inversés : la probabilité est retournée → l'écart reste nul
    s = series[sp['inverse']]
    e = pin[s['pin']]
    pts = [x for x in E.instants(s['t'], s['p'], e['t'], e['p'], e['ct']) if x[3] == 'avant']
    assert pts and max(abs(b - a) for _, b, a, _ in pts) < 0.004
    assert inf['matchs_kalshi_par_circuit'] == {'ATP': 5, 'WTA': 5, 'Challenger': 5}


def test_courbe_fusionnee_complete(tmp_path, sans_secrets):
    monde(tmp_path, n=6)
    pin, _, _ = E.charger_pinnacle(lignes_de(tmp_path))
    e = [v for k, v in pin.items() if 'a4_' in k][0]
    assert e['n_rec'] == 2 and len(e['t']) == 8 * 60 + 1                     # les deux moitiés, sans trou


def test_grille_shin_et_avant_le_debut(tmp_path):
    ct = 1_800_000_000.0                                                     # multiple de 300 s
    pt = [ct - 3600 + 60 * k for k in range(0, 61)] + [ct + 30.0, ct + 400.0]
    oh = [1.5 + 0.001 * k for k in range(len(pt))]
    h = {t: o for t, o in zip(pt, oh)}
    a = {t: 2.6 for t in pt}
    ts, ps = E.serie_shin(h, a)
    assert ps[0] == pytest.approx(pc.shin_ph(1.5, 2.6)) and pc.shin_ph(1.5, 2.6) != pytest.approx(pc.prop_ph(1.5, 2.6))
    kt = [ct - 3700 + 20 * k for k in range(0, 400)]
    kp = [0.6] * len(kt)
    pts = E.instants(kt, kp, ts, ps, ct, pas_min=5)
    av = [x for x in pts if x[3] == 'avant']
    assert all(T % 300 == 0 and T < ct for T, _, _, _ in av)
    assert len(av) == 12 and av[0][0] == ct - 3600                          # ct − 60 min … ct − 5 min
    assert av[-1][1] == pytest.approx(ps[ts.index(ct - 300)])                # dernière valeur connue, sans anticipation
    di = [x for x in pts if x[3] == 'direct']
    assert [x[0] for x in di] == [ct, ct + 300.0]                            # jusqu'au dernier point de la courbe
    assert di[0][1] == pytest.approx(pc.shin_ph(oh[60], 2.6)) and di[1][1] == pytest.approx(pc.shin_ph(oh[61], 2.6))
    vieux = E.instants(kt, kp, ts[:61] + E.array('d', [ct + 1500.0]), ps[:61] + E.array('d', [0.5]), ct, pas_min=5)
    assert [x[0] for x in vieux if x[3] == 'direct'] == [ct, ct + 300, ct + 600, ct + 1500]   # figée > 10 min : écartés


# ════════════════════════════════════════════════════════════════════════════ statistiques
def test_bootstrap_par_match_plus_large_que_le_naif():
    c = E.Cumul()
    for i in range(12):
        m = (i - 5.5) * 0.4                                                  # moyennes de match dispersées
        for k in range(200):                                                 # 200 instants quasi identiques par match
            c.ajouter('global', f'u{i}', m + 0.001 * (k % 3), m + 0.001 * (k % 3))
    s = E.stats_groupe(c, 'global', n_boot=500)
    assert s['n_matchs'] == 12 and s['n_instants'] == 2400
    lb, hb = s['fav']['ic_bootstrap_match']
    ln, hn = s['fav']['ic_naif_instants']
    assert (hb - lb) > 5 * (hn - ln)                                         # les instants ne sont pas indépendants
    assert lb < s['fav']['moyen'] < hb and s['fav']['ic_normal_match'][0] < 0 < s['fav']['ic_normal_match'][1]
    c2 = E.Cumul()
    for i in range(5):
        c2.ajouter('g', f'u{i}', 0.3, 0.3)
    assert E.stats_groupe(c2, 'g', n_boot=100)['home']['ic_bootstrap_match'] == [0.3, 0.3]
    assert E.bootstrap([1.0, 2.0], 50, 1) == E.bootstrap([1.0, 2.0], 50, 1)  # reproductible


def test_tranches_horizons_circuits():
    assert [E.tranche_de(x) for x in (0.5, 0.59, 0.6, 0.85, 0.95, 1.0)] == ['50–60 %', '50–60 %', '60–70 %', '80–90 %',
                                                                         '90 %+', '90 %+']
    assert [E.horizon_de(x) for x in (30, 24, 7, 1, 0.2)] == ['> 24 h', '> 24 h', '6–24 h', '1–6 h', '< 1 h']
    assert E.circuit_de('KXATPCHALLENGERMATCH-26DEC10X') == 'Challenger' and E.circuit_de('KXWTAMATCH-X') == 'WTA'
    assert E.circuit_de('KXATPMATCH-X') == 'ATP' and E.circuit_de(None, 'ITF M25 Lyon') == 'ITF'
    assert E.circuit_de(None, 'WTA 125 Paris') == 'WTA' and E.circuit_de(None, None) is None


# ════════════════════════════════════════════════════════════════════════════ règle du titre
def _g(n, fav, home, ic_f, ic_h, absolu):
    return {'n_matchs': n, 'fav': {'moyen': fav, 'ic_bootstrap_match': ic_f},
            'home': {'moyen': home, 'ic_bootstrap_match': ic_h}, 'absolu': {'moyen': absolu}}


def test_regle_du_titre():
    v = E.verdict(_g(300, -0.06, 0.02, [-0.17, 0.04], [-0.1, 0.12], 0.8))
    assert v['code'] == 'meme_prix' and 'même prix' in v['titre']
    v = E.verdict(_g(300, 0.1, 0.0, [-0.2, 0.55], [-0.1, 0.1], 0.8))        # intervalle qui sort de ±0,5
    assert v['code'] == 'incertain' and 'même prix' not in v['titre']
    v = E.verdict(_g(300, 0.1, 0.0, [-0.2, 0.3], [-0.1, 0.1], 1.4))          # pas de biais, mais 1,4 pt d'écart absolu
    assert v['code'] == 'sans_biais' and 'même prix' not in v['titre']
    v = E.verdict(_g(300, 0.9, 0.1, [0.6, 1.2], [-0.2, 0.3], 1.5))
    assert v['code'] == 'ecart' and 'pas le même prix' in v['titre'] and 'plus haut' in v['phrase']
    v = E.verdict(_g(300, -0.49, 0.0, [-0.6, -0.4], [-0.1, 0.1], 0.9))       # |m| < 0,5 mais IC hors bande
    assert v['code'] == 'incertain'
    v = E.verdict(_g(29, 0.0, 0.0, [-0.1, 0.1], [-0.1, 0.1], 0.2))
    assert v['code'] == 'trop_peu' and 'même prix' not in v['titre']
    v = E.verdict(_g(300, 0.0, 0.7, [-0.1, 0.1], [0.55, 0.85], 0.9))         # écart côté home seulement : pas « même prix »
    assert v['code'] == 'ecart'


def test_phrase_avance():
    base = {'n_paires': 100, 'grille_min': 5.0, 'seuil_bruit_95': 0.1}
    assert 'Aucune avance' in E.phrase_avance(dict(base, lag_optimal_min=-15, correlation_max=0.08))
    assert 'ensemble' in E.phrase_avance(dict(base, lag_optimal_min=5, correlation_max=0.5))
    assert 'Kalshi bouge en avance' in E.phrase_avance(dict(base, lag_optimal_min=-20, correlation_max=0.5))
    assert "Pinnacle bouge en avance sur Kalshi d'environ 10 min" in E.phrase_avance(
        dict(base, lag_optimal_min=10, correlation_max=0.5))
    assert 'pas encore assez' in E.phrase_avance(dict(base, n_paires=5, lag_optimal_min=0, correlation_max=0.9))


# ════════════════════════════════════════════════════════════════════════════ avance
def test_correlations_numpy_et_python_identiques():
    if E._np is None:
        pytest.skip('numpy absent : seul le calcul en Python pur existe ici')
    rng = random.Random(3)
    x = [rng.gauss(0, 1) for _ in range(150)]
    y = [0.0] * 4 + x[:-4]
    y = [v + rng.gauss(0, 0.3) for v in y]
    a, b = E.correls_lags(x, y, 12, numpy=True), E.correls_lags(x, y, 12, numpy=False)
    assert a.keys() == b.keys() and all(abs(a[k] - b[k]) < 1e-9 for k in a)
    assert max(a, key=a.get) == -4                                            # x en avance de 4 pas
    plat = [0.0] * 50
    assert E.correls_lags(plat, x[:50], 5, numpy=True) == {} == E.correls_lags(plat, x[:50], 5, numpy=False)


@pytest.mark.parametrize('numpy', [True, False])
def test_kalshi_en_retard_de_10_min_detecte(tmp_path, sans_secrets, numpy):
    if numpy and E._np is None:
        pytest.skip('numpy absent')
    fichiers, _ = monde(tmp_path, n=30, retard_min=10, pre_h=4, direct_h=0)
    pin, _, _ = E.charger_pinnacle(lignes_de(tmp_path))
    series, _ = E.charger_kalshi(fichiers, E.Apparieur(pin))
    _, matchs, _ = E.comparer(series, pin)
    ll = E.lead_lag(matchs, 5.0, 30, numpy=numpy)
    assert ll['lag_optimal_min'] == 10.0 and ll['concluant']
    assert ll['correlation_max'] > ll['seuil_bruit_95'] and ll['n_appariements_factices'] == 30
    assert 'Pinnacle bouge en avance sur Kalshi' in E.phrase_avance(ll)
    if numpy:
        fin = E.lead_lag(matchs, 1.0, 10, numpy=True)
        assert fin['lag_optimal_min'] == 10.0 and fin['concluant']


# ════════════════════════════════════════════════════════════════════════════ étude complète, rapport, image
def test_etude_complete_meme_prix_et_images(tmp_path, sans_secrets):
    fichiers, _ = monde(tmp_path, n=99)
    rap = E.etudier(fichiers, lignes_de(tmp_path), '20/12/2026', n_boot=300, n_permut=20, n_permut_fin=5)
    g = rap['global']
    assert rap['appariement']['matchs_kalshi'] == 102 and rap['appariement']['apparies'] == 101
    assert rap['appariement']['taux'] == pytest.approx(101 / 102, abs=1e-4)
    assert g['n_matchs'] == 101 and abs(g['fav']['moyen']) < 0.1 and g['absolu']['moyen'] < 0.3
    assert g['part_instants_moins_1pt'] > 0.99
    assert rap['verdict']['code'] == 'meme_prix'
    assert set(rap['par_circuit']) == {'ATP', 'WTA', 'Challenger'}
    assert set(rap['par_mois']) == {'2026-10', '2026-11'}
    assert set(rap['par_phase']) == {'avant', 'direct'} and rap['par_phase']['avant']['n_matchs'] == 101
    assert set(rap['par_tranche']) == {'50–60 %', '60–70 %', '70–80 %', '80–90 %', '90 %+'}
    assert {'1–6 h', '< 1 h'} <= set(rap['par_horizon']) and '> 24 h' not in rap['par_horizon']
    assert rap['resolution']['grille_1_min_possible'] and 'grille_1_min' in rap['lead_lag']
    assert 'ensemble' in rap['phrase_avance'] or 'Aucune avance' in rap['phrase_avance']
    sortie = tmp_path / 'sortie'
    chemins = E.ecrire(rap, str(sortie), R)
    doc = json.load(open(sortie / 'kalshi_pinnacle_complete.json', encoding='utf-8'))
    assert doc['verdict']['titre'] == 'Tennis : Kalshi et Pinnacle donnent le même prix'
    txt = (sortie / 'resume.txt').read_text(encoding='utf-8')
    assert 'Appariement : 101 / 102' in txt and 'bootstrap' in txt
    if not E.disponible():
        pytest.skip('Pillow absent : pas d\'image (le reste est vérifié)')
    pngs = [p for p in chemins if p.endswith('.png')]
    assert [os.path.basename(p) for p in pngs] == ['kalshi_pinnacle_tennis.png', 'kalshi_pinnacle_circuits.png']
    for p in pngs:
        assert png_taille(p) == (1080, 1080) and os.path.getsize(p) > 10000


def test_ecart_reel_le_titre_ne_dit_plus_meme_prix(tmp_path, sans_secrets):
    fichiers, _ = monde(tmp_path, n=45, biais=1.5)
    rap = E.etudier(fichiers, lignes_de(tmp_path), '20/12/2026', n_boot=300, n_permut=5, n_permut_fin=0)
    assert 1.2 < rap['global']['fav']['moyen'] < 1.6
    assert rap['verdict']['code'] == 'ecart' and 'même prix' not in rap['verdict']['titre'].replace('pas le même', '')
    assert 'plus haut' in rap['verdict']['phrase']
    assert set(rap['verdicts_par_circuit'].values()) == {'trop_peu'}           # 15 matchs par circuit
    sortie = tmp_path / 's'
    chemins = E.ecrire(rap, str(sortie), R)
    if E.disponible():
        assert [os.path.basename(p) for p in chemins if p.endswith('.png')] == ['kalshi_pinnacle_tennis.png']


def test_main_bout_en_bout_sans_reseau(tmp_path, sans_secrets, monkeypatch):
    monde(tmp_path, n=9, pre_h=3, direct_h=1)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(E, 'N_BOOT', 100)
    monkeypatch.setattr(E, 'N_PERMUT', 3)
    monkeypatch.setattr(E, 'N_PERMUT_FIN', 2)
    sortie = tmp_path / 'out'
    assert E.main(['--racine', str(tmp_path), '--sortie', str(sortie), '--date', '20/12/2026', '--coffre']) == 0
    doc = json.load(open(sortie / 'kalshi_pinnacle_complete.json', encoding='utf-8'))
    assert doc['global']['n_matchs'] == 11 and doc['verdict']['code'] == 'trop_peu'
    assert doc['donnees']['partitions_kalshi'] == len(list((tmp_path / 'parts').glob('kx_ticks_*')))


# ════════════════════════════════════════════════════════════════════════════ workflow et garde-fous
def test_workflow_manuel_discret_et_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'etude_kalshi_complete.yml'), encoding='utf-8').read()
    nom = w.split('\n')[0]
    assert nom.startswith('name: ') and ': ' not in nom[6:]
    assert 'workflow_dispatch' in w and 'schedule' not in w and 'cron' not in w
    assert 'rapidapi' not in w.lower()
    assert 'scripts/discret.py --pouls 5 -- python scripts/etude_kalshi_pinnacle_complete.py' in w
    assert '--rapatrier --coffre' in w and 'R2_HIST_MATERIALIZE' in w
    assert 'sendPhoto' in w and '-o /dev/null' in w and 'telegram_envoi' in w
    assert 'git push' not in w and 'contents: read' in w
    assert 'scripts/etude_kalshi_pinnacle_complete.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'),
                                                               encoding='utf-8').read()
    s = open(os.path.join(R, 'scripts', 'etude_kalshi_pinnacle_complete.py'), encoding='utf-8').read()
    assert "CLE_COFFRE = 'prive/etudes/kalshi_pinnacle_complete.json'" in s
    assert 'RÈGLE DU TITRE — ÉCRITE LE 20/12/2026 AVANT LE CODE' in s
    for f in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        p = os.path.join(R, '.github', 'workflows', f)
        if os.path.exists(p):
            assert 'rapidapi' not in open(p, encoding='utf-8').read().lower()


def test_nombres_a_la_francaise():
    assert E.fr_nb(-0.0612, 2, True) == '−0,06' and E.fr_nb(0.04, 2, True) == '+0,04'
    assert E.fr_ent(27597) == '27 597' and E.fr_nb(1234.5, 1) == '1 234,5'
