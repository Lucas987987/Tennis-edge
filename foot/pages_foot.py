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
  /foot/pronostics-aujourd-hui                              1123 : les matchs du jour (ou du prochain jour), le bilan de la veille
  /sitemap-foot.xml
  988 — Coupes d'Europe (ligue-des-champions, ligue-europa, conference-league) :
  /foot/<coupe>                                             la coupe : matchs à venir, résultats, phase de ligue, joueurs
  /foot/match/<coupe>-<date>-<domicile>-<extérieur>         un match de coupe, comme un match de championnat : À VENIR
                                                            sans aucun % de l'algo ; TERMINÉ avec le résultat (« a.p. »,
                                                            « t.a.b. »), le % publié avant le match et la chronologie
  /foot/equipe/europe-<club>                                un club connu seulement par les coupes : ses matchs de
                                                            coupe de la saison et son bilan européen
  Un club de coupe relié à un championnat publié (clé « clubs » du bloc de la coupe) garde SA page de championnat,
  qui montre aussi ses matchs de coupe. Le « vu juste » d'un match de coupe est jugé sur le score à 90 minutes
  (foot/reglementaire_foot.py) ; un match allé en prolongation sans score à 90 minutes connu n'est pas jugé.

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
# 988 : les Coupes d'Europe ont leurs pages (les noms des clubs sont ceux d'ESPN, comme dans l'appli)
SLUGS_COUPES = {"CL": "ligue-des-champions", "EL": "ligue-europa", "ECL": "conference-league"}
NOMS_COUPES = {"CL": ("Ligue des champions", "Champions League"), "EL": ("Ligue Europa", "Europa League"),
               "ECL": ("Conference League", "Conference League")}
PREFIXE_EUROPE = "europe"
FICTIFS = ("winner", "loser", "tbd", "tba", "to be ")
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
# 988 : les pronostics de coupe (987) dans le bilan et sur la page d'un match de coupe terminé
LIB.update({"ecart_dom2": "Domicile par 2 buts ou plus", "ecart_ext2": "Extérieur par 2 buts ou plus",
            "score_exact": "Score exact", "qualif": "Qualification"})
LIB_EN.update({"ecart_dom2": "Home by 2+ goals", "ecart_ext2": "Away by 2+ goals", "score_exact": "Exact score",
               "qualif": "To qualify"})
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
    return f"/foot/match/{SLUGS.get(m['div']) or SLUGS_COUPES[m['div']]}-{m['date']}-{slug(m['dom'])}-{slug(m['ext'])}"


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
    nav = " · ".join([f'<a href="{P}/foot/{s}">{e(CO.DIVS[d])}</a>' for d, s in SLUGS.items()]
                     + [f'<a href="{P}/foot/{SLUGS_COUPES[c]}">{e(nom_coupe(c, L))}</a>' for c in COUPES_PAGES])   # 988
    url = SITE + P + chemin
    radar_lien = (f' · <a href="{P}/foot/radar">{tx(L, "Radar de l&#x27;algo", "Algo radar")}</a>' if RADAR_PAGE else "")   # 1102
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
<footer><p><a href="https://t.me/VestiaireAlgo" target="_blank" rel="noopener me">{tx(L, "Telegram : Le vestiaire de l'algo", 'Telegram (in French)')}</a></p><p><a href="{P}{CHEMIN_JOUR}">{tx(L, 'Pronostics foot aujourd&#x27;hui', 'Football predictions today')}</a> · {nav} · <a href="{P}/foot/bilan">{tx(L, "Bilan de l'algo", 'Track record')}</a>{radar_lien} · <a href="{tx(L, '/', '/?lang=en')}">Tennis</a> · <a href="/basket{tx(L, '', '?lang=en')}">{tx(L, 'Basket', 'Basketball')}</a></p><p>{e(tx(L, PIED, PIED_EN))}</p></footer>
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


def bloc_equipe(nom: str, s: dict | None, div: str | None = None, L: str = "fr", lien: str | None = None) -> str:
    lien = lien or (f'<a href="{pre(L)}{chemin_equipe(div, nom)}">{e(nom)}</a>' if div else e(nom))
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
                 f"<p class=\"sc\">{x} – {y}</p>{panneau_buteurs(m, L)}{pub}{stats}"   # 1077 : buteurs, passeurs, cartons
                 f'<a class="cta" href="{appli(L)}">{tx(L, "Les pronostics foot du jour →", "Today&#x27;s football predictions →")}</a>')
        corps += panneau_chrono(m, L)                       # 987 : buts, passes, cartons du match terminé
        return chemin, page(titre, desc, chemin, corps, fil, [ev_ld(m)], L=L)
    if jour_paris(m) == dt.datetime.now(PARIS).date().isoformat():     # 1123 : « aujourd'hui » le jour du match, comme au tennis (1061)
        titre = tx(L, f"Pronostic {m['dom']} – {m['ext']} aujourd'hui ({comp}, {jour_txt(m['date'])})",
                   f"{m['dom']} vs {m['ext']} prediction today ({comp}, {jour_txt(m['date'], L)})")
    else:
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


def panneau_buteurs(m: dict, L: str = "fr") -> str:
    """1077 (18/12/2026, Lucas : « en direct les buteurs et passeurs ? Cartons etc. ») — sous le score d'un match JOUÉ,
    équipe par équipe : les buteurs (« Castellanos 12&#x27;, 54&#x27; (pen.) »), les passeurs décisifs quand la source
    les donne et les cartons — seulement d'après la chronologie déjà relevée par la collecte quotidienne (987, clé
    « chrono ») ; rien quand elle manque. Des faits : aucun % ici."""
    c = m.get("chrono") if m.get("fini") else None
    ev = [x for x in (c.get("ev") or []) if isinstance(x, (list, tuple)) and len(x) >= 5] if isinstance(c, dict) else []
    blocs = ""
    for cote in ("dom", "ext"):
        buts: dict = {}
        passes: dict = {}
        cartons = []
        for x in ev:
            if x[2] != cote:
                continue
            if x[1] in ("but", "pen", "csc"):
                qui = str(x[3] or "") or tx(L, "joueur non précisé", "player not given")
                buts.setdefault(qui, []).append(e(str(x[0] or "")) + (" (pen.)" if x[1] == "pen" else tx(L, " (csc)", " (o.g.)") if x[1] == "csc" else ""))
                if x[1] == "but" and x[4]:
                    passes[str(x[4])] = passes.get(str(x[4]), 0) + 1
            elif x[1] in ("jaune", "rouge") and x[3]:
                cartons.append(f"{'🟨' if x[1] == 'jaune' else '🟥'} {e(str(x[3]))} {e(str(x[0] or ''))}".rstrip())
        lignes = []
        if buts:
            lignes.append("⚽ " + " · ".join(f"{e(q)} {', '.join(v)}" for q, v in buts.items()))
        if passes:
            lignes.append(tx(L, "👟 Passes décisives : ", "👟 Assists: ") + " · ".join(e(q) + (f" ({n})" if n > 1 else "") for q, n in passes.items()))
        if cartons:
            lignes.append(" · ".join(cartons))
        if lignes:
            blocs += f"<p><b>{e(m[cote])}</b><br>{'<br>'.join(lignes)}</p>"
    if not blocs:
        return ""
    return f'<div class="panel"><h2>{tx(L, "Buteurs, passeurs et cartons", "Scorers, assists and cards")}</h2>{blocs}</div>'


# ------------------------------------------------------------------ 988 : les pages des Coupes d'Europe
# Mêmes règles que les championnats : la page d'un match À VENIR ne contient aucun % de l'algo (le script VENIR_JS le
# demande au site avec les droits du visiteur) ; un match TERMINÉ montre le résultat, le % principal publié avant le
# match (déjà public) et la chronologie. Les faits viennent des blocs « competitions » (résultats de la coupe cette
# saison, phase de ligue, bilan européen, clubs reliés à leur championnat).
COUPES_PAGES: list = []                                   # les coupes qui ont une page à ce passage (pied de page)


def nom_coupe(div: str, L: str = "fr") -> str:
    return NOMS_COUPES[div][1 if L == "en" else 0]


def _fictif(nom) -> bool:
    return any(f in str(nom).lower() for f in FICTIFS)


def rows_coupe(div: str) -> list:
    """Les résultats de la coupe cette saison, au format des lignes de championnat (date, "", dom, ext, x, y)."""
    return [[r[0], "", r[1], r[2], r[3], r[4]] for r in (COMPETITIONS.get(div) or {}).get("resultats") or []
            if isinstance(r, (list, tuple)) and len(r) >= 5 and isinstance(r[3], int) and isinstance(r[4], int)
            and isinstance(r[0], str) and r[1] and r[2]]


def club_relie(nom: str):
    """(championnat publié, nom du site) d'un club de coupe relié par la table des noms, ou None."""
    for c in SLUGS_COUPES:
        v = ((COMPETITIONS.get(c) or {}).get("clubs") or {}).get(nom)
        if isinstance(v, (list, tuple)) and len(v) == 2 and v[0] in SLUGS and v[1]:
            return v[0], str(v[1])
    return None


def chemin_club(nom: str) -> str:
    """La page d'un club de coupe : sa page de championnat s'il y est relié, sinon /foot/equipe/europe-<club>."""
    r = club_relie(nom)
    return chemin_equipe(*r) if r else f"/foot/equipe/{PREFIXE_EUROPE}-{slug(nom)}"


def noms_espn_de(div: str, eq: str) -> set:
    """Les noms ESPN d'une équipe de championnat dans les coupes de la saison."""
    return {n for c in SLUGS_COUPES for n, v in ((COMPETITIONS.get(c) or {}).get("clubs") or {}).items()
            if isinstance(v, (list, tuple)) and len(v) == 2 and v[0] == div and v[1] == eq}


