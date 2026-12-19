#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/video_duel_court.py — 1087 (19/12/2026, Lucas : « un réel duel ») : LA VERSION COURTE DU DUEL (15-20 s).

Même scène, même style, même son que la vidéo complète (basket/video_duel.py) : c'est un MONTAGE du même scénario.
Aucun rendu complet en plus : seuls les plans retenus sont rendus (la scène dessine n'importe quel instant t sans état :
window.image(t)), et le son est découpé dans la bande-son de la vidéo complète (déjà calculée pour la verticale).

RÈGLE DU MONTAGE (écrite avant le code) :
  - Les 3 PLUS GROS COUPS du duel, rejoués dans l'ordre du match :
      1. le PANIER DÉCISIF (video_duel.coup_decisif : le premier panier du gagnant après lequel il n'est plus jamais
         rejoint ; avec son gel d'image s'il en a un) — rien en cas d'égalité ;
      2. le PLUS GROS 3 POINTS OU DUNK : celui rejoué au ralenti s'il en est un (avec son ralenti), sinon le mieux noté
         (note d'un coup : dunk 3, 3 points 2,5, contre 2, 2 points 1, lancer franc 0,2 ; +0,15 par point de série en
         cours au-delà de 5 ; +0,5 au 4e quart-temps ou en prolongation) ;
      3. le MEILLEUR COUP RESTANT (même note, +1,5 si c'est l'autre joueur : les deux sont à l'image), à plus de 1,2 s
         des deux autres si possible ; puis, à défaut de 1 ou 2, les suivants de la même façon.
  - Plans : ACCROCHE (0 → 2,4 s de la vidéo complète : « X vs Y : qui a gagné le duel ? »), chaque coup de « début du
    geste − avant » à « fin du coup + après » (avant 1,1 s, après 0,6 s au départ ; jamais avant le bandeau du round ni
    après sa sirène ; le ralenti d'un autre coup est évité), puis le K.O. (de la sirène finale − 0,2 s à la fin du K.O.)
    et la FIN ÉCLAIR (1,4 s de l'écran gamesetalgo.com). Deux plans qui se touchent sont fusionnés.
  - Durée : entre 15 et 20 s. Trop court : « avant » et « après » s'allongent (jusqu'à 2,2 s et 1,0 s) ; trop long :
    ils raccourcissent (jusqu'à 0,4 s et 0,3 s), puis le ralenti saute, puis le K.O. démarre plus tard.
  - Raccords : un éclair blanc de 0,12 s à chaque coupe (image), un fondu de 12 ms (son) ; le son est remis au même
    niveau que la vidéo complète (video_duel.mastering : ≈ −15 LUFS, crête ≤ −2 dBFS).
Sortie : <sortie>/duel_<id>_court.mp4 (1080×1920, 30 images/s ; < 50 Mo pour Telegram).
"""
import asyncio
import base64
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

import video_duel as V  # noqa: E402

COURT_MIN, COURT_MAX = 15.0, 20.0
ACCROCHE, FIN_ECLAIR, AVANT_KO = 2.4, 1.4, 0.2
AVANT, APRES = 1.1, 0.6
AVANT_BORNES, APRES_BORNES = (0.4, 2.2), (0.3, 1.0)
ECLAIR, FONDU_SON = 0.12, 0.012
ECART_COUPS = 1.2
POIDS_COUP = {'dunk': 3.0, '3': 2.5, 'contre': 2.0, '2': 1.0, 'lf': 0.2}


def note_coup(att, i):
    """La note d'un coup (règle en tête du module)."""
    a = att[i]
    s = POIDS_COUP[a['genre']]
    if a['pts'] > 0:
        _, run = V.serie_en_cours(att, i)
        if run >= V.SERIE_MIN:
            s += 0.15 * (run - V.SERIE_MIN + 1)
    if a['q'] >= 4:
        s += 0.5
    return round(s, 3)


def coups_courts(S, n=3):
    """Les indices des 3 plus gros coups (ordre du match) et leur rôle : [(i, 'decisif' | 'gros' | 'coup')]."""
    att = S['attaques']
    if not att:
        return []
    choisis = []
    dec = V.coup_decisif(att, S.get('gagnant'))
    if dec is not None:
        choisis.append((dec, 'decisif'))
    pris = lambda: {i for i, _ in choisis}                                          # noqa: E731
    gros = [i for i, a in enumerate(att) if a['genre'] in ('3', 'dunk') and i not in pris()]
    if gros:
        ral = S.get('ralenti')
        k = ral['i'] if ral and ral['i'] in gros else max(gros, key=lambda i: (note_coup(att, i), i))
        choisis.append((k, 'gros'))
    while len(choisis) < n:
        vus = {att[i]['qui'] for i, _ in choisis}
        reste = [i for i, a in enumerate(att) if i not in pris() and (a['pts'] > 0 or a['genre'] == 'contre')]
        if not reste:
            break
        loin = [i for i in reste if all(abs(att[i]['t'] - att[j]['t']) > ECART_COUPS for j, _ in choisis)]
        k = max(loin or reste, key=lambda i: (note_coup(att, i) + (1.5 if att[i]['qui'] not in vus else 0.0), i))
        choisis.append((k, 'coup'))
    return sorted(choisis)


def _plans(S, coups, avant, apres, avec_ralenti=True, ko_plus_tard=0.0):
    att, ral, R = S['attaques'], S.get('ralenti'), S['rounds']
    L = [['accroche', 0.0, min(ACCROCHE, R[0]['t0'])]]
    for i, role in coups:
        a = att[i]
        r = next((x for x in R if x['q'] == a['q']), R[-1])
        t0, t1 = max(r['t0'], a['t0'] - avant), a['t1'] + apres
        if ral and ral['i'] == i and avec_ralenti:
            t1 = max(t1, ral['t1'] + 0.1)
        elif ral and ral['i'] == i:
            t1 = min(t1, ral['t0'])
        elif ral:
            if t0 < ral['t0'] < t1:
                t1 = ral['t0']
            if t0 < ral['t1'] < t1:
                t0 = ral['t1']
        t1 = min(t1, r['t_fin'])
        L.append([f'coup{i}', t0, t1])
    L.append(['ko', R[-1]['t_fin'] - AVANT_KO + ko_plus_tard, S['ko'] + V.KO])
    L.append(['fin', S['fin'], min(S['duree'], S['fin'] + FIN_ECLAIR)])
    L.sort(key=lambda x: x[1])
    out = []
    for p in L:                                         # deux plans qui se touchent : fusionnés
        if out and p[1] <= out[-1][2] + 1e-6:
            out[-1][2] = max(out[-1][2], p[2])
            out[-1][0] += '+' + p[0]
        elif p[2] - p[1] > 0.05:
            out.append(list(p))
    return [{'nom': p[0], 't0': round(p[1], 3), 't1': round(p[2], 3), 'n': int(round((p[2] - p[1]) * V.IPS))} for p in out]


def duree(plans):
    return round(sum(p['n'] for p in plans) / V.IPS, 3)


def plan_court(S):
    """Le montage de la version courte : {coups, plans [{nom, t0, t1, n}], duree} (règle en tête du module)."""
    coups = coups_courts(S)
    av, ap = AVANT, APRES
    P = _plans(S, coups, av, ap)
    pas = 0.05
    while duree(P) < COURT_MIN and (av < AVANT_BORNES[1] or ap < APRES_BORNES[1]):
        av, ap = min(AVANT_BORNES[1], av + pas), min(APRES_BORNES[1], ap + pas / 2)
        P = _plans(S, coups, av, ap)
    while duree(P) > COURT_MAX and (av > AVANT_BORNES[0] or ap > APRES_BORNES[0]):
        av, ap = max(AVANT_BORNES[0], av - pas), max(APRES_BORNES[0], ap - pas / 2)
        P = _plans(S, coups, av, ap)
    ral = True
    if duree(P) > COURT_MAX:
        ral = False
        P = _plans(S, coups, av, ap, False)
    ko = 0.0
    while duree(P) > COURT_MAX and ko < 1.0:
        ko += 0.1
        P = _plans(S, coups, av, ap, False, ko)
    return {'coups': coups, 'plans': P, 'duree': duree(P), 'avant': round(av, 2), 'apres': round(ap, 2), 'ralenti': ral}


def son_court(S, plan, son=None):
    """Le son de la version courte : les mêmes tranches de la bande-son complète, fondu de 12 ms à chaque raccord,
    remises au niveau (mastering)."""
    import numpy as np
    import video_basket as VB
    SR = VB.SR
    x = son if son is not None else V.bande_son(S)
    morceaux = []
    f = int(FONDU_SON * SR)
    for k, p in enumerate(plan['plans']):
        i0 = int(round(p['t0'] * SR))
        n = int(round(p['n'] * SR / V.IPS))
        m = np.zeros((n, x.shape[1]), np.float64)
        bout = x[i0:i0 + n]
        m[:len(bout)] = bout
        if k:
            m[:f] *= np.linspace(0, 1, f)[:, None]
        if k + 1 < len(plan['plans']):
            m[-f:] *= np.linspace(1, 0, f)[:, None]
        morceaux.append(m)
    y, _ = V.mastering(np.concatenate(morceaux), SR)
    return y


async def _rendre_plans_async(S, url, base, plans, n_ouvriers, journal):
    """Les plans retenus, rendus par plusieurs pages du navigateur (même scène que la vidéo complète) ; un fichier par
    plan (nom temporaire renommé au succès), éclair blanc à l'entrée de chaque plan sauf le premier."""
    from playwright.async_api import async_playwright
    ff = __import__('video_basket').ffmpeg_bin()
    lw, lh = S.get('taille') or V.FORMATS['vertical']
    file = sorted(range(len(plans)), key=lambda k: -plans[k]['n'])
    fait = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--disable-gpu'])
        try:
            async def ouvrier():
                ctx = await b.new_context(viewport={'width': int(lw), 'height': int(lh)}, device_scale_factor=1)
                pg = await ctx.new_page()
                erreurs = []
                pg.on('pageerror', lambda e: erreurs.append(str(e)))
                await pg.goto(url)
                await pg.wait_for_function('window.charger !== undefined')
                await pg.evaluate('s => window.charger(s)', S)
                while file:
                    k = file.pop(0)
                    pl = plans[k]
                    final, tmp = f'{base}.p{k}.mp4', f'{base}.p{k}.tmp.mp4'
                    vf = ['-vf', f'fade=t=in:st=0:d={ECLAIR}:color=white'] if k else []
                    pr = await asyncio.create_subprocess_exec(
                        ff, '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(V.IPS), '-c:v', 'mjpeg', '-i', '-',
                        *vf, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-maxrate', '7M', '-bufsize', '14M',
                        '-pix_fmt', 'yuv420p', '-r', str(V.IPS), tmp,
                        stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                    LOT = 6
                    for j in range(0, pl['n'], LOT):
                        lot = await pg.evaluate('([t0, a, b, ips]) => { const o = []; for (let k = a; k < b; k++) o.push(window.image(t0 + k / ips)); return o; }',
                                                [pl['t0'], j, min(pl['n'], j + LOT), V.IPS])
                        for data in lot:
                            pr.stdin.write(base64.b64decode(data.split(',', 1)[1]))
                        await pr.stdin.drain()
                    pr.stdin.close()
                    err = (await pr.stderr.read()).decode('utf-8', 'replace')
                    if await pr.wait() != 0:
                        raise V.ErreurDuel('ffmpeg a échoué (plan court) : ' + err[-300:].replace('\n', ' '))
                    os.replace(tmp, final)
                    fait[k] = final
                    journal(f"  plan court {k + 1}/{len(plans)} : {pl['n']} images")
                if erreurs:
                    raise V.ErreurDuel('scène : ' + erreurs[0][:200])
            await asyncio.gather(*[ouvrier() for _ in range(max(1, min(n_ouvriers, len(plans))))])
        finally:
            await b.close()
    return [fait[k] for k in range(len(plans))]


def rendre_court(S, sortie, nom, son=True, journal=print, page='basket/video_duel_scene.html', ouvriers=None):
    """La version courte → (chemin du .mp4, plan). S : le scénario de la verticale (même scène, même son)."""
    import video_basket as VB
    S = dict(S, format='vertical', taille=list(V.FORMATS['vertical']))
    plan = plan_court(S)
    os.makedirs(sortie, exist_ok=True)
    srv = VB.servir(V.RACINE)
    url = f'http://127.0.0.1:{srv.server_address[1]}/{page}'
    base = os.path.join(sortie, nom)
    ff = VB.ffmpeg_bin()
    try:
        morceaux = asyncio.run(_rendre_plans_async(S, url, base, plan['plans'], ouvriers or V.ouvriers_defaut(), journal))
    finally:
        srv.shutdown()
    liste = base + '.liste.txt'
    with open(liste, 'w', encoding='utf-8') as f:
        for mo in morceaux:
            f.write(f"file '{os.path.abspath(mo)}'\n")
    muet, muet_tmp = base + '.muet.mp4', base + '.muet.tmp.mp4'
    V._ffmpeg([ff, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', liste, '-c', 'copy', muet_tmp])
    os.replace(muet_tmp, muet)
    mp4, tmp = base + '.mp4', base + '.tmp.mp4'
    if son:
        wav = base + '.wav'
        cle = (S['id'], S['duree'])
        complet = V._SONS.get(cle)                       # la bande-son de la verticale, si elle vient d'être calculée
        if complet is None:
            complet = V.bande_son(S)
            V._SONS.clear()
            V._SONS[cle] = complet
        VB.ecrire_wav(wav, son_court(S, plan, complet))
        V._ffmpeg([ff, '-y', '-loglevel', 'error', '-i', muet, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
                   '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', tmp])
        os.remove(wav)
    else:
        V._ffmpeg([ff, '-y', '-loglevel', 'error', '-i', muet, '-c', 'copy', '-movflags', '+faststart', tmp])
    os.replace(tmp, mp4)
    for f in morceaux + [liste, muet]:
        try:
            os.remove(f)
        except OSError:
            pass
    return mp4, plan
