#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/nba/fatigue_nba.py — 1053 (16/12/2026, Lucas : « badges de fatigue NBA »). LES BADGES DE CALENDRIER de chaque
équipe d'un match NBA : des FAITS de calendrier, jamais un conseil, sans effet sur le % de l'algo.

Pour chaque match du document NBA publié (basket/nba/previsions_nba.py), et pour chaque équipe :
  - b2b             : l'équipe a joué LA VEILLE (« 2e soir de suite ») ;
  - b2b_algo        : (seulement si b2b) le match de la veille est déjà joué ET l'algo NBA lit « match la veille »
                      (colonnes veille_dom / veille_ext de modele_nba.REGLAGES) : le % en tient déjà compte. Tant que le
                      match de la veille n'est pas joué, le modèle ne le connaît pas encore (modele_nba._repos ne voit
                      que les matchs appris) : faux ;
  - trois_en_quatre : c'est son 3e match en 4 soirs (au moins 2 matchs dans les 3 jours d'avant ; même règle que
                      modele_nba._repos, qui ne sert pas au % : « repos et voyages » n'a pas passé l'étude 797) ;
  - repos           : jours SANS match depuis son match précédent de la même saison (0 = la veille) ; None si c'est
                      son premier match de la saison ou si un jour de l'intervalle n'est pas couvert par les données ;
  - tournee         : nombre de matchs d'affilée hors de chez elle, celui-ci compris (0 à domicile) ; un match sur
                      terrain neutre compte « hors de chez elle » pour les deux équipes quand on le sait (ESPN), sinon
                      l'équipe « à domicile » est comptée chez elle (on ne peut que sous-compter) ; None si un jour
                      de la tournée n'est pas couvert par les données.
Jours : le JOUR DE NEW YORK du début (le même que celui du modèle, etude_nba.charger / fantome_nba.preparer_a_venir) :
un match de Los Angeles à 19 h 30 (3 h 30 UTC le lendemain) reste le soir même ; jour_du() accepte un autre fuseau.

Calendrier complet de la saison : les matchs joués (etude_nba.charger), le calendrier de la collecte (brut/
calendrier.json : de la veille à la fin de la saison régulière ; les reportés/annulés, « post » sans être finis, sont
écartés) et les matchs à venir (brut/a_venir.json). Les matchs des étoiles ne comptent pas. Un jour n'est « couvert »
que si l'une des sources donne TOUS ses matchs : les jours joués jusqu'au dernier jour des matchs chargés, les jours
du calendrier, les jours APRÈS aujourd'hui de a_venir.json (qui ne garde que les matchs pas encore commencés). Un badge
n'est jamais déduit d'un trou : rien plutôt que faux.