def bilan_europe_txt(nom: str, L: str = "fr") -> str:
    for c in SLUGS_COUPES:
        eu = ((COMPETITIONS.get(c) or {}).get("europe") or {}).get(nom)
        if isinstance(eu, dict) and isinstance(eu.get("n"), int) and eu["n"] > 0:
            n, v, nu, d = (eu.get(k) if isinstance(eu.get(k), int) else 0 for k in ("n", "v", "nuls", "d"))
            en = lambda k, un, plusieurs: f"{k} {un if k == 1 else plusieurs}"                         # noqa: E731
            return tx(L, f"Coupes d&#x27;Europe depuis 2011 : {pl(n, 'match', 'matchs')}, {pl(v, 'victoire')}, {pl(nu, 'nul')}, "
                         f"{pl(d, 'défaite')}, buts {_n(eu.get('bp'), 0, L)}-{_n(eu.get('bc'), 0, L)}",
                      f"European cups since 2011: {en(n, 'match', 'matches')}, {en(v, 'win', 'wins')}, {en(nu, 'draw', 'draws')}, "
                         f"{en(d, 'loss', 'losses')}, goals {_n(eu.get('bp'), 0, L)}-{_n(eu.get('bc'), 0, L)}")
    return ""


def rang_phase(div: str, nom: str, L: str = "fr") -> str:
    cl = (COMPETITIONS.get(div) or {}).get("classement") or []
    i = next((k for k, r in enumerate(cl, 1) if isinstance(r, dict) and r.get("e") == nom), None)
    if not i:
        return ""
    r = cl[i - 1]
    pts, j = (r.get(k) if isinstance(r.get(k), int) else 0 for k in ("pts", "j"))
    return tx(L, f"Phase de ligue : {i}{'er' if i == 1 else 'e'} sur {len(cl)}, {pl(pts, 'point')} en {pl(j, 'match', 'matchs')}",
              f"League phase: position {i} of {len(cl)}, {pts} point{'' if pts == 1 else 's'} from {j} match{'' if j == 1 else 'es'}")


def bloc_club(nom: str, div: str, L: str = "fr") -> str:
    """Un club sur la page d'un match de coupe : son parcours dans la coupe cette saison, sa place, son bilan européen."""
    s = stats_equipe(rows_coupe(div), nom)
    lien = f'<a href="{pre(L)}{chemin_club(nom)}">{e(nom)}</a>'
    if s:
        h = bloc_equipe(nom, s, None, L, lien=lien)
    else:
        h = f"<p><b>{lien}</b> : {tx(L, 'pas encore de match dans cette coupe cette saison.', 'no match in this cup this season yet.')}</p>"
    plus = [x for x in (rang_phase(div, nom, L), bilan_europe_txt(nom, L)) if x]
    return h + (f"<p><small>{' · '.join(plus)}</small></p>" if plus else "")


def mention_fin(m: dict, L: str = "fr") -> str:
    """« a.p. » / « t.a.b. 4-3 » d'un match de coupe terminé, ou ""."""
    if m.get("prol") == "tab":
        t = m.get("tab")
        ok = isinstance(t, (list, tuple)) and len(t) == 2 and all(isinstance(x, int) for x in t)
        return tx(L, "t.a.b.", "pens") + (f" {t[0]}-{t[1]}" if ok else "")
    return tx(L, "a.p.", "a.e.t.") if m.get("prol") == "ap" else ""


def score_juge(m: dict):
    """Le score qui juge les pronostics du temps réglementaire : à 90 minutes en coupe (None : non jugé)."""
    sc = m.get("score")
    if m.get("prol"):
        sc = m.get("s90")
    return sc if isinstance(sc, (list, tuple)) and len(sc) == 2 and all(isinstance(x, int) for x in sc) else None


ISSUES = {"btts": lambda x, y: x > 0 and y > 0, "1N": lambda x, y: x >= y, "N2": lambda x, y: x <= y, "12": lambda x, y: x != y,
          "ecart_dom2": lambda x, y: x - y >= 2, "ecart_ext2": lambda x, y: y - x >= 2}


def panneau_avant_match(m: dict, L: str = "fr") -> str:
    """Le % principal publié avant un match de coupe TERMINÉ, et s'il a vu juste — jugé sur le score à 90 minutes."""
    p = m.get("p") or {}
    k = "1n2" if "1n2" in p else next(iter(p), None)
    if not k:
        return ""
    sj = score_juge(m)
    v = p[k]
    if k == "1n2" and isinstance(v, dict) and all(isinstance(v.get(r), (int, float)) for r in "1N2"):
        fav = max("1N2", key=lambda r: v[r])
        nomf = {"1": m["dom"], "N": tx(L, "le nul", "the draw"), "2": m["ext"]}[fav]
        ligne = (f'<p class="vs"><b>{e(m["dom"])}</b> {pc(v["1"], L)} · {tx(L, "nul", "draw")} {pc(v["N"], L)} · <b>{e(m["ext"])}</b> {pc(v["2"], L)}</p>'
                 f'<p>{tx(L, "Favori de l&#x27;algo", "Algo&#x27;s favourite")} : {e(nomf)}')
        ok = None if sj is None else fav == ("1" if sj[0] > sj[1] else ("N" if sj[0] == sj[1] else "2"))
    elif isinstance(v, (int, float)) and not isinstance(v, bool) and (k in ISSUES or (k.startswith("plus") and k[4:].replace(".", "").isdigit())):
        ligne = f"<p>{e(lib(L, k))} : <b>{pc(v, L)}</b>"
        ok = None if sj is None else (ISSUES[k](*sj) if k in ISSUES else sj[0] + sj[1] > float(k[4:])) == (v >= .5)
    else:
        return ""
    verdict = "" if ok is None else (f' — <span class="{"ok" if ok else "ko"}">{tx(L, "✓ vu juste", "✓ right") if ok else tx(L, "✗ raté", "✗ missed")}</span>')
    note = ""
    if m.get("prol"):
        note = ("<p><small>" + (tx(L, f"Ce pronostic porte sur le temps réglementaire : il est jugé sur le score à 90 minutes ({sj[0]}-{sj[1]}), pas sur le score après prolongation.",
                                   f"This prediction covers regular time: it is judged on the score after 90 minutes ({sj[0]}-{sj[1]}), not on the score after extra time.") if sj is not None
                                else tx(L, "Match allé en prolongation : le score à 90 minutes n&#x27;est pas connu de nos relevés, ce pronostic (qui porte sur le temps réglementaire) n&#x27;est donc pas jugé.",
                                        "The match went to extra time: the 90-minute score is not in our records, so this prediction (which covers regular time) is not judged.")) + "</small></p>")
    return (f'<div class="panel"><h2>{tx(L, "Le % de l&#x27;algo avant le match", "The algo&#x27;s % before kick-off")}</h2>{ligne}{verdict}</p>{note}'
            f'<p><small>{tx(L, "Figé au coup d&#x27;envoi, compté dans le bilan public, erreurs comprises. Coupe d&#x27;Europe en rodage.", "Frozen at kick-off, counted in the public record, misses included. European cup, still learning.")}</small></p></div>')


def page_match_coupe(m: dict, L: str = "fr") -> tuple[str, str]:
    div = m["div"]
    comp, chemin = nom_coupe(div, L), chemin_match(m)
    rows = rows_coupe(div)
    face = sorted((r for r in rows if {r[2], r[3]} == {m["dom"], m["ext"]} and r[0] < m["date"]), key=lambda r: r[0])[-5:]
    lh = "".join(f"<li>{jour_txt(r[0], L)} : {e(r[2])} {r[4]}-{r[5]} {e(r[3])}</li>" for r in reversed(face))
    aller = m.get("aller")
    if isinstance(aller, (list, tuple)) and len(aller) == 2 and all(isinstance(x, int) for x in aller) and not lh:
        lh = f"<li>{tx(L, 'Match aller', 'First leg')} : {e(m['ext'])} {aller[1]}-{aller[0]} {e(m['dom'])}</li>"
    stats = (f'<div class="panel"><h2>{tx(L, "Les deux clubs dans cette coupe cette saison", "Both clubs in this cup this season")}</h2>'
             f'{bloc_club(m["dom"], div, L)}{bloc_club(m["ext"], div, L)}</div>'
             + (f'<div class="panel"><h2>{tx(L, "Déjà joué cette saison", "Already played this season")}</h2><ul class="l">{lh}</ul></div>' if lh else ""))
    fil = [(comp, f"/foot/{SLUGS_COUPES[div]}"), (f"{m['dom']} – {m['ext']}", chemin)]
    sc = m.get("score")
    if m.get("fini") and isinstance(sc, (list, tuple)) and len(sc) == 2 and all(isinstance(x, int) for x in sc):
        x, y = sc
        fin = mention_fin(m, L)
        fin_t = f" ({fin})" if fin else ""
        titre = tx(L, f"{m['dom']} {x}-{y} {m['ext']}{fin_t} · {comp} · résultat et % de l'algo avant le match",
                   f"{m['dom']} {x}-{y} {m['ext']}{fin_t} · {comp} · result and the algo's % before kick-off")
        desc = tx(L, f"{comp}, {jour_txt(m['date'])} : {m['dom']} {x}-{y} {m['ext']}{fin_t}. Le résultat, les buteurs et le % publié par l'algo avant le match, figé.",
                  f"{comp}, {jour_txt(m['date'], L)}: {m['dom']} {x}-{y} {m['ext']}{fin_t}. The result, the scorers and the algo's % published before the match, frozen.")
        corps = (f"<h1>{e(m['dom'])} {x}-{y} {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m, L))}</p>"
                 f"<p class=\"sc\">{x} – {y}{f' <small>{e(fin)}</small>' if fin else ''}</p>{panneau_buteurs(m, L)}{panneau_avant_match(m, L)}{panneau_chrono(m, L)}{stats}"   # 1077
                 f'<a class="cta" href="{appli(L)}">{tx(L, "Les pronostics foot du jour →", "Today&#x27;s football predictions →")}</a>')
        return chemin, page(titre, desc, chemin, corps, fil, [ev_ld(m)], L=L)
    titre = tx(L, f"Pronostic {m['dom']} – {m['ext']} ({comp}, {jour_txt(m['date'])}) · Game Set Algo",
               f"{m['dom']} vs {m['ext']} prediction ({comp}, {jour_txt(m['date'], L)}) · Game Set Algo")
    desc = tx(L, f"{m['dom']} – {m['ext']}, {comp}, {quand(m)}. Le parcours des deux clubs dans la coupe, leur forme et leur bilan européen ; le % de l'algo gratuit avec un compte.",
              f"{m['dom']} vs {m['ext']}, {comp}, {quand(m, L)}. Both clubs' run in the cup, their form and European record; the algo's % free with an account.")
    corps = (f"<h1>{tx(L, 'Pronostic', 'Prediction:')} {e(m['dom'])} – {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m, L))}{tx(L, ' (heure de Paris)', '')}</p>"
             f"{panneau_compte(m, L)}{stats}"
             f"<p><small>{tx(L, 'Coupe d&#x27;Europe en rodage : l&#x27;algo calcule chaque match à partir des résultats seuls, sans aucune cote ; ses pronostics portent sur le temps réglementaire (90 minutes).', 'European cup, still learning: the algo computes each match from results only, without any odds; its predictions cover regular time (90 minutes).')} "
             f"<a href=\"{pre(L)}/foot/bilan\">{tx(L, 'Son bilan public', 'Its public record')}</a>.</small></p>")
    return chemin, page(titre, desc, chemin, corps, fil, [ev_ld(m)], VENIR_JS, L)


