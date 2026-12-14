#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
top30_cotes.py — paquet 1002 (14/12/2026, Lucas : « donne-moi le détail des cotes du top 30 % sur les derniers jours »).

PRIVÉ, DESCRIPTIF. Les matchs du « Top 30 % » du tableau des scores (les 30 % de matchs où le favori de l'algo avait le %
le plus haut, sur la période : même tri que simulateur/vitrine._top_confiance, sur le dernier % affiché avant le match),
chacun relié à la ligne Pinnacle du même match (closing_lines : premier relevé avant le début = ouverture, dernier
relevé avant le début = clôture). Pour chaque match : le favori de l'algo, son %, la cote d'ouverture et de clôture de
ce joueur chez Pinnacle (brutes) et la probabilité juste de clôture (marge retirée), le résultat.
Résumé : vainqueurs trouvés, % moyen de l'algo, % juste moyen de la clôture, cote moyenne, et ce qu'aurait rendu
1 unité sur chaque favori de l'algo À LA COTE DE CLÔTURE Pinnacle (indicatif : ce n'est pas un conseil, et la cote
française est en général plus basse), par tranche de cote.
Rien n'est conclu ici (pas de règle) ; tout part sur le Telegram PRIVÉ. Le journal public du workflow ne reçoit que
des nombres de matchs, jamais une cote.

    python simulateur/top30_cotes.py [racine] [--jours 30] [--telegram]
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.parse
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
PART = 0.30
TRANCHES = ((1.0, 1.20), (1.20, 1.40), (1.40, 1.70), (1.70, 100.0))
# 1006 : lettres que la décomposition Unicode ne ramène pas à l'ASCII (« Branko Đurić » ne trouvait pas sa ligne)
_TRANSLIT = str.maketrans({'Đ': 'Dj', 'đ': 'dj', 'ß': 'ss', 'Ø': 'O', 'ø': 'o', 'Ł': 'L', 'ł': 'l', 'Æ': 'Ae', 'æ': 'ae',
                           'Þ': 'Th', 'þ': 'th', 'ı': 'i'})


def translit(nom):
    return str(nom or '').translate(_TRANSLIT)


def _p(pt):
    try:
        a, b = 1 / float(pt['home']), 1 / float(pt['away'])
        return a / (a + b)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def _cote(pt, cote_home):
    try:
        return float(pt['home'] if cote_home else pt['away'])
    except (KeyError, TypeError, ValueError):
        return None


def matchs_juges(doc, depuis):
    """[(match, p_home affiché, gagnant 'home'/'away')] jugés depuis `depuis` (AAAA-MM-JJ), sans abandon."""
    out = []
    for m in (doc or {}).get('matchs') or []:
        r, p = m.get('reel') or {}, m.get('p_affiche')
        if (p is None or r.get('gagnant') not in ('home', 'away') or r.get('abandon') or r.get('forfait')
                or r.get('interrompu')):                  # 1006 : le fichier écrit « interrompu » (abandon, forfait)
            continue
        if str(m.get('debut') or '')[:10] < depuis or m.get('circuit') == 'ITF':
            continue
        out.append((m, float(p), r['gagnant']))
    return dedoublonner(out)


def _mots_longs(nom):
    import elo as E
    return {w for w in E.mots(translit(nom)) if len(w) >= 4}


def dedoublonner(L):
    """1006 — un même match présent deux fois sous deux graphies (« Adnrei Gorban » / « GORBAN A. ») : même jour, et
    pour chaque joueur, les mots de 4 lettres ou plus de l'une des graphies sont tous dans l'autre (dans le même ordre
    ou inversé ; un prénom commun seul ne suffit pas). On garde le pronostic le plus récent (pronostique_le)."""
    def meme(u, v):
        return bool(u and v) and (u <= v or v <= u)
    garde = []
    for x in sorted(L, key=lambda x: str(x[0].get('pronostique_le') or ''), reverse=True):
        m = x[0]
        j, h, a = str(m.get('debut') or '')[:10], _mots_longs(m.get('home')), _mots_longs(m.get('away'))
        double = False
        for y in garde:
            n = y[0]
            if str(n.get('debut') or '')[:10] != j:
                continue
            h2, a2 = _mots_longs(n.get('home')), _mots_longs(n.get('away'))
            if (meme(h, h2) and meme(a, a2)) or (meme(h, a2) and meme(a, h2)):
                double = True
                break
        if not double:
            garde.append(x)
    return sorted(garde, key=lambda x: str(x[0].get('debut') or ''))


def top(L, part=PART):
    conf = lambda x: max(x[1], 1 - x[1])  # noqa: E731
    tri = sorted(L, key=conf, reverse=True)
    return tri[:max(1, math.ceil(len(tri) * part))] if tri else []


