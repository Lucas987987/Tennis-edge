#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
defaites_favoris.py — pourquoi le favori de l'algo a perdu (30/11/2026, paquet 581, Lucas : « sur le site de l'algo
mais pas en public, l'analyse de la défaite d'un joueur favori. Pourquoi il a perdu. Ça donnera des données
supplémentaires à l'algo pour apprendre »).

Pour chaque match jugé (Tennis_Edge_Lab/live/pronostics_resultats.json) où le joueur que l'algo donnait gagnant
(% affiché > 50) a perdu : les causes MESURÉES, sans interprétation.
  Pendant le match (feuille réelle contre la feuille prévue et sa fourchette 8 sur 10, déjà calculées après le match) :
    abandon            match interrompu (abandon, forfait en cours) : pas une erreur de l'algo ;
    plus_de_points     le favori a gagné au moins autant de points que l'adversaire ;
    tie_breaks         tie-break(s) perdu(s) par le favori ;
    balles_break       le favori a converti ses balles de break bien moins souvent que l'adversaire (20 points d'écart,
                       au moins 3 balles obtenues) ;
    service_favori     statistiques de service du favori SOUS leur fourchette 8 sur 10 (doubles fautes : au-dessus) ;
    adversaire_haut    statistiques de service de l'adversaire AU-DESSUS de leur fourchette 8 sur 10 ;
    (chaque cause est aussi comptée dans les VICTOIRES des favoris : une cause aussi fréquente quand le favori gagne
     n'explique rien.)
    rien_d_anormal     aucune des causes ci-dessus : une défaite dans la part attendue (un favori à 70 % perd 3 fois sur 10).
  Connu avant le match (ce sont ces repères-là qui peuvent un jour servir à l'algo) :
    annonce_serre      favori à moins de 60 % ;
    favori_peu_documente / outsider_peu_documente   moins de 30 matchs connus de l'algo ;
    fiabilite_fragile  fiabilité « fragile » annoncée ;
    simulation_contre  la simulation donnait l'autre joueur gagnant ;
    stats_contre       la version « stats » (l'Elo) donnait l'autre joueur gagnant (30/11/2026, paquet 590 : les deux
                       cas séparés — en direct, presque tout l'écart vient de celui-ci ; piste jugée par le suivi 383) ;
    fatigue            le favori avait joué au moins 60 minutes de plus que l'adversaire les 3 jours d'avant (nos feuilles).

APPRENDRE : pour chaque repère connu avant le match, on compte sur TOUS les favoris (gagnés et perdus) le % annoncé
et le % réellement gagné. Rien n'entre dans le % de l'algo ici : un repère qui s'écarte devient un candidat d'étude,
jugé par la règle habituelle (fixée avant de regarder, au moins 1 000 cas, même sens sur les deux périodes, circuit par
circuit). Les causes se recalculent à tout moment depuis les résultats jugés : aucune donnée à stocker en plus.

PRIVÉ : section interne du site (site_admin.json, administrateur seulement) ; retirée de la copie publique du dépôt.
Aucune cote, aucune donnée de marché.
"""
import collections
import datetime as dt

SEUIL_SERRE = 0.60
PEU_DE_MATCHS = 30
ECART_BREAK = 0.20
MIN_BALLES_BREAK = 3
FATIGUE_MIN = 60
FATIGUE_JOURS = 3
JOURS_LISTE = 30
MAX_LISTE = 200
SERVICE = ('premiere_pct', 'gagnes_1re_pct', 'gagnes_2e_pct', 'jeux_service_gagnes_pct')
AVANT_MATCH = ('annonce_serre', 'favori_peu_documente', 'outsider_peu_documente', 'fiabilite_fragile',
               'simulation_contre', 'stats_contre', 'fatigue')


def _sets(score):
    out = []
    for s in str(score or '').split():
        try:
            a, b = s.split('(')[0].split('-')
            out.append((int(a), int(b)))
        except ValueError:
            continue
    return out


def _jour(debut):
    try:
        return dt.date.fromisoformat(str(debut)[:10])
    except ValueError:
        return None


def minutes_par_joueur(racine, depuis=None):
    """{(jour ISO, clé du joueur): minutes jouées} depuis nos feuilles (durée du match)."""
    try:
        import feuilles as FE
        import elo as E
    except ImportError:
        return {}
    out = collections.Counter()
    for r in FE.lire(racine, depuis):
        if r.get('duree_min') and r.get('jour'):
            for c in ('home', 'away'):
                out[(r['jour'], E.cle((r.get(c) or {}).get('nom')))] += r['duree_min']
    return out


def _minutes_avant(minutes, nom, jour):
    if not minutes or not jour:
        return None
    import elo as E
    k = E.cle(nom)
    return sum(minutes.get(((jour - dt.timedelta(days=i)).isoformat(), k), 0) for i in range(1, FATIGUE_JOURS + 1))


VERSIONS = ('combinaison', 'simulation', 'stats')


def bloc_juge(m):
    """737 (Lucas : « Falei – Burel était à 50-50 mais dans les défaites on voit Falei à 53 % ») : le pronostic jugé est
    le MÊME que celui du bilan public (simulateur/vitrine.py, _juge) — le dernier avant le match, sinon le premier.
    Avant, cette section prenait le premier (« p_affiche ») : deux % différents pour un même match.
    ('dernier'|'premier', p_home) ou (None, p_affiche) pour un vieux résultat sans détail."""
    for bloc in ('dernier', 'premier'):
        b = m.get(bloc) or {}
        for k in VERSIONS:
            v = b.get(k)
            if isinstance(v, dict) and v.get('p_home') is not None and v.get('vainqueur_juste') is not None:
                return bloc, float(v['p_home'])
    return None, m.get('p_affiche')


def favori(m):
    """('home'|'away', p du favori) ou None (pas de %, ou 50 % pile)."""
    p = bloc_juge(m)[1]
    if not isinstance(p, (int, float)) or p == 0.5:
        return None
    return ('home', p) if p > 0.5 else ('away', 1 - p)


def avant_match(m, cote, p_fav, minutes=None):
    """Repères connus avant le match : {code: détail}."""
    autre = 'away' if cote == 'home' else 'home'
    i, j = (0, 1) if cote == 'home' else (1, 0)
    out = {}
    if p_fav < SEUIL_SERRE:
        out['annonce_serre'] = {'p': round(p_fav, 3)}
    mj = m.get('matchs_joues') or []
    if len(mj) == 2:
        if isinstance(mj[i], int) and mj[i] < PEU_DE_MATCHS:
            out['favori_peu_documente'] = {'matchs': mj[i]}
        if isinstance(mj[j], int) and mj[j] < PEU_DE_MATCHS:
            out['outsider_peu_documente'] = {'matchs': mj[j]}
    fi = m.get('fiabilite') or {}
    if fi.get('niveau') == 'fragile':
        out['fiabilite_fragile'] = {'criteres': fi.get('fragile_criteres') or []}
    ps = m.get('p_simulation')                    # % donné AU FAVORI par le modèle qui s'y oppose
    if isinstance(ps, (int, float)) and ps != 0.5 and (ps > 0.5) != (cote == 'home'):
        out['simulation_contre'] = {'favori': round(ps if cote == 'home' else 1 - ps, 3)}
    pst = (((m.get(bloc_juge(m)[0] or 'premier') or {}).get('stats')) or {}).get('p_home')   # 737 : même passage que le %
    if isinstance(pst, (int, float)) and pst != 0.5 and (pst > 0.5) != (cote == 'home'):
        out['stats_contre'] = {'favori': round(pst if cote == 'home' else 1 - pst, 3)}
    jour = _jour(m.get('debut'))
    mf, mo = _minutes_avant(minutes, m.get(cote), jour), _minutes_avant(minutes, m.get(autre), jour)
    if mf is not None and mo is not None and mf - mo >= FATIGUE_MIN:
        out['fatigue'] = {'favori_min': mf, 'adversaire_min': mo}
    return out


def pendant_match(m, cote):
    """Causes mesurées pendant le match (le favori a perdu) : {code: détail}."""
    r = m.get('reel') or {}
    if r.get('interrompu'):
        return {'abandon': {'texte': str(r.get('interrompu'))}}
    i, j = (0, 1) if cote == 'home' else (1, 0)
    side, autre = ('home', 'away') if cote == 'home' else ('away', 'home')
    out = {}
    fe = r.get('feuille') or []
    if len(fe) == 2 and all(isinstance(x, dict) for x in fe):
        F, O = fe[i], fe[j]
        pf, po = F.get('points_gagnes'), O.get('points_gagnes')
        if isinstance(pf, (int, float)) and isinstance(po, (int, float)) and pf >= po:
            out['plus_de_points'] = {'favori': pf, 'adversaire': po}
        bf, bbf, bo, bbo = F.get('breaks'), F.get('balles_break_obtenues'), O.get('breaks'), O.get('balles_break_obtenues')
        if all(isinstance(x, (int, float)) for x in (bf, bbf, bo, bbo)) and bbf >= MIN_BALLES_BREAK and bbo > 0:
            if bf / bbf + ECART_BREAK <= bo / bbo:
                out['balles_break'] = {'favori': [bf, bbf], 'adversaire': [bo, bbo]}
    tb = sum(1 for s in _sets(r.get('score')) if sorted(s) == [6, 7] and s[i] == 6)
    if tb:
        out['tie_breaks'] = {'perdus': tb}
    st = ((m.get('diagnostic') or {}).get('stats')) or {}
    bas, haut = [], []
    for k in SERVICE + ('doubles_fautes', 'aces'):
        f, o = (st.get(k) or {}).get(side) or {}, (st.get(k) or {}).get(autre) or {}
        if f.get('dans') is False and isinstance(f.get('reel'), (int, float)):
            mauvais = f['reel'] > f.get('haut', 1e9) if k == 'doubles_fautes' else f['reel'] < f.get('bas', -1e9)
            if mauvais and k != 'aces':
                bas.append({'stat': k, 'reel': round(f['reel'], 1), 'prevu': f.get('prevu'), 'fourchette': [f.get('bas'), f.get('haut')]})
        if o.get('dans') is False and isinstance(o.get('reel'), (int, float)) and k != 'doubles_fautes':
            if o['reel'] > o.get('haut', 1e9):
                haut.append({'stat': k, 'reel': round(o['reel'], 1), 'prevu': o.get('prevu'), 'fourchette': [o.get('bas'), o.get('haut')]})
    if bas:
        out['service_favori'] = bas
    if haut:
        out['adversaire_haut'] = haut
    if not out:
        out['rien_d_anormal'] = {}
    return out


def analyser(resultats, minutes=None, maintenant=None, jours=JOURS_LISTE):
    """La section interne du site : défaites récentes expliquées + repères d'avant-match sur tous les favoris."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    lim = (maintenant - dt.timedelta(days=jours)).date()
    liste, causes, causes_v = [], collections.Counter(), collections.Counter()
    resume = collections.defaultdict(lambda: {'favoris': 0, 'defaites': 0, 'attendues': 0.0})
    reperes = {c: {'n': 0, 'annonce': 0.0, 'gagnes': 0} for c in AVANT_MATCH + ('aucun',)}
    for m in (resultats or {}).get('matchs') or []:
        r = m.get('reel') or {}
        fv = favori(m)
        if not fv or r.get('gagnant') not in ('home', 'away'):
            continue
        cote, p = fv
        gagne = r['gagnant'] == cote
        av = avant_match(m, cote, p, minutes)
        for c in (list(av) or ['aucun']):
            reperes[c]['n'] += 1
            reperes[c]['annonce'] += p
            reperes[c]['gagnes'] += int(gagne)
        jour = _jour(m.get('debut'))
        if not jour or jour < lim:
            continue
        for k in ('TOUS', m.get('circuit') or '?'):
            resume[k]['favoris'] += 1
            resume[k]['attendues'] += 1 - p
            resume[k]['defaites'] += int(not gagne)
        pm = pendant_match(m, cote)
        if gagne:                       # même mesure sur les victoires : une cause fréquente partout n'explique rien
            causes_v.update([k for k in pm if k != 'rien_d_anormal'] + list(av))
            continue
        causes.update(list(pm) + list(av))
        autre = 'away' if cote == 'home' else 'home'
        liste.append({'uid': m.get('uid'), 'debut': m.get('debut'), 'circuit': m.get('circuit'), 'tournoi': m.get('tournoi'),
                      'surface': m.get('surface'), 'favori': m.get(cote), 'vainqueur': m.get(autre), 'p_favori': round(p, 3),
                      'score': r.get('score'), 'favori_home': cote == 'home', 'pendant': pm, 'avant': av})
    liste.sort(key=lambda x: str(x['debut']), reverse=True)
    rep = {c: {'n': v['n'], 'annonce_pct': round(100 * v['annonce'] / v['n'], 1) if v['n'] else None,
               'gagne_pct': round(100 * v['gagnes'] / v['n'], 1) if v['n'] else None,
               'jugeable': v['n'] >= 1000} for c, v in reperes.items()}
    return {'genere_le': maintenant.isoformat(timespec='seconds'), 'jours': jours,
            'resume': {k: dict(v, attendues=round(v['attendues'], 1)) for k, v in resume.items()},
            'causes': dict(causes.most_common()), 'causes_victoires': dict(causes_v),
            'reperes_avant_match': rep, 'matchs': liste[:MAX_LISTE]}
