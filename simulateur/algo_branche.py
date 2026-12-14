#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
algo_branche.py — paquet 1006 (14/12/2026). L'ALGO BRANCHÉ SUR LA COTE, EN PRIVÉ.

Lucas : « on a peut-être atteint la limite de l'algo indépendant […] le connecter, en tout cas de manière privée, et
voir si on a un vrai gain », puis « connecte-le sur tout notre algo, tout match confondu ».

PRIVÉ DE BOUT EN BOUT. Le site, le journal public et tout ce qui est publié gardent l'algo INDÉPENDANT des cotes : ce
module n'écrit rien dans le dépôt ; le détail part sur le Telegram privé, les coefficients au coffre (R2). Le journal
public du workflow ne reçoit que des nombres de matchs. (Le rapport des désaccords du 28/10 disait « jamais une entrée
du modèle » : c'est Lucas qui lève cette règle, pour ce modèle privé seulement.)

RÈGLE (écrite AVANT tout calcul ; appliquée telle quelle, jugée une seule fois au gel, puis suivie à part) :
 1. Données : TOUS les matchs jugés du tableau des scores (Tennis_Edge_Lab/live/pronostics_resultats.json), pas l'ITF,
    pas les matchs interrompus, doublons retirés (top30_cotes), reliés à la ligne Pinnacle du même match avec un
    relevé d'OUVERTURE et un relevé de CLÔTURE avant le début. Le prix « disponible » est l'ouverture (connue avant).
 2. Modèle branché : p = σ(a · logit(p_algo) + b · logit(p_ouverture)), sans constante (domicile et extérieur n'ont pas
    de sens au tennis), p bornés à [1 %, 99 %]. a et b appris par vraisemblance maximale.
 3. HORS ÉCHANTILLON, jour par jour : le % branché d'un jour n'est calculé qu'avec a et b appris sur les matchs des
    jours d'AVANT (au moins N_APPRENTISSAGE matchs, sinon le jour n'est pas noté).
 4. Sélection branchée : le joueur dont le % branché dépasse le % juste d'ouverture de SEUIL_SELECTION (3 pts) ou plus,
    cote d'ouverture de ce joueur ≤ COTE_MAX (3.00). Un match au plus.
 5. Juge (la CLV est la seule validation ; rien avant 30) :
      a. précision : log loss du branché < log loss de l'ouverture seule, sur les mêmes matchs hors échantillon ;
      b. gain : CLV moyenne de la sélection (cote d'ouverture × % juste de clôture − 1) > 0 sur N_MIN (30) matchs ou
         plus, ET positive sur chacune des deux moitiés (dates) de la sélection.
    « Gain réel » seulement si a ET b. Sinon « pas de gain ». Moins de 30 : « rien n'est conclu ».
 6. Gel : GEL (15/12/2026). Les matchs à partir du gel sont aussi montrés À PART (« jamais vus au gel ») : c'est le
    vrai suivi en avant, qui jugera le modèle.
 7. Désaccords forts (descriptif, pas une règle) : |algo − ouverture| ≥ SEUIL_DESACCORD (15 pts). Réussite, % moyens,
    et part des cas où la cote a bougé vers l'algo entre l'ouverture et la clôture.

EN DIRECT (--direct tennis, lancé par « Courbes live + alertes forward », qui a les prix frais) : pour les pronostics
à venir (algo/donnees.json), le prix juste Pinnacle du moment ; alerte privée une seule fois par match
  - « désaccord fort » : |algo − Pinnacle| ≥ 15 pts (il manque peut-être une info à l'algo : blessure, forme, homonyme) ;
  - « branché » : si des coefficients sont au coffre, le joueur dont le % branché dépasse Pinnacle de 3 pts ou plus.
    EN TEST : rien n'est validé tant que l'étude n'a pas dit « gain réel ». Aucun conseil de pari.

    python simulateur/algo_branche.py [racine] [--jours 180] [--telegram] [--coffre] [--afficher]
    python simulateur/algo_branche.py --direct tennis [--telegram] [--local DOSSIER]
"""
import datetime as dt
import json
import math
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.join(ICI, '..')
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
import top30_cotes as T  # noqa: E402

PAQUET = 1006
GEL = '2026-12-15'
N_APPRENTISSAGE = 200
SEUIL_SELECTION = 0.03
COTE_MAX = 3.00
N_MIN = 30
SEUIL_DESACCORD = 0.15
CLE_COEFS = 'prive/branche/coefs.json'
CLE_ENVOYES = 'prive/branche/envoyes.json'
FENETRE_H = 36


def _borne(p):
    return min(0.99, max(0.01, float(p)))


def logit(p):
    p = _borne(p)
    return math.log(p / (1 - p))


def sig(z):
    if z >= 0:
        return 1 / (1 + math.exp(-z))
    e = math.exp(z)
    return e / (1 + e)


def apprendre(X, iters=25, ridge=1e-6):
    """(a, b) par Newton sur [(u = logit algo, v = logit ouverture, y)] ; sans constante."""
    a, b = 0.0, 1.0
    for _ in range(iters):
        ga = gb = 0.0
        haa, hab, hbb = ridge, 0.0, ridge
        for u, v, y in X:
            p = sig(a * u + b * v)
            w = p * (1 - p)
            ga += (y - p) * u
            gb += (y - p) * v
            haa += w * u * u
            hab += w * u * v
            hbb += w * v * v
        det = haa * hbb - hab * hab
        if det <= 0:
            break
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        a, b = a + da, b + db
        if abs(da) + abs(db) < 1e-9:
            break
    return a, b


def predire(coefs, p_algo, p_ref):
    a, b = coefs
    return sig(a * logit(p_algo) + b * logit(p_ref))


def utilisables(L):
    """Les lignes de top30_cotes.relier avec ouverture ET clôture (favori de l'algo orienté)."""
    return sorted([x for x in L if x.get('cote_ouv') and x.get('cote_clo') and x.get('p_ouv') is not None
                   and x.get('p_clo') is not None], key=lambda x: (x['jour'], x.get('heure') or ''))


def hors_echantillon(L):
    """Règle 3 : chaque ligne reçoit 'p_br' calculé avec a, b appris sur les jours d'avant."""
    jours = sorted({x['jour'] for x in L})
    out = []
    for j in jours:
        avant = [(logit(x['p_algo']), logit(x['p_ouv']), 1 if x['gagne'] else 0) for x in L if x['jour'] < j]
        if len(avant) < N_APPRENTISSAGE:
            continue
        c = apprendre(avant)
        for x in L:
            if x['jour'] == j:
                y = dict(x)
                y['p_br'] = predire(c, x['p_algo'], x['p_ouv'])
                out.append(y)
    return out


def selection(x):
    """Règle 4 : (côté 'fav' | 'adv', p branché du côté, p ouverture, p clôture, cote ouverture, gagné) ou None."""
    if 'p_br' not in x:
        return None
    if x['p_br'] - x['p_ouv'] >= SEUIL_SELECTION and x['cote_ouv'] <= COTE_MAX:
        return ('fav', x['p_br'], x['p_ouv'], x['p_clo'], x['cote_ouv'], x['gagne'])
    if (1 - x['p_br']) - (1 - x['p_ouv']) >= SEUIL_SELECTION and x.get('cote_ouv_adv') and x['cote_ouv_adv'] <= COTE_MAX:
        return ('adv', 1 - x['p_br'], 1 - x['p_ouv'], 1 - x['p_clo'], x['cote_ouv_adv'], not x['gagne'])
    return None


def _ll(P):
    return -sum(math.log(_borne(p)) if y else math.log(1 - _borne(p)) for p, y in P) / len(P) if P else None


def bloc_selection(S):
    if not S:
        return {'n': 0}
    S = sorted(S, key=lambda s: s['jour'])
    clv = lambda X: sum(s['cote'] * s['p_clo'] - 1 for s in X) / len(X) if X else None  # noqa: E731
    A, B = S[:len(S) // 2], S[len(S) // 2:]
    return {'n': len(S), 'reel': sum(s['gagne'] for s in S) / len(S), 'p_br': sum(s['p_br'] for s in S) / len(S),
            'p_ouv': sum(s['p_ouv'] for s in S) / len(S), 'p_clo': sum(s['p_clo'] for s in S) / len(S),
            'cote': sum(s['cote'] for s in S) / len(S), 'clv': clv(S), 'clv_1': clv(A), 'clv_2': clv(B),
            'vers_algo': sum(1 for s in S if s['p_clo'] > s['p_ouv']) / len(S)}


def etude(L):
    U = utilisables(L)
    H = hors_echantillon(U)
    out = {'paquet': PAQUET, 'matchs_relies': len(U), 'hors_echantillon': len(H)}
    if len(U) >= N_APPRENTISSAGE:
        a, b = apprendre([(logit(x['p_algo']), logit(x['p_ouv']), 1 if x['gagne'] else 0) for x in U])
        out['coefs'] = {'a': round(a, 4), 'b': round(b, 4), 'n': len(U)}
    if H:
        out['logloss'] = {k: _ll([(x[c], x['gagne']) for x in H]) for k, c in
                          (('algo', 'p_algo'), ('ouverture', 'p_ouv'), ('branche', 'p_br'), ('cloture', 'p_clo'))}
    S = []
    for x in H:
        s = selection(x)
        if s:
            S.append({'jour': x['jour'], 'cote_fav': s[0] == 'fav', 'p_br': s[1], 'p_ouv': s[2], 'p_clo': s[3],
                      'cote': s[4], 'gagne': s[5]})
    out['selection'] = bloc_selection(S)
    out['depuis_gel'] = bloc_selection([s for s in S if s['jour'] >= GEL])
    D = [x for x in U if abs(x['p_algo'] - x['p_ouv']) >= SEUIL_DESACCORD]
    if D:
        out['desaccords'] = {'n': len(D), 'algo': sum(x['p_algo'] for x in D) / len(D),
                             'ouv': sum(x['p_ouv'] for x in D) / len(D), 'clo': sum(x['p_clo'] for x in D) / len(D),
                             'reel': sum(x['gagne'] for x in D) / len(D),
                             'vers_algo': sum(1 for x in D if (x['p_clo'] - x['p_ouv']) * (x['p_algo'] - x['p_ouv']) > 0) / len(D)}
    out['verdict'] = verdict(out)
    return out


def verdict(R):
    s, ll = R.get('selection') or {}, R.get('logloss') or {}
    if s.get('n', 0) < N_MIN or not ll:
        return "rien n'est conclu (moins de 30 matchs sélectionnés hors échantillon)"
    precis = ll['branche'] < ll['ouverture']
    gain = s['clv'] > 0 and s['clv_1'] > 0 and s['clv_2'] > 0
    if precis and gain:
        return "gain réel : plus précis que l'ouverture, CLV positive sur les deux moitiés (à confirmer depuis le gel)"
    raisons = ([] if precis else ["pas plus précis que l'ouverture"]) + ([] if gain else ["CLV pas positive sur les deux moitiés"])
    return "pas de gain : " + ", ".join(raisons)


def _pc(x):
    return f"{100 * x:.1f} %".replace('.', ',')


def _ligne_sel(nom, s):
    if not s.get('n'):
        return [f"{nom} : aucun match"]
    return [f"{nom} : {s['n']} matchs · branché {_pc(s['p_br'])} · ouverture {_pc(s['p_ouv'])} · clôture {_pc(s['p_clo'])} · "
            f"réel {_pc(s['reel'])} · cote moy. {s['cote']:.2f}",
            f"  CLV {s['clv'] * 100:+.1f} % [1re moitié {s['clv_1'] * 100:+.1f} / 2e {s['clv_2'] * 100:+.1f}]"
            if s.get('clv_1') is not None and s.get('clv_2') is not None else f"  CLV {s['clv'] * 100:+.1f} %",
            f"  la cote a bougé vers le branché : {_pc(s['vers_algo'])}"]


def texte(R, jours):
    l = [f"🔌 Algo branché sur la cote — {jours} derniers jours, tous les matchs (PRIVÉ, paquet {PAQUET})",
         f"{R['matchs_relies']} matchs avec ouverture et clôture · {R['hors_echantillon']} notés hors échantillon"]
    c = R.get('coefs')
    if c:
        l.append(f"Poids appris sur tout : algo {c['a']:.2f} · ouverture {c['b']:.2f} (0 pour l'algo = il n'apporte rien à la cote)")
    ll = R.get('logloss')
    if ll:
        l.append("Log loss (plus bas = mieux) : " + " · ".join(f"{k} {v:.4f}" for k, v in ll.items()))
    l += [""] + _ligne_sel("Sélection branchée (+3 pts sur l'ouverture)", R['selection'])
    l += _ligne_sel(f"Depuis le gel ({GEL[8:10]}/{GEL[5:7]}, jamais vus)", R['depuis_gel'])
    d = R.get('desaccords')
    if d:
        l += ["", f"Désaccords forts (algo à 15 pts ou + de l'ouverture) : {d['n']} matchs · algo {_pc(d['algo'])} · "
              f"ouverture {_pc(d['ouv'])} · clôture {_pc(d['clo'])} · réel {_pc(d['reel'])}",
              f"  la cote a bougé vers l'algo : {_pc(d['vers_algo'])}"]
    l += ["", f"Verdict : {R['verdict']}", "Rien n'est un conseil de pari ; la CLV est la seule validation."]
    return l


# ───────────────────────────────────────────── en direct ─────────────────────────────────────────────
def _norm(s):
    import unicodedata
    import re
    s = unicodedata.normalize('NFD', T.translit(s).lower().strip())
    return re.sub(r'[^a-z0-9]+', '_', ''.join(c for c in s if not unicodedata.combining(c))).strip('_')


def _utc(s):
    try:
        d = dt.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    except (ValueError, TypeError):
        return None
    return d.astimezone(dt.timezone.utc).replace(tzinfo=None) if d.tzinfo else d


def alertes(doc, M, maintenant, coefs, pinnacle_a, deja=()):
    """Les alertes du moment : [{uid, type, fav, adv, p_algo, p_pin, (p_br), cote, debut}] pour les pronostics à venir
    dans les FENETRE_H heures (pas l'ITF) qui ont un prix Pinnacle frais. `pinnacle_a(m, t)` : celui du radar 984."""
    idx = {}
    for m in (M or {}).values():
        if m.get('sport', 'tennis') == 'tennis' and 'draw' not in m['noms']:
            idx.setdefault(frozenset((_norm(m['noms'].get('home')), _norm(m['noms'].get('away')))), []).append(m)
    out = []
    for x in (doc or {}).get('matchs') or []:
        p, uid = x.get('p_home'), x.get('uid')
        if not uid or not isinstance(p, (int, float)) or x.get('circuit') == 'ITF' or p == 0.5:
            continue
        debut = _utc(x.get('debut_utc') or x.get('debut'))
        if debut is None or not (maintenant < debut <= maintenant + dt.timedelta(hours=FENETRE_H)):
            continue
        h, a = _norm(x.get('home')), _norm(x.get('away'))
        cands = [m for m in idx.get(frozenset((h, a)), []) if abs((m['debut'] - debut).total_seconds()) <= 36 * 3600]
        if len(cands) != 1:
            continue                                           # aucun ou deux matchs possibles : on ne devine pas
        m = cands[0]
        pin = pinnacle_a(m, maintenant)
        if not pin or 'home' not in pin or 'away' not in pin:
            continue
        droit = _norm(m['noms'].get('home')) == h
        fav_home = p > 0.5
        cote_fav = 'home' if fav_home == droit else 'away'
        cote_adv = 'away' if cote_fav == 'home' else 'home'
        p_algo, p_pin = max(p, 1 - p), pin[cote_fav][2]
        base = {'uid': uid, 'fav': x['home'] if fav_home else x['away'], 'adv': x['away'] if fav_home else x['home'],
                'p_algo': p_algo, 'p_pin': p_pin, 'cote_fav': pin[cote_fav][1], 'cote_adv': pin[cote_adv][1],
                'debut': debut.isoformat(timespec='minutes'), 'circuit': x.get('circuit'), 'tournoi': x.get('tournoi')}
        if abs(p_algo - p_pin) >= SEUIL_DESACCORD and (uid, 'desaccord') not in deja:
            out.append(dict(base, type='desaccord'))
        if coefs and (uid, 'branche') not in deja:
            pb = predire(coefs, p_algo, p_pin)
            if pb - p_pin >= SEUIL_SELECTION and pin[cote_fav][1] <= COTE_MAX:
                out.append(dict(base, type='branche', p_br=pb, joueur=base['fav'], cote=pin[cote_fav][1]))
            elif (1 - pb) - (1 - p_pin) >= SEUIL_SELECTION and pin[cote_adv][1] <= COTE_MAX:
                out.append(dict(base, type='branche', p_br=1 - pb, joueur=base['adv'], cote=pin[cote_adv][1]))
    return out


def texte_alertes(A):
    l = []
    for x in A:
        h = x['debut'][11:16]
        if x['type'] == 'desaccord':
            l.append(f"⚠️ Désaccord fort · {x['circuit']} {h} UTC · {x['fav']} (c. {x['adv']}) : algo {_pc(x['p_algo'])}, "
                     f"Pinnacle {_pc(x['p_pin'])} ({x['cote_fav']:.2f}) — il manque peut-être une info à l'algo")
        else:
            l.append(f"🔌 Branché (EN TEST) · {x['circuit']} {h} UTC · {x['joueur']} : branché {_pc(x['p_br'])}, "
                     f"Pinnacle {x['cote']:.2f} — non validé, aucun conseil")
    return (["Algo branché — en direct (PRIVÉ)"] + l) if l else []


def _coffre(argv):
    if '--local' in argv:
        import radar_valeur as RV
        return RV.Dossier(argv[argv.index('--local') + 1])
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def _lire(cf, cle):
    try:
        b = cf.get(cle) if cf is not None else None
        return json.loads(b) if b else None
    except (ValueError, TypeError):
        return None


def direct(argv):
    import radar_valeur as RV
    cf = _coffre(argv)
    if cf is None:
        print('branché : coffre indisponible, rien fait')
        return 0
    chemin = os.environ.get('CURVES', 'book_curves_live.jsonl')
    if not os.path.exists(chemin):
        print('branché : courbes en direct absentes, rien fait')
        return 0
    try:
        with open(os.path.join(RACINE, 'algo', 'donnees.json'), encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError):
        print('branché : pronostics du jour absents, rien fait')
        return 0
    with open(chemin, encoding='utf-8') as f:
        M = RV.matchs_tennis(RV.utiles(f))
    maintenant = _utc(os.environ.get('BRANCHE_MAINTENANT')) or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    c = _lire(cf, CLE_COEFS) or {}
    coefs = (c['a'], c['b']) if isinstance(c.get('a'), (int, float)) and isinstance(c.get('b'), (int, float)) else None
    env = _lire(cf, CLE_ENVOYES) or {}
    limite = (maintenant - dt.timedelta(days=7)).isoformat()
    env = {k: v for k, v in env.items() if str(v) >= limite}
    deja = {tuple(k.split('|', 1)) for k in env}
    A = alertes(doc, M, maintenant, coefs, RV.pinnacle_a, deja)
    for x in A:
        env[f"{x['uid']}|{x['type']}"] = x['debut']
    if A:
        cf.put(CLE_ENVOYES, json.dumps(env, ensure_ascii=False).encode())
        if '--telegram' in argv:
            T.envoyer(texte_alertes(A))
    print(f"branché : {len(M)} matchs lus, {sum(x['type'] == 'desaccord' for x in A)} désaccord(s) fort(s), "
          f"{sum(x['type'] == 'branche' for x in A)} sélection(s) en test, coefficients {'oui' if coefs else 'non'}")
    return 0


def main(argv):
    if '--direct' in argv:
        return direct(argv)
    jours, args, i = 180, [], 1
    while i < len(argv):
        if argv[i] in ('--jours', '--local'):
            if argv[i] == '--jours':
                jours = int(argv[i + 1])
            i += 2
            continue
        if not argv[i].startswith('--'):
            args.append(argv[i])
        i += 1
    racine = args[0] if args else RACINE
    import elo as E
    import closing_store as CS
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        doc = json.load(f)
    depuis = (dt.date.today() - dt.timedelta(days=jours - 1)).isoformat()
    closing = CS.load_all_or(os.path.join(racine, 'closing_lines.json'), {}, max_age_days=None) or {}
    L = T.relier(T.matchs_juges(doc, depuis), closing, E.cle)
    R = etude(L)
    print(f"branché : {R['matchs_relies']} matchs reliés, {R['hors_echantillon']} hors échantillon, "
          f"{R['selection'].get('n', 0)} sélectionnés (détail sur le Telegram privé)")
    if '--coffre' in argv and R.get('coefs'):
        cf = _coffre(argv)
        if cf is not None:
            cf.put(CLE_COEFS, json.dumps(dict(R['coefs'], maj=dt.date.today().isoformat(), paquet=PAQUET)).encode())
            print('coefficients rangés au coffre')
    lignes = texte(R, jours)
    if '--telegram' in argv:
        print('envoyé' if T.envoyer(lignes) else 'Telegram non configuré : rien envoyé')
    elif '--afficher' in argv:
        print('\n'.join(lignes))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
