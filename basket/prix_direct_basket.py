#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/prix_direct_basket.py — paquet 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket »). LE PRIX DE
CHAQUE ÉQUIPE EN DIRECT, pour la carte « Leur passé à ce prix » de la fiche d'un match de basket (accès Plus), la mini
courbe de la liste des matchs (accès Plus) et la courbe offerte à tous sur les matchs offerts du jour. Le pendant de
scripts/prix_direct.py (tennis, paquets 1037, 1041, 1049, 1050), dont il reprend la forme et les fonctions.

Une INFORMATION, jamais un conseil : aucune sélection, aucun rendement. L'algo n'est pas touché (son % ne dépend d'aucun
prix). La source des prix n'est jamais nommée.

RÈGLE ÉCRITE AVANT LE CODE
  - Prix : la collecte privée du coffre (scripts/cotes_basket.py, prive/basket/cotes/AAAA-MM.json) : NBA, EuroLeague,
    EuroCup. SEULEMENT les relevés de la référence (« history ») ; les autres relevés de l'entrée ne sont jamais lus.
    Un relevé compte si ses deux prix sont ceux d'un vainqueur de match (bilan_prix_basket._prix). 0 requête ici.
  - Matchs : ceux du SITE (coffre site/algo/basket.json et site/algo/nba.json, lecture seule) qui commencent dans les
    HORIZON_H heures ou ont commencé depuis moins de GARDE_H heures. La clé est l'identifiant du match du site
    (celui de algo/basket.html : « E2026_150 », « N2026_401… »).
  - RATTACHEMENT PRUDENT relevé ↔ match du site : celui de la carte (basket/bilan_prix_basket.py, code_de : un nom du
    fournisseur désigne une équipe seulement si elle est la seule à lui répondre) ; la même compétition, la même paire
    d'équipes, et des débuts à moins de HEURES_MAX heures (deux soirs de suite ne se confondent pas). Le relevé le plus
    proche en heure ; à égalité, rien. Un relevé et un match ne servent qu'une fois. Sinon : rien pour ce match.
  - Courbe de chaque équipe : les relevés d'AVANT le début seulement, de l'ouverture au dernier (au plus POINTS points,
    le premier et le dernier toujours gardés) — FIGÉE au début du match (rien pendant le match). Il faut au moins
    2 relevés. Dans l'ordre du site : domicile, extérieur (inversés si le fournisseur les donne dans l'autre sens).
  - Même forme que le tennis : {genere_le, matchs: {"<id>": {d, maj, fige, o, j: [{tr, mv, c: [[iso, prix], …]} × 2]}}}
    (tr : tranche du dernier prix ; mv : mouvement depuis l'ouverture, en %) → coffre privé
    prive/site/bilan_cotes/basket_direct.json, que le worker ne sert qu'à l'accès Plus (/bc/basket_direct.json).
  - Fichier PUBLIC, séparé : les seuls matchs OFFERTS du jour (« offert » dans le fichier du site, pas terminés, pas
    commencés depuis plus de OFFERT_GARDE_H heures), sans « tr », sans « mv », sans « o » — aucun autre match →
    prive/site/bilan_cotes/basket_mdj.json, servi à tous (/bc/basket_mdj.json). Aucun match offert avec courbe : un
    fichier dont « matchs » est vide (la courbe de la veille ne reste jamais en ligne).

Les deux fichiers n'entrent JAMAIS dans le dépôt public : envoyés au coffre, ou écrits hors du dépôt (--sortie, --mdj).
Les journaux d'Actions sont publics : ce script ne montre que des nombres (et le workflow le lance sous
scripts/discret.py).

Usage : python basket/prix_direct_basket.py [dossier brut] [--local DOSSIER des relevés] [--site DOSSIER des fichiers
        du site (basket.json, nba.json)] [--sortie FICHIER] [--mdj FICHIER]
