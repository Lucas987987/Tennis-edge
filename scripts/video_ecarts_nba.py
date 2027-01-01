#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_ecarts_nba.py — paquet 1254 (31/12/2026, Lucas : « On fait tout » : « Ceux qui font mentir l'algo » chaque lundi).

La course de barres des 30 équipes NBA : victoires réelles − victoires attendues (la somme des % d'avant-match de l'algo,
recalculés avec les seules données connues avant chaque match, comme le bilan de saison du site), depuis le début de la
saison régulière. Deux formats (1080×1920 et 1920×1080), 28 s, sans son, aucune cote. Envoyée au Telegram privé avec un
brouillon de post : Lucas publie lui-même. Descriptif : rien ici n'entre dans l'algo.

Usage : python scripts/video_ecarts_nba.py [racine] [--essai]   (--essai : rendu seul, rien d'envoyé)
"""
import collections
import datetime as dt
import io
import json
import os
import subprocess
import sys


RACINE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
POLICES = os.environ.get('TE_POLICES', '/tmp/te_polices')


def police(nom, defaut):
    for p in (os.path.join(POLICES, nom), defaut, '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if p and os.path.exists(p):
            return p
    return None


def donnees(racine=RACINE):
    """[[jour, dom, ext, p_dom, victoire_dom]] de la saison régulière en cours, et {code: nom}."""
    for d in (os.path.join(racine, 'basket', 'nba'), os.path.join(racine, 'basket'), os.path.join(racine, 'scripts')):
        sys.path.insert(0, d)
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(os.path.join(racine, 'basket', 'nba', 'brut'))
    jour = dt.date.today().isoformat()
    try:
        rap = F.charger_rapports(os.path.join(racine, 'basket', 'nba', 'blessures'), M, jour)
    except Exception:  # noqa: BLE001 — sans rapports : le % vivant
        rap = {}
    rj = F.rejouer_tout(M, rap)
    (Pv, _), (Pa, _) = rj['vivant'], rj['absences']
    saison = M[-1]['saison']
    out = [[m['jour'], m['dom'], m['ext'], float((Pa if Pa['rapport'][i] else Pv)['p'][i]), int(m['pd'] > m['pe'])]
           for i, m in enumerate(M) if m['saison'] == saison and m.get('type', 'reguliere') == 'reguliere']
    noms = {}
    for n, c in E.NOMS_EQUIPES.items():
        noms.setdefault(c, n)
    noms['LAC'] = 'LA Clippers'
    return out, noms


def rendre(M, NOMS, mode, sortie):
    from PIL import Image, ImageDraw, ImageFont   # ici seulement : les tests lisent ce module sans Pillow
    V = mode == 'v'
    W, H = (1080, 1920) if V else (1920, 1080)
    FPS = 30
    T_INTRO, T_RACE, T_FIN = 2.2, 21.0, 5.0
    DUR = T_INTRO + T_RACE + T_FIN
    BG, INK, DIM, P1, P2, BALL = (14, 10, 36), (244, 241, 255), (171, 163, 214), (46, 230, 255), (255, 79, 174), (212, 255, 58)
    LINE = (52, 44, 96)
    ANTON = police('Anton-Regular.ttf', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
    IB = police('Inter-Bold.ttf', '/usr/share/fonts/opentype/inter/Inter-Bold.otf')
    IX = police('Inter-ExtraBold.ttf', '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf')
    IS = police('Inter-SemiBold.ttf', '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf')
    IR = IS
    cache = {}
    a0 = int(M[0][0][:4]) if M else dt.date.today().year
    SAISON_LIB = f'{a0}-{(a0 + 1) % 100:02d}'

    def f(p, s):
        if (p, s) not in cache:
            cache[(p, s)] = ImageFont.truetype(p, s) if p else ImageFont.load_default()
        return cache[(p, s)]


    def court(c):
        n = NOMS.get(c, c)
        for long_ in ('Trail Blazers', 'Timberwolves'):
            if n.endswith(long_):
                return 'Blazers' if long_ == 'Trail Blazers' else 'Wolves'
        return n.split(' ')[-1]
    equipes = sorted(NOMS)
    jours = sorted({m[0] for m in M})
    cum = {c: [0.0, 0.0, 0] for c in equipes}       # réelles, attendues, matchs
    serie = []                                       # par jour : {c: écart}
    for j in jours:
        for d, a, b, p, v in (m for m in M if m[0] == j):
            cum[a][0] += v; cum[a][1] += p; cum[a][2] += 1
            cum[b][0] += 1 - v; cum[b][1] += 1 - p; cum[b][2] += 1
        serie.append({c: cum[c][0] - cum[c][1] for c in equipes})
    fin = serie[-1]
    reel_fin = {c: (round(cum[c][0]), cum[c][1], cum[c][2]) for c in equipes}

    def etat(t):
        """écarts et rangs interpolés à l'instant t (secondes)."""
        if t < T_INTRO:
            u = 0.0
        else:
            u = min(1.0, (t - T_INTRO) / T_RACE)
        x = u * (len(serie) - 1)
        i = int(x); fr = x - i
        a, b = serie[i], serie[min(i + 1, len(serie) - 1)]
        val = {c: a[c] + (b[c] - a[c]) * fr for c in equipes}
        jour = jours[min(len(jours) - 1, round(x))]
        return val, jour, u

    RANGS = []
    for jv in serie:
        o = sorted(equipes, key=lambda c: (-round(jv[c], 6), c))
        RANGS.append({c: k for k, c in enumerate(o)})
    def rangs_t(t):
        if t < T_INTRO:
            return RANGS[0]
        u = min(1.0, (t - T_INTRO) / T_RACE)
        x = u * (len(serie) - 1); i = int(x); fr = x - i
        fr = min(1.0, max(0.0, (fr - 0.55) / 0.45))
        fr = fr * fr * (3 - 2 * fr)
        a, b = RANGS[i], RANGS[min(i + 1, len(RANGS) - 1)]
        return {c: a[c] + (b[c] - a[c]) * fr for c in equipes}
    pos_lisse = {}

    MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
    def date_fr(j):
        d = dt.date.fromisoformat(j)
        return f'{d.day} {MOIS[d.month - 1]} {d.year}'
    def sg(x):
        s = f'{abs(x):.1f}'.replace('.', ',')
        return ('+' if x > 0.05 else '−' if x < -0.05 else '') + s

    ech_lisse = [None]
    def image(t, dtt):
        im = Image.new('RGB', (W, H), BG)
        d = ImageDraw.Draw(im)
        val, jour, u = etat(t)
        R = rangs_t(t)
        m = max(4.0, max(abs(v) for v in val.values()))
        ech_lisse[0] = m if ech_lisse[0] is None else ech_lisse[0] + (m - ech_lisse[0]) * min(1, dtt * 3)
        ech = ech_lisse[0]
        # titre
        if V:
            d.text((W // 2, 120), "CEUX QUI FONT", font=f(ANTON, 104), fill=INK, anchor='mm')
            d.text((W // 2, 232), "MENTIR L'ALGO", font=f(ANTON, 104), fill=BALL, anchor='mm')
            d.text((W // 2, 318), f'NBA {SAISON_LIB} · victoires réelles − victoires attendues', font=f(IS, 34), fill=DIM, anchor='mm')
            top, bas, gx, larg = 400, 1720, W // 2, 330
        else:
            d.text((70, 92), "CEUX QUI FONT MENTIR L'ALGO", font=f(ANTON, 92), fill=INK, anchor='lm')
            d.text((72, 160), f'NBA {SAISON_LIB} · victoires réelles − victoires attendues par l’algo', font=f(IS, 30), fill=DIM, anchor='lm')
            top, bas, gx, larg = 215, 985, 1120, 560
        d.text((W - 60 if not V else W // 2, 92 if not V else 1782), date_fr(jour), font=f(IX, 44 if V else 40), fill=BALL,
               anchor='rm' if not V else 'mm')
        nrang = 30 if V else 17
        pas = (bas - top) / nrang
        d.line([(gx, top - 10), (gx, bas)], fill=LINE, width=3)
        hb = pas * 0.72
        if not V:
            d.text((gx, top + 8 * pas + pas / 2), '· · ·', font=f(IB, int(pas * 0.6)), fill=DIM, anchor='mm')
        for c in equipes:
            r = R[c]
            if not V:
                if 7.5 < r < 21.5:
                    continue
                r = r if r <= 7.5 else r - 13
            y = top + r * pas + pas / 2
            v = val[c]
            L = v / ech * larg
            coul = P1 if v >= 0 else P2
            if abs(L) > 1:
                x0, x1 = (gx, gx + L) if L > 0 else (gx + L, gx)
                d.rounded_rectangle([x0, y - hb / 2, x1, y + hb / 2], radius=min(6, int(hb / 2)), fill=coul)
            fs = int(pas * (0.52 if V else 0.5))
            nom = court(c)
            if v >= 0:
                d.text((gx - 14, y), nom, font=f(IB, fs), fill=INK, anchor='rm')
                d.text((gx + L + 12, y), sg(v), font=f(IX, fs), fill=coul, anchor='lm')
            else:
                d.text((gx + 14, y), nom, font=f(IB, fs), fill=INK, anchor='lm')
                d.text((gx + L - 12, y), sg(v), font=f(IX, fs), fill=coul, anchor='rm')
        # légende et pied
        if V:
            d.text((W // 2, 1845), '◀ moins de victoires que prévu      plus de victoires que prévu ▶', font=f(IS, 28), fill=DIM, anchor='mm')
            d.text((W // 2, 1890), 'gamesetalgo.com · le % de chaque match, sans aucune cote', font=f(IB, 28), fill=INK, anchor='mm')
        else:
            d.text((gx, 1042), '◀ moins de victoires que prévu      plus de victoires que prévu ▶', font=f(IS, 26), fill=DIM, anchor='mm')
            d.text((70, 1042), 'gamesetalgo.com', font=f(IX, 30), fill=INK, anchor='lm')
            expl = ['Victoires attendues =', 'la somme des % que l’algo', 'donnait à l’équipe', 'avant chaque match.', '',
                    'Écart positif : l’équipe', 'gagne plus que prévu.', 'Écart négatif : moins.']
            for k, l in enumerate(expl):
                d.text((70, 300 + k * 44), l, font=f(IS if k not in (0, 5, 6) else IB, 30), fill=DIM if k not in (0,) else INK, anchor='lm')
        # intro et fin
        if t < T_INTRO:
            a = 1 - max(0, (t - T_INTRO + 0.6) / 0.6)
            voile = Image.new('RGBA', (W, H), BG + (int(235 * a),))
            im.paste(voile, (0, 0), voile)
            d = ImageDraw.Draw(im)
            d.text((W // 2, H // 2 - 70), 'Victoires réelles', font=f(ANTON, 96 if V else 110), fill=INK, anchor='mm')
            d.text((W // 2, H // 2 + 40), '− victoires attendues', font=f(ANTON, 96 if V else 110), fill=BALL, anchor='mm')
            d.text((W // 2, H // 2 + 150), 'par l’algo, depuis le début de la saison', font=f(IS, 40), fill=DIM, anchor='mm')
        if t > T_INTRO + T_RACE + 0.4:
            a = min(1, (t - T_INTRO - T_RACE - 0.4) / 0.5)
            ordre = sorted(equipes, key=lambda c: -fin[c])
            hi, lo = ordre[0], ordre[-1]
            voile = Image.new('RGBA', (W, H), BG + (int(215 * a),))
            im.paste(voile, (0, 0), voile)
            d = ImageDraw.Draw(im)
            if a > 0.3:
                cx, y0 = W // 2, H // 2 - (330 if V else 260)
                for k, (c, coul, lab) in enumerate(((hi, P1, 'Le plus au-dessus de l’algo'), (lo, P2, 'Le plus en dessous'))):
                    rv, at, n = reel_fin[c]
                    y = y0 + k * (330 if V else 270)
                    d.text((cx, y), lab, font=f(IS, 40), fill=DIM, anchor='mm')
                    d.text((cx, y + 80), NOMS[c], font=f(ANTON, 88 if V else 92), fill=coul, anchor='mm')
                    d.text((cx, y + 170), f'{rv} victoires pour {str(round(at, 1)).replace(".", ",")} attendues ({sg(fin[c])})', font=f(IB, 40), fill=INK, anchor='mm')
                d.text((cx, y0 + (720 if V else 560)), 'Chaque % est calculé sans aucune cote.', font=f(IB, 38), fill=BALL, anchor='mm')
                d.text((cx, y0 + (785 if V else 615)), 'Bilan complet, ratés compris : gamesetalgo.com', font=f(IS, 34), fill=INK, anchor='mm')
        return im


    tmp = sortie + '.tmp.mp4'
    ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', tmp],
                          stdin=subprocess.PIPE)
    for k in range(int(DUR * FPS)):
        b = io.BytesIO()
        image(k / FPS, 1 / FPS).save(b, 'JPEG', quality=90)
        ff.stdin.write(b.getvalue())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError('ffmpeg')
    os.replace(tmp, sortie)
    ordre = sorted(equipes, key=lambda c: -fin[c])
    return {'haut': (NOMS[ordre[0]], reel_fin[ordre[0]], fin[ordre[0]]), 'bas': (NOMS[ordre[-1]], reel_fin[ordre[-1]], fin[ordre[-1]])}


def legende(r):
    v = lambda x: f"{x:+.1f}".replace('.', ',').replace('-', '−')
    (nh, (rh, ah, _), eh), (nb, (rb, ab, _), eb) = r['haut'], r['bas']
    a = lambda x: str(round(x, 1)).replace('.', ',')
    return ("🏀 Ceux qui font mentir l'algo.\n\n"
            f"{nh} : {rh} victoires alors que l'algo en attendait {a(ah)} ({v(eh)}).\n"
            f"{nb} : {rb} victoires pour {a(ab)} attendues ({v(eb)}).\n\n"
            "Victoires attendues = la somme des % d'avant-match de l'algo (recalculés avec les seules données connues avant "
            "chaque match), sans aucune cote. NBA en rodage.\n\ngamesetalgo.com")


def main(argv):
    essai = '--essai' in argv
    M, noms = donnees()
    if len({m[0] for m in M}) < 7:
        print('Vidéo des écarts NBA : trop tôt dans la saison')
        return 0
    dossier = os.environ.get('TE_SORTIE', '/tmp/ecarts_nba')
    os.makedirs(dossier, exist_ok=True)
    res = {}
    for mode in ('v', 'h'):
        res[mode] = rendre(M, noms, mode, os.path.join(dossier, f'ceux-qui-font-mentir-l-algo-{mode}.mp4'))
    txt = legende(res['v'])
    print(f"Vidéo des écarts NBA : {len(M)} matchs")                        # des nombres seulement
    if essai:
        return 0
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not (tok and chat):
        print('::warning::Telegram non configuré : rien envoyé')
        return 0
    for mode, lib in (('v', 'vertical'), ('h', 'horizontal')):
        cap = ('Brouillon de post :\n\n' + txt) if mode == 'v' else 'Format ' + lib
        chemin = os.path.join(dossier, f'ceux-qui-font-mentir-l-algo-{mode}.mp4')
        r = subprocess.run(['curl', '--fail-with-body', '-sS', '-o', '/dev/null', '-w', '%{http_code}', '-F', f'chat_id={chat}',
                            '-F', 'supports_streaming=true', '-F', 'caption=' + cap[:1000], '-F', f'video=@{chemin}',
                            f'https://api.telegram.org/bot{tok}/sendVideo'], capture_output=True, text=True)
        print(f"Envoi {lib} : {r.stdout.strip()}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
