#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/pages_foot.py — paquet 951 : les pages Google du foot (coffre R2, jamais le dépôt).

    python foot/pages_foot.py /tmp/foot          # lit /tmp/foot/foot_libre.json (écrit par previsions_foot.py)
    python foot/pages_foot.py /tmp/foot --local /tmp/pages   # écrit les pages dans un dossier (essai)

Pages (français ; 955 : les mêmes en anglais sous /en/foot/…) :
  /foot/match/<championnat>-<date>-<domicile>-<extérieur>   un match à venir ou joué
  /foot/<championnat>                                       ligue-1, premier-league, bundesliga, serie-a, liga, ligue-2, championship
  /foot/equipe/<championnat>-<équipe>                       955 : une page par équipe (forme, domicile/extérieur, prochains matchs)
  /foot/bilan                                               le bilan public de l'algo (saisons rejouées et depuis le lancement)
  /sitemap-foot.xml

Comme le basket (paquets 766 et 846) : la page d'un match À VENIR ne contient aucun % (Google n'en voit jamais) ;
seulement l'affiche, la forme et les statistiques des deux équipes cette saison (résultats publics). Un petit script
demande au site le fichier foot que CE visiteur a le droit de lire et affiche le % s'il a un compte. Un match joué
montre le % publié avant le match et le résultat. Le générateur ne lit que la version libre (foot_libre.json) : il ne
peut écrire aucun % d'un match à venir. Aucune cote.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import unicodedata
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "basket"))
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import collecte_foot as CO  # noqa: E402
import pages_basket as PB  # noqa: E402

SITE = "https://gamesetalgo.com"
CLE_ETAT = "prive/foot/pages.json"
SITEMAP = "sitemap-foot.xml"
SLUGS = {"F1": "ligue-1", "E0": "premier-league", "D1": "bundesliga", "I1": "serie-a", "SP1": "liga",
         "F2": "ligue-2", "E1": "championship"}
PARIS = zoneinfo.ZoneInfo("Europe/Paris")
MOIS = PB.MOIS
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
JOURS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
LIB = {"1n2": "Victoire / nul", "plus1.5": "Plus de 1,5 but", "plus2.5": "Plus de 2,5 buts",
       "plus3.5": "Plus de 3,5 buts", "btts": "Les deux équipes marquent"}
LIB_EN = {"1n2": "Win / draw", "plus1.5": "Over 1.5 goals", "plus2.5": "Over 2.5 goals",
          "plus3.5": "Over 3.5 goals", "btts": "Both teams to score"}
# 963 : les nouveaux pronostics (954) dans le bilan
LIB.update({"1N": "Double chance domicile ou nul", "N2": "Double chance nul ou extérieur", "12": "Pas de match nul",
            "dom_marque": "Le domicile marque", "ext_marque": "L'extérieur marque", "dom_sans_encaisser": "Le domicile n'encaisse pas",
            "ext_sans_encaisser": "L'extérieur n'encaisse pas", "plus0.5": "Au moins un but", "mt_1n2": "Résultat à la mi-temps",
            "mt_plus0.5": "Au moins un but en 1re mi-temps", "mt_plus1.5": "Plus de 1,5 but en 1re mi-temps",
            "corners_plus8.5": "Plus de 8,5 corners", "corners_plus9.5": "Plus de 9,5 corners", "corners_plus10.5": "Plus de 10,5 corners",
            "corners_le_plus": "Qui obtient le plus de corners", "jaunes_plus3.5": "Plus de 3,5 cartons jaunes",
            "jaunes_plus4.5": "Plus de 4,5 cartons jaunes", "jaunes_plus5.5": "Plus de 5,5 cartons jaunes"})
LIB_EN.update({"1N": "Double chance home or draw", "N2": "Double chance draw or away", "12": "No draw",
               "dom_marque": "Home team scores", "ext_marque": "Away team scores", "dom_sans_encaisser": "Home clean sheet",
               "ext_sans_encaisser": "Away clean sheet", "plus0.5": "At least one goal", "mt_1n2": "Half-time result",
               "mt_plus0.5": "First-half goal", "mt_plus1.5": "Over 1.5 first-half goals",
               "corners_plus8.5": "Over 8.5 corners", "corners_plus9.5": "Over 9.5 corners", "corners_plus10.5": "Over 10.5 corners",
               "corners_le_plus": "Most corners", "jaunes_plus3.5": "Over 3.5 yellow cards",
               "jaunes_plus4.5": "Over 4.5 yellow cards", "jaunes_plus5.5": "Over 5.5 yellow cards"})
PIED_EN = ("Results: football-data.co.uk. Game Set Algo publishes its calculations before each match, freezes them at "
           "kick-off and then compares them with the result; the algo uses no odds. " + PB.MENTION_JEU_EN)
PIED = ("Résultats : football-data.co.uk. Game Set Algo publie ses calculs avant chaque match, les fige au coup "
        "d'envoi et les compare ensuite au résultat ; l'algo n'utilise aucune cote. " + PB.MENTION_JEU)
CSS = PB.CSS + ".vs{font-size:1.15rem}.forme b{display:inline-block;width:22px;text-align:center;border-radius:5px;margin-right:2px;color:#141225}.forme .V{background:#45F0A0}.forme .N{background:#E8B931}.forme .D{background:#FF6B86}"

e = html.escape


def tx(L: str, fr: str, en: str) -> str:
    return en if L == "en" else fr


def pre(L: str) -> str:
    return "/en" if L == "en" else ""


def appli(L: str) -> str:
    return "/foot?lang=en" if L == "en" else "/foot"


def lib(L: str, k: str) -> str:
    return (LIB_EN if L == "en" else LIB).get(k, k)


def slug(txt: str, n: int = 50) -> str:
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:n].strip("-")


def chemin_match(m: dict) -> str:
    return f"/foot/match/{SLUGS[m['div']]}-{m['date']}-{slug(m['dom'])}-{slug(m['ext'])}"


def chemin_equipe(div: str, eq: str) -> str:
    return f"/foot/equipe/{SLUGS[div]}-{slug(eq)}"


def quand(m: dict, L: str = "fr") -> str:
    d = dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00")).astimezone(PARIS)
    if L == "en":
        return f"{JOURS_EN[d.weekday()]} {d.day} {PB.MOIS_ANGLAIS[d.month - 1]} {d.year}, {d.hour}:{d.minute:02d} (Paris time)"
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year} à {d.hour} h {d.minute:02d}"


def jour_txt(date: str, L: str = "fr") -> str:
    d = dt.date.fromisoformat(date)
    return f"{d.day} {(PB.MOIS_ANGLAIS if L == 'en' else MOIS)[d.month - 1]} {d.year}"


def pl(n: int, mot: str, plusieurs: str | None = None) -> str:
    return f"{n} {mot if n <= 1 else (plusieurs or mot + 's')}"


def pc(v: float, L: str = "fr") -> str:
    return f"{round(100 * v)}%" if L == "en" else f"{round(100 * v)} %"


# ------------------------------------------------------------------ statistiques des équipes (résultats publics)
def lignes_saison(div: str, saison: str) -> list:
    return CO.charger(div)["saisons"].get(saison, [])