def relier(T, closing, cle0):
    cle = lambda n: cle0(translit(n))  # noqa: E731  (1006)
    idx = {}
    for v in (closing or {}).values():
        if v.get('home') and v.get('away') and v.get('history'):
            idx[(v.get('date'), frozenset((cle(v['home']), cle(v['away']))))] = v
    out = []
    for m, p, g in T:
        fav_home = p >= 0.5
        ligne = {'jour': str(m.get('debut'))[:10], 'heure': str(m.get('debut'))[11:16], 'circuit': m.get('circuit'),
                 'tournoi': m.get('tournoi'), 'fav': m['home'] if fav_home else m['away'],
                 'adv': m['away'] if fav_home else m['home'], 'p_algo': p if fav_home else 1 - p,
                 'gagne': (g == 'home') == fav_home}
        ps = m.get('p_simulation')                     # 1002 : le % de la simulation seule (point par point)
        if isinstance(ps, (int, float)):
            ligne['p_simu'] = float(ps) if fav_home else 1 - float(ps)
        h, a = cle(m.get('home') or ''), cle(m.get('away') or '')
        v = None
        for d in (ligne['jour'], (dt.date.fromisoformat(ligne['jour']) - dt.timedelta(days=1)).isoformat(),
                  (dt.date.fromisoformat(ligne['jour']) + dt.timedelta(days=1)).isoformat()):
            v = idx.get((d, frozenset((h, a))))
            if v:
                break
        if v:
            avant = [x for x in v['history'] if x.get('mins_before') is None or x['mins_before'] >= 0]
            if avant:
                meme = cle(v['home']) == h
                fav_est_home_pin = fav_home == meme
                po, pc = _p(avant[0]), _p(avant[-1])
                if po is not None and pc is not None:
                    ligne.update({'cote_ouv': _cote(avant[0], fav_est_home_pin), 'cote_clo': _cote(avant[-1], fav_est_home_pin),
                                  'p_clo': pc if fav_est_home_pin else 1 - pc, 'p_ouv': po if fav_est_home_pin else 1 - po,
                                  # 1006 : les cotes de l'adversaire (le modèle branché peut choisir l'autre joueur)
                                  'cote_ouv_adv': _cote(avant[0], not fav_est_home_pin),
                                  'cote_clo_adv': _cote(avant[-1], not fav_est_home_pin)})
        out.append(ligne)
    return out


def resume(L):
    def bloc(X):
        if not X:
            return None
        avec = [x for x in X if x.get('cote_clo')]
        r = {'n': len(X), 'gagnes': sum(x['gagne'] for x in X), 'p_algo': sum(x['p_algo'] for x in X) / len(X),
             'avec_cote': len(avec)}
        if avec:
            r.update({'p_clo': sum(x['p_clo'] for x in avec) / len(avec), 'cote_moy': sum(x['cote_clo'] for x in avec) / len(avec),
                      'gagnes_cote': sum(x['gagne'] for x in avec),
                      'rendement': sum((x['cote_clo'] - 1) if x['gagne'] else -1 for x in avec) / len(avec)})
        return r
    out = {'tous': bloc(L), 'tranches': {}, 'ecarts': {}}
    # 1002 (Lucas : « une comparaison entre les cotes et nos % de simulation ») : l'algo plus haut, proche ou plus bas
    # que le % juste de clôture, de combien, et qui avait raison
    for nom, lo, hi in (("algo plus haut de 5 pts ou +", 0.05, 1), ("algo plus haut de 2 à 5 pts", 0.02, 0.05),
                        ("à moins de 2 pts", -0.02, 0.02), ("algo plus bas de 2 pts ou +", -1, -0.02)):
        X = [x for x in L if x.get('cote_clo') and lo <= x['p_algo'] - x['p_clo'] < hi]
        out['ecarts'][nom] = bloc(X)
    for lo, hi in TRANCHES:
        X = [x for x in L if x.get('cote_clo') and lo <= x['cote_clo'] < hi]
        out['tranches'][f"{lo:.2f}-{hi:.2f}" if hi < 100 else f"{lo:.2f}+"] = bloc(X)
    return out