def _liste_matchs(ms: list, L: str, lien: bool = True) -> str:
    out = ""
    for m in ms:
        txt = (f"{e(m['dom'])} {m['score'][0]}-{m['score'][1]} {e(m['ext'])}" + (f" ({e(mention_fin(m, L))})" if mention_fin(m, L) else "")) \
            if m.get("fini") and m.get("score") else f"{e(m['dom'])} – {e(m['ext'])}"
        quand_t = jour_txt(m["date"], L) if m.get("fini") else quand(m, L)
        out += (f'<li><a href="{pre(L)}{chemin_match(m)}">{txt}</a>' if lien else f"<li>{txt}") + f" <small>{e(nom_coupe(m['div'], L))} · {e(quand_t)}</small></li>"
    return out


def panneau_records(div: str, L: str = "fr") -> str:
    """988 : records et curiosités de la saison (plus large victoire, match le plus prolifique, plus longues séries)."""
    r = (COMPETITIONS.get(div) or {}).get("records") or {}
    lignes = ""
    for cle, lib_ in (("ecart", ("Plus large victoire", "Biggest win")), ("buts", ("Match avec le plus de buts", "Highest-scoring match"))):
        v = r.get(cle)
        if isinstance(v, (list, tuple)) and len(v) >= 5 and isinstance(v[3], int) and isinstance(v[4], int) and (cle == "buts" or v[3] != v[4]):
            lignes += f"<li>{tx(L, *lib_)} : {e(v[1])} {v[3]}-{v[4]} {e(v[2])} <small>{jour_txt(v[0], L) if isinstance(v[0], str) and len(v[0]) == 10 else ''}</small></li>"
    for cle, lib_ in (("victoires", ("victoires de suite", "wins in a row")), ("invaincu", ("matchs sans défaite", "matches unbeaten")),
                      ("sans_victoire", ("matchs sans victoire", "matches without a win"))):
        v = (r.get("series") or {}).get(cle)
        if isinstance(v, (list, tuple)) and len(v) >= 2 and isinstance(v[1], int):
            lignes += f"<li>{tx(L, 'Plus longue série', 'Longest run')} : <b>{v[1]}</b> {tx(L, *lib_)} — {e(v[0])}</li>"
    if not lignes:
        return ""
    return f'<div class="panel"><h2>{tx(L, "Records de la saison", "Season records")}</h2><ul class="l">{lignes}</ul></div>'


def panneau_saisons_joueurs(div: str, eq: str | None = None, L: str = "fr") -> str:
    """988 : les meilleurs buteurs des saisons passées — d'une compétition, ou d'une équipe (saison par saison)."""
    S = (COMPETITIONS.get(div) or {}).get("saisons_joueurs") or {}
    lignes = ""
    for sn, b in S.items():
        if not isinstance(b, dict) or not isinstance(sn, str) or len(sn) != 4:
            continue
        L2 = ((b.get("equipes") or {}).get(eq) or []) if eq else [[r[0] + f" ({r[1]})", r[2]] for r in (b.get("buteurs") or [])[:3] if isinstance(r, (list, tuple)) and len(r) >= 3]
        noms = ", ".join(f"{e(str(r[0]))} {_n(r[1], 0, L)}" for r in L2 if isinstance(r, (list, tuple)) and len(r) >= 2)
        if noms:
            lignes += f"<tr><td>20{e(sn[:2])}-{e(sn[2:])}</td><td>{noms}</td></tr>"
    if not lignes:
        return ""
    return (f'<div class="panel"><h2>{tx(L, "Meilleurs buteurs, saison par saison", "Top scorers, season by season")}</h2><table class="cp">{lignes}</table>'
            f"<p><small>{tx(L, 'D&#x27;après les tableaux publics des matchs ; un match sans chronologie ne compte pas.', 'From public match boards; a match without a timeline is not counted.')}</small></p></div>")


def page_coupe(div: str, ch: dict, matchs: list, L: str = "fr") -> tuple[str, str]:
    """La page d'une coupe : matchs à venir (sans %), résultats, phase de ligue, chiffres, joueurs, records."""
    comp, chemin, P = nom_coupe(div, L), f"/foot/{SLUGS_COUPES[div]}", pre(L)
    venir = [m for m in matchs if m.get("div") == div and not m.get("fini") and not m.get("attente") and not _fictif(m.get("dom")) and not _fictif(m.get("ext"))]
    joues = sorted([m for m in matchs if m.get("div") == div and m.get("fini") and m.get("score")], key=lambda m: m["debut"], reverse=True)
    lv, lj = _liste_matchs(venir, L), _liste_matchs(joues[:20], L)
    rows = sorted(rows_coupe(div), key=lambda r: r[0], reverse=True)[:20]
    if rows:                                              # les 20 derniers résultats de la saison ; un lien quand le match a sa page
        par = {(m["date"], m["dom"], m["ext"]): m for m in joues}
        lj = "".join(_liste_matchs([par.get((r[0], r[2], r[3]), {"div": div, "date": r[0], "dom": r[2], "ext": r[3], "score": [r[4], r[5]], "fini": True})], L,
                                   lien=(r[0], r[2], r[3]) in par) for r in rows)
    cl = [r for r in (COMPETITIONS.get(div) or {}).get("classement") or [] if isinstance(r, dict) and r.get("e")]
    tcl = "".join(f"<tr><td>{i}</td><td class=\"n\"><a href=\"{P}{chemin_club(r['e'])}\">{e(r['e'])}</a></td><td>{_n(r.get('pts'), 0, L)}</td><td>{_n(r.get('j'), 0, L)}</td>"
                  f"<td>{_n(r.get('bp'), 0, L)}-{_n(r.get('bc'), 0, L)}</td></tr>" for i, r in enumerate(cl, 1))
    publie = bool((ch or {}).get("publiables"))          # une coupe sans pronostic publié : une page de faits, sans promesse de %
    pubs = ", ".join(lib(L, x) for x in (ch or {}).get("publiables", []))
    tete = (f"<h1>{tx(L, f'Pronostics {comp} par algorithme', f'{comp} predictions by algorithm')}</h1><p class=\"sub\">"
            f"{tx(L, 'Coupe d&#x27;Europe en rodage. Le % de l&#x27;algo pour chaque match, gratuit avec un compte. Publié pour cette coupe', 'European cup, still learning. The algo&#x27;s % for every match, free with an account. Published for this cup')} : {e(pubs)}.</p>"
            if publie else
            f"<h1>{tx(L, f'{comp} : matchs, résultats et classement', f'{comp}: fixtures, results and table')}</h1><p class=\"sub\">"
            f"{tx(L, 'Les résultats, le classement et les buteurs de la saison. L&#x27;algo ne publie pas encore de pronostic pour cette coupe.', 'This season&#x27;s results, table and scorers. The algo does not publish predictions for this cup yet.')}</p>")
    corps = (tete +
             f'<div class="panel"><h2>{tx(L, "Matchs à venir", "Upcoming matches")}</h2>{f"<ul class=l>{lv}</ul>" if lv else "<p>" + tx(L, "Pas de match annoncé pour le moment.", "No match announced yet.") + "</p>"}'
             + (f'<a class="cta" href="{appli(L)}">{tx(L, "Voir les % dans l&#x27;appli →", "See the % in the app →")}</a></div>' if publie
                else f'<a class="cta" href="{appli(L)}">{tx(L, "Voir la coupe dans l&#x27;appli →", "See the cup in the app →")}</a></div>')
             + (f'<div class="panel"><h2>{tx(L, "Derniers résultats", "Latest results")}</h2><ul class="l">{lj}</ul></div>' if lj else "")
             + (f'<div class="panel"><h2>{tx(L, "Phase de ligue", "League phase")}</h2><table class="cp"><tr><th>#</th><th>{tx(L, "Club", "Club")}</th>'
                f'<th>Pts</th><th>{tx(L, "J", "P")}</th><th>{tx(L, "Buts", "Goals")}</th></tr>{tcl}</table>'
                f"<p><small>{tx(L, 'Départage : points, différence de buts, buts marqués ; le classement officiel peut différer.', 'Tie-break: points, goal difference, goals scored; the official table may differ.')}</small></p></div>" if tcl else "")
             + panneau_chiffres(div, L) + panneau_records(div, L) + panneau_joueurs(div, None, L) + panneau_saisons_joueurs(div, None, L)
             + f'<p><small>{tx(L, "Les pronostics portent sur le temps réglementaire : un match allé en prolongation est jugé sur son score à 90 minutes.", "Predictions cover regular time: a match that went to extra time is judged on its 90-minute score.")} '
               f'<a href="{P}/foot/bilan">{tx(L, "Le bilan public de l&#x27;algo", "The algo&#x27;s public record")}</a>.</small></p>')
    titre = tx(L, f"Pronostics {comp} : matchs, résultats, classement et % de l'algo · Game Set Algo",
               f"{comp} predictions: fixtures, results, table and the algo's % · Game Set Algo")
    desc = tx(L, f"{comp} : les matchs à venir, les résultats, le classement de la phase de ligue, les buteurs et le % de l'algo pour chaque match (en rodage).",
              f"{comp}: upcoming fixtures, results, the league-phase table, top scorers and the algo's % for every match (still learning).")
    if not publie:
        titre = tx(L, f"{comp} : matchs, résultats, classement et buteurs · Game Set Algo", f"{comp}: fixtures, results, table and scorers · Game Set Algo")
        desc = tx(L, f"{comp} : les matchs à venir, les résultats, le classement de la phase de ligue et les buteurs de la saison.",
                  f"{comp}: upcoming fixtures, results, the league-phase table and this season's top scorers.")
    return chemin, page(titre, desc, chemin, corps, [(comp, chemin)], L=L)