def stats_equipe(rows: list, eq: str, cote: str | None = None) -> dict | None:
    """cote : None (tous), « dom » ou « ext » (955 : domicile / extérieur)."""
    ms = [r for r in rows if (eq in (r[2], r[3])) and (cote is None or (cote == "dom") == (r[2] == eq))]
    if not ms:
        return None
    v = n = d = bm = be = o25 = btts = cs = 0
    forme = []
    for r in sorted(ms, key=lambda r: r[0]):
        dom = r[2] == eq
        a, b = (r[4], r[5]) if dom else (r[5], r[4])
        bm += a
        be += b
        o25 += a + b > 2
        btts += a > 0 and b > 0
        cs += b == 0
        res = "V" if a > b else ("N" if a == b else "D")
        v += res == "V"
        n += res == "N"
        d += res == "D"
        forme.append((res, r[3] if dom else r[2], dom, a, b, r[0]))
    j = len(ms)
    return {"j": j, "v": v, "n": n, "d": d, "pts": 3 * v + n, "bm": bm, "be": be, "o25": o25 / j, "btts": btts / j,
            "cs": cs / j, "forme": forme[-5:], "tous": forme}


def classement(rows: list) -> list:
    eqs = {r[2] for r in rows} | {r[3] for r in rows}
    t = [(eq, stats_equipe(rows, eq)) for eq in eqs]
    return sorted(t, key=lambda x: (-x[1]["pts"], -(x[1]["bm"] - x[1]["be"]), -x[1]["bm"], x[0]))


def face_a_face(div: str, a: str, b: str, n: int = 5) -> list:
    out = []
    for s in CO.charger(div)["saisons"].values():
        out += [r for r in s if {r[2], r[3]} == {a, b}]
    return sorted(out, key=lambda r: r[0])[-n:]


# ------------------------------------------------------------------ pages
def page(titre: str, desc: str, chemin: str, corps: str, fil=None, ld=None, script: str = "", L: str = "fr") -> str:
    etapes = [("Game Set Algo", tx(L, "/", "/?lang=en")), (tx(L, "Foot", "Football"), appli(L))] + \
        [(n, pre(L) + c) for n, c in (fil or [])]
    visible = " › ".join(f'<a href="{e(c)}">{e(n)}</a>' for n, c in etapes[:-1]) + f" › <span>{e(etapes[-1][0])}</span>"
    lds = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + c} for i, (n, c) in enumerate(etapes, 1)]}]
    lds += list(ld or [])
    ldt = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/")
                  + "</script>" for x in lds)
    P = pre(L)
    nav = " · ".join(f'<a href="{P}/foot/{s}">{e(CO.DIVS[d])}</a>' for d, s in SLUGS.items())
    url = SITE + P + chemin
    autre = "en" if L == "fr" else "fr"
    alt = (f'<link rel="alternate" hreflang="fr" href="{SITE}{e(chemin)}"><link rel="alternate" hreflang="en" '
           f'href="{SITE}/en{e(chemin)}"><link rel="alternate" hreflang="x-default" href="{SITE}{e(chemin)}">')
    return f"""<!doctype html>
<html lang="{L}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}">{alt}
<meta name="theme-color" content="#0E0A24"><meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}"><meta property="og:type" content="article"><meta property="og:site_name" content="Game Set Algo">
<meta property="og:locale" content="{tx(L, 'fr_FR', 'en_GB')}"><meta property="og:image" content="{SITE}/partage.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icone-192.png">{ldt}<style>{CSS}</style></head><body><div class="w">
<header><img src="/mascotte/logo-duo.svg" alt="" width="30" height="30"><a href="{appli(L)}">Game Set Algo · {tx(L, 'foot', 'football')}</a><a class="lg" href="{e(pre(autre) + chemin)}" hreflang="{autre}" lang="{autre}">{tx(L, 'English', 'Français')}</a></header>
<nav class="fil" aria-label="{tx(L, "Fil d'Ariane", 'Breadcrumb')}">{visible}</nav>{corps}
<footer><p><a href="{appli(L)}">{tx(L, 'Pronostics foot du jour', 'Today&#x27;s football predictions')}</a> · {nav} · <a href="{P}/foot/bilan">{tx(L, "Bilan de l'algo", 'Track record')}</a> · <a href="{tx(L, '/', '/?lang=en')}">Tennis</a> · <a href="/basket{tx(L, '', '?lang=en')}">{tx(L, 'Basket', 'Basketball')}</a></p><p>{e(tx(L, PIED, PIED_EN))}</p></footer>
</div>{('<script>' + script + '</script>') if script else ''}</body></html>
"""


# Le % d'un match à venir n'est jamais dans le HTML : ce script le demande au site avec les droits du visiteur.
VENIR_JS = (
    "(function(){var z=document.querySelector('.panel.prono-f[data-id]');if(!z||!window.fetch)return;var fr=document.documentElement.lang!=='en';"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function p(v){return Math.round(100*v)+(fr?' %':'%');}"
    "var L=fr?{'plus1.5':'Plus de 1,5 but','plus2.5':'Plus de 2,5 buts','plus3.5':'Plus de 3,5 buts','btts':'Les deux équipes marquent'}"
    ":{'plus1.5':'Over 1.5 goals','plus2.5':'Over 2.5 goals','plus3.5':'Over 3.5 goals','btts':'Both teams to score'};"
    "fetch('/foot.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){"
    "var m=((d&&d.matchs)||[]).filter(function(x){return x.id===z.getAttribute('data-id')&&x.p;})[0];if(!m)return;"
    "var h='',k;if(m.p['1n2']){var q=m.p['1n2'];h+='<p class=\"vs\"><b>'+e(m.dom)+'</b> '+p(q['1'])+(fr?' · nul ':' · draw ')+p(q['N'])+' · <b>'+e(m.ext)+'</b> '+p(q['2'])+'</p>';}"
    "for(k in L){if(typeof m.p[k]==='number')h+='<p>'+L[k]+' : <b>'+p(m.p[k])+'</b></p>';}"
    "z.innerHTML='<h2 style=\"margin-top:0\">'+(fr?'Le % de l\\'algo':'The algo\\'s %')+'</h2>'+h+'<a class=\"cta\" href=\"'+(fr?'/foot':'/foot?lang=en')+'\">'+(fr?'Voir le match dans l\\'appli →':'See the match in the app →')+'</a>';"
    "}).catch(function(){});})();")


