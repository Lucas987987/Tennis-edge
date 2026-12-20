"""1100 (20/12/2026, Lucas : « La même étude avec Polymarket, lancée en même temps ») — étude complète Polymarket / book
sharp et comparaison directe Polymarket / Kalshi, sur données SYNTHÉTIQUES au vrai format des collecteurs :
relevés Polymarket (parts/pm_ticks_*.jsonl.gz : une ligne par jeton, séparateurs compacts, market_type match/set1/set2,
événements de service sans local_uid, échanges sans milieu de fourchette), relevés Kalshi (parts/kx_ticks_*), courbes
(parts/hist_book_*). Appariement, source polymarket, même schéma JSON que Kalshi, comparaison Poly–Kalshi (écart et
avance retrouvés), n < 30 → « pas encore assez de matchs », images PNG valides (lues sans Pillow), workflow.
Pas de réseau, tout dans tmp_path, rien d'écrit dans le dépôt, dates fixes (--date, données d'octobre 2026)."""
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
_EPOCH = dt.datetime(1970, 1, 1)


def iso(t):
    return (_EPOCH + dt.timedelta(seconds=t)).strftime('%Y-%m-%dT%H:%M:%S.%f')


def iso_pm(t):
    """Horodatage du collecteur Polymarket (millisecondes + Z)."""
    return iso(t)[:23] + 'Z'


def cotes(p, marge=0.04):
    return round(1.0 / (p * (1 + marge)), 3), round(1.0 / ((1 - p) * (1 + marge)), 3)


def compact(x):
    """Comme polymarket_collector_scripts.append_jsonl : séparateurs compacts, accents gardés."""
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))