"""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, ICI)
import bilan_cotes as BC  # noqa: E402 — mêmes tranches que la carte
import bilan_prix_basket as BP  # noqa: E402 — le rattachement prudent des noms, la validité d'un relevé
import prix_direct as PD  # noqa: E402 — même forme que le tennis (reduire, _iso, ecrire)

PAQUET = 1051
CLE_DIRECT = 'prive/site/bilan_cotes/basket_direct.json'      # accès Plus (/bc/basket_direct.json)
CLE_MDJ = 'prive/site/bilan_cotes/basket_mdj.json'            # pour tous (/bc/basket_mdj.json)
CLES_SITE = ('site/algo/basket.json', 'site/algo/nba.json')   # les matchs du site (lecture seule)
HORIZON_H = 72               # matchs qui commencent dans les 72 h
GARDE_H = 72                 # un match commencé reste 72 h, figé
OFFERT_GARDE_H = 24          # fichier public : un match offert commencé reste 24 h (figé), pas plus
HEURES_MAX = BP.HEURES_MAX   # rattachement : débuts à moins de 18 h
POINTS = PD.POINTS           # au plus 40 points par courbe
UTC = dt.timezone.utc


def matchs_du_site(docs, maintenant):
    """Les matchs du site dans la fenêtre : [{id, comp, debut, dom, ext, offert, fini}] (codes des équipes du site)."""
    bas, haut = maintenant - dt.timedelta(hours=GARDE_H), maintenant + dt.timedelta(hours=HORIZON_H)
    out, vus = [], set()
    for d in docs or []:
        for m in (d.get('matchs') if isinstance(d, dict) else None) or []:
            if not isinstance(m, dict) or not m.get('id') or m.get('comp') not in BP.COMPS.values() or m['id'] in vus:
                continue
            debut = PD._dt(m.get('debut'))
            kd, ke = (m.get('dom') or {}).get('code') if isinstance(m.get('dom'), dict) else None, \
                     (m.get('ext') or {}).get('code') if isinstance(m.get('ext'), dict) else None
            if debut is None or not (bas < debut <= haut) or not kd or not ke or kd == ke:
                continue
            vus.add(m['id'])
            out.append({'id': str(m['id']), 'comp': m['comp'], 'debut': debut, 'dom': str(kd), 'ext': str(ke),
                        'offert': m.get('offert') is True, 'fini': m.get('statut') in ('termine', 'fini')})
    return out


def points(e, maintenant):
    """Les relevés de la référence d'avant le début (et d'avant maintenant) : ([(t, prix home)], [(t, prix away)])."""
    debut = PD._dt(e.get('commence_time'))
    if debut is None:
        return [], []
    lim, vus = min(debut, maintenant), {}
    for p in e.get('history') or []:                           # jamais un autre champ de l'entrée
        t = PD._dt(p.get('t')) if isinstance(p, dict) else None
        px = BP._prix(p) if t else None
        if px and t <= lim:
            vus[t] = px
    L = sorted(vus.items())
    return [(t, px[0]) for t, px in L], [(t, px[1]) for t, px in L]


def rattacher(E, R, S, maintenant):
    """{id du match du site: (entrée du fournisseur, inversé)} — voir la règle. E : [(identifiant, entrée)] (bilan_prix_
    basket.entrees) ; R : les résultats du dépôt (pour les équipes connues de chaque compétition) ; S : matchs_du_site."""
    par_comp, memo = BP._index(R)[1], {}
    bas, haut = maintenant - dt.timedelta(hours=GARDE_H + HEURES_MAX), maintenant + dt.timedelta(hours=HORIZON_H + HEURES_MAX)
    cands = []
    for fid, e in E:
        debut = PD._dt(e.get('commence_time'))
        if debut is None or not (bas < debut <= haut):
            continue
        c = BP.COMPS[e['comp']]
        eq = BP._equipes_autour(par_comp, c, debut, memo)
        kh, ka = BP.code_de(e.get('home'), eq), BP.code_de(e.get('away'), eq)
        if not kh or not ka or kh == ka:
            continue
        for m in S:
            if m['comp'] != c or {m['dom'], m['ext']} != {kh, ka}:
                continue
            ecart = abs((m['debut'] - debut).total_seconds())
            if ecart <= HEURES_MAX * 3600:
                cands.append((ecart, fid, m['id'], e, kh != m['dom']))
    cands.sort(key=lambda x: (x[0], x[1], x[2]))
    egal_f, egal_m = {}, {}
    for ecart, fid, mid, _, _ in cands:
        egal_f[(fid, ecart)] = egal_f.get((fid, ecart), 0) + 1
        egal_m[(mid, ecart)] = egal_m.get((mid, ecart), 0) + 1
    pris_f, pris_m, out = set(), set(), {}
    for ecart, fid, mid, e, inverse in cands:
        if fid in pris_f or mid in pris_m:
            continue
        pris_f.add(fid)
        pris_m.add(mid)
        if egal_f[(fid, ecart)] > 1 or egal_m[(mid, ecart)] > 1:
            continue                                            # deux candidats aussi proches l'un que l'autre : rien
        out[mid] = (e, inverse)
    return out


def entree(pts):
    """Une équipe : tranche du dernier prix, mouvement depuis l'ouverture (en %), courbe réduite."""
    o, d = pts[0][1], pts[-1][1]
    return {'tr': BC.NOMS_TRANCHES[BC.tranche(float(d))], 'mv': round(100 * (d / o - 1), 1),
            'c': [[PD._iso(t), round(c, 2)] for t, c in PD.reduire(pts, POINTS)]}


