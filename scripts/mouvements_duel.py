#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mouvements_duel.py — les mouvements captés des vidéos « Duel » du basket (19/12/2026, paquet 1090).

1090 (19/12/2026, Lucas : « gl est clairement meilleur. ») : Lucas a téléchargé sur Mixamo des gestes de combat et de
basket (Body_Block, Boxing, Capoeira, Dribble, Elbow_Punch, Elbow_Punching, Hurricane_Kick, Inside_Crescent_Kick,
Kicking, Knee_Jab, Pivot, Punching, Punching_Bag, Receive_Uppercut_To_The_Face, Roundhouse_Kick, Stunned, Sweep_Fall,
Warming_Up). Ce script les convertit pour la scène WebGL du Duel (basket/video_duel_scene_gl.html) et les écrit dans un
fichier SÉPARÉ, algo/modeles/duel_mouvements.bin : joueurs3d.bin (le direct tennis) n'est pas touché.

LICENCE (comme le paquet 326) : les animations Mixamo (Adobe) sont libres d'usage dans un projet, mais leurs fichiers
d'origine ne doivent pas être redistribués. Les .fbx ne sont JAMAIS mis dans le dépôt : ce script les lit sur la
machine de celui qui les a téléchargés et n'écrit que les ROTATIONS CONVERTIES (algo/modeles/LICENCE.txt).
Aucun geste d'arme : seuls les fichiers listés dans SEGMENTS sont lus (un .fbx d'attaque au couteau est refusé).

Conversion : le lecteur FBX et le transfert vers le squelette Quaternius (23 os) de scripts/mouvements_mixamo.py,
IMPORTÉS (pas copiés) : convertir(chemin, 'algo/modeles/joueurs3d.bin') donne, image par image (30 i/s), la rotation
monde de chaque os par rapport au repos (même format que les boucles Mixamo de joueurs3d.bin : quaternions int16) et
la translation du bassin (mètres, échelle des boucles).