def panneau_compte(m: dict, L: str = "fr") -> str:
    ins = tx(L, "/?compte=inscription", "/?lang=en&compte=inscription")
    cx = ins.replace("inscription", "connexion")
    if L == "en":
        h, txt = ("The algo's %", "🔓 The algo's % for this match is <b>free with an account</b> (an email address is "
                  "enough). <b>Free account: 3 days of Plus access on us</b> (expected goals, likely scores, over/under, "
                  "both teams to score), no card and no subscription to activate.")
        cta, deja = "Create my free account", "I already have an account"
    else:
        h, txt = ("Le % de l'algo", "🔓 Le % de l'algo pour ce match est <b>gratuit avec un compte</b> (une adresse e-mail "
                  "suffit). <b>Compte gratuit : 3 jours d'accès Plus offerts</b> (buts attendus, scores probables, "
                  "plus/moins, les deux équipes marquent), sans carte bancaire ni abonnement à activer.")
        cta, deja = "Créer mon compte gratuit", "J'ai déjà un compte"
    return (f'<div class="panel prono-f" data-id="{e(m["id"])}"><h2 style="margin-top:0">{e(h)}</h2><p>{txt}</p>'
            f'<p><a class="cta" href="{e(ins)}">{e(cta)} →</a> <a href="{e(cx)}">{e(deja)}</a></p></div>')


def forme_html(forme: list, L: str = "fr") -> str:
    lettre = {"V": tx(L, "V", "W"), "N": tx(L, "N", "D"), "D": tx(L, "D", "L")}
    return "".join(f'<b class="{r}" title="{e(tx(L, "contre " if dom else "chez ", "v " if dom else "at ") + adv)} {a}-{b}">{lettre[r]}</b>'
                   for r, adv, dom, a, b, _ in forme)


def bloc_equipe(nom: str, s: dict | None, div: str | None = None, L: str = "fr") -> str:
    lien = f'<a href="{pre(L)}{chemin_equipe(div, nom)}">{e(nom)}</a>' if div else e(nom)
    if not s:
        return f"<p><b>{lien}</b> : {tx(L, 'pas encore de match cette saison dans nos données.', 'no match this season in our data yet.')}</p>"
    if L == "en":
        bilan = f"{s['j']} matches: {s['v']} W, {s['n']} D, {s['d']} L · {s['bm']} scored, {s['be']} conceded"
        taux = f"Over 2.5 goals: {pc(s['o25'], L)} of its matches · both teams scored: {pc(s['btts'], L)}"
    else:
        bilan = (f"{pl(s['j'], 'match', 'matchs')} : {pl(s['v'], 'victoire')}, {pl(s['n'], 'nul')}, {pl(s['d'], 'défaite')}"
                 f" · {pl(s['bm'], 'but marqué', 'buts marqués')}, {pl(s['be'], 'encaissé')}")
        taux = f"Plus de 2,5 buts : {pc(s['o25'])} de ses matchs · les deux équipes marquent : {pc(s['btts'])}"
    return (f"<p><b>{lien}</b> · {bilan}<br><span class=\"forme\">{forme_html(s['forme'], L)}</span> "
            f"<small>({tx(L, '5 derniers', 'last 5')})</small><br>{taux}</p>")


def ev_ld(m: dict) -> dict:
    return {"@context": "https://schema.org", "@type": "SportsEvent", "name": f"{m['dom']} – {m['ext']}",
            "startDate": m["debut"], "sport": "Football", "eventStatus": "https://schema.org/EventScheduled",
            "homeTeam": {"@type": "SportsTeam", "name": m["dom"]}, "awayTeam": {"@type": "SportsTeam", "name": m["ext"]},
            "location": {"@type": "Place", "name": m["dom"]}}


def page_match(m: dict, saison: str, L: str = "fr") -> tuple[str, str]:
    rows = lignes_saison(m["div"], saison)
    comp, chemin = CO.DIVS[m["div"]], chemin_match(m)
    sd, se = stats_equipe(rows, m["dom"]), stats_equipe(rows, m["ext"])
    h2h = face_a_face(m["div"], m["dom"], m["ext"])
    lh = "".join(f"<li>{jour_txt(r[0], L)} : {e(r[2])} {r[4]}-{r[5]} {e(r[3])}</li>" for r in reversed(h2h))
    stats = (f'<div class="panel"><h2>{tx(L, "Forme et statistiques cette saison", "Form and stats this season")}</h2>'
             f'{bloc_equipe(m["dom"], sd, m["div"], L)}{bloc_equipe(m["ext"], se, m["div"], L)}</div>'
             + (f'<div class="panel"><h2>{tx(L, "Derniers face-à-face", "Latest head-to-heads")}</h2><ul class="l">{lh}</ul></div>' if lh else ""))
    fil = [(comp, f"/foot/{SLUGS[m['div']]}"), (f"{m['dom']} – {m['ext']}", chemin)]
    if m.get("fini") and "score" in m:
        x, y = m["score"]
        pub = ""
        q = (m.get("p") or {}).get("1n2")
        if q:
            fav = max("1N2", key=lambda k: q[k])
            res = "1" if x > y else ("N" if x == y else "2")
            nomf = {"1": m["dom"], "N": tx(L, "le nul", "the draw"), "2": m["ext"]}[fav]
            ok = fav == res
            pub = (f'<div class="panel"><h2>{tx(L, "Le % de l&#x27;algo avant le match", "The algo&#x27;s % before kick-off")}</h2>'
                   f'<p class="vs"><b>{e(m["dom"])}</b> {pc(q["1"], L)} · {tx(L, "nul", "draw")} {pc(q["N"], L)} · <b>{e(m["ext"])}</b> {pc(q["2"], L)}</p>'
                   f'<p>{tx(L, "Favori de l&#x27;algo", "Algo&#x27;s favourite")} : {e(nomf)} — <span class="{"ok" if ok else "ko"}">'
                   f'{tx(L, "✓ vu juste", "✓ right") if ok else tx(L, "✗ raté", "✗ missed")}</span></p>'
                   f'<p><small>{tx(L, "Figé au coup d&#x27;envoi, compté dans le bilan public, erreurs comprises.", "Frozen at kick-off, counted in the public record, misses included.")}</small></p></div>')
        else:
            k = next(iter((m.get("p") or {})), None)
            if k:
                v = m["p"][k]
                ok = ((x + y > float(k[4:])) if k.startswith("plus") else (x > 0 and y > 0)) == (v >= .5)
                pub = (f'<div class="panel"><h2>{tx(L, "L&#x27;algo avant le match", "The algo before kick-off")}</h2><p>{lib(L, k)} : <b>{pc(v, L)}</b> — '
                       f'<span class="{"ok" if ok else "ko"}">{tx(L, "✓ vu juste", "✓ right") if ok else tx(L, "✗ raté", "✗ missed")}</span></p></div>')
        titre = tx(L, f"{m['dom']} {x}-{y} {m['ext']} · {comp} · le % de l'algo avant le match",
                   f"{m['dom']} {x}-{y} {m['ext']} · {comp} · the algo's % before kick-off")
        desc = tx(L, f"{comp}, {jour_txt(m['date'])} : {m['dom']} {x}-{y} {m['ext']}. Le % publié par l'algo avant le match, figé, et le résultat.",
                  f"{comp}, {jour_txt(m['date'], L)}: {m['dom']} {x}-{y} {m['ext']}. The algo's % published before the match, frozen, and the result.")
        corps = (f"<h1>{e(m['dom'])} {x}-{y} {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m, L))}</p>"
                 f"<p class=\"sc\">{x} – {y}</p>{pub}{stats}"
                 f'<a class="cta" href="{appli(L)}">{tx(L, "Les pronostics foot du jour →", "Today&#x27;s football predictions →")}</a>')
        corps += panneau_chrono(m, L)                       # 987 : buts, passes, cartons du match terminé
        return chemin, page(titre, desc, chemin, corps, fil, [ev_ld(m)], L=L)
    titre = tx(L, f"Pronostic {m['dom']} – {m['ext']} ({comp}, {jour_txt(m['date'])}) · Game Set Algo",
               f"{m['dom']} vs {m['ext']} prediction ({comp}, {jour_txt(m['date'], L)}) · Game Set Algo")
    desc = tx(L, f"{m['dom']} – {m['ext']}, {comp}, {quand(m)}. Forme, buts, plus de 2,5 buts et les deux équipes marquent cette saison ; le % de l'algo gratuit avec un compte.",
              f"{m['dom']} vs {m['ext']}, {comp}, {quand(m, L)}. Form, goals, over 2.5 and both teams to score this season; the algo's % free with an account.")
    corps = (f"<h1>{tx(L, 'Pronostic', 'Prediction:')} {e(m['dom'])} – {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m, L))}{tx(L, ' (heure de Paris)', '')}</p>"
             f"{panneau_compte(m, L)}{stats}"
             f"<p><small>{tx(L, 'L&#x27;algo calcule chaque match à partir des résultats seuls (buts et tirs cadrés, les matchs récents pesant plus lourd), sans aucune cote.', 'The algo computes each match from results only (goals and shots on target, recent matches weighing more), without any odds.')} "
             f"<a href=\"{pre(L)}/foot/bilan\">{tx(L, 'Son bilan public', 'Its public record')}</a>.</small></p>")
    return chemin, page(titre, desc, chemin, corps, fil, [ev_ld(m)], VENIR_JS, L)