def construire(docs, R, sites, maintenant):
    """(document Plus, document public, compte) — compte : des nombres seulement."""
    S = matchs_du_site(sites, maintenant)
    E = BP.entrees(docs)
    A = rattacher(E, R, S, maintenant)
    M, pub = {}, {}
    for m in S:
        if m['id'] not in A:
            continue
        e, inverse = A[m['id']]
        h, a = points(e, maintenant)
        if len(h) < 2 or len(a) < 2:
            continue                                            # un seul relevé : pas encore une courbe
        if inverse:
            h, a = a, h
        x = {'d': PD._iso(m['debut']), 'maj': PD._iso(h[-1][0]), 'fige': m['debut'] <= maintenant, 'o': PD._iso(h[0][0]),
             'j': [entree(h), entree(a)]}
        M[m['id']] = x
        if m['offert'] and not m['fini'] and m['debut'] > maintenant - dt.timedelta(hours=OFFERT_GARDE_H):
            pub[m['id']] = {'d': x['d'], 'maj': x['maj'], 'fige': x['fige'], 'j': [{'c': [list(p) for p in j['c']]} for j in x['j']]}
    gen = PD._iso(maintenant)
    compte = {'site': len(S), 'releves': len(E), 'rattaches': len(A), 'courbes': len(M),
              'offerts': sum(1 for m in S if m['offert']), 'offerts_courbe': len(pub)}
    return ({'paquet': PAQUET, 'genere_le': gen, 'matchs': dict(sorted(M.items()))},
            {'genere_le': gen, 'matchs': dict(sorted(pub.items()))}, compte)


def journal(compte):
    """La ligne du journal : des nombres, jamais un nom ni un prix."""
    return (f"prix en direct basket : {compte['site']} match(s) du site dans la fenêtre, {compte['releves']} relevé(s) au coffre, "
            f"{compte['rattaches']} rattaché(s), {compte['courbes']} courbe(s) ; matchs offerts : {compte['offerts']}, "
            f"avec courbe publique : {compte['offerts_courbe']}")


def lire_site(cf):
    docs = []
    for cle in CLES_SITE:
        try:
            d = json.loads(cf.get(cle) or b'{}')
        except (ValueError, TypeError):
            d = {}
        docs.append(d if isinstance(d, dict) else {})
    return docs


def lire_site_local(dossier):
    docs = []
    for cle in CLES_SITE:
        try:
            with open(os.path.join(dossier, os.path.basename(cle)), encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        docs.append(d if isinstance(d, dict) else {})
    return docs


def main(argv=None, maintenant=None, cf=None):
    args = list(sys.argv[1:] if argv is None else argv)

    def option(nom):
        if nom in args:
            i = args.index(nom)
            v = args[i + 1] if i + 1 < len(args) else None
            del args[i:i + 2]
            return v
        return None
    local, site, sortie, mdj = option('--local'), option('--site'), option('--sortie'), option('--mdj')
    brut = args[0] if args else os.path.join(ICI, 'brut')
    maintenant = maintenant or dt.datetime.now(UTC)
    if (not local or not site or not (sortie and mdj)) and cf is None:
        import r2_io
        cf = r2_io.client(quiet=True)
        if cf is None:
            print('::warning::prix en direct basket : coffre R2 indisponible, rien fait')
            return 0
    docs = BP.lire_local(local) if local else BP.lire_coffre(cf)
    sites = lire_site_local(site) if site else lire_site(cf)
    plus, pub, compte = construire(docs, BP.lire_resultats(brut), sites, maintenant)
    for doc, chemin, cle in ((plus, sortie, CLE_DIRECT), (pub, mdj, CLE_MDJ)):
        texte = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
        if chemin:
            with open(chemin, 'w', encoding='utf-8') as f:
                f.write(texte)
        else:
            cf.put(cle, texte.encode('utf-8'), content_type='application/json; charset=utf-8')
    print(journal(compte))
    return 0


if __name__ == '__main__':
    sys.exit(main())
