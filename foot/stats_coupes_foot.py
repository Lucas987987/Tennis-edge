#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/stats_coupes_foot.py — paquet 987 : les statistiques DESCRIPTIVES d'un match de Coupe d'Europe (demande de
Lucas du 14/12/2026 : « Toutes les statistiques possibles et inimaginables »).

Des FAITS, sans prétention prédictive : rien ici n'entre dans un % de l'algo, rien n'est jugé. Tout est compté sur les
matchs joués AVANT le jour du match décrit (un match terminé garde la photo d'avant son coup d'envoi, plus ses propres
statistiques de match quand ESPN les donne). Aucune cote n'est lue. Fonctions pures : le module ne lit ni n'écrit
aucun fichier.

Pour chaque équipe :
  champ       son championnat (code, nom), le niveau appris par le modèle de coupe (décalage attaque + défense, rang
              parmi les championnats suivis) ; « non suivi » pour une équipe sans championnat connu ;
  forme       ses 5 derniers matchs, championnat et coupes confondus (date, compétition, lieu, adversaire, score, V/N/D) ;
  saison      buts marqués / encaissés par match en championnat cette saison, au total, à domicile, à l'extérieur ;
  classement  son rang en championnat (points, différence de buts, buts marqués), quand les résultats sont connus ;
  moyennes    corners et cartons jaunes par match en championnat (pour / contre), quand football-data les donne ;
  parcours    ses matchs dans CETTE coupe cette saison, avec le bilan ;
  europe      son bilan européen depuis 2011 (les trois coupes) : matchs, victoires, nuls, défaites, buts.