Pour chaque clip retenu (SEGMENTS) :
  - la tranche utile du fichier (les longs — Boxing, Punching_Bag, Warming_Up, Knee_Jab, Pivot, Hurricane_Kick… — sont
    découpés en segments : un direct, un droit, une garde qui sautille, un coup de genou, une vrille…) ; Capoeira,
    essayée pour le dunk, n'est pas retenue (la vrille puis le marteau sont plus lisibles) ;
  - l'instant du CONTACT, détecté AUTOMATIQUEMENT : l'image où l'effecteur (poing, coude, genou, pied) atteint son
    extension maximale vers l'avant (le maximum de sa position avant, affiné entre deux images par une parabole — c'est
    aussi là que sa vitesse avant s'annule), après un départ rapide (vitesse > 1,5 m/s dans les 0,3 s d'avant) ; pour le
    contre : la main la plus haute ; pour le coup reçu : le pic d'accélération de la tête ; pour la chute : l'impact au
    sol (le bassin s'arrête en bas) ; contrôlé à l'œil sur les images clés de la scène ;
  - l'effecteur au contact (repère du corps au début du clip, mètres) : la scène règle la distance et l'orientation
    pour que le coup touche ;
  - les appuis (pied au sol et immobile) : la scène plante les pieds pendant ces phases (pas de glissade) ;
  - les rebonds du dribble (ballon au sol) : la scène pose le ballon, le son pose le rebond au même instant ;
  - les boucles (garde) sont refermées par un fondu de 0,2 s (pas de saut à la reprise).
Quantification : rotations en int16 (comme joueurs3d.bin), translation du bassin en int16 au millimètre.

1095 (20/12/2026, Lucas : « Il faut changer la musique […] Il faut améliorer le son des attaques » + 9 nouvelles animations
téléchargées) : Getting_Up, Falling_Down, Shoulder_Hit_And_Fall, Big_Stomach_Hit, Head_Hit, Standing_Dodge_Right,
Standing_Dodge_Left, Dodging_Back, Dodging. Nouveaux clips (même format, même fichier) :
  - coups reçus : DU_Tete (Head_Hit, coup à la tête) et DU_Ventre (Big_Stomach_Hit, coup au corps), et leurs MIROIRS
    (DU_TeteM, DU_VentreM : gauche ↔ droite, mouvements_mixamo.miroir) — contact = pic d'accélération de la tête ;
  - chutes : DU_Tombe (Falling_Down) et DU_Projete (Shoulder_Hit_And_Fall), translation au sol gardée — contact = impact
    au sol (bassin), « touche » = le coup (pic d'accélération de la tête au début) ;
  - relevé : DU_Releve (Getting_Up, genre « releve ») — « debout » : la première image où le bassin a retrouvé 92 % de sa
    hauteur finale ;
  - esquives : DU_EsqDroite, DU_EsqGauche (Standing_Dodge_Right / Left : l'appel du pas de côté, 0,3 s, le corps qui
    s'écarte de ~0,35 m, translation au sol gardée, pied d'appui planté), DU_EsqArriere
    (Dodging_Back : le buste qui part en arrière), DU_Plonge (Dodging : la tête qui plonge) — genre « esquive », contact =
    l'écart maximal de la tête (là où le coup passe).
  - HÉMISPHÈRE DES QUATERNIONS ALIGNÉ (1095, à-coups de pose) : pour chaque os, le signe de tout le clip est choisi
    pour que sa première image soit du même côté que la garde (DU_Garde, image 0), puis la continuité image par image.
    La scène mélange alors deux clips du duel SANS changer de côté en cours de fondu (le plus court chemin basculait
    quand deux couches étaient presque opposées : la main sautait de 0,45 m au début du coup de pied croissant).

Usage : python3 scripts/mouvements_duel.py <dossier des .fbx> algo/modeles/joueurs3d.bin algo/modeles/duel_mouvements.bin
"""
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mouvements_mixamo as MM  # noqa: E402  (lecteur FBX et transfert de squelette du paquet 326)

FPS = 30
MAGIE = b'TEJD'
VERSION = 1
LICENCE = ('Mixamo (Adobe) : gestes de combat et de basket intégrés au projet (rotations converties seulement, '
           'fichiers d\'origine non distribués, pas sous CC0) ; squelette : Quaternius, Universal Base Characters, CC0 1.0')
# les fichiers que Lucas a téléchargés (et eux seuls) — jamais d'arme
FICHIERS = ('Body_Block', 'Boxing', 'Capoeira', 'Dribble', 'Elbow_Punch', 'Elbow_Punching', 'Hurricane_Kick',
            'Inside_Crescent_Kick', 'Kicking', 'Knee_Jab', 'Pivot', 'Punching', 'Punching_Bag',
            'Receive_Uppercut_To_The_Face', 'Roundhouse_Kick', 'Stunned', 'Sweep_Fall', 'Warming_Up',
            # 1095 (20/12/2026) : les neuf nouveaux fichiers de Lucas
            'Getting_Up', 'Falling_Down', 'Shoulder_Hit_And_Fall', 'Big_Stomach_Hit', 'Head_Hit', 'Standing_Dodge_Right',
            'Standing_Dodge_Left', 'Dodging_Back', 'Dodging')
REFUSES = ('stab', 'knife', 'couteau', 'sword', 'gun', 'pistol', 'rifle')
# nom du clip : (fichier, début s, fin s, genre, effecteur, fenêtre de recherche du contact (s, dans le fichier), racine)
#   genre : boucle (garde), coup (contact = extension max), contre (main la plus haute), recu (pic de la tête),
#           chute (impact au sol), dribble (rebonds), geste (sans contact)
#   racine : la translation au sol du bassin est gardée (pas, chute) ; sinon le clip est joué sur place
#   Capoeira n'est pas converti : à l'œil, la vrille (Hurricane_Kick) puis le marteau sont plus lisibles pour le dunk.
SEGMENTS = {
    'DU_Garde': ('Boxing', 0.0, 2.2, 'boucle', None, None, False),
    'DU_Sautille': ('Warming_Up', 2.0, 4.6, 'boucle', None, None, False),
    'DU_Direct': ('Punching', 0.1, 1.15, 'coup', 'hand_l', (0.3, 0.9), False),
    'DU_Jab': ('Punching_Bag', 0.2, 0.72, 'coup', 'hand_l', (0.3, 0.65), False),
    'DU_Droit': ('Punching_Bag', 0.85, 1.38, 'coup', 'hand_r', (0.95, 1.3), False),
    'DU_Coude': ('Elbow_Punch', 0.25, 1.3, 'coup', 'lowerarm_r', (0.45, 0.9), True),
    'DU_Coude2': ('Elbow_Punching', 0.4, 1.25, 'coup', 'lowerarm_r', (0.6, 1.0), False),
    'DU_PiedFace': ('Kicking', 0.6, 1.85, 'coup', 'foot_l', (0.9, 1.5), False),
    'DU_PiedCirc': ('Roundhouse_Kick', 0.4, 1.65, 'coup', 'foot_l', (0.8, 1.25), False),
    'DU_Croissant': ('Inside_Crescent_Kick', 0.75, 2.1, 'coup', 'foot_r', (1.1, 1.6), False),
    'DU_Genou': ('Knee_Jab', 2.0, 2.95, 'coup', 'calf_r', (2.3, 2.8), False),
    'DU_Dribble': ('Dribble', 0.0, 2.1, 'dribble', 'hand_r', None, False),
    'DU_Pivot': ('Pivot', 0.15, 1.25, 'geste', None, None, True),
    'DU_Vrille': ('Hurricane_Kick', 0.0, 1.0, 'coup', 'foot_l', (0.3, 0.6), False),
    'DU_Contre': ('Body_Block', 0.6, 1.9, 'contre', 'hand_l', (0.9, 1.5), False),
    'DU_Recu': ('Receive_Uppercut_To_The_Face', 0.0, 1.23, 'recu', 'Head', (0.0, 0.6), False),
    'DU_Sonne': ('Stunned', 0.0, 0.62, 'recu', 'Head', (0.0, 0.4), False),
    'DU_Chute': ('Sweep_Fall', 0.4, 2.5, 'chute', 'pelvis', (1.0, 1.9), True),
    # 1095 (20/12/2026) : coups reçus (tête, corps) et leurs miroirs, chutes, relevé, esquives
    'DU_Tete': ('Head_Hit', 0.0, 1.2, 'recu', 'Head', (0.0, 0.08), False),
    'DU_TeteM': ('Head_Hit', 0.0, 1.2, 'recu', 'Head', (0.0, 0.08), False, 'miroir'),
    'DU_Ventre': ('Big_Stomach_Hit', 0.0, 1.25, 'recu', 'Head', (0.0, 0.3), False),
    'DU_VentreM': ('Big_Stomach_Hit', 0.0, 1.25, 'recu', 'Head', (0.0, 0.3), False, 'miroir'),
    'DU_Tombe': ('Falling_Down', 0.25, 2.2, 'chute', 'pelvis', (0.65, 1.2), True),
    'DU_Projete': ('Shoulder_Hit_And_Fall', 0.2, 2.3, 'chute', 'pelvis', (1.0, 1.6), True),
    'DU_Releve': ('Getting_Up', 0.3, 2.0, 'releve', 'pelvis', None, False),
    'DU_EsqDroite': ('Standing_Dodge_Right', 0.0, 0.3, 'esquive', 'Head', (0.1, 0.27), True),
    'DU_EsqGauche': ('Standing_Dodge_Left', 0.0, 0.3, 'esquive', 'Head', (0.1, 0.27), True),
    'DU_EsqArriere': ('Dodging_Back', 0.3, 0.85, 'esquive', 'Head', (0.55, 0.85), False),
    'DU_Plonge': ('Dodging', 0.0, 0.75, 'esquive', 'Head', (0.15, 0.6), False),
}
GENRES = ('boucle', 'coup', 'contre', 'recu', 'chute', 'dribble', 'geste', 'releve', 'esquive')


def quaternions_continus(Q):
    """même hémisphère d'une image à l'autre (interpolation sans retournement)."""
    Q = Q.copy()
    for f in range(1, len(Q)):
        s = np.sign(np.sum(Q[f] * Q[f - 1], axis=1))
        s[s == 0] = 1
        Q[f] *= s[:, None]
    return Q


def slerp_tab(a, b, w):
    """slerp os par os entre deux tableaux (nb, 4)."""
    d = np.sum(a * b, axis=1)
    b = np.where(d[:, None] < 0, -b, b)
    d = np.abs(d)
    out = np.empty_like(a)
    for k in range(len(a)):
        if d[k] > 0.9995:
            r = a[k] + (b[k] - a[k]) * w
        else:
            th = np.arccos(min(1.0, d[k]))
            r = (a[k] * np.sin((1 - w) * th) + b[k] * np.sin(w * th)) / np.sin(th)
        out[k] = r / np.linalg.norm(r)
    return out


def positions(c, Q, T):
    """positions des os (repère du corps, mètres) image par image, la translation au sol du bassin comprise."""
    cc = dict(c, Q=Q, T=T)
    P = np.array([MM.pose_monde(cc, f) for f in range(len(Q))])
    P[:, :, 0] += T[:, None, 0]
    P[:, :, 2] += T[:, None, 2]
    return P


def affine(m, f):
    """le maximum de m autour de l'image f, entre deux images (parabole)."""
    if 0 < f < len(m) - 1:
        a, b, c = m[f - 1], m[f], m[f + 1]
        den = a - 2 * b + c
        if den < -1e-9:
            return f + float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))
    return float(f)