def matchs_coupe_de(noms: set, matchs: list) -> tuple[list, list]:
    """(résultats de coupe de la saison, matchs de coupe à venir) d'un club connu sous ces noms ESPN."""
    joues = []
    for c in SLUGS_COUPES:
        for r in rows_coupe(c):
            if r[2] in noms or r[3] in noms:
                joues.append({"div": c, "date": r[0], "dom": r[2], "ext": r[3], "score": [r[4], r[5]], "fini": True})
    connus = {(m.get("div"), m.get("date"), m.get("dom"), m.get("ext")): m for m in matchs if m.get("div") in SLUGS_COUPES and m.get("fini")}
    joues = [connus.get((m["div"], m["date"], m["dom"], m["ext"]), m) for m in joues]
    joues.sort(key=lambda m: m["date"], reverse=True)
    venir = [m for m in matchs if m.get("div") in SLUGS_COUPES and not m.get("fini") and not m.get("attente")
             and (m.get("dom") in noms or m.get("ext") in noms)]
    return joues, venir


def panneau_coupes_club(noms: set, matchs: list, L: str = "fr", bilan: bool = True) -> str:
    """Les matchs de Coupe d'Europe d'un club cette saison : à venir (liens, sans %) et joués."""
    joues, venir = matchs_coupe_de(noms, matchs)
    if not joues and not venir:
        return ""
    pages = {(m.get("div"), m.get("date"), m.get("dom"), m.get("ext")) for m in matchs if m.get("div") in SLUGS_COUPES and not m.get("attente")}
    h = f'<div class="panel"><h2>{tx(L, "Coupes d&#x27;Europe cette saison", "European cups this season")}</h2>'
    if venir:
        h += f'<h3>{tx(L, "À venir", "Upcoming")}</h3><ul class="l">{_liste_matchs(venir, L)}</ul>'
    if joues:
        avec = "".join(_liste_matchs([m], L, lien=(m["div"], m["date"], m["dom"], m["ext"]) in pages) for m in joues[:14])
        h += f'<h3>{tx(L, "Résultats", "Results")}</h3><ul class="l">{avec}</ul>'
    eu = next((t for t in (bilan_europe_txt(n, L) for n in sorted(noms)) if t), "") if bilan else ""
    return h + (f"<p><small>{eu}</small></p>" if eu else "") + "</div>"


def clubs_europe(matchs: list) -> list:
    """Les clubs des coupes de la saison qui ne sont reliés à AUCUN championnat publié : ils ont une page « europe »."""
    noms = set()
    for c in SLUGS_COUPES:
        noms.update(n for r in rows_coupe(c) for n in (r[2], r[3]))
        noms.update(n for n in ((COMPETITIONS.get(c) or {}).get("europe") or {}) if isinstance(n, str))
    noms.update(n for m in matchs if m.get("div") in SLUGS_COUPES and not m.get("attente") for n in (m.get("dom"), m.get("ext")) if n)
    vus, out = set(), []
    for n in sorted(noms):
        if _fictif(n) or club_relie(n) or not slug(n) or slug(n) in vus:
            continue
        vus.add(slug(n))
        out.append(n)
    return out


def page_club_europe(nom: str, matchs: list, L: str = "fr") -> tuple[str, str]:
    """Un club connu seulement par les coupes : vue minimale — ses matchs de coupe de la saison, son bilan européen,
    et son championnat quand la table des noms le relie à un championnat collecté comme données."""
    chemin = f"/foot/equipe/{PREFIXE_EUROPE}-{slug(nom)}"
    coupes = [c for c in SLUGS_COUPES if any(nom in (r[2], r[3]) for r in rows_coupe(c))
              or any(m.get("div") == c and nom in (m.get("dom"), m.get("ext")) for m in matchs)]
    sous = " · ".join(nom_coupe(c, L) for c in coupes) or tx(L, "Coupes d'Europe", "European cups")
    faits = [x for x in [rang_phase(c, nom, L) for c in coupes] + [bilan_europe_txt(nom, L)] if x]
    lien = next((v for c in SLUGS_COUPES for n, v in ((COMPETITIONS.get(c) or {}).get("clubs") or {}).items()
                 if n == nom and isinstance(v, (list, tuple)) and len(v) == 2), None)
    if lien:
        champ = (COMPETITIONS.get(lien[0]) or {})
        cl = [r for r in champ.get("classement") or [] if isinstance(r, dict)]
        i = next((k for k, r in enumerate(cl, 1) if r.get("e") == lien[1]), None)
        if champ.get("nom"):
            faits.append(tx(L, f"Championnat : {e(str(champ['nom']))}" + (f", {i}{'er' if i == 1 else 'e'} sur {len(cl)}" if i else ""),
                            f"League: {e(str(champ['nom']))}" + (f", position {i} of {len(cl)}" if i else "")))
    corps = (f"<h1>{e(nom)} : {tx(L, 'matchs de Coupe d&#x27;Europe et bilan', 'European cup matches and record')}</h1><p class=\"sub\">{e(sous)}</p>"
             + (f'<div class="panel"><h2>{tx(L, "En bref", "At a glance")}</h2><ul class="l">{"".join(f"<li>{x}</li>" for x in faits)}</ul></div>' if faits else "")
             + (panneau_coupes_club({nom}, matchs, L, bilan=False) or f'<div class="panel"><p>{tx(L, "Pas de match de coupe connu cette saison.", "No cup match known this season.")}</p></div>')
             + f'<a class="cta" href="{appli(L)}">{tx(L, "Le % de l&#x27;algo : gratuit avec un compte →", "The algo&#x27;s %: free with an account →")}</a>'
             + f"<p><small>{tx(L, 'Ce club n&#x27;appartient à aucun des championnats publiés sur le site : seuls ses matchs de coupe sont suivis ici.', 'This club is in none of the leagues published on the site: only its cup matches are tracked here.')}</small></p>")
    titre = tx(L, f"{nom} : matchs de Coupe d'Europe, résultats et bilan · Game Set Algo", f"{nom}: European cup matches, results and record · Game Set Algo")
    desc = tx(L, f"{nom} ({sous}) : prochains matchs de coupe, résultats de la saison et bilan européen depuis 2011.",
              f"{nom} ({sous}): next cup matches, this season's results and European record since 2011.")
    ld = {"@context": "https://schema.org", "@type": "SportsTeam", "name": nom, "sport": "Football"}
    fil = ([(nom_coupe(coupes[0], L), f"/foot/{SLUGS_COUPES[coupes[0]]}")] if coupes else []) + [(nom, chemin)]
    return chemin, page(titre, desc, chemin, corps, fil, [ld], L=L)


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
    corps += panneau_coupes_club(noms_espn_de(div, eq), matchs, L, bilan=False)   # 988 : ses matchs de Coupe d'Europe (club relié par la table des noms)
    corps += panneaux_equipe(div, eq, L)                  # 987 : séries, bilan européen, joueurs, saison par saison
    corps += panneau_saisons_joueurs(div, eq, L)          # 988 : meilleurs buteurs de l'équipe, saison par saison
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
    corps += panneau_chiffres(div, L) + panneau_records(div, L) + panneau_joueurs(div, None, L)      # 987 : chiffres, joueurs ; 988 : records
    corps += panneau_saisons_joueurs(div, None, L)        # 988 : les meilleurs buteurs des saisons passées
    return chemin, page(titre, desc, chemin, corps, [(comp, chemin)], L=L)