Pour le match : face (les confrontations passées des deux équipes en coupe), aller (le score du match aller d'un
match retour), match (mi-temps, tirs, possession, corners, cartons du match terminé, d'après ESPN).

Versions (cohérent avec les % : Plus = tout ; compte gratuit = une partie ; sans compte = la forme seulement ; un
match offert est entier pour tous) : version(stats, acces).
"""
from __future__ import annotations

import datetime as dt

import coupes_foot as CF

FORME_N = 5
PARCOURS_MAX, FACE_MAX = 14, 8
MOYENNES_MIN = 5
DEPUIS = 2011
INCONNU = "INC"
CLES_COMPTE = ("forme", "parcours", "europe", "champ")
CLES_LIBRE = ("forme",)


def _r(x: float, n: int = 2) -> float:
    return round(float(x) + 1e-9, n)


def _vnd(gf: int, ga: int) -> str:
    return "V" if gf > ga else ("N" if gf == ga else "D")


def _bilan(ms: list) -> dict:
    """ms = [(buts pour, buts contre)] → {"n", "v", "nuls", "d", "bp", "bc"}."""
    return {"n": len(ms), "v": sum(1 for a, b in ms if a > b), "nuls": sum(1 for a, b in ms if a == b),
            "d": sum(1 for a, b in ms if a < b), "bp": int(sum(a for a, _ in ms)), "bc": int(sum(b for _, b in ms))}


def _par_match(ms: list) -> dict | None:
    if not ms:
        return None
    return {"n": len(ms), "bp": _r(sum(a for a, _ in ms) / len(ms)), "bc": _r(sum(b for _, b in ms) / len(ms))}


class Contexte:
    """Tout ce qu'il faut pour décrire des matchs de coupe : construit une fois par passage.

    docs = {championnat: document de collecte_foot ({"saisons": {saison: [lignes]}})} ; noms = table des noms ESPN →
    football-data (identité pour les championnats lus sur ESPN) ; doc_coupes = foot/brut/coupes.json.gz ; details =
    {identifiant ESPN: {"mt", "st", "fin", "tab"}} ; decalages = niveaux appris par le modèle de coupe publié ;
    noms_champ = {code: nom du championnat} ; coupes = {code: nom} ; ete = championnats joués sur l'année civile."""

    def __init__(self, docs: dict, noms: dict, doc_coupes: dict, details: dict | None = None, decalages: dict | None = None,
                 noms_champ: dict | None = None, coupes: dict | None = None, ete=()):
        self.docs, self.noms, self.details = docs or {}, noms or {}, details or {}
        self.noms_champ, self.coupes, self.ete = noms_champ or {}, coupes or {}, set(ete)
        self.decalages = decalages or {}
        niveaux = sorted(((v.get("att", 0.0) + v.get("def", 0.0), d) for d, v in self.decalages.items()
                          if d != INCONNU and d in self.docs), reverse=True)
        self.rang = {d: k + 1 for k, (_, d) in enumerate(niveaux)}
        self.matchs = []                                    # coupes : (date, coupe, dom, ext, x, y, id)
        for c in self.coupes:
            for ident, m in ((doc_coupes or {}).get("matchs", {}).get(c) or {}).items():
                if len(m) >= 6 and m[5] == "post" and m[3] is not None and m[4] is not None and m[1] and m[2]:
                    self.matchs.append((str(m[0])[:10], c, m[1], m[2], int(m[3]), int(m[4]), str(ident)))
        self.matchs.sort()
        self.par_equipe: dict = {}
        for m in self.matchs:
            self.par_equipe.setdefault(m[2], []).append(m)
            self.par_equipe.setdefault(m[3], []).append(m)
        self._eq: dict = {}
        self._reco: dict = {}
        self._lignes: dict = {}

    # ---- reconnaissance et championnat
    def _equipes(self, saison: str) -> dict:
        if saison not in self._eq:
            prec = f"{(int(saison[:2]) - 1) % 100:02d}{int(saison[:2]) % 100:02d}"
            out = {}
            for d, doc in self.docs.items():
                lignes = doc.get("saisons", {}).get(saison) or doc.get("saisons", {}).get(prec) or []
                out[d] = {r[2] for r in lignes} | {r[3] for r in lignes}
            self._eq[saison] = out
        return self._eq[saison]

    def identite(self, nom: str, date: str):
        """(championnat, nom football-data) d'un nom ESPN à cette date, ou None."""
        s = CF.saison_du(date)
        if (nom, s) not in self._reco:
            self._reco[(nom, s)] = CF.reconnaitre(nom, self.noms, self._equipes(s))
        return self._reco[(nom, s)]

    def _championnat(self, div: str, equipe: str) -> list:
        """Les matchs de championnat d'une équipe, du plus ancien au plus récent : (date, à domicile, adversaire, buts
        pour, buts contre, corners pour, corners contre, jaunes pour, jaunes contre)."""
        if (div, equipe) not in self._lignes:
            out = []
            for lignes in self.docs.get(div, {}).get("saisons", {}).values():
                for r in lignes:
                    if r[2] == equipe:
                        out.append((r[0], True, r[3], r[4], r[5], r[12], r[13], r[14], r[15]))
                    elif r[3] == equipe:
                        out.append((r[0], False, r[2], r[5], r[4], r[13], r[12], r[15], r[14]))
            out.sort(key=lambda t: t[0])
            self._lignes[(div, equipe)] = out
        return self._lignes[(div, equipe)]

    def _debut_saison(self, div: str, date: str) -> str:
        """Le premier jour de la saison de championnat en cours : 1er juillet, ou 1er janvier pour un championnat d'été."""
        j = dt.date.fromisoformat(date)
        if div in self.ete:
            return f"{j.year}-01-01"
        return f"{j.year if j.month >= 7 else j.year - 1}-07-01"

    def classement(self, div: str, equipe: str, date: str) -> dict | None:
        debut = self._debut_saison(div, date)
        table: dict = {}
        for lignes in self.docs.get(div, {}).get("saisons", {}).values():
            for r in lignes:
                if debut <= r[0] < date:
                    for e, gf, ga in ((r[2], r[4], r[5]), (r[3], r[5], r[4])):
                        t = table.setdefault(e, [0, 0, 0, 0])
                        t[0] += 3 if gf > ga else (1 if gf == ga else 0)
                        t[1] += gf - ga
                        t[2] += gf
                        t[3] += 1
        if equipe not in table or len(table) < 4:
            return None
        ordre = sorted(table, key=lambda e: (-table[e][0], -table[e][1], -table[e][2], e))
        t = table[equipe]
        return {"rang": ordre.index(equipe) + 1, "sur": len(ordre), "pts": int(t[0]), "j": int(t[3]), "diff": int(t[1])}

    # ---- une équipe
    def equipe(self, nom: str, coupe: str, date: str) -> dict:
        out: dict = {}
        ident = self.identite(nom, date)
        cup = [m for m in self.par_equipe.get(nom, ()) if m[0] < date]
        derniers = [{"d": m[0], "c": m[1], "l": "D" if m[2] == nom else "E", "adv": m[3] if m[2] == nom else m[2],
                     "s": [m[4], m[5]] if m[2] == nom else [m[5], m[4]]} for m in cup[-FORME_N:]]
        if ident:
            div, fd = ident
            ch = [t for t in self._championnat(div, fd) if t[0] < date]
            derniers += [{"d": t[0], "c": div, "l": "D" if t[1] else "E", "adv": t[2], "s": [int(t[3]), int(t[4])]}
                         for t in ch[-FORME_N:]]
            dec = self.decalages.get(div) or {}
            out["champ"] = {"code": div, "nom": self.noms_champ.get(div, div)}
            if div in self.rang:
                out["champ"].update({"niveau": _r(dec.get("att", 0.0) + dec.get("def", 0.0)), "rang": self.rang[div],
                                     "sur": len(self.rang)})
            debut = self._debut_saison(div, date)
            cur = [t for t in ch if t[0] >= debut]
            tot = _par_match([(t[3], t[4]) for t in cur])
            if tot:
                out["saison"] = {**tot, "dom": _par_match([(t[3], t[4]) for t in cur if t[1]]),
                                 "ext": _par_match([(t[3], t[4]) for t in cur if not t[1]])}
            cl = self.classement(div, fd, date)
            if cl:
                out["classement"] = cl
            moy = {}
            for cle, i in (("corners", 5), ("jaunes", 7)):
                v = [(t[i], t[i + 1]) for t in cur if t[i] is not None and t[i + 1] is not None]
                if len(v) >= MOYENNES_MIN:
                    moy[cle] = {"n": len(v), "pour": _r(sum(a for a, _ in v) / len(v), 1), "contre": _r(sum(b for _, b in v) / len(v), 1)}
            if moy:
                out["moyennes"] = moy
        else:
            out["champ"] = {"code": INCONNU}
        derniers.sort(key=lambda t: t["d"])
        out["forme"] = [{**t, "r": _vnd(*t["s"])} for t in derniers[-FORME_N:]]
        s = CF.saison_du(date)
        ici = [m for m in cup if m[1] == coupe and CF.saison_du(m[0]) == s]
        if ici:
            vu = [(m[4], m[5]) if m[2] == nom else (m[5], m[4]) for m in ici]
            out["parcours"] = {**_bilan(vu), "matchs": [{"d": m[0], "l": "D" if m[2] == nom else "E",
                                                          "adv": m[3] if m[2] == nom else m[2],
                                                          "s": [m[4], m[5]] if m[2] == nom else [m[5], m[4]]}
                                                         for m in ici[-PARCOURS_MAX:]]}
        if cup:
            out["europe"] = {**_bilan([(m[4], m[5]) if m[2] == nom else (m[5], m[4]) for m in cup]), "depuis": DEPUIS,
                             "saisons": len({CF.saison_du(m[0]) for m in cup})}
        return out

    # ---- un match
    def match(self, coupe: str, date: str, dom: str, ext: str, ident: str | None = None, termine: bool = False) -> dict:
        """Les statistiques descriptives d'un match de coupe (photo d'avant le match, + le match lui-même s'il est fini)."""
        out = {"dom": self.equipe(dom, coupe, date), "ext": self.equipe(ext, coupe, date)}
        face = [m for m in self.par_equipe.get(dom, ()) if m[0] < date and ext in (m[2], m[3])]
        if face:
            vu = [(m[4], m[5]) if m[2] == dom else (m[5], m[4]) for m in face]
            out["face"] = {**_bilan(vu), "matchs": [{"d": m[0], "c": m[1], "dom": m[2], "ext": m[3], "s": [m[4], m[5]]}
                                                    for m in face[-FACE_MAX:]]}
            d0 = dt.date.fromisoformat(date)
            aller = [m for m in face if m[1] == coupe and m[2] == ext and 0 < (d0 - dt.date.fromisoformat(m[0])).days <= 40]
            if aller:
                out["aller"] = {"d": aller[-1][0], "s": [aller[-1][4], aller[-1][5]]}
        if termine:
            if ident is None:
                ident = next((m[6] for m in self.par_equipe.get(dom, ()) if m[1] == coupe and m[2] == dom and m[3] == ext
                              and abs((dt.date.fromisoformat(m[0]) - dt.date.fromisoformat(date)).days) <= 1), None)
            det = self.details.get(str(ident)) if ident is not None else None
            if det:
                bloc = {k: det[k] for k in ("mt", "fin", "tab") if k in det}
                if det.get("st"):
                    bloc["st"] = {k: v for k, v in det["st"].items() if isinstance(v, list) and len(v) == 2}
                if bloc:
                    out["match"] = bloc
        return out


def version(stats: dict | None, acces: str) -> dict | None:
    """La part des statistiques servie à chaque accès : "plus" = tout ; "compte" = forme, parcours, bilan européen,
    championnat, confrontations ; "libre" = la forme seulement."""
    if not stats:
        return None
    if acces == "plus":
        return stats
    cles = CLES_COMPTE if acces == "compte" else CLES_LIBRE
    out = {c: {k: v for k, v in (stats.get(c) or {}).items() if k in cles} for c in ("dom", "ext")}
    if acces == "compte":
        for k in ("face", "aller"):
            if k in stats:
                out[k] = stats[k]
    return out