# ------------------------------------------------------------------ 987 : des faits en plus sur les pages Google
# (Lucas, 14/12/2026 : « le plus complet possible, à l'image de TennisExplorer mais pour le foot »). Les blocs
# « competitions » de foot.json (foot/classements_foot.py) : buteurs, passeurs, cartons, chiffres du championnat,
# séries, historique saison par saison, bilan européen, chronologie d'un match terminé. Des données descriptives
# seulement : aucun % de l'algo, la règle des pages à venir ne change pas.
COMPETITIONS: dict = {}


def _n(v, d: int = 0, L: str = "fr") -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v:
        return "–"
    t = f"{v:.{d}f}"
    return t.replace(".", ",") if L == "fr" else t


def _table_joueurs(titre: str, lignes, eq: str | None, L: str, n: int = 10, pen: bool = False) -> str:
    L2 = [r for r in (lignes or []) if isinstance(r, (list, tuple)) and len(r) >= 3 and (eq is None or r[1] == eq)][:n]
    if not L2:
        return ""
    corps = "".join(f"<tr><td>{i}. {e(r[0])}" + ("" if eq else f" <small>{e(r[1])}</small>") + f"</td><td>{_n(r[2], 0, L)}"
                    + (f" <small>({_n(r[3], 0, L)} pen.)</small>" if pen and len(r) > 3 and isinstance(r[3], int) and r[3] > 0 else "")
                    + "</td></tr>" for i, r in enumerate(L2, 1))
    return f"<h3>{titre}</h3><table class=\"cp\">{corps}</table>"


def panneau_joueurs(div: str, eq: str | None = None, L: str = "fr") -> str:
    """Buteurs, passeurs et cartons d'une compétition (ou d'une équipe), d'après les tableaux publics des matchs."""
    j = (COMPETITIONS.get(div) or {}).get("joueurs") or {}
    corps = (_table_joueurs(tx(L, "Buteurs", "Top scorers"), j.get("buteurs"), eq, L, pen=True)
             + _table_joueurs(tx(L, "Passeurs", "Assists"), j.get("passeurs"), eq, L)
             + _table_joueurs(tx(L, "Cartons jaunes", "Yellow cards"), j.get("jaunes"), eq, L)
             + _table_joueurs(tx(L, "Cartons rouges", "Red cards"), j.get("rouges"), eq, L))
    if not corps:
        return ""
    note = tx(L, f"D&#x27;après {_n(j.get('n'), 0, L)} matchs dont la chronologie est connue ; les passes décisives ne sont pas données pour tous les matchs.",
              f"From {_n(j.get('n'), 0, L)} matches with a known timeline; assists are not given for every match.")
    return (f'<div class="panel"><h2>{tx(L, "Joueurs de l&#x27;équipe" if eq else "Buteurs, passeurs et cartons", "Team players" if eq else "Scorers, assists and cards")}</h2>'
            f"{corps}<p><small>{note}</small></p></div>")


def panneau_chiffres(div: str, L: str = "fr") -> str:
    s = (COMPETITIONS.get(div) or {}).get("stats") or {}
    if not s.get("n"):
        return ""
    return (f'<div class="panel"><h2>{tx(L, "Les chiffres de la saison", "The season in numbers")}</h2><p>'
            + tx(L, f"{_n(s.get('n'), 0, L)} matchs joués · {_n(s.get('buts'), 2, L)} buts par match · victoires à domicile {_n(s.get('dom'), 1, L)} % · nuls {_n(s.get('nul'), 1, L)} % · "
                    f"victoires à l&#x27;extérieur {_n(s.get('ext'), 1, L)} % · plus de 2,5 buts {_n(s.get('plus25'), 1, L)} % · les deux équipes marquent {_n(s.get('btts'), 1, L)} %.",
                 f"{_n(s.get('n'), 0, L)} matches played · {_n(s.get('buts'), 2, L)} goals per match · home wins {_n(s.get('dom'), 1, L)}% · draws {_n(s.get('nul'), 1, L)}% · "
                 f"away wins {_n(s.get('ext'), 1, L)}% · over 2.5 goals {_n(s.get('plus25'), 1, L)}% · both teams scored {_n(s.get('btts'), 1, L)}%.")
            + "</p></div>")


def _series(vu: list) -> list:
    """vu = [(buts pour, buts contre)] du plus ancien au plus récent → les séries en cours d'au moins 2 matchs."""
    def serie(test):
        n = 0
        for x in reversed(vu):
            if not test(x):
                break
            n += 1
        return n
    return [(k, v) for k, v in (("invaincu", serie(lambda x: x[0] >= x[1])), ("victoires", serie(lambda x: x[0] > x[1])),
                                ("sans_victoire", serie(lambda x: x[0] <= x[1])), ("sans_encaisser", serie(lambda x: x[1] == 0)),
                                ("sans_marquer", serie(lambda x: x[0] == 0))) if v >= 2]


SERIES_LIB = {"invaincu": ("matchs sans défaite", "unbeaten"), "victoires": ("victoires de suite", "wins in a row"),
              "sans_victoire": ("matchs sans victoire", "winless"), "sans_encaisser": ("matchs sans encaisser", "clean sheets in a row"),
              "sans_marquer": ("matchs sans marquer", "without scoring")}


