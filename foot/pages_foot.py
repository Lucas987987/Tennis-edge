#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/pages_foot.py — paquet 951 : les pages Google du foot (coffre R2, jamais le dépôt).

    python foot/pages_foot.py /tmp/foot          # lit /tmp/foot/foot_libre.json (écrit par previsions_foot.py)
    python foot/pages_foot.py /tmp/foot --local /tmp/pages   # écrit les pages dans un dossier (essai)

Pages (français) :
  /foot/match/<championnat>-<date>-<domicile>-<extérieur>   un match à venir ou joué
  /foot/<championnat>                                       ligue-1, premier-league, bundesliga, serie-a, liga, ligue-2, championship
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
LIB = {"1n2": "Victoire / nul", "plus1.5": "Plus de 1,5 but", "plus2.5": "Plus de 2,5 buts",
       "plus3.5": "Plus de 3,5 buts", "btts": "Les deux équipes marquent"}
PIED = ("Résultats : football-data.co.uk. Game Set Algo publie ses calculs avant chaque match, les fige au coup "
        "d'envoi et les compare ensuite au résultat ; l'algo n'utilise aucune cote. " + PB.MENTION_JEU)
CSS = PB.CSS + ".vs{font-size:1.15rem}.forme b{display:inline-block;width:22px;text-align:center;border-radius:5px;margin-right:2px;color:#141225}.forme .V{background:#45F0A0}.forme .N{background:#E8B931}.forme .D{background:#FF6B86}"

e = html.escape


def slug(txt: str, n: int = 50) -> str:
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:n].strip("-")


def chemin_match(m: dict) -> str:
    return f"/foot/match/{SLUGS[m['div']]}-{m['date']}-{slug(m['dom'])}-{slug(m['ext'])}"


def quand(m: dict) -> str:
    d = dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00")).astimezone(PARIS)
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year} à {d.hour} h {d.minute:02d}"


def jour_txt(date: str) -> str:
    d = dt.date.fromisoformat(date)
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def pl(n: int, mot: str, plusieurs: str | None = None) -> str:
    return f"{n} {mot if n <= 1 else (plusieurs or mot + 's')}"


def pc(v: float) -> str:
    return f"{round(100 * v)} %"


# ------------------------------------------------------------------ statistiques des équipes (résultats publics)
def lignes_saison(div: str, saison: str) -> list:
    return CO.charger(div)["saisons"].get(saison, [])