def monde(tmp, n=60, pre_h=4, direct_h=1, pm_retard_min=0, kx_retard_min=0, pm_biais=0.0, pm_saute=None, graine=11,
          kalshi=True, polymarket=True, bruit=0.002):
    """Écrit courbes + relevés Kalshi + relevés Polymarket. Polymarket et Kalshi = Shin(book) (± bruit) à l'instant
    − retard ; pm_biais (points) retiré du favori côté Polymarket ; pm_saute(i) → match absent de Polymarket.
    Les trois derniers matchs : sans courbe, date décalée (+1 jour) et noms inversés, côté Polymarket comme Kalshi."""
    rng = random.Random(graine)
    parts = tmp / 'parts'
    parts.mkdir(parents=True, exist_ok=True)
    courbes, kx, pm, speciaux = {}, {}, {}, {}
    debut = dt.datetime(2026, 10, 20, 12, 0)
    for i in range(n + 3):
        circuit = ('ATP', 'WTA', 'Challenger')[i % 3]
        ct_dt = debut + dt.timedelta(days=i // 3, minutes=40 * (i % 3))
        ct = (ct_dt - _EPOCH).total_seconds()
        jour = ct_dt.strftime('%Y-%m-%d')
        home, away = f'Joueur A{i}', f'Joueur B{i}'
        uid = f'{jour}_{E.uid_nom(home)}_{E.uid_nom(away)}'
        p = (0.52, 0.65, 0.75, 0.85, 0.93)[i % 5]
        if i % 2:
            p = 1 - p
        lo = math.log(p / (1 - p))
        t0, t_fin = ct - pre_h * 3600, ct + direct_h * 3600
        chemin, t = [], t0 - (max(pm_retard_min, kx_retard_min) + 5) * 60
        while t <= t_fin:
            lo += rng.gauss(0, 0.03)
            chemin.append((t, 1 / (1 + math.exp(-lo))))
            t += 60
        hc, ac, sh_t, sh_p = [], [], [], []
        for t, q in chemin:
            if t < t0:
                continue
            oh, oa = cotes(q)
            hc.append([iso(t), oh])
            ac.append([iso(t), oa])
            sh_t.append(t)
            sh_p.append(pc.shin_ph(oh, oa))
        special = {n: 'sans_courbe', n + 1: 'date', n + 2: 'inverse'}.get(i)
        if special != 'sans_courbe':
            part = f"hist_book_{ct_dt.strftime('%Y')}-W{ct_dt.isocalendar()[1]:02d}.jsonl.gz"
            rec = {'uid': uid, 'book': 'pinnacle', 'commence_time': ct_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
                   'home': home, 'away': away, 'tournament': TOURNOIS[circuit], 'home_curve': hc, 'away_curve': ac}
            courbes.setdefault(part, []).append(rec)
        ruid, flip = uid, False
        if special == 'date':
            ruid = f"{(ct_dt + dt.timedelta(days=1)).strftime('%Y-%m-%d')}_{E.uid_nom(home)}_{E.uid_nom(away)}"
        elif special == 'inverse':
            ruid, flip = f'{jour}_{E.uid_nom(away)}_{E.uid_nom(home)}', True
        speciaux[special or uid] = ruid

        def prix(t, retard, biais):
            v = E.valeur_avant(sh_t, sh_p, t - retard * 60)[0]
            v = sh_p[0] if v is None else v
            if biais:
                v = v - biais / 100.0 if v >= 0.5 else v + biais / 100.0
            v = min(max(v + rng.uniform(-bruit, bruit), 0.01), 0.99)
            return (1 - v, v) if flip else (v, 1 - v)

        evt = f"{SERIES[circuit]}-26OCT{i:03d}"
        sur_pm = polymarket and not (pm_saute and pm_saute(i) and special is None)
        mid_pm = f'77{i:05d}'
        # outcome 0 = joueur « away » un match sur deux : c'est local_side qui fait foi, jamais outcome_index
        cotes_pm = ('away', 'home') if i % 2 else ('home', 'away')
        if sur_pm:
            pm.setdefault(iso(ct - (pre_h + 1) * 3600)[:10], []).append(
                {'ts': iso_pm(ct - (pre_h + 1) * 3600), 'event_type': 'new_market', 'market_id': mid_pm})
        t, j = ct - (pre_h + 1) * 3600, 0
        while t <= t_fin:
            if kalshi:
                for side, mid in zip(('home', 'away'), prix(t, kx_retard_min, 0.0)):
                    sp = 0.15 if j % 97 == 13 else 0.02
                    kx.setdefault(iso(t)[:10], []).append(
                        {'ts': iso(t) + 'Z', 'ticker': f'{evt}-{side[:1].upper()}', 'event_ticker': evt,
                         'local_uid': ruid, 'local_side': side, 'yes_bid': mid - sp / 2, 'yes_ask': mid + sp / 2,
                         'mid': mid, 'spread': sp, 'status': 'active'})
            if sur_pm:
                vals = dict(zip(('home', 'away'), prix(t, pm_retard_min, pm_biais)))
                typ = ('price_change', 'book', 'best_bid_ask')[j % 3]
                for idx, side in enumerate(cotes_pm):
                    mid = round(vals[side], 4)
                    sp = 0.15 if j % 89 == 5 else 0.02
                    row = {'ts': iso_pm(t), 'event_type': typ, 'market_id': mid_pm, 'outcome_index': idx,
                           'market_type': 'match', 'local_side': side, 'local_uid': ruid,
                           'bid': round(mid - sp / 2, 4), 'ask': round(mid + sp / 2, 4), 'mid': mid, 'spread': sp}
                    if typ == 'price_change':
                        row.update({'price': 0.07, 'size': 12.0, 'side': 'BUY'})
                    pm.setdefault(iso(t)[:10], []).append(row)
                    # set 1 au même instant, prix sans rapport : ne doit JAMAIS entrer dans l'étude « match »
                    pm[iso(t)[:10]].append(dict(row, market_type='set1', market_id=mid_pm + '1', mid=0.5,
                                                bid=0.49, ask=0.51, spread=0.02))
                if j % 10 == 0:          # échange : pas de milieu de fourchette (ignoré)
                    pm[iso(t)[:10]].append({'ts': iso_pm(t + 8), 'event_type': 'last_trade_price',
                                            'market_id': mid_pm, 'outcome_index': 0, 'market_type': 'match',
                                            'local_side': cotes_pm[0], 'local_uid': ruid, 'price': 0.99,
                                            'size': 5.0, 'side': 'BUY'})
                if j % 50 == 0:          # marché Polymarket non apparié au match local : local_uid nul
                    pm[iso(t)[:10]].append(dict(row, local_uid=None, local_side=None, market_id='999'))
            j += 1
            t += 30
    for nom, lignes in courbes.items():
        with gzip.open(parts / nom, 'wt', encoding='utf-8') as f:
            f.write(''.join(json.dumps(x) + '\n' for x in lignes))
    fk, fp = [], []
    for jour, lignes in sorted(kx.items()):
        p = parts / f'kx_ticks_{jour}.jsonl.gz'
        with gzip.open(p, 'wt', encoding='utf-8') as f:
            f.write(''.join(json.dumps(x) + '\n' for x in lignes))
        fk.append(str(p))
    for jour, lignes in sorted(pm.items()):
        p = parts / f'pm_ticks_{jour}.jsonl.gz'
        with gzip.open(p, 'wt', encoding='utf-8') as f:
            f.write(''.join(compact(x) + '\n' for x in lignes))
        fp.append(str(p))
    return fk, fp, speciaux


def lignes_de(tmp):
    for p in sorted((tmp / 'parts').glob('hist_book_*')):
        with pc._open(str(p)) as f:
            yield from f


def png_valide(chemin):
    """(largeur, hauteur) d'un PNG complet, sans Pillow : signature, CRC d'IHDR, et IEND à la fin."""
    b = open(chemin, 'rb').read()
    assert b[:8] == b'\x89PNG\r\n\x1a\n' and b[12:16] == b'IHDR'
    assert struct.unpack('>I', b[29:33])[0] == zlib.crc32(b[12:29])
    assert b[-12:] == b'\x00\x00\x00\x00IEND\xaeB`\x82'
    return struct.unpack('>II', b[16:24])


def cles(d, prefixe=''):
    """Ensemble des chemins de clés d'un rapport (dictionnaires imbriqués), sans les valeurs : sert à comparer les
    schémas. Les tableaux par clé variable (mois, tranches…) sont réduits à leur première entrée."""
    out = set()
    for k, v in d.items():
        p = f'{prefixe}/{k}'
        if prefixe.split('/')[-1] in ('par_mois', 'par_tranche', 'par_circuit', 'par_phase', 'par_horizon', 'profil',
                                      'modes', 'matchs_kalshi_par_circuit', 'apparies_par_circuit',
                                      'verdicts_par_circuit'):
            p = f'{prefixe}/*'
        out.add(p)
        if isinstance(v, dict):
            out |= cles(v, p)
    return out


@pytest.fixture
def sans_secrets(monkeypatch):
    for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT', 'R2_PRIMARY', 'R2_HIST_MATERIALIZE',
              'TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'PM_TICKS_GLOB', 'KX_TICKS_GLOB', 'MARKET_TYPE'):
        monkeypatch.delenv(n, raising=False)


# ════════════════════════════════════════════════════════════════════════════ lecture Polymarket et appariement
def test_lecture_polymarket_format_reel_et_appariement(tmp_path, sans_secrets):
    _, fp, sp = monde(tmp_path, n=12, kalshi=False)
    assert E.uids_kalshi(fp) == set(sp.values())                     # local_uid nul : ignoré
    pin, st_pin, _ = E.charger_pinnacle(lignes_de(tmp_path))
    assert st_pin['matchs_avec_courbe'] == 14
    app = E.Apparieur(pin)
    series, inf = E.charger_polymarket(fp, app)
    assert inf['matchs_kalshi'] == 15 and inf['apparies'] == 14                     # celui sans courbe : non
    assert inf['modes'] == {'exact': 12, 'date': 1, 'inverse': 1}
    # circuit d'après le tournoi de la courbe (le relevé Polymarket ne le porte pas) ; sans courbe : inconnu
    assert inf['matchs_kalshi_par_circuit'] == {'ATP': 4, 'WTA': 5, 'Challenger': 5, 'inconnu': 1}
    assert {s['circuit'] for s in series.values()} == {'ATP', 'WTA', 'Challenger'}
    # set1 (prix 0,5), échanges à 0,99, fourchettes larges, outcome_index inversé : rien ne fausse la série « match »
    for kuid, s in series.items():
        e = pin[s['pin']]
        pts = [x for x in E.instants(s['t'], s['p'], e['t'], e['p'], e['ct']) if x[3] == 'avant']
        ecarts = [abs(b - a) for _, b, a, _ in pts]
        # (un relevé écarté pour fourchette large laisse la minute précédente : quelques dixièmes au plus ; un set 1 à
        # 0,5 mêlé à la série donnerait plusieurs points de moyenne)
        assert pts and sum(ecarts) / len(ecarts) < 0.003 and max(ecarts) < 0.03, kuid
    # lignes lues : seulement les « match » (les set1 sont écartées avant le décodage JSON)
    n_match = sum(1 for p in fp for l in gzip.open(p, 'rt', encoding='utf-8')
                  if '"market_type":"match"' in l and '"local_uid"' in l)
    assert inf['ticks_lus'] == n_match


def test_lecture_kalshi_inchangee_par_le_lecteur_commun(tmp_path, sans_secrets):
    fk, _, _ = monde(tmp_path, n=6, polymarket=False)
    pin, _, _ = E.charger_pinnacle(lignes_de(tmp_path))
    a = E.charger_kalshi(fk, E.Apparieur(pin))
    b = E.charger_releves(fk, E.Apparieur(pin), source='kalshi')
    assert a[1] == b[1] and list(a[0]) == list(b[0])
    assert all(list(a[0][k]['p']) == list(b[0][k]['p']) for k in a[0])
    assert a[1]['matchs_kalshi_par_circuit'] == {'ATP': 3, 'WTA': 3, 'Challenger': 3}


# ════════════════════════════════════════════════════════════════════════════ étude Polymarket : rapport et images
def test_etude_polymarket_meme_prix_meme_schema_et_images(tmp_path, sans_secrets):
    fk, fp, _ = monde(tmp_path, n=93)
    raps = E.etudier_sources({'kalshi': fk, 'polymarket': fp}, lignes_de(tmp_path), '20/12/2026', n_boot=200,
                             n_permut=10, n_permut_fin=3)
    assert set(raps) == {'kalshi', 'polymarket', 'polymarket_kalshi'}
    rk, rp = raps['kalshi'], raps['polymarket']
    assert rk['source'] == 'kalshi' and rk['etude'] == 'kalshi_pinnacle_complete' and rk['reference'] == 'pinnacle'
    assert rp['source'] == 'polymarket' and rp['etude'] == 'polymarket_pinnacle_complete'
    assert cles(rp) == cles(rk)                                                  # même schéma JSON
    assert rp['appariement']['matchs_kalshi'] == 96 and rp['appariement']['apparies'] == 95
    assert rp['global']['n_matchs'] == 95 and abs(rp['global']['fav']['moyen']) < 0.1
    assert rp['verdict'] == {'code': 'meme_prix', 'titre': 'Tennis : Polymarket et Pinnacle donnent le même prix',
                             'phrase': rp['verdict']['phrase']}
    assert rk['verdict']['titre'] == 'Tennis : Kalshi et Pinnacle donnent le même prix'
    assert set(rp['par_circuit']) == {'ATP', 'WTA', 'Challenger'} and set(rp['par_mois']) == {'2026-10', '2026-11'}
    assert rp['par_phase']['avant']['n_matchs'] == 95 and 'direct' in rp['par_phase']
    assert 'Polymarket' in rp['phrase_avance'] and 'Kalshi' not in rp['phrase_avance']
    sortie = tmp_path / 'sortie'
    chemins = []
    for r in raps.values():
        chemins += E.ecrire(r, str(sortie), R)
    noms = {os.path.basename(p) for p in chemins}
    assert {'kalshi_pinnacle_complete.json', 'resume.txt', 'legende.txt', 'polymarket_pinnacle_complete.json',
            'resume_polymarket.txt', 'legende_polymarket.txt', 'polymarket_kalshi_complete.json',
            'resume_polymarket_kalshi.txt', 'legende_polymarket_kalshi.txt'} <= noms
    doc = json.load(open(sortie / 'polymarket_pinnacle_complete.json', encoding='utf-8'))
    assert doc['source'] == 'polymarket' and doc['verdict']['code'] == 'meme_prix'
    txt = (sortie / 'resume_polymarket.txt').read_text(encoding='utf-8')
    assert txt.startswith('Étude complète Polymarket ↔ Pinnacle (tennis) — 20/12/2026')
    assert 'Appariement : 95 / 96 matchs Polymarket' in txt and 'lisait en réalité les relevés Kalshi' in txt
    assert 'Kalshi' not in (sortie / 'legende_polymarket.txt').read_text(encoding='utf-8')
    assert 'Pour mémoire, étude du 10/12' in (sortie / 'resume.txt').read_text(encoding='utf-8')
    if not E.disponible():
        pytest.skip('Pillow absent : pas d\'image (le reste est vérifié)')
    pngs = sorted(os.path.basename(p) for p in chemins if p.endswith('.png'))
    assert pngs == ['kalshi_pinnacle_circuits.png', 'kalshi_pinnacle_tennis.png', 'polymarket_kalshi_tennis.png',
                    'polymarket_pinnacle_circuits.png', 'polymarket_pinnacle_tennis.png']
    for p in pngs:
        assert png_valide(sortie / p) == (1080, 1080) and os.path.getsize(sortie / p) > 10000


# ════════════════════════════════════════════════════════════════════════════ comparaison Polymarket ↔ Kalshi
def test_comparaison_poly_kalshi_ecart_retrouve(tmp_path, sans_secrets):
    fk, fp, _ = monde(tmp_path, n=45, pm_biais=1.5, pm_saute=lambda i: i % 4 == 3)
    raps = E.etudier_sources({'kalshi': fk, 'polymarket': fp}, lignes_de(tmp_path), '20/12/2026', n_boot=200,
                             n_permut=5, n_permut_fin=0)
    c = raps['polymarket_kalshi']
    assert c['etude'] == 'polymarket_kalshi_complete' and c['source'] == 'polymarket' and c['reference'] == 'kalshi'
    n_pm = raps['polymarket']['appariement']['apparies']
    assert raps['kalshi']['appariement']['apparies'] == 47 and n_pm == 47 - 11      # 11 matchs absents de Polymarket
    assert c['appariement']['communs'] == n_pm and c['global']['n_matchs'] == n_pm
    assert c['appariement']['part_des_kalshi'] == pytest.approx(n_pm / 47, abs=1e-4)
    assert 1.2 < c['global']['fav']['moyen'] < 1.6                                   # Kalshi − Polymarket, côté favori
    assert c['verdict']['code'] == 'ecart' and c['verdict']['titre'] == 'Tennis : Polymarket et Kalshi ne donnent pas le même prix'
    assert c['verdict']['phrase'].startswith('Kalshi place le favori 1,') and 'plus haut que Polymarket' in c['verdict']['phrase']
    assert raps['polymarket']['verdict']['code'] == 'ecart'
    assert 'Pinnacle (sans marge) place le favori' in raps['polymarket']['verdict']['phrase']
    assert raps['kalshi']['verdict']['code'] == 'meme_prix'                          # Kalshi n'a pas de biais
    txt = E.resume_texte(c)
    assert txt.startswith('Étude complète Polymarket ↔ Kalshi (tennis)')
    assert f'Mêmes matchs : {n_pm}' in txt and 'Écart côté favori (Kalshi − Polymarket)' in txt
    sortie = tmp_path / 's'
    chemins = E.ecrire(c, str(sortie), R)
    assert os.path.basename(chemins[0]) == 'polymarket_kalshi_complete.json'
    if E.disponible():
        assert [os.path.basename(p) for p in chemins if p.endswith('.png')] == ['polymarket_kalshi_tennis.png']
        assert png_valide(sortie / 'polymarket_kalshi_tennis.png') == (1080, 1080)


@pytest.mark.parametrize('numpy', [True, False])
def test_comparaison_poly_kalshi_avance_retrouvee(tmp_path, sans_secrets, numpy):
    if numpy and E._np is None:
        pytest.skip('numpy absent')
    fk, fp, _ = monde(tmp_path, n=30, pm_retard_min=10, direct_h=0)
    pin, _, _ = E.charger_pinnacle(lignes_de(tmp_path))
    sk, _ = E.charger_kalshi(fk, E.Apparieur(pin))
    sp, ip = E.charger_polymarket(fp, E.Apparieur(pin))
    c = E.etude_croisee(sp, sk, pin, '20/12/2026', ip['ecart_median_releves_min'], n_boot=100, n_permut=30,
                        n_permut_fin=0, numpy=numpy)
    ll = c['lead_lag']['grille_principale']
    assert ll['lag_optimal_min'] == 10.0 and ll['concluant'] and ll['correlation_max'] > ll['seuil_bruit_95']
    assert c['phrase_avance'] == "Kalshi bouge en avance sur Polymarket d'environ 10 min (au-dessus du seuil du bruit)."


def test_phrases_et_titres_par_sujet():
    base = {'n_paires': 100, 'grille_min': 5.0, 'seuil_bruit_95': 0.1}
    assert E.phrase_avance(dict(base, lag_optimal_min=-20, correlation_max=0.5), 'polymarket_kalshi') == \
        "Polymarket bouge en avance sur Kalshi d'environ 20 min (au-dessus du seuil du bruit)."
    assert E.phrase_avance(dict(base, lag_optimal_min=5, correlation_max=0.5), 'polymarket').startswith(
        'Polymarket et Pinnacle bougent ensemble')
    assert E.phrase_avance(dict(base, lag_optimal_min=-20, correlation_max=0.5)).startswith('Kalshi bouge en avance')
    g = {'n_matchs': 300, 'fav': {'moyen': 0.0, 'ic_bootstrap_match': [0.0, 0.0]},
         'home': {'moyen': 0.7, 'ic_bootstrap_match': [0.55, 0.85]}, 'absolu': {'moyen': 0.9}}
    assert E.verdict(g, sujet='polymarket_kalshi')['phrase'].endswith('(Kalshi au-dessus de Polymarket).')
    assert E.verdict(g)['phrase'].endswith('(Pinnacle sans marge au-dessus de Kalshi).')
    assert E.verdict({'n_matchs': 0}, sujet='polymarket')['titre'] == \
        'Tennis : pas encore assez de matchs pour comparer Polymarket et Pinnacle'


# ════════════════════════════════════════════════════════════════════════════ bout en bout, n < 30, sans Polymarket
def test_main_les_deux_trop_peu_de_matchs(tmp_path, sans_secrets, monkeypatch):
    monde(tmp_path, n=9, pre_h=3, direct_h=1)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(E, 'N_BOOT', 100)
    monkeypatch.setattr(E, 'N_PERMUT', 3)
    monkeypatch.setattr(E, 'N_PERMUT_FIN', 2)
    sortie = tmp_path / 'out'
    assert E.main(['--racine', str(tmp_path), '--sortie', str(sortie), '--date', '20/12/2026', '--coffre',
                   '--source', 'les_deux']) == 0
    k = json.load(open(sortie / 'kalshi_pinnacle_complete.json', encoding='utf-8'))
    p = json.load(open(sortie / 'polymarket_pinnacle_complete.json', encoding='utf-8'))
    c = json.load(open(sortie / 'polymarket_kalshi_complete.json', encoding='utf-8'))
    assert k['global']['n_matchs'] == 11 and k['verdict']['code'] == 'trop_peu' and k['source'] == 'kalshi'
    assert p['global']['n_matchs'] == 11 and p['verdict']['code'] == 'trop_peu'
    assert p['verdict']['titre'] == 'Tennis : pas encore assez de matchs pour comparer Polymarket et Pinnacle'
    assert p['donnees']['partitions_kalshi'] == len(list((tmp_path / 'parts').glob('pm_ticks_*')))
    assert c['verdict']['code'] == 'trop_peu' and c['appariement']['communs'] == 11
    assert c['verdict']['titre'] == 'Tennis : pas encore assez de matchs pour comparer Polymarket et Kalshi'
    assert 'pas encore assez' in c['phrase_avance']
    assert not (sortie / 'polymarket_pinnacle_circuits.png').exists()
    # sans --source : l'étude du 1099, et elle seule
    s2 = tmp_path / 'out2'
    assert E.main(['--racine', str(tmp_path), '--sortie', str(s2), '--date', '20/12/2026']) == 0
    assert not any(n.startswith('polymarket') or n.endswith('_polymarket.txt') for n in os.listdir(s2))
    assert (s2 / 'kalshi_pinnacle_complete.json').exists() and (s2 / 'resume.txt').exists()


def test_les_deux_sans_releve_polymarket(tmp_path, sans_secrets):
    fk, fp, _ = monde(tmp_path, n=9, polymarket=False)
    assert fp == []
    raps = E.etudier_sources({'kalshi': fk, 'polymarket': fp}, lignes_de(tmp_path), '20/12/2026', n_boot=50,
                             n_permut=2, n_permut_fin=0)
    assert set(raps) == {'kalshi', 'polymarket'}                                  # pas de comparaison directe
    assert raps['polymarket']['global'] == {'n_matchs': 0, 'n_instants': 0}
    assert raps['polymarket']['verdict']['code'] == 'trop_peu' and raps['kalshi']['global']['n_matchs'] == 11
    sortie = tmp_path / 'o'
    chemins = E.ecrire(raps['polymarket'], str(sortie), R)
    assert [os.path.basename(p) for p in chemins] == ['polymarket_pinnacle_complete.json', 'resume_polymarket.txt',
                                                      'legende_polymarket.txt']


# ════════════════════════════════════════════════════════════════════════════ coffre et rapatriement (simulés)
class FauxCoffre:
    def __init__(self):
        self.mis = {}

    def put(self, cle, data, content_type=None):
        self.mis[cle] = content_type

    def list(self, prefixe):
        return []


def test_coffre_cles_privees(tmp_path, monkeypatch):
    import r2_io
    faux = FauxCoffre()
    monkeypatch.setattr(r2_io, 'client', lambda *a, **k: faux)
    chemins = []
    for nom in ('kalshi_pinnacle_complete.json', 'polymarket_pinnacle_complete.json', 'polymarket_kalshi_complete.json',
                'resume_polymarket.txt', 'polymarket_kalshi_tennis.png'):
        (tmp_path / nom).write_bytes(b'{}')
        chemins.append(str(tmp_path / nom))
    assert E.vers_coffre(chemins) == 5
    assert set(faux.mis) == {E.CLE_COFFRE, E.CLE_COFFRE_POLY, E.CLE_COFFRE_POLY_KALSHI,
                             'prive/etudes/resume_polymarket.txt', 'prive/etudes/polymarket_kalshi_tennis.png'}
    assert E.CLE_COFFRE_POLY == 'prive/etudes/polymarket_pinnacle_complete.json'
    assert E.CLE_COFFRE_POLY_KALSHI == 'prive/etudes/polymarket_kalshi_complete.json'
    assert faux.mis['prive/etudes/polymarket_kalshi_tennis.png'] == 'image/png'


def test_rapatrier_familles_demandees(tmp_path, monkeypatch):
    import r2_io
    monkeypatch.setattr(r2_io, 'client', lambda *a, **k: FauxCoffre())
    demandes, gh = [], []
    monkeypatch.setattr(r2_io, 'sync_from_r2', lambda fams, **k: demandes.append((tuple(fams), k.get('days'))) or {})
    monkeypatch.setattr(r2_io, 'materialize_hist', lambda *a, **k: {})

    class Fini:
        returncode = 0

    def faux_run(cmd, **k):
        gh.append(cmd)
        open(os.path.join(cmd[-1], cmd[5]), 'w').close()      # gh release download TAG -p NOM -D DIR
        return Fini()
    monkeypatch.setattr(E.subprocess, 'run', faux_run)
    parts = tmp_path / 'parts'
    parts.mkdir()
    (parts / 'ARCHIVE_INDEX.json').write_text(json.dumps({'archives': [
        {'fichier': 'pm_ticks_2026-08-19.jsonl.gz', 'release': 'ticks-2026-08'},
        {'fichier': 'kx_ticks_2026-08-20.jsonl.gz', 'release': 'ticks-2026-08'},
        {'fichier': 'pm_ticks_2026-11-05.jsonl.gz', 'release': 'r2:parts/ticks/pm_ticks_2026-11-05.jsonl.gz'}]}))
    out = E.rapatrier(str(tmp_path), ('polymarket',))
    assert (('pm',), 0) in demandes and not any('kx' in f for f, _ in demandes)
    assert out['pm_releases'] == 1 and out['kx_releases'] == 0
    assert [c[3] for c in gh] == ['ticks-2026-08'] and gh[0][5] == 'pm_ticks_2026-08-19.jsonl.gz'
    demandes.clear()
    out = E.rapatrier(str(tmp_path), ('kalshi', 'polymarket'))
    assert (('kx',), 0) in demandes and (('pm',), 0) in demandes and out['kx_releases'] == 1


# ════════════════════════════════════════════════════════════════════════════ workflow et garde-fous
def test_workflow_source_au_choix_discret_et_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'etude_kalshi_complete.yml'), encoding='utf-8').read()
    nom = w.split('\n')[0]
    assert nom.startswith('name: ') and ': ' not in nom[6:]
    assert 'workflow_dispatch' in w and 'schedule' not in w and 'cron' not in w and 'rapidapi' not in w.lower()
    entree = w[w.index('inputs:'):w.index('permissions:')]
    assert 'source:' in entree and 'type: choice' in entree and 'default: les_deux' in entree
    for o in ('- kalshi', '- polymarket', '- les_deux'):
        assert o in entree
    minutes = [int(l.split(':')[1]) for l in w.splitlines() if l.strip().startswith('timeout-minutes:')]
    assert minutes and max(minutes) <= 180
    assert ('scripts/discret.py --pouls 5 -- python scripts/etude_kalshi_pinnacle_complete.py --racine . --sortie '
            '/tmp/etude_kalshi_complete --source "${SOURCE_ETUDE}" --rapatrier --coffre') in w
    assert "SOURCE_ETUDE: ${{ inputs.source || 'les_deux' }}" in w and '/parts/pm_ticks_*' in w
    for f in ('kalshi_pinnacle_tennis.png', 'kalshi_pinnacle_circuits.png', 'polymarket_pinnacle_tennis.png',
              'polymarket_pinnacle_circuits.png', 'polymarket_kalshi_tennis.png', 'resume.txt', 'resume_polymarket.txt',
              'resume_polymarket_kalshi.txt', 'legende_polymarket.txt', 'legende_polymarket_kalshi.txt'):
        assert f in w
    assert 'sendPhoto' in w and '-o /dev/null' in w and 'telegram_envoi' in w
    assert 'git push' not in w and 'contents: read' in w and 'R2_HIST_MATERIALIZE' in w
    # aucune commande du journal public n'affiche de résultat : seuls des nombres de fichiers / codes HTTP
    for l in w.splitlines():
        if l.strip().startswith('echo '):
            assert 'cat ' not in l and 'resume' not in l
    assert 'scripts/etude_kalshi_pinnacle_complete.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'),
                                                               encoding='utf-8').read()


def test_textes_kalshi_du_1099_inchanges():
    s = open(os.path.join(R, 'scripts', 'etude_kalshi_pinnacle_complete.py'), encoding='utf-8').read()
    assert "CLE_COFFRE = 'prive/etudes/kalshi_pinnacle_complete.json'" in s
    assert 'RÈGLE DU TITRE — ÉCRITE LE 20/12/2026 AVANT LE CODE' in s
    k = E.SUJETS['kalshi']
    assert (k['fichier'], k['resume'], k['legende']) == ('kalshi_pinnacle', 'resume.txt', 'legende.txt')
    assert k['pied'].format(date='20/12/2026') == ('Pinnacle sans marge : méthode de Shin. Données relevées par Game '
                                                   'Set Algo, étude du 20/12/2026.')
    assert E.sujet_de({'etude': 'polymarket_kalshi_complete'})['b'] == 'Kalshi' and E.sujet_de(None) is k