def panneaux_equipe(div: str, eq: str, L: str = "fr") -> str:
    """987 : séries en cours, bilan européen depuis 2011, joueurs de l'équipe, historique saison par saison."""
    c = COMPETITIONS.get(div) or {}
    out = ""
    vu = [((r[3], r[4]) if r[1] == eq else (r[4], r[3])) for r in (c.get("resultats") or [])
          if isinstance(r, (list, tuple)) and len(r) >= 5 and eq in (r[1], r[2])]
    faits = [f"<li><b>{v}</b> {tx(L, *SERIES_LIB[k])}</li>" for k, v in _series(vu)]
    eu = (c.get("europe") or {}).get(eq)
    if isinstance(eu, dict) and eu.get("n"):
        faits.append("<li>" + tx(L, f"Coupes d&#x27;Europe depuis 2011 : {_n(eu.get('n'), 0, L)} matchs, {_n(eu.get('v'), 0, L)} victoires, {_n(eu.get('nuls'), 0, L)} nuls, "
                                    f"{_n(eu.get('d'), 0, L)} défaites, buts {_n(eu.get('bp'), 0, L)}-{_n(eu.get('bc'), 0, L)}",
                                 f"European cups since 2011: {_n(eu.get('n'), 0, L)} matches, {_n(eu.get('v'), 0, L)} wins, {_n(eu.get('nuls'), 0, L)} draws, "
                                 f"{_n(eu.get('d'), 0, L)} losses, goals {_n(eu.get('bp'), 0, L)}-{_n(eu.get('bc'), 0, L)}") + "</li>")
    if faits:
        out += f'<div class="panel"><h2>{tx(L, "Séries et bilan européen", "Runs and European record")}</h2><ul class="l">{"".join(faits)}</ul></div>'
    out += panneau_joueurs(div, eq, L)
    h = (c.get("historique") or {}).get(eq)
    if isinstance(h, list) and h:
        lignes = "".join(f"<tr><td>20{e(str(r[0])[:2])}-{e(str(r[0])[2:])}</td><td>{_n(r[1], 0, L)}</td><td>{_n(r[2], 0, L)}</td><td>{_n(r[3], 0, L)}</td></tr>"
                         for r in h if isinstance(r, (list, tuple)) and len(r) >= 4)
        out += (f'<div class="panel"><h2>{tx(L, "Saison par saison", "Season by season")}</h2><table class="cp"><tr><th>{tx(L, "Saison", "Season")}</th>'
                f'<th>{tx(L, "Rang", "Rank")}</th><th>Pts</th><th>{tx(L, "J", "P")}</th></tr>{lignes}</table><p><small>'
                + tx(L, "Dans ce championnat seulement. Départage : points, différence de buts, buts marqués ; pénalités de points non connues.",
                     "In this league only. Tie-break: points, goal difference, goals scored; points deductions are not known.") + "</small></p></div>")
    return out


def panneau_chrono(m: dict, L: str = "fr") -> str:
    """987 : la chronologie d'un match TERMINÉ (buts, passes, cartons) et ses statistiques d'équipe."""
    c = m.get("chrono") if m.get("fini") else None
    if not isinstance(c, dict):
        return ""
    icones = {"but": "⚽", "pen": "⚽", "csc": "⚽", "jaune": "🟨", "rouge": "🟥"}
    lignes = ""
    for x in c.get("ev") or []:
        if not isinstance(x, (list, tuple)) or len(x) < 5 or x[1] not in icones:
            continue
        plus = tx(L, " (penalty)", " (pen.)") if x[1] == "pen" else tx(L, " (contre son camp)", " (own goal)") if x[1] == "csc" \
            else (tx(L, f" (passe {e(x[4])})", f" (assist {e(x[4])})") if x[4] else "")
        qui = e(m["dom"] if x[2] == "dom" else m["ext"]) if x[2] in ("dom", "ext") else ""
        lignes += f"<li>{icones[x[1]]} {e(x[0])} {e(x[3] or tx(L, 'joueur non précisé', 'player not given'))}{plus}" + (f" <small>{qui}</small>" if qui else "") + "</li>"
    noms = {"possession": ("Possession (%)", "Possession (%)"), "tirs": ("Tirs", "Shots"), "cadres": ("Tirs cadrés", "Shots on target"),
            "corners": ("Corners", "Corners"), "fautes": ("Fautes", "Fouls"), "jaunes": ("Cartons jaunes", "Yellow cards"), "rouges": ("Cartons rouges", "Red cards")}
    st = "".join(f"<tr><td>{_n(v[0], 1 if k == 'possession' else 0, L)}</td><td>{tx(L, *noms[k])}</td><td>{_n(v[1], 1 if k == 'possession' else 0, L)}</td></tr>"
                 for k, v in (c.get("st") or {}).items() if k in noms and isinstance(v, (list, tuple)) and len(v) == 2)
    if not lignes and not st:
        return ""
    return (f'<div class="panel"><h2>{tx(L, "Le film du match", "Match timeline")}</h2>' + (f'<ul class="l">{lignes}</ul>' if lignes else "")
            + (f'<table class="cp"><tr><th>{e(m["dom"])}</th><th></th><th>{e(m["ext"])}</th></tr>{st}</table>' if st else "") + "</div>")


def tableau_calibration(cal: list, L: str = "fr") -> str:
    if not cal:
        return ""
    lignes = "".join(f"<tr><td>{t['tranche']} %</td><td>{t['n']}</td><td>{t['annonce']} %</td><td>{t['realise']} %</td></tr>"
                     for t in cal)
    return (f"<table><tr><th>{tx(L, 'Tranche', 'Band')}</th><th>{tx(L, 'Cas', 'Cases')}</th><th>{tx(L, 'Annoncé', 'Announced')}</th>"
            f"<th>{tx(L, 'Réalisé', 'Actual')}</th></tr>{lignes}</table>")