def detecter_contact(genre, P, noms, eff, f0, f1):
    """1090 : l'image (fractionnaire) du contact, détectée sur les positions P (images f0..f1 du segment)."""
    k = noms.index(eff)
    f0, f1 = max(1, f0), min(len(P) - 2, f1)
    if genre == 'coup':
        m = P[:, k, 2]                                   # l'extension vers l'avant (z)
        v = np.gradient(m) * FPS
        f = f0 + int(np.argmax(m[f0:f1 + 1]))
        assert v[max(0, f - 9):f + 1].max() > 1.5, (eff, f)       # un vrai départ rapide avant l'extension
        return affine(m, f)
    if genre == 'contre':
        m = np.max(P[:, [noms.index('hand_l'), noms.index('hand_r')], 1], axis=1)
        f = f0 + int(np.argmax(m[f0:f1 + 1]))
        return affine(m, f)
    if genre == 'recu':                                  # le choc : le pic d'accélération de la tête
        a = np.linalg.norm(np.gradient(np.gradient(P[:, k], axis=0), axis=0), axis=1) * FPS * FPS
        f = f0 + int(np.argmax(a[f0:f1 + 1]))
        return float(f)
    if genre == 'esquive':                               # 1095 : l'écart maximal de la tête (repère du corps, sans le sol)
        d = np.linalg.norm(P[:, k] - P[0, k], axis=1)
        f = f0 + int(np.argmax(d[f0:f1 + 1]))
        return affine(d, f)
    if genre == 'chute':                                 # l'impact au sol : la plus forte décélération du bassin vers le bas
        y = P[:, k, 1]
        vy = np.gradient(y) * FPS
        ay = np.gradient(vy) * FPS
        f = f0 + int(np.argmax(ay[f0:f1 + 1]))
        return float(f)
    return None