# 1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats du foot et d'avoir le taux de
# réussite ») — LE TAUX DE RÉUSSITE sur le bilan public. Règle (la même que foot/brouillon_resultats_x.py et que
# previsions_foot.bilan_direct, d'où viennent les comptes « favori_ok » / « n_1n2 ») : un pronostic est réussi si l'issue
# la plus probable annoncée (1, N ou 2, temps réglementaire ; score à 90 minutes en coupe) est l'issue réelle ; % figé au
# coup d'envoi ; matchs reportés ou annulés exclus (sans score, jamais jugés). Toujours « x sur n » ; un pourcentage
# seulement à partir de 30 matchs jugés, sinon « n < 30 : rien n'est conclu ».
SEUIL_TAUX = 30


def comptes_taux(d: dict) -> tuple[int, int]:
    """(réussis, jugés) du bloc « direct » d'une compétition (victoire / nul) ; (0, 0) si rien n'est jugé."""
    try:
        n = int(d.get("n_1n2") or 0)
    except (TypeError, ValueError):
        return 0, 0
    if n <= 0:
        return 0, 0
    ok = d.get("favori_ok")
    if not isinstance(ok, int) or isinstance(ok, bool):
        try:
            ok = int(round(float(d.get("favori_gagne")) * n / 100))      # document d'avant le 1053 : à partir du %
        except (TypeError, ValueError):
            return 0, 0
    return max(0, min(ok, n)), n


def texte_taux(ok: int, n: int, L: str = "fr") -> str:
    if n >= SEUIL_TAUX:
        return tx(L, f"{ok} sur {n} ({pc(ok / n, L)})", f"{ok} out of {n} ({pc(ok / n, L)})")
    return tx(L, f"{ok} sur {n} (n &lt; 30 : rien n'est conclu)", f"{ok} out of {n} (n &lt; 30: nothing is concluded)")


def panneau_taux(champs: dict, L: str = "fr") -> str:
    """1101 : le taux de réussite depuis le lancement, toutes compétitions réunies, et sa règle."""
    ok = n = 0
    for ch in champs.values():
        a, b = comptes_taux((ch or {}).get("direct") or {})
        ok, n = ok + a, n + b
    if not n:
        return ""
    return (f'<div class="panel"><h2>{tx(L, "Taux de réussite depuis le lancement", "Success rate since launch")}</h2><p>'
            + tx(L, f"Toutes compétitions réunies : <b>{texte_taux(ok, n, L)}</b>.", f"All competitions together: <b>{texte_taux(ok, n, L)}</b>.")
            + "</p><p><small>" + tx(L, "Un pronostic est réussi quand l'issue que l'algo voyait la plus probable (victoire de l'une ou "
                                       "l'autre équipe, ou nul, au temps réglementaire) est celle du match. Le % est figé au coup d'envoi ; "
                                       "les matchs reportés ou annulés ne comptent pas. Pas de pourcentage avant 30 matchs.",
                                       "A prediction is a success when the outcome the algo saw as most likely (either team winning, or a "
                                       "draw, in regular time) is the match outcome. The % is frozen at kick-off; postponed or cancelled "
                                       "matches do not count. No percentage before 30 matches.")
            + "</small></p></div>")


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
        if ch.get("coupe"):                                # 988 : jugé sur le score à 90 minutes ; les matchs écartés sont comptés
            ne = d.get("prolongation_ecartes") if isinstance(d.get("prolongation_ecartes"), int) else 0
            dtxt += ("<p><small>" + tx(L, "Victoire / nul et buts : jugés sur le score à 90 minutes, pas sur le score après prolongation.",
                                       "Win / draw and goals: judged on the 90-minute score, not on the score after extra time.")
                     + (" " + tx(L, f"{pl(ne, 'match allé', 'matchs allés')} en prolongation sans score à 90 minutes connu : compté{'s' if ne > 1 else ''}, non jugé{'s' if ne > 1 else ''} sur ces pronostics.",
                                 f"{ne} match{'es' if ne > 1 else ''} that went to extra time without a known 90-minute score: counted, not judged on these predictions.") if ne else "")
                     + "</small></p>")
        t_ok, t_n = comptes_taux(d)                       # 1101 : le taux de réussite (victoire / nul) depuis le lancement
        if t_n:
            dtxt += f"<p>{tx(L, 'Taux de réussite', 'Success rate')} : {texte_taux(t_ok, t_n, L)}</p>"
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
    return chemin, page(titre, desc, chemin, intro + panneau_taux(champs, L) + blocs, [(tx(L, "Bilan", "Record"), chemin)], L=L)   # 1101


# 1102 (21/12/2026, Lucas : « Créer un radar foot sur les meilleurs choix à faire, sur les vainqueurs des matchs mais
# aussi sur les différents critères où l'on est efficace. Il faut que l'on mette en avant notre algo. ») : la page
# publique du RADAR DE L'ALGO (/foot/radar, /en/foot/radar), écrite à partir du bloc « radar » de foot_libre.json
# (foot/radar_foot.py, règles dans sa docstring). Comme les pages de match (951) : aucun % d'un match à venir dans le
# HTML — RADAR_JS demande au site le fichier foot que CE visiteur a le droit de lire (sans compte : 1 carte, compte
# gratuit : 2, Plus : toutes). Les cartes déjà jugées (✅ / ❌), les compteurs du radar et les preuves sont publics.
RADAR_PAGE: list = []                                    # 1102 : [True] quand le document porte un radar (lien du pied)
# 1103 (21/12/2026, Lucas : « Oui pour les trois ») : un match n'apparaît qu'UNE fois. RADAR_JS regroupe les cartes du
# fichier lu par match (dans l'ordre de leur première carte) : les cartes visibles d'un même match (résultat + buts) dans
# un même bloc, les cartes verrouillées en une seule ligne (« 🔒 2 cartes réservées à Plus »). Le décompte gratuit
# (1 sans compte, 2 avec un compte gratuit) reste compté en cartes par foot/radar_foot.py : rien ne change côté accès.
RADAR_JS = (
    "(function(){var z=document.querySelector('.panel.radar-f');if(!z||!window.fetch)return;var fr=document.documentElement.lang!=='en',l=fr?'fr':'en';"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function p(v){return Math.round(100*v)+(fr?' %':'%');}"
    "function h2(s){try{return new Date(s).toLocaleString(fr?'fr-FR':'en-GB',{weekday:'short',hour:'2-digit',minute:'2-digit'});}catch(x){return '';}}"
    "function nv(n){return fr?(n+(n>1?' cartes réservées':' carte réservée')+' à Plus'):(n+' Plus-only card'+(n>1?'s':''));}"
    "fetch('/foot.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){"
    "var R=d&&d.radar;if(!R||!R.cartes||!R.cartes.length)return;var h='',v=0,G=[],ix={};"
    "R.cartes.forEach(function(c){var k=c.m||(c.dom+'|'+c.ext+'|'+c.debut);if(!(k in ix)){ix[k]=G.length;G.push({t:c,s:[],n:0});}"
    "var g=G[ix[k]];if(c.verrou)g.n++;else g.s.push(c);});"
    "G.forEach(function(g){var c=g.t,t='<b>'+e(c.dom)+' – '+e(c.ext)+'</b> <small>'+e((c.comp||{})[l])+' · '+e(h2(c.debut));"
    "v+=g.n;if(!g.s.length){h+='<div class=\"rc rv\">'+t+' · 🔒 '+nv(g.n)+'</small></div>';return;}"
    "h+='<div class=\"rc\">'+t+'</small>';g.s.forEach(function(x){h+='<p class=\"vs\">'+e((x.lib||{})[l])+' : <b>'+p(x.p)+'</b></p><p><small>'+e((x.preuve_txt||{})[l])+' '+e((x.taux_txt||{})[l])+'</small></p>';});"
    "if(g.n)h+='<p class=\"rv\"><small>🔒 '+nv(g.n)+'</small></p>';h+='</div>';});"
    "if(v)h+='<p><a class=\"cta\" href=\"'+(fr?'/#plus':'/?lang=en#plus')+'\">'+(fr?'Voir toutes les cartes avec Plus →':'See every card with Plus →')+'</a></p>';"
    "var q=z.querySelector('.radar-l');if(q)q.innerHTML=h;"
    "}).catch(function(){});})();")


def groupes_radar(cartes: list) -> list:
    """1103 : les cartes regroupées par match, dans l'ordre de la première carte de chaque match (même règle que
    RADAR_JS et que foot/radar_foot.groupes) → [{"m", "tete", "visibles", "verrous"}]."""
    out, ix = [], {}
    for c in cartes or []:
        k = c.get("m") or f"{c.get('dom')}|{c.get('ext')}|{c.get('debut')}"
        if k not in ix:
            ix[k] = len(out)
            out.append({"m": k, "tete": c, "visibles": [], "verrous": 0})
        g = out[ix[k]]
        if c.get("verrou"):
            g["verrous"] += 1
        else:
            g["visibles"].append(c)
    return out


def _pc_radar(v, L: str = "fr", d: int = 0) -> str:
    s = f"{v:.{d}f}"
    return s + "%" if L == "en" else s.replace(".", ",") + " %"


def texte_compteur(x: dict, L: str = "fr") -> str:
    """1102 : « 12 sur 17 » (pas de % avant 30), puis le % et son intervalle."""
    if not x or not x.get("n"):
        return tx(L, "aucune carte jugée pour l'instant", "no card judged yet")
    s = tx(L, f"{x['ok']} sur {x['n']}", f"{x['ok']} out of {x['n']}")
    if x.get("pct") is None:
        return s + tx(L, " (pas de % avant 30 cartes jugées)", " (no % before 30 judged cards)")
    return s + f" ({_pc_radar(x['pct'], L, 1)}, " + tx(L, "intervalle à 95 % ", "95% interval ") + f"{_pc_radar(x['ic'][0], L)}–{_pc_radar(x['ic'][1], L)})"