def page_equipe(div: str, eq: str, matchs: list, saison: str, L: str = "fr") -> tuple[str, str]:
    """955 : une page par équipe — bilan, domicile et extérieur, forme, prochains matchs (sans %), place au classement."""
    comp, chemin = CO.DIVS[div], chemin_equipe(div, eq)
    rows = lignes_saison(div, saison)
    s, sd, se = stats_equipe(rows, eq), stats_equipe(rows, eq, "dom"), stats_equipe(rows, eq, "ext")
    rang = next((i for i, (n, _) in enumerate(classement(rows), 1) if n == eq), None) if rows else None
    venir = [m for m in matchs if m["div"] == div and eq in (m["dom"], m["ext"]) and not m.get("fini") and not m.get("attente")]
    lv = "".join(f'<li><a href="{pre(L)}{chemin_match(m)}">{e(m["dom"])} – {e(m["ext"])}</a> <small>{e(quand(m, L))}</small></li>' for m in venir)
    def ligne(nom, x):
        if not x:
            return ""
        return (f"<tr><td>{nom}</td><td>{x['j']}</td><td>{x['v']}-{x['n']}-{x['d']}</td><td>{x['bm']}-{x['be']}</td>"
                f"<td>{pc(x['o25'], L)}</td><td>{pc(x['btts'], L)}</td><td>{pc(x['cs'], L)}</td></tr>")
    tab = (f"<table class=\"cp\"><tr><th></th><th>{tx(L, 'J', 'P')}</th><th>{tx(L, 'V-N-D', 'W-D-L')}</th><th>{tx(L, 'Buts', 'Goals')}</th>"
           f"<th>+2,5</th><th>{tx(L, 'Les deux marquent', 'BTTS')}</th><th>{tx(L, 'Sans encaisser', 'Clean sheet')}</th></tr>"
           f"{ligne(tx(L, 'Total', 'Total'), s)}{ligne(tx(L, 'Domicile', 'Home'), sd)}{ligne(tx(L, 'Extérieur', 'Away'), se)}</table>")
    derniers = "".join(f"<li>{jour_txt(d, L)} : {tx(L, 'contre' if dom else 'chez', 'v' if dom else 'at')} {e(adv)} {a}-{b}</li>"
                       for _, adv, dom, a, b, d in reversed((s or {}).get("tous", [])[-10:]))
    rang_txt = ""
    if rang:
        suffixe = ("er" if rang == 1 else "e") if L == "fr" else ("th" if 4 <= rang % 100 <= 20 or rang % 10 > 3 or rang % 10 == 0 else ["", "st", "nd", "rd"][rang % 10])
        rang_txt = f" · {rang}{suffixe} {tx(L, 'au classement', 'in the table')}"
    corps = (f"<h1>{e(eq)} : {tx(L, 'forme, statistiques et pronostics', 'form, stats and predictions')}</h1>"
             f"<p class=\"sub\">{e(comp)}{rang_txt}</p>"
             + (f'<div class="panel"><h2>{tx(L, "La saison", "The season")}</h2>{tab}<p class="forme">{forme_html(s["forme"], L)} <small>({tx(L, "5 derniers", "last 5")})</small></p></div>' if s else "")
             + f'<div class="panel"><h2>{tx(L, "Prochains matchs", "Next matches")}</h2>'
             + (f'<ul class="l">{lv}</ul>' if lv else f"<p>{tx(L, 'Pas de match annoncé pour le moment.', 'No match announced yet.')}</p>")
             + f'<a class="cta" href="{appli(L)}">{tx(L, "Le % de l&#x27;algo : gratuit avec un compte →", "The algo&#x27;s %: free with an account →")}</a></div>'
             + (f'<div class="panel"><h2>{tx(L, "Derniers résultats", "Latest results")}</h2><ul class="l">{derniers}</ul></div>' if derniers else ""))
    titre = tx(L, f"{eq} : prochain match, forme et pronostics · {comp} · Game Set Algo",
               f"{eq}: next match, form and predictions · {comp} · Game Set Algo")
    desc = tx(L, f"{eq} ({comp}) : prochain match, résultats, forme, buts à domicile et à l'extérieur, plus de 2,5 buts et les deux équipes marquent cette saison.",
              f"{eq} ({comp}): next match, results, form, home and away goals, over 2.5 and both teams to score this season.")
    ld = {"@context": "https://schema.org", "@type": "SportsTeam", "name": eq, "sport": "Football",
          "memberOf": {"@type": "SportsOrganization", "name": comp}}
    corps += panneaux_equipe(div, eq, L)                  # 987 : séries, bilan européen, joueurs, saison par saison
    return chemin, page(titre, desc, chemin, corps, [(comp, f"/foot/{SLUGS[div]}"), (eq, chemin)], [ld], L=L)


def page_championnat(div: str, ch: dict, matchs: list, saison: str, L: str = "fr") -> tuple[str, str]:
    comp, chemin, P = CO.DIVS[div], f"/foot/{SLUGS[div]}", pre(L)
    venir = [m for m in matchs if m["div"] == div and not m.get("fini") and not m.get("attente")]
    joues = sorted([m for m in matchs if m["div"] == div and m.get("fini")], key=lambda m: m["debut"], reverse=True)
    lv = "".join(f'<li><a href="{P}{chemin_match(m)}">{e(m["dom"])} – {e(m["ext"])}</a> <small>{e(quand(m, L))}</small></li>'
                 for m in venir)
    lj = "".join(f'<li><a href="{P}{chemin_match(m)}">{e(m["dom"])} {m["score"][0]}-{m["score"][1]} {e(m["ext"])}</a> '
                 f'<small>{jour_txt(m["date"], L)}</small></li>' for m in joues[:20])
    rows = lignes_saison(div, saison)
    cl = classement(rows) if rows else []
    tcl = "".join(f"<tr><td>{i}</td><td class=\"n\"><a href=\"{P}{chemin_equipe(div, eq)}\">{e(eq)}</a></td><td>{s['pts']}</td><td>{s['j']}</td>"
                  f"<td>{s['bm']}-{s['be']}</td><td>{pc(s['o25'], L)}</td><td>{pc(s['btts'], L)}</td></tr>"
                  for i, (eq, s) in enumerate(cl, 1))
    h = ch.get("historique", {})
    pubs = ", ".join(lib(L, x) for x in ch.get("publiables", [])) or tx(L, "aucun pour l'instant", "none yet")
    corps = (f"<h1>{tx(L, f'Pronostics {comp} par algorithme', f'{comp} predictions by algorithm')}</h1><p class=\"sub\">"
             f"{tx(L, 'Le % de l&#x27;algo pour chaque match, gratuit avec un compte. Publié pour ce championnat', 'The algo&#x27;s % for every match, free with an account. Published for this league')} : {e(pubs)}.</p>"
             f'<div class="panel"><h2>{tx(L, "Matchs à venir", "Upcoming matches")}</h2>{f"<ul class=l>{lv}</ul>" if lv else "<p>" + tx(L, "Pas de match annoncé pour le moment.", "No match announced yet.") + "</p>"}'
             f'<a class="cta" href="{appli(L)}">{tx(L, "Voir les % dans l&#x27;appli →", "See the % in the app →")}</a></div>'
             + (f'<div class="panel"><h2>{tx(L, "Derniers résultats", "Latest results")}</h2><ul class="l">{lj}</ul></div>' if lj else "")
             + (f'<p><a href="{P}/foot/{SLUGS[div]}/statistiques">{tx(L, "📊 Statistiques des équipes : buts, corners, cartons →", "📊 Team stats: goals, corners, cards →")}</a></p>' if tcl else "")
             + (f'<div class="panel"><h2>{tx(L, "Classement et profil des équipes", "Table and team profiles")}</h2><table class="cp"><tr><th>#</th><th>{tx(L, "Équipe", "Team")}</th>'
                f'<th>{tx(L, "Pts", "Pts")}</th><th>{tx(L, "J", "P")}</th><th>{tx(L, "Buts", "Goals")}</th><th>+2,5</th><th>{tx(L, "Les deux marquent", "BTTS")}</th></tr>{tcl}</table>'
                f"<p><small>{tx(L, 'Calculé à partir des résultats connus ; « +2,5 » : part des matchs de l&#x27;équipe avec au moins 3 buts.', 'Computed from known results; “+2.5”: share of the team&#x27;s matches with at least 3 goals.')}</small></p></div>" if tcl else "")
             + (f'<div class="panel"><h2>{tx(L, f"Le bilan de l&#x27;algo en {comp}", f"The algo&#x27;s record in the {comp}")}</h2><p>'
                + tx(L, f'Sur {h.get("n")} matchs rejoués ({e(h.get("saisons", ""))}), le favori de l&#x27;algo a gagné {h.get("favori_gagne")} % du temps. Score de Brier 1N2 : {h.get("brier_1n2")} (référence naïve : {h.get("brier_1n2_naif")} ; plus bas = mieux).',
                     f'Over {h.get("n")} replayed matches ({e(h.get("saisons", ""))}), the algo&#x27;s favourite won {h.get("favori_gagne")}% of the time. 1X2 Brier score: {h.get("brier_1n2")} (naive baseline: {h.get("brier_1n2_naif")}; lower is better).')
                + f'</p>{tableau_calibration(h.get("calibration_1n2", []), L)}<p><a href="{P}/foot/bilan">{tx(L, "Tout le bilan →", "Full record →")}</a></p></div>'
                if h.get("n") else ""))
    titre = tx(L, f"Pronostics {comp} : le % de l'algo pour chaque match · Game Set Algo",
               f"{comp} predictions: the algo's % for every match · Game Set Algo")
    desc = tx(L, f"Pronostics {comp} par algorithme : victoire, nul, plus de 2,5 buts, les deux équipes marquent. Classement, forme et bilan public de l'algo.",
              f"{comp} predictions by algorithm: win, draw, over 2.5 goals, both teams to score. Table, form and the algo's public record.")
    corps += panneau_chiffres(div, L) + panneau_joueurs(div, None, L)      # 987 : chiffres de la saison, buteurs, passeurs, cartons
    return chemin, page(titre, desc, chemin, corps, [(comp, chemin)], L=L)