def appuis(P, noms):
    """les phases où chaque pied est au sol et immobile : {'l': [[i0, i1], …], 'r': …} (images du segment)."""
    out = {}
    for s in ('l', 'r'):
        k = noms.index('foot_' + s)
        y = P[:, k, 1]
        v = np.hypot(*np.gradient(P[:, k][:, [0, 2]], axis=0).T) * FPS
        sol = (y < y.min() + 0.04) & (v < 0.5) & (y < 0.2)
        ph, i = [], 0
        while i < len(sol):
            if sol[i]:
                j = i
                while j + 1 < len(sol) and sol[j + 1]:
                    j += 1
                if j - i >= 2:
                    ph.append([i, j])
                i = j + 1
            else:
                i += 1
        out[s] = ph
    return out


def rebonds(P, noms):
    """les instants (images) où le ballon du dribble touche le parquet : à mi-chemin entre le point bas de la main (le
    ballon est lâché) et le point haut suivant (la main le reprend)."""
    y = P[:, noms.index('hand_r'), 1]
    bas = [f for f in range(1, len(y) - 1) if y[f] <= y[f - 1] and y[f] < y[f + 1]]
    haut = [f for f in range(1, len(y) - 1) if y[f] >= y[f - 1] and y[f] > y[f + 1]]
    out = []
    for b in bas:
        h = [x for x in haut if x > b]
        if h:
            out.append((b + h[0]) / 2.0)
    return out, bas, haut