EuroLeague / EuroCup : pas de badges — les clubs jouent aussi leur championnat national, absent des données (un
« 3 jours de repos » y serait souvent faux).
"""
import datetime as dt

PAQUET = 1053
TYPES_COMPTES = ('reguliere', 'play_in', 'finales')


def jour_du(debut_iso, fuseau='America/New_York'):
    """« 2026-12-12T03:30Z » → date du match dans ce fuseau (New York par défaut) ; None si illisible."""
    try:
        t = dt.datetime.fromisoformat(str(debut_iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo(fuseau)).date()
    except Exception:  # noqa: BLE001 — sans base de fuseaux : New York par la règle américaine (etude_nba.new_york)
        if fuseau != 'America/New_York':
            return None
        import etude_nba as E
        return E.new_york(t.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')).date()


def _par_equipe(matchs):
    """[{id, jour (date), dom, ext, neutre?}] → {code: [(jour, id, chez_elle ?)], triés par jour}."""
    P = {}
    for m in matchs:
        for camp in ('dom', 'ext'):
            chez = camp == 'dom' and m.get('neutre') is not True
            P.setdefault(m[camp], []).append((m['jour'], str(m['id']), chez))
    for L in P.values():
        L.sort()
    return P


def badges(matchs, couverts=None, joues=(), algo_veille=True):
    """matchs : la saison d'une ligue, [{id, jour (date), dom, ext, neutre?}] (un id par match) ; couverts : ensemble
    des jours (dates) dont on connaît tous les matchs (None : tous) ; joues : ids des matchs déjà appris par le modèle ;
    algo_veille : le % lit-il « match la veille » ? → {id: {'dom': {…}, 'ext': {…}}} (voir le docstring du module)."""
    joues = {str(x) for x in joues}
    vu = lambda j: couverts is None or j in couverts   # noqa: E731
    P = _par_equipe(matchs)
    out = {}
    for m in matchs:
        r = {}
        for camp in ('dom', 'ext'):
            L = P[m[camp]]
            k = next(i for i, x in enumerate(L) if x[1] == str(m['id']))
            j = m['jour']
            avant = [x for x in L[:k] if x[0] < j]
            prec = avant[-1] if avant else None
            b2b = bool(prec and (j - prec[0]).days == 1)
            e = {'b2b': b2b,
                 'trois_en_quatre': sum(1 for x in avant[-2:] if 1 <= (j - x[0]).days <= 3) >= 2,
                 'repos': None, 'tournee': None}
            if b2b:
                e['b2b_algo'] = bool(algo_veille and prec[1] in joues)
            if prec and all(vu(prec[0] + dt.timedelta(days=d)) for d in range(1, (j - prec[0]).days)):
                e['repos'] = (j - prec[0]).days - 1
            if L[k][2]:
                e['tournee'] = 0
            else:
                n, depuis = 1, None                      # depuis : jour du dernier match chez elle (None : aucun)
                for x in reversed(avant):
                    if x[2]:
                        depuis = x[0]
                        break
                    n += 1
                d0 = depuis + dt.timedelta(days=1) if depuis else (avant[0][0] if avant else j)
                if all(vu(d0 + dt.timedelta(days=d)) for d in range((j - d0).days)):
                    e['tournee'] = n
            r[camp] = e
        out[str(m['id'])] = r
    return out


def calendrier_saison(M, calendrier, saison_cal, a_venir, saison, aujourd_hui):
    """La saison `saison` réunie (ids uniques) : (matchs [{id, jour, dom, ext, neutre?}], jours couverts, ids joués).
    M : matchs préparés (etude_nba.charger) ; calendrier : liste de brut/calendrier.json (saison_cal) ; a_venir : liste
    de brut/a_venir.json ; aujourd_hui : jour de New York (date)."""
    import etude_nba as E
    T, neutres, couverts = {}, set(), set()
    joues = set()
    jours_m = []
    for m in M:
        if m.get('saison') != saison:
            continue
        j = dt.date.fromisoformat(m['jour'])
        T[str(m['id'])] = {'id': str(m['id']), 'jour': j, 'dom': m['dom'], 'ext': m['ext']}
        joues.add(str(m['id']))
        jours_m.append(j)
        if m.get('neutre') is True:
            neutres.add(str(m['id']))
    if jours_m:
        d = min(jours_m)
        while d <= max(jours_m):
            couverts.add(d)
            d += dt.timedelta(days=1)

    def ajouter(c):
        mid = str(c.get('id') or '')
        if (not mid or c.get('etoiles') or c.get('dom') not in E.FRANCHISES or c.get('ext') not in E.FRANCHISES
                or c['dom'] == c['ext'] or c.get('type', 'reguliere') not in TYPES_COMPTES):
            return
        if c.get('etat') == 'post' and not c.get('fini'):
            return                                     # reporté ou annulé
        if c.get('neutre') is True:
            neutres.add(mid)
        if mid in T:
            return
        j = jour_du(c.get('date'))
        if j is not None:
            T[mid] = {'id': mid, 'jour': j, 'dom': c['dom'], 'ext': c['ext']}

    if saison_cal == saison:
        for c in calendrier or []:
            if isinstance(c, dict):
                ajouter(c)
    for c in a_venir or []:
        if isinstance(c, dict) and str(c.get('saison')) == str(saison):
            ajouter(c)
    return T, neutres, couverts, joues


def couverture(couverts, jours_calendrier, a_venir_au, aujourd_hui):
    """Ajoute aux jours couverts ceux du calendrier et ceux de a_venir.json APRÈS aujourd'hui (jusqu'à « au »)."""
    out = set(couverts)
    for k in jours_calendrier or ():
        try:
            out.add(dt.date.fromisoformat(str(k)))
        except ValueError:
            pass
    try:
        au = dt.date.fromisoformat(str(a_venir_au))
    except (TypeError, ValueError):
        au = None
    d = aujourd_hui + dt.timedelta(days=1)
    while au is not None and d <= au:
        out.add(d)
        d += dt.timedelta(days=1)
    return out


def algo_lit_la_veille():
    """Le % NBA publié (vivant, et vivant + absences) lit-il « match la veille » ? Lu dans les réglages du modèle."""
    import modele_nba as V
    return all('veille_dom' in ((R.get('etage1') or {}).get('colonnes') or ()) and 'veille_ext' in R['etage1']['colonnes']
               for R in (V.REGLAGES, V.REGLAGES_AVEC_ABSENCES))


def enrichir(doc, M, calendrier, saison_cal, jours_cal, a_venir_doc, maintenant, comp='N'):
    """Pose m['fatigue'] = {'dom': {…}, 'ext': {…}} sur chaque match `comp` du document (à venir, en cours, joués).
    → nombre de matchs marqués. Jamais bloquant pour l'appelant (qui l'enveloppe)."""
    import etude_nba as E
    saison = doc.get('saison')
    if saison is None:
        return 0
    auj = E.new_york(maintenant.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')).date()
    a_venir = (a_venir_doc or {}).get('matchs') or []
    T, neutres, couverts, joues = calendrier_saison(M, calendrier, saison_cal, a_venir, saison, auj)
    couverts = couverture(couverts, jours_cal if saison_cal == saison else (), (a_venir_doc or {}).get('au'), auj)
    for mid in neutres:
        if mid in T:
            T[mid]['neutre'] = True
    B = badges(list(T.values()), couverts, joues, algo_lit_la_veille())
    n = 0
    prefixe = f'{comp}{saison}_'
    for m in doc.get('matchs') or []:
        mid = str(m.get('id') or '')
        if m.get('comp') != comp or not mid.startswith(prefixe):
            continue
        b = B.get(mid[len(prefixe):])
        if b:
            m['fatigue'] = b
            n += 1
    return n