def page_bilan(champs: dict, L: str = "fr") -> tuple[str, str]:
    chemin, blocs = "/foot/bilan", ""
    for div, ch in champs.items():
        h, d = ch.get("historique", {}), ch.get("direct", {})
        if not h.get("n"):
            continue
        if d.get("rodage", True):
            suite = tx(L, " (en rodage : rien n'est conclu avant 30).", " (learning: nothing is concluded before 30).")
        else:
            suite = (tx(L, f", favori de l'algo gagnant {d.get('favori_gagne')} %, Brier {d.get('brier_1n2')}",
                        f", algo's favourite won {d.get('favori_gagne')}%, Brier {d.get('brier_1n2')}") if d.get("n_1n2") else "")
            suite += "".join(f", {lib(L, k).lower()} : {tx(L, 'vu juste', 'right')} {x['vu_juste']} %" for k, x in d.get("marches", {}).items()) + "."
        n = d.get("n", 0)
        dtxt = f"<p>{tx(L, 'Depuis le lancement', 'Since launch')} : {tx(L, pl(n, 'match jugé', 'matchs jugés'), f'{n} matches judged')}{suite}</p>"
        pubs = ", ".join(lib(L, x) for x in ch.get("publiables", [])) or tx(L, "rien pour l’instant", "nothing yet")
        nom_c = CO.DIVS.get(div) or ch.get("nom", div)                # 983 : les Coupes d'Europe, publiées « en rodage »
        rod = (" <small>(" + tx(L, f"en rodage : {h['n']} matchs rejoués seulement, la mesure continue en direct",
                                f"learning: only {h['n']} replayed matches, live measurement continues") + ")</small>") if ch.get("coupe") else ""
        blocs += (f'<div class="panel"><h2>{e(nom_c)}{rod}</h2><p>'
                  + tx(L, f'Saisons rejouées {e(h.get("saisons", ""))} : {h["n"]} matchs, favori de l&#x27;algo gagnant {h["favori_gagne"]} %, Brier 1N2 {h["brier_1n2"]} (référence naïve {h["brier_1n2_naif"]}).',
                       f'Replayed seasons {e(h.get("saisons", ""))}: {h["n"]} matches, algo&#x27;s favourite won {h["favori_gagne"]}%, 1X2 Brier {h["brier_1n2"]} (naive baseline {h["brier_1n2_naif"]}).')
                  + f'</p>{tableau_calibration(h.get("calibration_1n2", []), L)}'
                  + ("" if "1n2" in ch.get("publiables", []) else "<p><small>" + tx(L, "Victoire / nul non publié dans ce championnat : sa calibration n'a pas passé le contrôle ; seuls les pronostics de buts y sont publiés.", "Win / draw not published in this league: its calibration did not pass the check; only goal predictions are published.") + "</small></p>")
                  + f'{dtxt}<p><small>{tx(L, "Publié", "Published")} : {e(pubs)}.</small></p></div>')
    intro = tx(L, ("<h1>Le bilan public de l'algo foot</h1><p class=\"sub\">Quand l'algo annonce 60 %, est-ce que ça arrive 6 fois sur 10 ? "
                   "Chaque tranche compare le % annoncé à ce qui s'est réellement passé.</p><div class=\"panel\"><p>Les saisons 2022-23 à "
                   "2025-26 ont été rejouées comme en direct : chaque lundi, l'algo n'apprenait que des matchs déjà joués, puis prédisait "
                   "la semaine. Un pronostic n'est publié dans un championnat que s'il bat une référence naïve (les fréquences du "
                   "championnat) sur au moins 1 000 matchs, dans chaque moitié de la période, sans être moins bien calibré. Depuis le "
                   "lancement, chaque % est figé au coup d'envoi puis comparé au résultat : tous les matchs comptent, erreurs comprises.</p></div>"),
               ("<h1>The football algo's public record</h1><p class=\"sub\">When the algo says 60%, does it happen 6 times out of 10? "
                "Each band compares the announced % with what actually happened.</p><div class=\"panel\"><p>The 2022-23 to 2025-26 seasons "
                "were replayed as if live: every Monday, the algo only learned from matches already played, then predicted the week. A "
                "prediction is only published in a league if it beats a naive baseline (the league frequencies) over at least 1,000 "
                "matches, in each half of the period, without being worse calibrated. Since launch, every % is frozen at kick-off and "
                "then compared with the result: every match counts, misses included.</p></div>"))
    titre = tx(L, "Bilan de l'algo foot : % annoncé contre % réalisé · Game Set Algo", "Football algo record: announced vs actual % · Game Set Algo")
    desc = tx(L, "Le bilan public de l'algo foot, championnat par championnat : calibration, score de Brier, favori gagnant. Tous les matchs comptent.",
              "The football algo's public record, league by league: calibration, Brier score, favourite won. Every match counts.")
    return chemin, page(titre, desc, chemin, intro + blocs, [(tx(L, "Bilan", "Record"), chemin)], L=L)


def moy(v: list) -> float | None:
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def stats_detail(rows: list, eq: str) -> dict | None:
    """970 : buts en 1re mi-temps, corners et cartons jaunes de l'équipe cette saison (résultats publics)."""
    ms = [r for r in rows if eq in (r[2], r[3])]
    if not ms:
        return None
    pour = lambda r, i: r[i] if r[2] == eq else r[i + 1]
    contre = lambda r, i: r[i + 1] if r[2] == eq else r[i]
    mt = [r for r in ms if r[6] is not None and r[7] is not None]
    return {"j": len(ms), "bm": moy([pour(r, 4) for r in ms]), "be": moy([contre(r, 4) for r in ms]),
            "mt_but": (sum(1 for r in mt if r[6] + r[7] > 0) / len(mt)) if mt else None,
            "co_pour": moy([pour(r, 12) for r in ms]), "co_contre": moy([contre(r, 12) for r in ms]),
            "jaunes": moy([pour(r, 14) for r in ms])}