def boucler(Q, T, n_fondu):
    """referme une boucle : les n_fondu dernières images fondues dans les premières, puis retirées."""
    n = len(Q)
    Q2, T2 = Q[:n - n_fondu].copy(), T[:n - n_fondu].copy()
    for j in range(n_fondu):
        w = j / n_fondu
        w = w * w * (3 - 2 * w)
        Q2[j] = slerp_tab(Q[n - n_fondu + j], Q[j], w)
        T2[j] = T[n - n_fondu + j] * (1 - w) + T[j] * w
    return Q2, T2


def convertir_tout(src, binp, journal=print):
    """→ (noms des os, bassin, {nom: dict du clip avec Q (nf, 23, 4) float et T (nf, 3)})."""
    for f in os.listdir(src):
        if f.lower().endswith('.fbx') and any(r in f.lower() for r in REFUSES):
            journal(f'refusé (arme) : {f}')
    cache, clips = {}, {}
    noms = bassin = None
    ref = None                                           # 1095 : l'hémisphère de référence (DU_Garde, image 0)
    for nom, seg in SEGMENTS.items():
        fich, a, b, genre, eff, fen, racine = seg[:7]
        assert fich in FICHIERS and not any(r in fich.lower() for r in REFUSES) and genre in GENRES
        if fich not in cache:
            cache[fich] = MM.convertir(os.path.join(src, fich + '.fbx'), binp)
        c = cache[fich]
        if len(seg) > 7 and seg[7] == 'miroir':          # 1095 : la variante vue dans un miroir (gauche ↔ droite)
            c = MM.miroir(c)
        noms = c['O']['noms']
        bassin = MM.cible_repos(binp)[3]
        i0, i1 = int(round(a * FPS)), min(len(c['Q']) - 1, int(round(b * FPS)))
        Q = quaternions_continus(c['Q'][i0:i1 + 1])
        if ref is None:
            ref = Q[0].copy()
        Q = Q * np.where(np.sum(Q[0] * ref, axis=1) < 0, -1.0, 1.0)[None, :, None]   # 1095 : du côté de la garde
        T = c['T'][i0:i1 + 1].copy()
        T[:, [0, 2]] -= T[0, [0, 2]]                      # au sol : depuis le début du segment
        if not racine:
            T[:, [0, 2]] = 0.0                            # joué sur place (la scène place le joueur)
        P = positions(c, Q, T)
        d = {'source': fich, 'debut': a, 'fin': round(i1 / FPS, 4), 'genre': genre, 'racine': racine, 'Q': Q, 'T': T}
        if len(seg) > 7:
            d['variante'] = seg[7]
        if genre == 'boucle':
            Q, T = boucler(Q, T, int(0.2 * FPS))
            d['Q'], d['T'] = Q, T
            P = positions(c, Q, T)
        if fen:
            fc = detecter_contact(genre, P, noms, eff, int(round(fen[0] * FPS)) - i0, int(round(fen[1] * FPS)) - i0)
            d['contact'] = round(fc / FPS, 4)
            fi = int(round(fc))
            d['effecteur'] = eff
            d['cible'] = [round(float(v), 3) for v in P[fi, noms.index(eff)]]
        if genre == 'chute' and fen:                     # 1095 : le coup qui fait tomber (pic d'accélération de la tête)
            d['touche'] = round(detecter_contact('recu', P, noms, 'Head', 0, min(len(P) - 2, int(0.5 * FPS))) / FPS, 4)
        if genre == 'releve':                            # 1095 : debout (le bassin à 92 % de sa hauteur finale)
            y = P[:, noms.index('pelvis'), 1]
            d['debout'] = round(int(np.argmax(y >= y[0] + 0.92 * (y[-1] - y[0]))) / FPS, 4)
        if genre == 'dribble':                            # le ballon : lâché au point bas de la main, au sol, repris en haut
            r, bas, haut = rebonds(P, noms)
            d['sol'] = [round(x / FPS, 4) for x in r]
            d['lacher'] = [round(b / FPS, 4) for b in bas if any(h > b for h in haut)]
            d['reprise'] = [round(min(h for h in haut if h > b) / FPS, 4) for b in bas if any(h > b for h in haut)]
        d['appuis'] = {s: [[round(p0 / FPS, 4), round(p1 / FPS, 4)] for p0, p1 in ph] for s, ph in appuis(P, noms).items()}
        d['dur'] = round((len(d['Q']) - 1) / FPS, 4)
        clips[nom] = d
        journal(f"{nom:13s} {fich:30s} {d['dur']:5.2f} s" + (f"  contact {d['contact']:.3f} s ({eff})" if 'contact' in d else '')
                + (f"  rebonds {d['sol']}" if 'sol' in d else ''))
    return noms, bassin, clips