def stats_equipe(rows: list, eq: str) -> dict | None:
    ms = [r for r in rows if eq in (r[2], r[3])]
    if not ms:
        return None
    v = n = d = bm = be = o25 = btts = 0
    forme = []
    for r in sorted(ms, key=lambda r: r[0]):
        dom = r[2] == eq
        a, b = (r[4], r[5]) if dom else (r[5], r[4])
        bm += a
        be += b
        o25 += a + b > 2
        btts += a > 0 and b > 0
        res = "V" if a > b else ("N" if a == b else "D")
        v += res == "V"
        n += res == "N"
        d += res == "D"
        forme.append((res, r[3] if dom else r[2], dom, a, b, r[0]))
    j = len(ms)
    return {"j": j, "v": v, "n": n, "d": d, "pts": 3 * v + n, "bm": bm, "be": be, "o25": o25 / j, "btts": btts / j,
            "forme": forme[-5:]}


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
def page(titre: str, desc: str, chemin: str, corps: str, fil=None, ld=None, script: str = "") -> str:
    etapes = [("Game Set Algo", "/"), ("Foot", "/foot")] + list(fil or [])
    visible = " › ".join(f'<a href="{e(c)}">{e(n)}</a>' for n, c in etapes[:-1]) + f" › <span>{e(etapes[-1][0])}</span>"
    lds = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + c} for i, (n, c) in enumerate(etapes, 1)]}]
    lds += list(ld or [])
    ldt = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/")
                  + "</script>" for x in lds)
    nav = " · ".join(f'<a href="/foot/{s}">{e(CO.DIVS[d])}</a>' for d, s in SLUGS.items())
    url = SITE + chemin
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}">
<meta name="theme-color" content="#0E0A24"><meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}"><meta property="og:type" content="article"><meta property="og:site_name" content="Game Set Algo">
<meta property="og:locale" content="fr_FR"><meta property="og:image" content="{SITE}/partage.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/icone-192.png">{ldt}<style>{CSS}</style></head><body><div class="w">
<header><img src="/mascotte/logo-duo.svg" alt="" width="30" height="30"><a href="/foot">Game Set Algo · foot</a></header>
<nav class="fil" aria-label="Fil d'Ariane">{visible}</nav>{corps}
<footer><p><a href="/foot">Pronostics foot du jour</a> · {nav} · <a href="/foot/bilan">Bilan de l'algo</a> · <a href="/">Tennis</a> · <a href="/basket">Basket</a></p><p>{e(PIED)}</p></footer>
</div>{('<script>' + script + '</script>') if script else ''}</body></html>
"""


# Le % d'un match à venir n'est jamais dans le HTML : ce script le demande au site avec les droits du visiteur.
VENIR_JS = (
    "(function(){var z=document.querySelector('.panel.prono-f[data-id]');if(!z||!window.fetch)return;"
    "function e(s){return String(s==null?'':s).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c];});}"
    "function p(v){return Math.round(100*v)+' %';}"
    "var L={'plus1.5':'Plus de 1,5 but','plus2.5':'Plus de 2,5 buts','plus3.5':'Plus de 3,5 buts','btts':'Les deux équipes marquent'};"
    "fetch('/foot.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){"
    "var m=((d&&d.matchs)||[]).filter(function(x){return x.id===z.getAttribute('data-id')&&x.p;})[0];if(!m)return;"
    "var h='',k;if(m.p['1n2']){var q=m.p['1n2'];h+='<p class=\"vs\"><b>'+e(m.dom)+'</b> '+p(q['1'])+' · nul '+p(q['N'])+' · <b>'+e(m.ext)+'</b> '+p(q['2'])+'</p>';}"
    "for(k in L){if(typeof m.p[k]==='number')h+='<p>'+L[k]+' : <b>'+p(m.p[k])+'</b></p>';}"
    "z.innerHTML='<h2 style=\"margin-top:0\">Le % de l\\'algo</h2>'+h+'<a class=\"cta\" href=\"/foot\">Voir le match dans l\\'appli →</a>';"
    "}).catch(function(){});})();")


def panneau_compte(m: dict) -> str:
    return (f'<div class="panel prono-f" data-id="{e(m["id"])}"><h2 style="margin-top:0">Le % de l\'algo</h2>'
            "<p>🔓 Le % de l'algo pour ce match est <b>gratuit avec un compte</b> (une adresse e-mail suffit). "
            "<b>Compte gratuit : 3 jours d'accès Plus offerts</b> (buts attendus, scores probables, plus/moins, "
            "les deux équipes marquent), sans carte bancaire ni abonnement à activer.</p>"
            '<p><a class="cta" href="/?compte=inscription">Créer mon compte gratuit →</a> '
            '<a href="/?compte=connexion">J\'ai déjà un compte</a></p></div>')


def bloc_equipe(nom: str, s: dict | None) -> str:
    if not s:
        return f"<p><b>{e(nom)}</b> : pas encore de match cette saison dans nos données.</p>"
    forme = "".join(f'<b class="{r}" title="{e(("contre " if dom else "chez ") + adv)} {a}-{b}">{r}</b>'
                    for r, adv, dom, a, b, _ in s["forme"])
    return (f"<p><b>{e(nom)}</b> · {pl(s['j'], 'match', 'matchs')} : {pl(s['v'], 'victoire')}, {pl(s['n'], 'nul')}, "
            f"{pl(s['d'], 'défaite')} · {pl(s['bm'], 'but marqué', 'buts marqués')}, {pl(s['be'], 'encaissé')}<br><span class=\"forme\">{forme}</span> "
            f"<small>(5 derniers)</small><br>Plus de 2,5 buts : {pc(s['o25'])} de ses matchs · "
            f"les deux équipes marquent : {pc(s['btts'])}</p>")


def page_match(m: dict, saison: str) -> tuple[str, str]:
    rows = lignes_saison(m["div"], saison)
    comp, chemin = CO.DIVS[m["div"]], chemin_match(m)
    sd, se = stats_equipe(rows, m["dom"]), stats_equipe(rows, m["ext"])
    h2h = face_a_face(m["div"], m["dom"], m["ext"])
    lh = "".join(f"<li>{jour_txt(r[0])} : {e(r[2])} {r[4]}-{r[5]} {e(r[3])}</li>" for r in reversed(h2h))
    stats = (f'<div class="panel"><h2>Forme et statistiques cette saison</h2>{bloc_equipe(m["dom"], sd)}'
             f'{bloc_equipe(m["ext"], se)}</div>'
             + (f'<div class="panel"><h2>Derniers face-à-face</h2><ul class="l">{lh}</ul></div>' if lh else ""))
    fil = [(comp, f"/foot/{SLUGS[m['div']]}"), (f"{m['dom']} – {m['ext']}", chemin)]
    ev = {"@context": "https://schema.org", "@type": "SportsEvent", "name": f"{m['dom']} – {m['ext']}",
          "startDate": m["debut"], "sport": "Football",
          "homeTeam": {"@type": "SportsTeam", "name": m["dom"]}, "awayTeam": {"@type": "SportsTeam", "name": m["ext"]},
          "location": {"@type": "Place", "name": f"Domicile de {m['dom']}"},
          "eventStatus": "https://schema.org/EventScheduled"}
    if m.get("fini") and "score" in m:
        x, y = m["score"]
        pub = ""
        q = (m.get("p") or {}).get("1n2")
        if q:
            fav = max("1N2", key=lambda k: q[k])
            res = "1" if x > y else ("N" if x == y else "2")
            nomf = {"1": m["dom"], "N": "le nul", "2": m["ext"]}[fav]
            pub = (f'<div class="panel"><h2>Le % de l\'algo avant le match</h2><p class="vs"><b>{e(m["dom"])}</b> '
                   f'{pc(q["1"])} · nul {pc(q["N"])} · <b>{e(m["ext"])}</b> {pc(q["2"])}</p><p>Favori de l\'algo : '
                   f'{e(nomf)} — <span class="{"ok" if fav == res else "ko"}">{"✓ vu juste" if fav == res else "✗ raté"}'
                   "</span></p><p><small>Figé au coup d'envoi, compté dans le bilan public, erreurs comprises.</small></p></div>")
        else:
            k = next(iter((m.get("p") or {})), None)
            if k:
                v = m["p"][k]
                ok = (x + y > float(k[4:])) if k.startswith("plus") else (x > 0 and y > 0)
                pub = (f'<div class="panel"><h2>L\'algo avant le match</h2><p>{LIB[k]} : <b>{pc(v)}</b> — '
                       f'<span class="{"ok" if (v >= .5) == ok else "ko"}">{"✓ vu juste" if (v >= .5) == ok else "✗ raté"}</span></p></div>')
        titre = f"{m['dom']} {x}-{y} {m['ext']} · {comp} · le % de l'algo avant le match"
        desc = (f"{comp}, {jour_txt(m['date'])} : {m['dom']} {x}-{y} {m['ext']}. Le % publié par l'algo avant le "
                "match, figé, et le résultat.")
        corps = (f"<h1>{e(m['dom'])} {x}-{y} {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m))}</p>"
                 f"<p class=\"sc\">{x} – {y}</p>{pub}{stats}"
                 '<a class="cta" href="/foot">Les pronostics foot du jour →</a>')
        ev["eventStatus"] = "https://schema.org/EventScheduled"
        return chemin, page(titre, desc, chemin, corps, fil, [ev])
    titre = f"Pronostic {m['dom']} – {m['ext']} ({comp}, {jour_txt(m['date'])}) · Game Set Algo"
    desc = (f"{m['dom']} – {m['ext']}, {comp}, {quand(m)}. Forme, buts, plus de 2,5 buts et les deux équipes "
            "marquent cette saison ; le % de l'algo gratuit avec un compte.")
    corps = (f"<h1>Pronostic {e(m['dom'])} – {e(m['ext'])}</h1><p class=\"sub\">{e(comp)} · {e(quand(m))} (heure de Paris)</p>"
             f"{panneau_compte(m)}{stats}"
             "<p><small>L'algo calcule chaque match à partir des résultats seuls (buts et tirs cadrés, les matchs "
             "récents pesant plus lourd), sans aucune cote. <a href=\"/foot/bilan\">Son bilan public</a>.</small></p>")
    return chemin, page(titre, desc, chemin, corps, fil, [ev], VENIR_JS)


def tableau_calibration(cal: list) -> str:
    if not cal:
        return ""
    lignes = "".join(f"<tr><td>{t['tranche']} %</td><td>{t['n']}</td><td>{t['annonce']} %</td><td>{t['realise']} %</td></tr>"
                     for t in cal)
    return f"<table><tr><th>Tranche</th><th>Cas</th><th>Annoncé</th><th>Réalisé</th></tr>{lignes}</table>"


def page_championnat(div: str, ch: dict, matchs: list, saison: str) -> tuple[str, str]:
    comp, chemin = CO.DIVS[div], f"/foot/{SLUGS[div]}"
    venir = [m for m in matchs if m["div"] == div and not m.get("fini") and not m.get("attente")]
    joues = sorted([m for m in matchs if m["div"] == div and m.get("fini")], key=lambda m: m["debut"], reverse=True)
    lv = "".join(f'<li><a href="{chemin_match(m)}">{e(m["dom"])} – {e(m["ext"])}</a> <small>{e(quand(m))}</small></li>'
                 for m in venir)
    lj = "".join(f'<li><a href="{chemin_match(m)}">{e(m["dom"])} {m["score"][0]}-{m["score"][1]} {e(m["ext"])}</a> '
                 f'<small>{jour_txt(m["date"])}</small></li>' for m in joues[:20])
    rows = lignes_saison(div, saison)
    cl = classement(rows) if rows else []
    tcl = "".join(f"<tr><td>{i}</td><td class=\"n\">{e(eq)}</td><td>{s['pts']}</td><td>{s['j']}</td>"
                  f"<td>{s['bm']}-{s['be']}</td><td>{pc(s['o25'])}</td><td>{pc(s['btts'])}</td></tr>"
                  for i, (eq, s) in enumerate(cl, 1))
    h = ch.get("historique", {})
    pubs = ", ".join(LIB[x] for x in ch.get("publiables", [])) or "aucun pour l'instant"
    corps = (f"<h1>Pronostics {e(comp)} par algorithme</h1><p class=\"sub\">Le % de l'algo pour chaque match, gratuit "
             f"avec un compte. Publié pour ce championnat : {e(pubs)}.</p>"
             f'<div class="panel"><h2>Matchs à venir</h2>{f"<ul class=l>{lv}</ul>" if lv else "<p>Pas de match annoncé pour le moment.</p>"}'
             '<a class="cta" href="/foot">Voir les % dans l\'appli →</a></div>'
             + (f'<div class="panel"><h2>Derniers résultats</h2><ul class="l">{lj}</ul></div>' if lj else "")
             + (f'<div class="panel"><h2>Classement et profil des équipes</h2><table class="cp"><tr><th>#</th><th>Équipe</th>'
                f'<th>Pts</th><th>J</th><th>Buts</th><th>+2,5</th><th>Les deux marquent</th></tr>{tcl}</table>'
                "<p><small>Calculé à partir des résultats connus ; « +2,5 » : part des matchs de l'équipe avec au "
                "moins 3 buts.</small></p></div>" if tcl else "")
             + (f'<div class="panel"><h2>Le bilan de l\'algo en {e(comp)}</h2><p>Sur {h.get("n")} matchs rejoués '
                f'({e(h.get("saisons", ""))}), le favori de l\'algo a gagné {h.get("favori_gagne")} % du temps. '
                f'Score de Brier 1N2 : {h.get("brier_1n2")} (référence naïve : {h.get("brier_1n2_naif")} ; plus bas = '
                f'mieux).</p>{tableau_calibration(h.get("calibration_1n2", []))}<p><a href="/foot/bilan">Tout le bilan →</a></p></div>'
                if h.get("n") else ""))
    titre = f"Pronostics {comp} : le % de l'algo pour chaque match · Game Set Algo"
    desc = (f"Pronostics {comp} par algorithme : victoire, nul, plus de 2,5 buts, les deux équipes marquent. "
            "Classement, forme et bilan public de l'algo.")
    return chemin, page(titre, desc, chemin, corps, [(comp, chemin)])


def page_bilan(champs: dict) -> tuple[str, str]:
    chemin, blocs = "/foot/bilan", ""
    for div, ch in champs.items():
        h, d = ch.get("historique", {}), ch.get("direct", {})
        if not h.get("n"):
            continue
        if d.get("rodage", True):
            suite = " (en rodage : rien n'est conclu avant 30)."
        else:
            suite = (f", favori de l'algo gagnant {d.get('favori_gagne')} %, Brier {d.get('brier_1n2')}" if d.get("n_1n2") else "")
            suite += "".join(f", {LIB.get(k, k).lower()} : vu juste {x['vu_juste']} %" for k, x in d.get("marches", {}).items()) + "."
        dtxt = f"<p>Depuis le lancement : {pl(d.get('n', 0), 'match jugé', 'matchs jugés')}{suite}</p>"
        blocs += (f'<div class="panel"><h2>{e(CO.DIVS[div])}</h2><p>Saisons rejouées {e(h.get("saisons", ""))} : '
                  f'{h["n"]} matchs, favori de l\'algo gagnant {h["favori_gagne"]} %, Brier 1N2 {h["brier_1n2"]} '
                  f'(référence naïve {h["brier_1n2_naif"]}).</p>{tableau_calibration(h.get("calibration_1n2", []))}'
                  + ("" if "1n2" in ch.get("publiables", []) else "<p><small>Victoire / nul non publié dans ce championnat : "
                     "sa calibration n'a pas passé le contrôle ; seuls les pronostics de buts y sont publiés.</small></p>")
                  + f'{dtxt}'
                  f'<p><small>Publié : {e(", ".join(LIB[x] for x in ch.get("publiables", [])) or "rien pour l’instant")}.</small></p></div>')
    corps = ("<h1>Le bilan public de l'algo foot</h1><p class=\"sub\">Quand l'algo annonce 60 %, est-ce que ça arrive "
             "6 fois sur 10 ? Chaque tranche compare le % annoncé à ce qui s'est réellement passé.</p>"
             "<div class=\"panel\"><p>Les saisons 2022-23 à 2025-26 ont été rejouées comme en direct : chaque lundi, "
             "l'algo n'apprenait que des matchs déjà joués, puis prédisait la semaine. Un marché n'est publié dans un "
             "championnat que s'il bat une référence naïve (les fréquences du championnat) sur au moins 1 000 matchs, "
             "dans chaque moitié de la période, sans être moins bien calibré. Depuis le lancement, chaque % est figé "
             "au coup d'envoi puis comparé au résultat : tous les matchs comptent, erreurs comprises.</p></div>" + blocs)
    return chemin, page("Bilan de l'algo foot : % annoncé contre % réalisé · Game Set Algo",
                        "Le bilan public de l'algo foot, championnat par championnat : calibration, score de Brier, "
                        "favori gagnant. Tous les matchs comptent.", chemin, corps, [("Bilan", chemin)])


def construire(doc: dict, aujourd_hui: dt.date | None = None) -> dict:
    auj = aujourd_hui or dt.date.today()
    saison = CO.saison_en_cours(auj)
    pages = {}
    matchs = doc.get("matchs", [])
    for m in matchs:
        if m.get("attente") or m.get("div") not in SLUGS:
            continue
        c, t = page_match(m, saison)
        pages[c[1:] + ".html"] = t
    for div, ch in doc.get("championnats", {}).items():
        if div in SLUGS:
            c, t = page_championnat(div, ch, matchs, saison)
            pages[c[1:] + ".html"] = t
    c, t = page_bilan(doc.get("championnats", {}))
    pages[c[1:] + ".html"] = t
    jour = auj.isoformat()
    pages[SITEMAP] = PB.sitemap([("/" + k[:-5], jour) for k in sorted(pages) if k.endswith(".html")])
    return pages


def main(argv: list[str]) -> int:
    dossier = argv[0] if argv else "/tmp/foot"
    with open(os.path.join(dossier, "foot_libre.json"), encoding="utf-8") as f:
        doc = json.load(f)
    pages = construire(doc)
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
    PB.publier(r2, pages, modifiees=modifiees, cle_etat=CLE_ETAT, plan_site=SITEMAP, nom="Pages du foot")
    PB.signaler_indexnow(modifiees, racine="foot")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
