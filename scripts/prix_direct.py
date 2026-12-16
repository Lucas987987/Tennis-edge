#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prix_direct.py — paquet 1037 (16/12/2026, Lucas : « construis la carte, la courbe », « en direct », « qu'on puisse voir
la courbe en direct du mouvement de cote »). LE PRIX DE CHAQUE JOUEUR EN DIRECT, pour la carte « Son passé à ce prix »
de la fiche du match (accès Plus).

Lancé par courbes_alertes.yml à chaque relevé des cotes (environ toutes les 15 min), sur les MÊMES courbes live que les
alertes (book_curves_live.jsonl) : aucune requête API. Pour chaque match à venir (début dans les HORIZON_H heures) :
  • la courbe de la cote de référence de chaque joueur, de l'ouverture au dernier relevé AVANT le début (au plus
    POINTS points, le premier et le dernier toujours gardés) — rien pendant le match ;
  • la tranche de sa cote du moment (mêmes tranches que scripts/bilan_cotes.py, NOMS_TRANCHES) ;
  • son mouvement depuis l'ouverture, en %.
Clés de nom comme le site (profils_saison.cle), dans les deux ordres « clé 1|clé 2 ». La source n'est jamais nommée.

Le fichier n'entre JAMAIS dans le dépôt public : il est écrit hors du dépôt (chemin donné en argument, /tmp/… dans le
workflow) puis envoyé par scripts/cotes_privees.py (action site) à prive/site/bilan_cotes/direct.json, que le worker ne
sert qu'à l'accès Plus (/bc/direct.json). Les journaux d'Actions sont publics : ce script ne montre que des nombres de
matchs (et le workflow le lance sous scripts/discret.py).
1049 (16/12/2026, Lucas : « montrer la courbe sans nom de book sur le match du jour à tout le monde », vitrine de l'accès
Plus) : dans le MÊME passage, un second fichier, PUBLIC, avec la seule courbe du match du jour du site (algo/donnees.json,
choisi par la règle fixe de la somme des Elo) — ni tranche, ni mouvement, ni bilan, ni nom de book, aucun autre match.
Écrit lui aussi hors du dépôt (/tmp/gsa_bc_mdj.json par défaut, à côté de la sortie), envoyé par cotes_privees.py
(action site) à prive/site/bilan_cotes/mdj.json, que le worker sert à tout le monde (/bc/mdj.json). Le match du jour
sans courbe : un fichier dont « matchs » est vide (la courbe de la veille ne reste jamais en ligne).
Usage : python scripts/prix_direct.py <racine> <sortie.json> [<mdj.json>]
"""
import datetime as dt
import importlib.util
import json
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

HORIZON_H = 72
GARDE_H = 72     # 1041 (Lucas : « elle peut rester sans être modifiée ? ») : un match commencé reste 3 jours, figé
POINTS = 40


def _dt(s):
    try:
        d = dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def _iso(t):
    return t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')


def tranche(c):
    import bilan_cotes as BC
    return BC.NOMS_TRANCHES[BC.tranche(float(c))]


def reduire(pts, n=POINTS):
    """Garde au plus n points, le premier et le dernier compris ; les valeurs répétées à la suite sont fusionnées."""
    out = []
    for t, c in pts:
        if out and out[-1][1] == c:
            continue
        out.append((t, c))
    if pts and (not out or out[-1][0] != pts[-1][0]):
        out.append(pts[-1])                                   # le dernier relevé, même inchangé (heure de la mise à jour)
    if len(out) <= n:
        return out
    idx = sorted({round(i * (len(out) - 1) / (n - 1)) for i in range(n)})
    return [out[i] for i in idx]


def cote_ok(c):
    try:
        return 1.0 < float(c) < 1000
    except (TypeError, ValueError):
        return False


def courbes(lignes, maintenant):
    """{uid: {home, away, debut, h: [(t, c)], a: [(t, c)]}} — référence seulement, points d'avant le début."""
    import direct_matchs as DM
    out = {}
    for line in lignes:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not r.get('uid') or 'double' in str(r.get('tournament') or '').lower():
            continue
        if DM.books.normalize(r.get('book') or '') != 'pinnacle':
            continue
        debut = _dt(r.get('commence_time'))
        if debut is None or not (maintenant - dt.timedelta(hours=GARDE_H) < debut <= maintenant + dt.timedelta(hours=HORIZON_H)):
            continue
        lim = min(maintenant, debut)
        h = sorted((t, float(c)) for t, c in ((_dt(p[0]), p[1]) for p in r.get('home_curve') or []) if t and cote_ok(c) and t <= lim)
        a = sorted((t, float(c)) for t, c in ((_dt(p[0]), p[1]) for p in r.get('away_curve') or []) if t and cote_ok(c) and t <= lim)
        if len(h) and len(a):
            out[r['uid']] = {'home': r.get('home'), 'away': r.get('away'), 'debut': debut, 'h': h, 'a': a}
    return out


def entree(pts):
    o, d = pts[0][1], pts[-1][1]
    return {'tr': tranche(d), 'mv': round(100 * (d / o - 1), 1), 'c': [[_iso(t), round(c, 2)] for t, c in reduire(pts)]}


def construire(C, maintenant):
    import profils_saison as PSA
    M = {}
    for x in C.values():
        kh, ka = PSA.cle(x['home']), PSA.cle(x['away'])
        if not kh or not ka or kh == ka:
            continue
        eh, ea = entree(x['h']), entree(x['a'])
        base = {'d': _iso(x['debut']), 'o': _iso(min(x['h'][0][0], x['a'][0][0])), 'maj': _iso(max(x['h'][-1][0], x['a'][-1][0])),
                'fige': x['debut'] <= maintenant}                     # 1041 : commencé → la courbe s'arrête au début
        M[f'{kh}|{ka}'] = {**base, 'j': [eh, ea]}
        M[f'{ka}|{kh}'] = {**base, 'j': [ea, eh]}
    return {'genere_le': _iso(maintenant), 'matchs': dict(sorted(M.items()))}