LIB_RADAR = {"1n2": ("Vainqueur", "Winner"), "1N": ("Double chance domicile ou nul", "Double chance home or draw"),
             "N2": ("Double chance nul ou extérieur", "Double chance draw or away"), "12": ("Pas de match nul", "No draw"),
             "plus1.5": ("Plus / moins de 1,5 but", "Over / under 1.5 goals"), "plus2.5": ("Plus / moins de 2,5 buts", "Over / under 2.5 goals"),
             "plus3.5": ("Plus / moins de 3,5 buts", "Over / under 3.5 goals"), "btts": ("Les deux équipes marquent", "Both teams to score")}
RAISONS_RADAR = {"publie": ("pas publié dans ce championnat", "not published in this league"),
                 "n": ("moins de 30 matchs", "fewer than 30 matches"),
                 "brier": ("pas nettement meilleur que la référence naïve", "not clearly better than the naive baseline"),
                 "calibration": ("% annoncés pas assez fidèles (écart de plus de 5 points)", "announced % not faithful enough (gap over 5 points)"),
                 "direct": ("moins bon que la référence depuis le lancement", "worse than the baseline since launch"),
                 "autre": ("autre", "other")}


def _nom_radar(div: str, L: str) -> str:
    return nom_coupe(div, L) if div in SLUGS_COUPES else CO.DIVS.get(div, div)


def page_radar(R: dict, L: str = "fr") -> tuple[str, str]:
    """1102 : la page publique du radar de l'algo."""
    chemin, P = "/foot/radar", pre(L)
    lr = 1 if L == "en" else 0
    venir = R.get("cartes") or []
    # 1103 : une seule ligne par match (le HTML ne porte aucun % : le nombre de cartes du match seulement)
    lst = "".join(f'<div class="rc"><b>{e(c.get("dom") or "")} – {e(c.get("ext") or "")}</b> <small>{e(_nom_radar(c.get("div", ""), L))}'
                  f' · {e(quand(c, L))}' + (f' · {pl(n, tx(L, "carte", "card"))}' if n > 1 else "") + '</small></div>'
                  for c, n in ((g["tete"], len(g["visibles"]) + g["verrous"]) for g in groupes_radar(venir)) if c.get("debut"))
    jour = (f'<div class="panel radar-f"><h2 style="margin-top:0">{tx(L, "Les cartes du radar", "Radar cards")}</h2>'
            f'<div class="radar-l">{lst or "<p>" + tx(L, "Aucune carte pour les matchs à venir : le radar ne retient un match que si l&#x27;algo y est très sûr de lui, sur un critère où il a fait ses preuves.", "No card for the upcoming matches: the radar only keeps a match when the algo is very sure of itself, on a criterion where it has proven itself.") + "</p>"}</div>'
            f'<p><small>{tx(L, "Le % de l&#x27;algo s&#x27;affiche ici selon ton accès : sans compte, la première carte ; avec un compte gratuit, les deux premières ; avec Plus, toutes.", "The algo&#x27;s % shows here depending on your access: without an account, the first card; with a free account, the first two; with Plus, all of them.")}</small></p></div>')
    K = R.get("compteurs") or {}
    crit = "".join(f"<li>{e(LIB_RADAR.get(k, (k, k))[lr])} : {texte_compteur(v, L)}</li>" for k, v in (K.get("criteres") or {}).items())
    bilan = (f'<div class="panel"><h2 style="margin-top:0">{tx(L, "Le bilan du radar", "The radar&#x27;s record")}</h2>'
             f'<p>{tx(L, "Toutes les cartes jugées", "All judged cards")} : <b>{texte_compteur(K, L)}</b>.</p>'
             + (f'<ul class="l">{crit}</ul>' if crit else "")
             + f'<p><small>{tx(L, "Chaque carte est figée avant le coup d&#x27;envoi, puis jugée sur le score (à 90 minutes en coupe). Toutes comptent, erreurs comprises ; un match non joué ne compte pas.", "Every card is frozen before kick-off, then judged on the score (90 minutes in cups). Every card counts, misses included; a match not played does not count.")}</small></p></div>')
    H = R.get("historique") or []
    lignes = []
    for c in H[:40]:
        r = c.get("resultat")
        ic = "✅" if r == "ok" else "❌" if r == "ko" else "⏳"
        sc = f' · {c["score"][0]}-{c["score"][1]}' if c.get("score") else ""
        lignes.append(f'<li>{ic} <b>{e(c.get("dom") or "")} – {e(c.get("ext") or "")}</b> <small>({e(_nom_radar(c.get("div", ""), L))}, '
                      f'{e(jour_txt(c.get("date") or c.get("jour") or "2026-01-01", L))})</small> : {e((c.get("lib") or {}).get(L, ""))}, '
                      f'{_pc_radar(100 * c.get("p", 0), L)}{sc}'
                      # 1103 : une carte jugée reste visible EN ENTIER pour tous (décision du 21/12/2026), preuve comprise
                      + (f'<br><small>{e((c.get("preuve_txt") or {}).get(L, ""))}</small>' if (c.get("preuve_txt") or {}).get(L) else "")
                      + '</li>')
    histo = (f'<div class="panel"><h2 style="margin-top:0">{tx(L, "Les dernières cartes jugées", "Latest judged cards")}</h2>'
             + (f'<ul class="l">{"".join(lignes)}</ul>' if lignes else f'<p>{tx(L, "Pas encore de carte jugée.", "No judged card yet.")}</p>') + "</div>")
    rows = []
    for x in R.get("efficaces") or []:
        ic = x.get("ic") or [0, 0]
        rows.append(f'<tr><td>{e(_nom_radar(x["div"], L))}</td><td>{e(LIB_RADAR.get(x["critere"], (x["critere"],) * 2)[lr])}</td>'
                    f'<td>{x["n"]}</td><td>{x.get("brier")}</td><td>{x.get("brier_naif")}</td>'
                    f'<td>{x.get("gain")} ({ic[0]} ; {ic[1]})</td><td>{x.get("cal_max")} pt</td></tr>')
    tab = (f'<table><tr><th>{tx(L, "Compétition", "Competition")}</th><th>{tx(L, "Critère", "Criterion")}</th><th>{tx(L, "Matchs", "Matches")}</th>'
           f'<th>Brier</th><th>{tx(L, "Naïf", "Naive")}</th><th>{tx(L, "Gain (IC 95 %)", "Gain (95% CI)")}</th><th>{tx(L, "Calibration", "Calibration")}</th></tr>'
           + "".join(rows) + "</table>") if rows else f'<p>{tx(L, "Aucun critère ne passe la règle aujourd&#x27;hui.", "No criterion passes the rule today.")}</p>'
    preuves = (f'<div class="panel"><h2 style="margin-top:0">{tx(L, "Où l&#x27;algo a fait ses preuves", "Where the algo has proven itself")}</h2>'
               f'<p>{tx(L, "Le radar ne regarde que ces critères. Brier : plus bas, c&#x27;est mieux ; la référence naïve annonce toujours les fréquences du championnat. Calibration : le plus grand écart entre % annoncé et % réalisé, tranche par tranche.", "The radar only looks at these criteria. Brier: lower is better; the naive baseline always announces the league frequencies. Calibration: the largest gap between announced and actual %, band by band.")}</p>{tab}</div>')
    ecartes: dict = {}
    for x in R.get("ecartes") or []:
        ecartes.setdefault(x.get("raison", "autre"), []).append(f'{_nom_radar(x["div"], L)} · {LIB_RADAR.get(x["critere"], (x["critere"],) * 2)[lr]}')
    ec = "".join(f'<li><b>{e(RAISONS_RADAR.get(k, RAISONS_RADAR["autre"])[lr])}</b> : {e(", ".join(v))}</li>' for k, v in ecartes.items())
    S = R.get("seuil") or {}
    regle = (f'<div class="panel"><h2 style="margin-top:0">{tx(L, "La règle, écrite avant le code", "The rule, written before the code")}</h2><p>'
             + tx(L, "Un critère entre au radar dans une compétition seulement s'il a été mesuré sur au moins 30 matchs (quatre saisons "
                     "rejouées comme en direct, puis le suivi depuis le lancement dès 30 matchs), s'il fait nettement mieux que la "
                     "référence naïve (l'intervalle à 95 % de son avance reste au-dessus de zéro) et si ses % sont fidèles : dans chaque "
                     "tranche de 30 matchs ou plus, l'écart entre le % annoncé et le % réalisé ne dépasse pas 5 points. "
                     f"Une carte ne sort que si l'algo annonce au moins {round(100 * S.get('p_min', 0.65))} %, au moins "
                     f"{round(100 * S.get('avance_min', 0.10))} points au-dessus de la fréquence habituelle, au plus "
                     f"{S.get('par_critere', 3)} par jour et par critère.",
                     "A criterion enters the radar in a competition only if it was measured on at least 30 matches (four seasons "
                     "replayed as if live, then live tracking since launch from 30 matches), if it does clearly better than the naive "
                     "baseline (the 95% interval of its lead stays above zero) and if its % are faithful: in every band of 30 matches "
                     "or more, the gap between announced and actual % is at most 5 points. "
                     f"A card only comes out if the algo announces at least {round(100 * S.get('p_min', 0.65))}%, at least "
                     f"{round(100 * S.get('avance_min', 0.10))} points above the usual frequency, at most {S.get('par_critere', 3)} per day "
                     "and per criterion.")
             + "</p>" + (f'<details><summary>{tx(L, "Ce qui ne passe pas, et pourquoi", "What does not pass, and why")}</summary><ul class="l">{ec}</ul></details>' if ec else "")
             + f'<p><small>{tx(L, "Des probabilités et leur bilan, jamais un conseil.", "Probabilities and their record, never advice.")}</small></p></div>')
    intro = tx(L, ("<h1>Le radar de l'algo foot</h1><p class=\"sub\">Chaque jour, les matchs où l'algo est le plus sûr de lui, "
                   "critère par critère, seulement là où il a prouvé son efficacité. Avec la preuve à côté.</p>"),
               ("<h1>The football algo's radar</h1><p class=\"sub\">Every day, the matches where the algo is most sure of itself, "
                "criterion by criterion, only where it has proven itself. With the proof alongside.</p>"))
    style = ("<style>.radar-l .rc,.radar-f .rc{border:1px solid rgba(127,127,127,.3);border-radius:12px;padding:10px 12px;margin:8px 0}"
             ".rc.rv{opacity:.75}.rc p{margin:4px 0}</style>")
    corps = (style + intro + jour + bilan + histo + preuves + regle
             + f'<p><a href="{appli(L)}">{tx(L, "Tous les matchs et le % de l&#x27;algo →", "Every match and the algo&#x27;s % →")}</a> · '
               f'<a href="{P}/foot/bilan">{tx(L, "Le bilan complet de l&#x27;algo", "The algo&#x27;s full record")}</a></p>')
    titre = tx(L, "Radar de l'algo foot : les matchs où il est le plus sûr de lui · Game Set Algo",
               "Football algo radar: the matches where it is most sure of itself · Game Set Algo")
    desc = tx(L, "Chaque jour, les matchs où l'algo foot est le plus sûr de lui, seulement sur les critères où il a prouvé son efficacité, avec la preuve et le bilan du radar.",
              "Every day, the matches where the football algo is most sure of itself, only on the criteria where it has proven itself, with the proof and the radar's record.")
    return chemin, page(titre, desc, chemin, corps, [(tx(L, "Radar", "Radar"), chemin)], script=RADAR_JS, L=L)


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