def ecrire(noms, bassin, clips, sortie):
    """le fichier « TEJD » : en-tête JSON (aligné sur 4 octets) puis les données brutes (int16)."""
    blob = bytearray()

    def morceau(arr):
        while len(blob) % 4:
            blob.append(0)
        o = len(blob)
        blob.extend(np.ascontiguousarray(arr).tobytes())
        return o
    J = {'version': VERSION, 'fps': FPS, 'os': list(noms), 'bassin': bassin, 'licence': LICENCE, 'clips': {}}
    for nom, d in clips.items():
        q = np.clip(np.round(d['Q'] * 32767), -32767, 32767).astype('<i2')
        t = np.clip(np.round(d['T'] * 1000), -32767, 32767).astype('<i2')      # millimètres
        e = {k: v for k, v in d.items() if k not in ('Q', 'T')}
        e.update({'nf': int(len(q)), 'boucle': d['genre'] == 'boucle', 'q': morceau(q), 't': morceau(t)})
        J['clips'][nom] = e
    js = json.dumps(J, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    js += b' ' * ((4 - len(js) % 4) % 4)
    with open(sortie, 'wb') as f:
        f.write(MAGIE + struct.pack('<I', len(js)) + js + bytes(blob))
    return os.path.getsize(sortie)


def lire(chemin):
    """→ (en-tête JSON, {nom: (Q float (nf, nb, 4), T mètres (nf, 3))}) — pour les contrôles et les tests."""
    b = open(chemin, 'rb').read()
    assert b[:4] == MAGIE
    n = struct.unpack('<I', b[4:8])[0]
    J = json.loads(b[8:8 + n].decode('utf-8'))
    B, nb, out = 8 + n, len(J['os']), {}
    for nom, c in J['clips'].items():
        Q = np.frombuffer(b, '<i2', c['nf'] * nb * 4, B + c['q']).reshape(c['nf'], nb, 4) / 32767.0
        T = np.frombuffer(b, '<i2', c['nf'] * 3, B + c['t']).reshape(c['nf'], 3) / 1000.0
        out[nom] = (Q, T)
    return J, out


def principal(src, binp, sortie):
    noms, bassin, clips = convertir_tout(src, binp)
    taille = ecrire(noms, bassin, clips, sortie)
    print(f'{sortie} : {len(clips)} clips, {taille / 1e6:.3f} Mo')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    sys.exit(principal(sys.argv[1], sys.argv[2], sys.argv[3]))