def page_statistiques(div: str, saison: str, L: str = "fr") -> tuple[str, str] | None:
    """970 : les statistiques des équipes d'un championnat (de quoi répondre à « quelle équipe… » sur Google)."""
    rows = lignes_saison(div, saison)
    if not rows:
        return None
    comp, chemin, P = CO.DIVS[div], f"/foot/{SLUGS[div]}/statistiques", pre(L)
    f1 = lambda v: "–" if v is None else (f"{v:.1f}" if L == "en" else f"{v:.1f}".replace(".", ","))
    lignes = []
    for eq in sorted({r[2] for r in rows} | {r[3] for r in rows}):
        s, d = stats_equipe(rows, eq), stats_detail(rows, eq)
        lignes.append((eq, s, d))
    lignes.sort(key=lambda x: -x[1]["o25"])
    tab = "".join(f'<tr><td class="n"><a href="{P}{chemin_equipe(div, eq)}">{e(eq)}</a></td><td>{s["j"]}</td>'
                  f'<td>{f1(d["bm"])}</td><td>{f1(d["be"])}</td><td>{pc(s["o25"], L)}</td><td>{pc(s["btts"], L)}</td>'
                  f'<td>{pc(s["cs"], L)}</td><td>{"–" if d["mt_but"] is None else pc(d["mt_but"], L)}</td>'
                  f'<td>{f1(d["co_pour"])}</td><td>{f1(d["co_contre"])}</td><td>{f1(d["jaunes"])}</td></tr>'
                  for eq, s, d in lignes)
    tete = tx(L, "<th>Équipe</th><th>J</th><th>Buts pour</th><th>Buts contre</th><th>+2,5</th><th>Les deux marquent</th>"
                 "<th>Sans encaisser</th><th>But en 1re MT</th><th>Corners pour</th><th>Corners contre</th><th>Jaunes</th>",
              "<th>Team</th><th>P</th><th>Goals for</th><th>Goals against</th><th>+2.5</th><th>BTTS</th>"
              "<th>Clean sheets</th><th>1st-half goal</th><th>Corners for</th><th>Corners against</th><th>Yellows</th>")
    corps = (f"<h1>{tx(L, f'Statistiques {comp} : buts, corners, cartons', f'{comp} stats: goals, corners, cards')}</h1>"
             f"<p class=\"sub\">{tx(L, 'Saison en cours, par équipe. Moyennes par match ; % de matchs. Triées par « plus de 2,5 buts ».', 'Current season, by team. Averages per match; % of matches. Sorted by over 2.5 goals.')}</p>"
             f'<div class="panel"><table class="cp hm"><tr>{tete}</tr>{tab}</table></div>'
             f'<p><a href="{P}/foot/{SLUGS[div]}">{tx(L, f"Pronostics {comp} →", f"{comp} predictions →")}</a> · '
             f'<a href="{appli(L)}">{tx(L, "Le % de l&#x27;algo pour chaque match →", "The algo&#x27;s % for every match →")}</a></p>')
    titre = tx(L, f"Statistiques {comp} : plus de 2,5 buts, les deux équipes marquent, corners, cartons · Game Set Algo",
               f"{comp} stats: over 2.5 goals, both teams to score, corners, cards · Game Set Algo")
    desc = tx(L, f"{comp} : pour chaque équipe cette saison, les buts, le % de matchs à plus de 2,5 buts, les deux équipes marquent, sans encaisser, les corners et les cartons jaunes.",
              f"{comp}: for every team this season, goals, % of matches over 2.5 goals, both teams to score, clean sheets, corners and yellow cards.")
    return chemin, page(titre, desc, chemin, corps, [(comp, f"/foot/{SLUGS[div]}"), (tx(L, "Statistiques", "Stats"), chemin)], L=L)


def construire(doc: dict, aujourd_hui: dt.date | None = None) -> dict:
    auj = aujourd_hui or dt.date.today()
    saison = CO.saison_en_cours(auj)
    pages = {}
    matchs = doc.get("matchs", [])
    COMPETITIONS.clear()                                  # 987 : les faits des compétitions, pour les pages équipe et championnat
    COMPETITIONS.update({k: v for k, v in (doc.get("competitions") or {}).items() if isinstance(v, dict)})
    for L in ("fr", "en"):
        P = "en/" if L == "en" else ""
        for m in matchs:
            if m.get("attente") or m.get("div") not in SLUGS:
                continue
            c, t = page_match(m, saison, L)
            pages[P + c[1:] + ".html"] = t
        for div, ch in doc.get("championnats", {}).items():
            if div not in SLUGS:
                continue
            c, t = page_championnat(div, ch, matchs, saison, L)
            pages[P + c[1:] + ".html"] = t
            st = page_statistiques(div, saison, L)          # 970
            if st:
                pages[P + st[0][1:] + ".html"] = st[1]
            rows = lignes_saison(div, saison)
            for eq in sorted({r[2] for r in rows} | {r[3] for r in rows}):
                c, t = page_equipe(div, eq, matchs, saison, L)
                pages[P + c[1:] + ".html"] = t
        c, t = page_bilan(doc.get("championnats", {}), L)
        pages[P + c[1:] + ".html"] = t
    jour = auj.isoformat()
    pages[SITEMAP] = PB.sitemap([("/" + k[:-5], jour) for k in sorted(pages) if k.endswith(".html")])
    return pages


def main(argv: list[str]) -> int:
    dossier = argv[0] if argv else "/tmp/foot"
    with open(os.path.join(dossier, "foot_libre.json"), encoding="utf-8") as f:
        doc = json.load(f)
    pages = construire(doc)
    import cartes_foot as CF                              # 970 : une image de partage par match
    S = CF.specs([m for m in doc.get("matchs", []) if m.get("div") in SLUGS], chemin_match, quand, dt.date.today())   # 983 : pas de page par match de coupe
    pages = CF.appliquer(pages, S)
    if "--local" in argv:
        sortie = argv[argv.index("--local") + 1]
        for k, v in pages.items():
            p = os.path.join(sortie, k)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(v)
        print(f"{len(pages)} pages écrites dans {sortie}")
        return 0
    if not os.environ.get("R2_ACCESS_KEY_ID"):
        print("R2 absent : rien d'envoyé.")
        return 0
    import r2_io
    r2 = r2_io.client(quiet=True)
    modifiees = []
    try:
        CF.publier(r2, CF.dessiner(S))
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        print(f"Images de partage du foot : non envoyées ({type(x).__name__}).")
    PB.publier(r2, pages, modifiees=modifiees, cle_etat=CLE_ETAT, plan_site=SITEMAP, nom="Pages du foot")
    PB.signaler_indexnow(modifiees, racine="foot")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