# ------------------------------------------------------------------ 1123 : les pronostics foot d'aujourd'hui
# 26/12/2026 (paquet 1123, Lucas : « surtout, travaille pour faire des visites ») — le tennis a sa page du jour (642), le
# foot n'en avait pas, alors que « pronostic foot aujourd'hui » est une façon courante de chercher. UNE page (et sa version
# anglaise), pas une vague de pages. Règles, écrites avant le code :
#   - les matchs du jour (jour de Paris) ; s'il n'y en a pas, ceux du prochain jour de matchs, et le titre le dit ;
#   - le % des SEULS matchs offerts du jour (déjà ouverts à tous dans l'appli), comme la page du jour du tennis ; les
#     autres : forme et buts de la saison, et le % gratuit avec un compte. Le générateur ne lit que la version libre ;
#   - la veille : chaque match jugé, le % publié avant, ✓ ou ✗, et le compte « x sur n » — les erreurs aussi.
CHEMIN_JOUR = "/foot/pronostics-aujourd-hui"
ORDRE_JOUR = ("CL", "F1", "E0", "SP1", "I1", "D1", "EL", "ECL", "F2", "E1")


def jour_paris(m: dict) -> str:
    return dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00")).astimezone(PARIS).date().isoformat()


def _heure(m: dict, L: str) -> str:
    d = dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00")).astimezone(PARIS)
    return f"{d.hour}:{d.minute:02d}" if L == "en" else f"{d.hour} h {d.minute:02d}"


def _affichable(m: dict) -> bool:
    return bool(m.get("div") in SLUGS or (m.get("div") in SLUGS_COUPES and not _fictif(m.get("dom")) and not _fictif(m.get("ext"))
                                          and slug(m.get("dom") or "") and slug(m.get("ext") or "")))


def pronostic_txt(m: dict, L: str) -> str | None:
    p = m.get("p") or {}
    if isinstance(p.get("1n2"), dict):
        a, b = (int(100 * p["1n2"][k] + 0.5) / 100 for k in "12")          # la somme fait toujours 100, comme dans le post X
        return f'{e(m["dom"])} {pc(a, L)} · {tx(L, "nul", "draw")} {pc(max(0, 1 - a - b), L)} · {e(m["ext"])} {pc(b, L)}'
    k = next((x for x in p if isinstance(p[x], (int, float))), None)
    return f"{e(lib(L, k))} : {pc(p[k], L)}" if k else None


def vu_juste(m: dict) -> bool | None:
    """Le pronostic principal d'un match fini, jugé comme dans l'appli ; None : pas jugé."""
    p, s = m.get("p") or {}, score_juge(m)
    if not p or not s:
        return None
    x, y = s
    if isinstance(p.get("1n2"), dict):
        return max("1N2", key=lambda r: p["1n2"][r]) == ("1" if x > y else "N" if x == y else "2")
    k = next(iter(p))
    if k == "btts" or k.startswith("plus"):
        return (p[k] >= 0.5) == ((x > 0 and y > 0) if k == "btts" else x + y > float(k[4:]))
    return None


def _forme_courte(m: dict, saison: str, L: str) -> str:
    if m["div"] not in SLUGS:
        return ""
    rows, out = lignes_saison(m["div"], saison), []
    for eq in (m["dom"], m["ext"]):
        s = stats_equipe(rows, eq)
        if s:
            out.append(f'{e(eq)} <span class="forme">{forme_html(s["forme"], L)}</span> '
                       + tx(L, f"buts {s['bm'] / s['j']:.1f} – {s['be'] / s['j']:.1f}".replace(".", ","),
                            f"goals {s['bm'] / s['j']:.1f} – {s['be'] / s['j']:.1f}"))
    return "<br><small>" + "<br>".join(out) + "</small>" if out else ""