# 1049 (16/12/2026, Lucas : « la courbe sans nom de book sur le match du jour, à tout le monde ») — le fichier PUBLIC
MDJ = 'gsa_bc_mdj.json'


def match_du_jour(racine, champ='match_du_jour'):
    """(clé home, clé away) du match du jour du site (algo/donnees.json, ordre du site), ou None. Le choix du match ne
    change pas : il est lu, jamais refait ici. 1050 : champ='match_offert' pour le second match offert."""
    import profils_saison as PSA
    try:
        with open(os.path.join(racine, 'algo', 'donnees.json'), encoding='utf-8') as f:
            d = json.load(f)
        uid = (d.get(champ) or {}).get('uid')
        m = next((x for x in d.get('matchs') or [] if isinstance(x, dict) and uid and x.get('uid') == uid), None)
    except (OSError, ValueError, AttributeError, TypeError):
        return None
    if not m:
        return None
    kh, ka = PSA.cle(m.get('home')), PSA.cle(m.get('away'))
    return (kh, ka) if kh and ka and kh != ka else None


def matchs_offerts(racine):
    """1050 (16/12/2026, Lucas : « pour le match offert, il faut qu'il y ait la courbe ») — les matchs offerts du jour
    (match du jour, puis second match offert), sans doublon : la liste des paires dont la courbe devient publique."""
    out = []
    for champ in ('match_du_jour', 'match_offert'):
        c = match_du_jour(racine, champ)
        if c and c not in out:
            out.append(c)
    return out


def public_mdj(doc, cles):
    """1049 : la seule courbe du match du jour, dans l'ordre du site — {genere_le, matchs: {"kh|ka": {d, maj, fige,
    j: [{c}, {c}]}}} ; ni « tr », ni « mv », ni « o », aucun autre match. Pas de courbe : matchs vide."""
    out = {}
    liste = [cles] if isinstance(cles, tuple) else list(cles or [])     # 1050 : une paire, ou la liste des matchs offerts
    for c in liste:
        e = (doc.get('matchs') or {}).get(f'{c[0]}|{c[1]}') if c else None
        if e and isinstance(e.get('j'), list) and len(e['j']) == 2 and all(isinstance(x, dict) and x.get('c') for x in e['j']):
            out[f'{c[0]}|{c[1]}'] = {'d': e.get('d'), 'maj': e.get('maj'), 'fige': bool(e.get('fige')),
                                     'j': [{'c': [list(p) for p in x['c']]} for x in e['j']]}
    return {'genere_le': doc.get('genere_le'), 'matchs': out}


def ecrire(chemin, doc):
    """True si le fichier a changé (écrit), False s'il était déjà identique."""
    texte = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
    if os.path.exists(chemin) and open(chemin, encoding='utf-8').read() == texte:
        return False
    with open(chemin, 'w', encoding='utf-8') as f:
        f.write(texte)
    return True


BRUT = '/tmp/gsa_courbes_prix.jsonl'


def source_courbes(rebuild=None):
    """1045 (Lucas : « je n'ai toujours pas les cotes en live ») — book_curves_live.jsonl est filtré par
    scripts/prematch_guard.py pour les ALERTES : il ne garde que les courbes relevées dans les 25 dernières minutes et
    retire tout match commencé. Les matchs relevés toutes les 2 h (la plupart des matchs du site, à J+1 et plus)
    n'y étaient donc presque jamais : la carte restait vide. Ici, les courbes COMPLÈTES, reconstruites depuis les
    partitions append-only (parts/, scripts/curves_parts.py), hors du dépôt ; les points d'après le début restent
    écartés par courbes(). CURVES force un fichier (tests)."""
    if os.environ.get('CURVES'):
        return os.environ['CURVES']
    try:
        if rebuild is None:
            import curves_parts as CP
            rebuild = CP.rebuild
        rebuild('match', out_file=BRUT)
        return BRUT
    except Exception as e:  # noqa: BLE001 — repli : le fichier filtré (comme avant)
        print(f'courbes complètes indisponibles ({type(e).__name__}) : fichier des alertes')
        return 'book_curves_live.jsonl'


def main(argv):
    racine, sortie = (argv[1] if len(argv) > 1 else '.'), (argv[2] if len(argv) > 2 else '/tmp/gsa_bc_direct.json')
    import direct_matchs as DM
    maintenant = dt.datetime.now(dt.timezone.utc)
    cur = os.getcwd()
    os.chdir(racine)
    try:
        C = courbes(DM.lignes(source_courbes()), maintenant)
    finally:
        os.chdir(cur)
    doc = construire(C, maintenant)
    # 1049 : la courbe offerte du match du jour (fichier public), dans le même passage — jamais bloquant
    mdj = argv[3] if len(argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(sortie)), MDJ)
    try:
        pub = public_mdj(doc, matchs_offerts(racine))                 # 1050 : match du jour ET second match offert
        print(f'match du jour : courbe {"offerte" if pub["matchs"] else "absente"}{"" if ecrire(mdj, pub) else " (inchangé)"}'
              + (f' · matchs offerts avec courbe : {len(pub["matchs"])}' if len(pub['matchs']) > 1 else ''))
    except Exception as e:  # noqa: BLE001
        print(f'::warning::courbe du match du jour non écrite ({type(e).__name__})')
    if not ecrire(sortie, doc):
        print('prix en direct : inchangé')
        return 0
    print(f'prix en direct : {len(doc["matchs"]) // 2} match(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