# 1003 (Lucas, 14/12/2026 : « voir notre taux de réussite en fonction des cotes pour essayer de trouver les meilleurs
# coups ») — GRILLE sur TOUS les matchs jugés (pas seulement le Top 30 %) : tranche de la cote de clôture du favori de
# l'algo × accord avec la cote (algo plus sûr de 5 pts ou +, de 2 à 5, à moins de 2, moins sûr). Par case : n, réel,
# % juste de clôture, rendement d'1 unité à la cote de clôture, et LE MÊME RENDEMENT SUR CHAQUE MOITIÉ DE LA PÉRIODE
# (dates) : une case qui ne gagne que sur une moitié est du hasard. Rien n'est affiché sous 30 matchs ; rien n'est
# conclu : c'est une loupe pour choisir quoi suivre ensuite (en figé, par la CLV), pas une sélection.
GRILLE_COTES = ((1.0, 1.15), (1.15, 1.30), (1.30, 1.50), (1.50, 1.80), (1.80, 2.20), (2.20, 3.00), (3.00, 100.0))
GRILLE_ECARTS = (("algo +5 pts ou +", 0.05, 1), ("algo +2 à +5", 0.02, 0.05), ("±2 pts", -0.02, 0.02), ("algo −2 ou −", -1, -0.02))
GRILLE_MIN = 30