def page_du_jour(matchs: list, saison: str, auj: dt.date, L: str = "fr") -> tuple[str, str]:
    P, j = pre(L), auj.isoformat()
    V = sorted([m for m in matchs if _affichable(m) and not m.get("fini") and not m.get("attente") and jour_paris(m) >= j], key=lambda m: m["debut"])
    F = sorted([m for m in matchs if _affichable(m) and m.get("fini") and "score" in m], key=lambda m: m["debut"])
    joues_auj = [m for m in F if jour_paris(m) == j]
    jm = j if joues_auj or not V else jour_paris(V[0])          # le jour montré : aujourd'hui, sinon le prochain jour de matchs
    M, est_auj = [m for m in V if jour_paris(m) == jm], jm == j
    d = dt.date.fromisoformat(jm)
    dtxt = f"{JOURS_EN[d.weekday()]} {d.day} {PB.MOIS_ANGLAIS[d.month - 1]}" if L == "en" else f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]}"
    G: dict = {}
    for m in M:
        G.setdefault(m["div"], []).append(m)
    divs = sorted(G, key=lambda c: ORDRE_JOUR.index(c) if c in ORDRE_JOUR else 99)
    nom = lambda c: CO.DIVS[c] if c in SLUGS else nom_coupe(c, L)
    liste = ", ".join(nom(c) for c in divs[:3])
    n = len(M)
    nb = tx(L, pl(n, "match", "matchs"), f"{n} match{'es' if n != 1 else ''}")
    vide = not M
    if L == "en":
        titre = (f"Football predictions today ({d.day} {PB.MOIS_ANGLAIS[d.month - 1]})" if est_auj else f"Football predictions for {dtxt}") + (f": {liste}" if liste else "")
        h1 = "Football predictions today" if est_auj else f"Football predictions for {dtxt}"
        desc = f"Football predictions, {dtxt}: {nb} by algorithm{', ' + liste if liste else ''}. Form, goals, 2 free matches with the % and yesterday's record."
    else:
        titre = (f"Pronostics foot aujourd'hui ({d.day} {MOIS[d.month - 1]})" if est_auj else f"Pronostics foot du {dtxt}") + (f" : {liste}" if liste else "")
        h1 = "Pronostics foot aujourd'hui" if est_auj else f"Pronostics foot du {dtxt}"
        desc = f"Pronostics foot, {dtxt} : {nb} par algorithme{', ' + liste if liste else ''}. Forme, buts, 2 matchs offerts avec le % et le bilan de la veille."
    corps = f'<h1>{e(h1)}</h1><p class="sub">{e(dtxt)} · {nb}{tx(L, " · heure de Paris", " · Paris time")}</p>'
    if not est_auj:
        corps += f'<p>{tx(L, "Pas de match aujourd&#x27;hui dans les compétitions suivies : voici le prochain jour de matchs.", "No match today in the competitions we follow: here is the next matchday.")}</p>'
    off = [(m, pronostic_txt(m, L)) for m in M if m.get("offert")]
    off = [(m, t) for m, t in off if t]
    if off:
        corps += (f'<div class="panel"><h2>{tx(L, "Les matchs offerts : le % de l&#x27;algo", "Free matches: the algo&#x27;s %")}</h2>'
                  + "".join(f'<p><b><a href="{P}{chemin_match(m)}">{e(m["dom"])} – {e(m["ext"])}</a></b> <small>{e(nom(m["div"]))}, {_heure(m, L)}</small><br>{t}</p>' for m, t in off)
                  + f'<a class="cta" href="{appli(L)}">{tx(L, "Le scénario complet de ces matchs →", "The full scenario of these matches →")}</a></div>')
    for c in divs:
        s = SLUGS.get(c) or SLUGS_COUPES[c]
        corps += (f'<div class="panel"><h2><a href="{P}/foot/{s}">{e(nom(c))}</a></h2><ul class="l">'
                  + "".join(f'<li>{_heure(m, L)} · <a href="{P}{chemin_match(m)}">{tx(L, "Pronostic ", "")}{e(m["dom"])} – {e(m["ext"])}{tx(L, "", " prediction")}</a>{_forme_courte(m, saison, L)}</li>' for m in G[c])
                  + "</ul></div>")
    if any(c in SLUGS for c in divs):
        corps += f'<p><small>{tx(L, "Pour chaque équipe : ses 5 derniers matchs, puis ses buts marqués et encaissés par match cette saison.", "For each team: its last 5 matches, then goals scored and conceded per match this season.")}</small></p>'
    if vide and not joues_auj:
        corps += f'<p>{tx(L, "Pas de match annoncé pour le moment.", "No match announced yet.")}</p>'
    ins = tx(L, "/?compte=inscription", "/?lang=en&compte=inscription")
    corps += (f'<div class="panel"><p>{tx(L, "🔓 Le % de l&#x27;algo pour chaque match est <b>gratuit avec un compte</b> : une adresse e-mail suffit, sans carte bancaire.", "🔓 The algo&#x27;s % for every match is <b>free with an account</b>: an email address is enough, no card.")}</p>'
              f'<a class="cta" href="{e(ins)}">{tx(L, "Créer mon compte gratuit", "Create my free account")} →</a></div>')
    veille = max((jour_paris(m) for m in F if jour_paris(m) < j and vu_juste(m) is not None), default=None)
    for jr, t in ((j, tx(L, "Déjà joués aujourd'hui", "Already played today")), (veille, None)):
        R = [m for m in F if jr and jour_paris(m) == jr]
        if not R:
            continue
        J = [vu_juste(m) for m in R]
        k, tot = sum(v is True for v in J), sum(v is not None for v in J)
        lig = ""
        for m, v in zip(R, J):
            pr = pronostic_txt(m, L)
            lig += (f'<li><a href="{P}{chemin_match(m)}">{e(m["dom"])} {m["score"][0]}-{m["score"][1]} {e(m["ext"])}</a>'
                    + (f'<br><small>{pr}</small>' if pr else "")
                    + ("" if v is None else f' <span class="{"ok" if v else "ko"}">{tx(L, "✓ vu juste", "✓ right") if v else tx(L, "✗ raté", "✗ missed")}</span>') + "</li>")
        corps += (f'<div class="panel"><h2>{e(t or tx(L, "Les derniers résultats : ", "Latest results: ") + jour_txt(jr, L))}</h2>'
                  + (f'<p>{tx(L, f"Pronostics justes : {k} sur {tot}. Les % étaient publiés avant les matchs.", f"Right predictions: {k} out of {tot}. The % were published before the matches.")}</p>' if tot else "")
                  + f'<ul class="l">{lig}</ul><p><a href="{P}/foot/bilan">{tx(L, "Tout le bilan, erreurs comprises →", "Full record, misses included →")}</a></p></div>')
    suite = sorted({jour_paris(m) for m in V if jour_paris(m) > jm})[:1]
    if suite:
        S = [m for m in V if jour_paris(m) == suite[0]]
        corps += (f'<div class="panel"><h2>{tx(L, "Ensuite : ", "Next: ")}{jour_txt(suite[0], L)}</h2><ul class="l">'
                  + "".join(f'<li>{_heure(m, L)} · <a href="{P}{chemin_match(m)}">{e(m["dom"])} – {e(m["ext"])}</a> <small>{e(nom(m["div"]))}</small></li>' for m in S) + "</ul></div>")
    corps += (f'<p><small>{tx(L, "L&#x27;algo part des résultats seuls (buts, tirs cadrés, forme récente), sans aucune cote. Une information, pas un conseil.", "The algo works from results only (goals, shots on target, recent form), without any odds. Information, not advice.")}</small></p>'
              f'<p><a href="{P}/tennis-predictions-today">{tx(L, "Pronostics tennis du jour", "Tennis predictions today")}</a> · <a href="{P}/nba/matchs">{tx(L, "Pronostics NBA cette nuit", "NBA predictions tonight")}</a></p>')
    ld = [{"@context": "https://schema.org", "@type": "ItemList", "name": h1, "numberOfItems": n, "itemListElement": [
        {"@type": "ListItem", "position": i, "url": f"{SITE}{P}{chemin_match(m)}", "name": f"{m['dom']} – {m['ext']}"}
        for i, m in enumerate([m for c in divs for m in G[c]], 1)]}] if M else []
    return CHEMIN_JOUR, page(titre, desc, CHEMIN_JOUR, corps, [(tx(L, "Aujourd'hui", "Today"), CHEMIN_JOUR)], ld, L=L)


def construire(doc: dict, aujourd_hui: dt.date | None = None) -> dict:
    auj = aujourd_hui or dt.date.today()
    saison = CO.saison_en_cours(auj)
    pages = {}
    # 1246 : les championnats en rodage (Pays-Bas, Portugal, Belgique, Turquie) sont sur l'appli, pas encore en pages Google
    # (décision du 17/12 : plus de nouvelle vague de pages générées) — leurs matchs ne passent pas ici.
    matchs = [m for m in doc.get("matchs", []) if m.get("div") in SLUGS or m.get("div") in SLUGS_COUPES]
    COMPETITIONS.clear()                                  # 987 : les faits des compétitions, pour les pages équipe et championnat
    COMPETITIONS.update({k: v for k, v in (doc.get("competitions") or {}).items() if isinstance(v, dict)})
    champs = doc.get("championnats", {}) or {}
    COUPES_PAGES[:] = [c for c in SLUGS_COUPES if c in champs or c in COMPETITIONS]      # 988 : les coupes ont leurs pages
    R = doc.get("radar") if isinstance(doc.get("radar"), dict) else None
    RADAR_PAGE[:] = [True] if R else []                   # 1102 : la page du radar et son lien dans le pied
    europe = clubs_europe(matchs) if COUPES_PAGES else []
    plaf = PB.SQ.Plafonds()                               # 1065 : « plus de vague » (plafond par famille)

    def age(m: dict) -> int | None:                       # 1125 : l'âge d'un match joué, en jours (seo_qualite, R8 a)
        try:
            return (auj - dt.date.fromisoformat(str(m.get("date"))[:10])).days
        except ValueError:
            return None

    decision: dict = {}                                   # 1065 : {chemin: indexable ?}, décidé en français

    def famille(L: str, c: str, texte: str, fam: str, jours: int | None = None) -> str:
        # 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces ») : seo_qualite.indexable() ; retirée, la
        # page garde tout son contenu, reçoit « noindex, follow » et sort du plan (plus bas : jamais une page noindex).
        # Le corps utile (R6) se mesure sur la page française ; l'anglaise suit la même décision.
        if L == "fr" or c not in decision:
            decision[c] = PB.SQ.indexable(fam, {"texte": PB.SQ.longueur_utile(texte), "jours": jours})
        if decision[c] and plaf.accepter(fam, L):
            return texte
        return PB.SQ.marquer_noindex(texte)
    for L in ("fr", "en"):
        P = "en/" if L == "en" else ""
        for m in matchs:
            if m.get("attente"):
                continue
            if m.get("div") in SLUGS_COUPES:               # 988 : un match de coupe (à venir : aucun %)
                if _fictif(m.get("dom")) or _fictif(m.get("ext")) or not slug(m.get("dom") or "") or not slug(m.get("ext") or ""):
                    continue
                c, t = page_match_coupe(m, L)
                pages[P + c[1:] + ".html"] = famille(L, c, t, "foot_match", age(m))
                continue
            if m.get("div") not in SLUGS:
                continue
            c, t = page_match(m, saison, L)
            pages[P + c[1:] + ".html"] = famille(L, c, t, "foot_match", age(m))
        for div in COUPES_PAGES:
            c, t = page_coupe(div, champs.get(div) or {}, matchs, L)
            pages[P + c[1:] + ".html"] = t
        for nom in europe:
            c, t = page_club_europe(nom, matchs, L)
            pages[P + c[1:] + ".html"] = famille(L, c, t, "foot_club")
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
                pages[P + c[1:] + ".html"] = famille(L, c, t, "foot_equipe")
        c, t = page_bilan(doc.get("championnats", {}), L)
        pages[P + c[1:] + ".html"] = t
        c, t = page_du_jour(matchs, saison, auj, L)        # 1123
        pages[P + c[1:] + ".html"] = t
        if R:                                              # 1102 : le radar de l'algo
            c, t = page_radar(R, L)
            pages[P + c[1:] + ".html"] = t
    jour = auj.isoformat()
    pages[SITEMAP] = PB.sitemap([("/" + k[:-5], jour) for k in sorted(pages) if k.endswith(".html")
                                 and not PB.SQ.est_noindex(pages[k])])   # 1065 : seulement les pages indexables
    return pages


def main(argv: list[str]) -> int:
    dossier = argv[0] if argv else "/tmp/foot"
    with open(os.path.join(dossier, "foot_libre.json"), encoding="utf-8") as f:
        doc = json.load(f)
    pages = construire(doc)
    import cartes_foot as CF                              # 970 : une image de partage par match
    S = CF.specs([m for m in doc.get("matchs", []) if m.get("div") in SLUGS or (m.get("div") in SLUGS_COUPES and not _fictif(m.get("dom"))
                  and not _fictif(m.get("ext")))], chemin_match, quand, dt.date.today())   # 988 : + les matchs de coupe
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
    PB.signaler_indexnow(modifiees, racine="foot", pages=pages)   # 1069 : jamais une page noindex (seo_qualite, 1065)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