def grille(L):
    avec = sorted([x for x in L if x.get('cote_clo')], key=lambda x: x['jour'])
    if not avec:
        return {}
    milieu = avec[len(avec) // 2]['jour']

    def rend(X):
        return sum((x['cote_clo'] - 1) if x['gagne'] else -1 for x in X) / len(X) if X else None
    out = {}
    for lo, hi in GRILLE_COTES:
        k = f"{lo:.2f}-{hi:.2f}" if hi < 100 else f"{lo:.2f}+"
        for nom, a, b in (("toutes", -2, 2),) + GRILLE_ECARTS:
            X = [x for x in avec if lo <= x['cote_clo'] < hi and a <= x['p_algo'] - x['p_clo'] < b]
            if len(X) < GRILLE_MIN:
                out[(k, nom)] = {'n': len(X)}
                continue
            A, B = [x for x in X if x['jour'] < milieu], [x for x in X if x['jour'] >= milieu]
            M = [x['cote_ouv'] * x['p_clo'] - 1 for x in X if x.get('cote_ouv')]
            out[(k, nom)] = {'n': len(X), 'reel': sum(x['gagne'] for x in X) / len(X),
                             'clv_ouv': sum(M) / len(M) if M else None,   # 1006 : prise à l'ouverture contre clôture juste
                             'juste': sum(x['p_clo'] for x in X) / len(X), 'rend': rend(X),
                             'rend_1': rend(A), 'rend_2': rend(B), 'n_1': len(A), 'n_2': len(B)}
    return out


def texte_grille(G, jours, n):
    l = [f"📊 Réussite selon la cote — {jours} derniers jours, {n} matchs reliés à une ligne (PRIVÉ)",
         "Favori de l'algo · cote de clôture · réel contre % juste · rendement 1 u à la clôture [1re moitié / 2e moitié]",
         "Une case n'est intéressante que si les DEUX moitiés sont positives. Rien sous 30 matchs.",
         "CLV ouv. = pris à la cote d'ouverture, contre le % juste de clôture (positif = la cote a bougé vers l'algo)."]
    for lo, hi in GRILLE_COTES:
        k = f"{lo:.2f}-{hi:.2f}" if hi < 100 else f"{lo:.2f}+"
        lignes = []
        for nom in ("toutes",) + tuple(e[0] for e in GRILLE_ECARTS):
            c = G.get((k, nom)) or {}
            if 'reel' not in c:
                continue
            deux = (c['rend_1'] or 0) > 0 and (c['rend_2'] or 0) > 0
            r1 = f"{c['rend_1'] * 100:+.1f}" if c['rend_1'] is not None else "—"
            r2 = f"{c['rend_2'] * 100:+.1f}" if c['rend_2'] is not None else "—"
            clv = f" · CLV ouv. {c['clv_ouv'] * 100:+.1f} %" if c.get('clv_ouv') is not None else ""
            lignes.append(f"  {'⭐ ' if deux else ''}{nom} : {c['n']} · réel {_pc(c['reel'])} / juste {_pc(c['juste'])} · "
                          f"{c['rend'] * 100:+.1f} % [{r1} / {r2}]{clv}")
        if lignes:
            l += ["", f"Cote {k} :"] + lignes
    return l


def _pc(x):
    return f"{100 * x:.1f} %".replace('.', ',')


def texte(L, R, jours):
    t = R['tous']
    if not t:
        return ["Top 30 % — aucun match jugé sur la période."]
    l = [f"🎯 Top 30 % — {jours} derniers jours (PRIVÉ)",
         f"{t['n']} matchs · vainqueurs trouvés {t['gagnes']}/{t['n']} ({_pc(t['gagnes'] / t['n'])}) · % moyen de l'algo {_pc(t['p_algo'])}"]
    if t.get('avec_cote'):
        l += [f"Avec la ligne Pinnacle : {t['avec_cote']} matchs · gagnés {t['gagnes_cote']} ({_pc(t['gagnes_cote'] / t['avec_cote'])})",
              f"% juste moyen à la clôture {_pc(t['p_clo'])} · cote moyenne de clôture {t['cote_moy']:.2f}",
              f"1 unité sur chaque favori à la cote de clôture : rendement {t['rendement'] * 100:+.1f} % (indicatif)", "",
              "Par tranche de cote de clôture :"]
        for k, b in R['tranches'].items():
            if b:
                l.append(f"  {k} : {b['n']} matchs, gagnés {_pc(b['gagnes'] / b['n'])}, juste {_pc(b['p_clo'])}, rendement {b['rendement'] * 100:+.1f} %")
        avec = [x for x in L if x.get('cote_clo')]
        if avec:
            l += ["", f"Algo contre clôture : écart moyen {100 * sum(x['p_algo'] - x['p_clo'] for x in avec) / len(avec):+.1f} pts "
                  "(positif = l'algo plus sûr que la cote)"]
            for k, b in R['ecarts'].items():
                if b:
                    l.append(f"  {k} : {b['n']} matchs · algo {_pc(b['p_algo'])} · cote {_pc(b['p_clo'])} · réel {_pc(b['gagnes'] / b['n'])}")
            S = [x for x in avec if 'p_simu' in x]
            if S:
                l.append(f"  simulation seule : {_pc(sum(x['p_simu'] for x in S) / len(S))} en moyenne sur {len(S)} matchs "
                         f"(cote {_pc(sum(x['p_clo'] for x in S) / len(S))}, réel {_pc(sum(x['gagne'] for x in S) / len(S))})")
    l += ["", "Détail (favori de l'algo · % algo [simulation] · cote ouverture → clôture · % juste clôture · écart · résultat) :"]
    for x in sorted(L, key=lambda x: (x['jour'], x['heure'])):
        c = (f"{x['cote_ouv']:.2f} → {x['cote_clo']:.2f} · juste {_pc(x['p_clo'])} · écart {100 * (x['p_algo'] - x['p_clo']):+.1f}"
             if x.get('cote_clo') else "pas de ligne Pinnacle")
        simu = f" [{_pc(x['p_simu'])}]" if 'p_simu' in x else ""
        l.append(f"{x['jour'][8:10]}/{x['jour'][5:7]} {x['circuit']} · {x['fav']} (c. {x['adv']}) · {_pc(x['p_algo'])}{simu} · {c} · "
                 f"{'✅' if x['gagne'] else '❌'}")
    return l


def envoyer(lignes):
    tok, chat = os.environ.get('TELEGRAM_TOKEN'), os.environ.get('TELEGRAM_CHAT_ID')
    if not tok or not chat:
        return False
    paquets, cur = [], ''
    for x in lignes:
        if len(cur) + len(x) + 1 > 3800:
            paquets.append(cur)
            cur = ''
        cur += x + '\n'
    if cur:
        paquets.append(cur)
    for p in paquets:
        data = urllib.parse.urlencode({'chat_id': chat, 'text': p, 'disable_web_page_preview': 'true'}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, timeout=30).read()
    return True


def main(argv):
    jours, args, i = 30, [], 1
    while i < len(argv):
        if argv[i] == '--jours':
            jours, i = int(argv[i + 1]), i + 2
            continue
        if not argv[i].startswith('--'):
            args.append(argv[i])
        i += 1
    racine = args[0] if args else os.path.join(ICI, '..')
    import elo as E
    import closing_store as CS
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        doc = json.load(f)
    depuis = (dt.date.today() - dt.timedelta(days=jours - 1)).isoformat()
    tous = '--tous' in argv                             # 1003 : la grille sur tous les matchs jugés
    J = matchs_juges(doc, depuis)
    T = J if tous else top(J)
    closing = CS.load_all_or(os.path.join(racine, 'closing_lines.json'), {}, max_age_days=None) or {}
    L = relier(T, closing, E.cle)
    R = resume(L)
    lignes = texte(L, R, jours)
    if tous:
        lignes = texte_grille(grille(L), jours, sum(1 for x in L if x.get('cote_clo')))
    t = R['tous'] or {}
    print(f"{'Tous les matchs' if tous else 'Top 30 %'} : {t.get('n', 0)} matchs, dont {t.get('avec_cote', 0)} reliés à une ligne (détail sur le Telegram privé).")
    if '--telegram' in argv:
        print('envoyé' if envoyer(lignes) else 'Telegram non configuré : rien envoyé')
    elif '--afficher' in argv:
        print('\n'.join(lignes))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
