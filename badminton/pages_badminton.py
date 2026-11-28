#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pages_badminton.py — PAGES DE RÉFÉRENCEMENT DU BADMINTON (27/11/2026, paquet 521, Lucas : « les pages pour Google par
match et par joueur »). Même principe que le tennis de table (tennis_de_table/pages_tt.py, paquet 514).

Seulement des matchs TERMINÉS et jugés (le pronostic figé à l'heure prévue, le résultat, juste ou faux) : rien d'un
match à venir. Pages en français, statiques, envoyées directement à R2 (site/algo/badminton/…) par
pronostics_badminton.py à chaque passage, au fil des matchs jugés (aucun commit) :
  /badminton/match/<numéro>     un match terminé : % de l'algo avant le match, résultat (points de chaque manche), verdict ;
  /badminton/joueur/<nom>       un joueur (à partir de MIN_JOUEUR matchs jugés) : bilan de l'algo sur ses matchs, ses
                                derniers matchs ; en double, chacun des deux joueurs de la paire (comme l'Elo) ;
  /badminton/matchs, /badminton/joueurs  les index ;
  /sitemap-bad.xml              le plan de ces pages (annoncé dans robots.txt par le worker).
Le suivi des joueurs vit au coffre privé (prive/badminton/pages.json). Au premier passage, les matchs déjà archivés
depuis novembre 2026 sont rattrapés par lots de RATTRAPAGE. Un joueur est reconnu par son nom. Aucun conseil.

28/11/2026 (paquet 547, Lucas : « pages en anglais pour le badminton et le ping-pong », « une page par tournoi de
badminton… on peut chercher « Syed Modi 2026 » et tomber sur nous ») :
  /badminton/tournoi/<nom-année>  un tournoi (à partir de MIN_TOURNOI matchs jugés) : le % de l'algo et le résultat de
                                ses matchs, le compte par épreuve ; /badminton/tournois l'index ;
  /en/badminton/…               les mêmes pages en anglais (mêmes adresses précédées de /en), reliées par hreflang ;
                                le plan du site les contient toutes. Toujours rien d'un match à venir.
"""
import datetime as dt
import html
import json
import re
import unicodedata

SITE = 'https://gamesetalgo.com'
BASE = '/badminton'
CLE_ETAT = 'prive/badminton/pages.json'
PREFIXE = 'site/algo/badminton/'
CLE_SITEMAP = 'site/algo/sitemap-bad.xml'
MIN_JOUEUR = 3                    # matchs jugés pour avoir une page joueur
DERNIERS = 20                     # matchs gardés par joueur
RATTRAPAGE = 800                  # matchs archivés rattrapés par passage
DEBUT = (2026, 11)                # premier mois de l'archive
INDEX_MATCHS = 300                # matchs sur la page « matchs »
SITEMAP_JOURS = 90                # pages de match dans le plan : les 90 derniers jours (les joueurs : toutes)
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November',
          'December')
EPREUVES_EN = {'simple messieurs': "men's singles", 'simple dames': "women's singles", 'double messieurs': "men's doubles",
               'double dames': "women's doubles", 'double mixte': 'mixed doubles'}
LANGUES = ('fr', 'en')            # 547 : chaque page en français et en anglais (/en/badminton/…)
MIN_TOURNOI = 5                   # 547 : matchs jugés pour avoir une page tournoi
TOURNOI_MATCHS = 400              # 547 : matchs listés sur une page tournoi (les plus récents)
RATTRAPAGE_547 = 250              # 547 : matchs archivés relus par passage pour les tournois et l'anglais
LOT_JOUEURS_EN = 300              # 547 : pages joueur déjà là, refaites (avec l'anglais) par passage
PLAFOND_PLAN = 45000              # adresses dans le plan du site (la limite est 50 000)
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo('Europe/Paris')
except Exception:  # noqa: BLE001
    PARIS = dt.timezone(dt.timedelta(hours=1))

e = html.escape


LETTRES = str.maketrans({'ł': 'l', 'Ł': 'L', 'ø': 'o', 'Ø': 'O', 'đ': 'd', 'Đ': 'D', 'ß': 'ss', 'æ': 'ae', 'œ': 'oe', 'ı': 'i'})


def slug(nom):
    s = unicodedata.normalize('NFD', str(nom or '').translate(LETTRES)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:80] or 'joueur'


def cle_joueur(nom):
    return slug(nom)


def tournoi_fr(t, epreuve=None):
    court = re.sub(r',\s*(MS|WS|MD|WD|XD|Men|Women|Mixed)\b.*$', '', str(t or ''), flags=re.I).strip()
    return f"{court} · {epreuve}" if epreuve else court


def joueurs(nom):
    """Les joueurs d'un camp : le nom seul en simple, les deux noms de la paire en double (« A / B »)."""
    L = [x.strip() for x in str(nom or '').split('/') if x.strip()]
    return L if len(L) == 2 else [str(nom or '').strip()]


def date_fr(t):
    d = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).astimezone(PARIS)
    return f"{d.day} {MOIS[d.month - 1]} {d.year} à {d.hour} h {d.minute:02d}"


def date_en(t):
    d = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).astimezone(PARIS)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year} at {d.hour}:{d.minute:02d} (Paris time)"


def date_l(t, L):
    return date_en(t) if L == 'en' else date_fr(t)


def jour(t, L='fr'):
    """547 : la date seule."""
    d = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).astimezone(PARIS)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}" if L == 'en' else f"{d.day} {MOIS[d.month - 1]} {d.year}"


def epreuve_l(ep, L):
    ep = str(ep or '')
    return EPREUVES_EN.get(ep, ep) if L == 'en' else ep


def base(L):
    return '/en' + BASE if L == 'en' else BASE


def accueil(L):
    """La page du jour (elle lit ?lang=en)."""
    return BASE + '?lang=en' if L == 'en' else BASE


def prefixe(L):
    return 'site/algo/en/' + PREFIXE[len('site/algo/'):] if L == 'en' else PREFIXE


def alternes(chemin):
    """547 : (adresse française, adresse anglaise) d'une page."""
    fr = chemin[3:] if chemin.startswith('/en/') else chemin
    return fr, '/en' + fr


AN = re.compile(r'\b(?:19|20)\d\d\b')


def nom_tournoi(x):
    """547 : le tournoi et son année (« Syed Modi International 2026 ») ; l'année est celle du match (heure de Paris)."""
    court = tournoi_fr(x.get('tournoi'))
    if not court:
        return ''
    if AN.search(court):
        return court
    return f"{court} {dt.datetime.fromtimestamp(int(x['t']), dt.timezone.utc).astimezone(PARIS).year}"


def slug_tournoi(nom):
    s = unicodedata.normalize('NFD', str(nom or '').translate(LETTRES)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:100]


def score(x):
    h = sum(1 for a, b in x.get('manches') or [] if a > b)
    a = sum(1 for p, q in x.get('manches') or [] if q > p)
    return h, a


CSS = """:root{--bg:#0E0A24;--panel:#191338;--ink:#F4F1FF;--dim:#A9A2CC;--ok:#3ee08a;--ko:#ff6b7d;--ball:#D4FF3A;--line:rgba(255,255,255,.12)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.w{max-width:760px;margin:0 auto;padding:14px}header{display:flex;gap:10px;align-items:center;margin-bottom:10px}
header a{color:var(--ink);text-decoration:none;font-weight:700}.b{width:18px;height:18px;border-radius:50%;background:var(--ball);display:inline-block}
a{color:#2EE6FF}h1{font-size:1.5rem;line-height:1.2;margin:14px 0 6px}.sub{color:var(--dim);margin:0 0 12px}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:12px 14px;margin:12px 0}
.ok{color:var(--ok)}.ko{color:var(--ko)}ul.l{padding-left:18px}ul.l li{margin:6px 0}small{color:var(--dim)}
.fav{background:none;border:1px solid var(--ball);color:inherit;border-radius:999px;padding:6px 14px;font:inherit;cursor:pointer}.fav[aria-pressed="true"]{color:var(--ball)}.fav-msg{font-size:.85rem}
.part{display:inline-block;margin:8px 0 0 8px;background:transparent;color:inherit;border:1px solid var(--line);font:inherit;font-weight:600;padding:8px 14px;border-radius:999px;cursor:pointer}
.cta{display:inline-block;margin-top:8px;background:var(--ball);color:#141225;font-weight:600;padding:9px 15px;border-radius:999px;text-decoration:none}
footer{color:var(--dim);font-size:.8rem;margin-top:24px}"""
# 28/11/2026 (paquet 536) : la page compte sa visite (anonyme, sans cookie) seulement après un signe humain — toucher,
# clic, touche, défilement réels ou 20 s visible ; jamais un navigateur piloté. Les robots ne font plus les statistiques.
HUMAIN_JS = "(function(){var p=location.pathname,m=p.match(/^\\/(?:en\\/)?(?:(tennis-de-table|badminton)\\/)?(match|joueur|tournoi|bilan)\\//),t=m?'page_'+m[2]+(m[1]==='tennis-de-table'?'_tt':m[1]==='badminton'?'_bad':''):/^\\/tennis-de-table\\/?$/.test(p)?'accueil_tt':/^\\/badminton\\/?$/.test(p)?'accueil_bad':'';if(!t||navigator.webdriver||!/(^|\\.)gamesetalgo\\.com$/.test(location.hostname))return;var ok=0,v=0;function go(){if(ok)return;ok=1;var b={e:{},h:1,l:document.documentElement.lang==='en'?'en':'fr'};b.e[t]=1;try{var d=document.referrer?new URL(document.referrer).hostname:'';if(d&&d!==location.hostname)b.r=d}catch(x){}var c=JSON.stringify(b);try{if(navigator.sendBeacon&&navigator.sendBeacon('/stats/evt',new Blob([c],{type:'application/json'})))return}catch(x){}fetch('/stats/evt',{method:'POST',body:c,headers:{'Content-Type':'application/json'},keepalive:true,credentials:'omit'}).catch(function(){})}['pointerdown','touchstart','keydown','wheel','scroll'].forEach(function(n){addEventListener(n,function(x){if(x.isTrusted)go()},{passive:true})});var i=setInterval(function(){if(ok)return clearInterval(i);if(document.visibilityState==='visible'&&++v>=4)go()},5000)})();"
# 539 : bouton « Partager » des pages match — le partage du téléphone, sinon le lien copié ; compté (anonyme)
PARTAGE_JS = ("(function(){document.querySelectorAll('[data-partage]').forEach(function(x){x.addEventListener('click',function(){"
              "var u=location.href.split('#')[0],t=document.title,ok=function(){try{var c=JSON.stringify({e:{partage:1},h:1});"
              "if(/(^|\\.)gamesetalgo\\.com$/.test(location.hostname)&&navigator.sendBeacon)navigator.sendBeacon('/stats/evt',new Blob([c],{type:'application/json'}))}catch(z){}};"
              "if(navigator.share){navigator.share({title:t,url:u}).then(ok).catch(function(){});return}"
              "if(navigator.clipboard)navigator.clipboard.writeText(u).then(function(){ok();x.textContent=document.documentElement.lang==='en'?'✓ Link copied':'✓ Lien copié'})})})})();")
BOUTON_PARTAGE = '<button class="part" type="button" data-partage>📤 Partager</button>'
BOUTON_SHARE = '<button class="part" type="button" data-partage>📤 Share</button>'   # 547 : pages en anglais
# 546 (Lucas : « Suis ce joueur ») : suivre le joueur depuis sa page (favori du compte, préfixe du sport) ; sans compte,
# l'inscription retient le joueur et le met en favori dès que le compte existe.
FAV_JOUEUR = "(function(){var b=document.querySelector('[data-fav-joueur]');if(!b||!/(^|\\.)gamesetalgo\\.com$/.test(location.hostname))return;var n=b.getAttribute('data-fav-joueur'),k=b.getAttribute('data-cle')||n,fr=document.documentElement.lang!=='en',on=false,cpt=null,m=document.querySelector('.fav-msg');function maj(){b.textContent=(on?'⭐ ':'☆ ')+(fr?(on?'Joueur suivi':'Suivre '+n):(on?'Following':'Follow '+n));b.setAttribute('aria-pressed',String(on));}maj();b.hidden=false;fetch('/compte/api/moi',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.json();}).then(function(o){if(!o)return;cpt=o.compte||null;on=!!(cpt&&cpt.favoris&&(cpt.favoris.joueurs||[]).indexOf(k)>=0);maj();}).catch(function(){});b.addEventListener('click',function(){if(!cpt){location.href='/?'+(fr?'':'lang=en&')+'suivre='+encodeURIComponent(k);return;}fetch('/compte/api/favoris',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:'joueur',cle:k,actif:!on})}).then(function(r){return r.json();}).then(function(o){if(o&&o.ok){on=(o.favoris.joueurs||[]).indexOf(k)>=0;maj();if(m)m.textContent=on?(fr?'Ajouté à tes favoris.':'Added to your favourites.'):'';}}).catch(function(){});});})();"
SUIVRE_TXT_EN = 'Free account: a star on their matches and the “My favourites” filter. With Plus: a notification for each of their matches.'
SUIVRE_TXT = 'Compte gratuit : une étoile sur ses matchs et le filtre « Mes favoris ». Avec Plus : une notification à chacun de ses matchs.'
JOURS_CARTE = 3                                                # 539 : image de partage pour les matchs des 3 derniers jours


PIED = ("Ce site ne donne pas de conseil de pari. Les paris sportifs sont interdits aux mineurs. Jouer comporte des risques : "
        "endettement, isolement, dépendance. Pour être aidé, appelez le 09 74 75 13 13 (appel non surtaxé).")
PIED_EN = ("This site gives no betting advice. Sports betting is forbidden to minors. Gambling involves risks: debt, isolation, "
           "addiction. For help in France, call 09 74 75 13 13 (standard rate).")


def page(titre, desc, chemin, corps, ld=None, indexer=True, image=None, L='fr'):
    fr = L != 'en'
    c_fr, c_en = alternes(chemin)
    b, acc = base(L), accueil(L)
    lds = ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    alt = (f'<link rel="alternate" hreflang="fr" href="{SITE}{e(c_fr)}"><link rel="alternate" hreflang="en" href="{SITE}{e(c_en)}">'
           f'<link rel="alternate" hreflang="x-default" href="{SITE}{e(c_fr)}">')
    if fr:
        nav = (f'<a href="{acc}">Les pronostics du jour</a> · <a href="{b}/matchs">Matchs terminés</a> · <a href="{b}/joueurs">Joueurs</a>'
               f' · <a href="{b}/tournois">Tournois</a> · <a href="/">Tennis</a> · <a href="{e(c_en)}" hreflang="en" lang="en">English</a>')
    else:
        nav = (f'<a href="{acc}">Today’s predictions</a> · <a href="{b}/matchs">Finished matches</a> · <a href="{b}/joueurs">Players</a>'
               f' · <a href="{b}/tournois">Tournaments</a> · <a href="/?lang=en">Tennis</a> · <a href="{e(c_fr)}" hreflang="fr" lang="fr">Français</a>')
    return f"""<!doctype html>
<html lang="{'fr' if fr else 'en'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{SITE}{e(chemin)}">{alt}
{'' if indexer else '<meta name="robots" content="noindex, follow">'}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{e(chemin)}">
<meta property="og:site_name" content="Game Set Algo"><meta property="og:locale" content="{'fr_FR' if fr else 'en_GB'}"><meta property="og:image" content="{SITE}{e(image or '/partage.png')}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{CSS}</style></head><body><div class="w">
<header><span class="b" aria-hidden="true"></span><a href="{acc}">Game Set Algo · badminton</a></header>
{corps}
<footer><p>{nav}</p><p>{e(PIED if fr else PIED_EN)}</p></footer>
</div><script>{HUMAIN_JS}{PARTAGE_JS}{FAV_JOUEUR}</script></body></html>
"""


def _lien_joueur(nom, J, L='fr'):
    out = []
    for n in joueurs(nom):
        k = cle_joueur(n)
        out.append(f'<a href="{base(L)}/joueur/{k}">{e(n)}</a>' if (J.get(k) or {}).get('n', 0) >= MIN_JOUEUR else e(n))
    return ' / '.join(out)


def _lien_tournoi(x, T, L='fr'):
    """547 : la ligne « Le tournoi » d'une page match, si le tournoi a sa page."""
    nom = nom_tournoi(x)
    k = slug_tournoi(nom)
    if not k or (T or {}).get(k, {}).get('n', 0) < MIN_TOURNOI:
        return ''
    lien = f'<a href="{base(L)}/tournoi/{k}">{e(nom)}</a>'
    return f'<p>The tournament: {lien}</p>' if L == 'en' else f'<p>Le tournoi : {lien}</p>'


def page_match(x, J, image=None, L='fr', T=None):
    fr = L != 'en'
    b = base(L)
    sh, sa = score(x)
    gagnant, perdant = (x['h'], x['a']) if x['g'] == 1 else (x['a'], x['h'])
    sc = f"{sh}-{sa}" if x['g'] == 1 else f"{sa}-{sh}"
    manches = ', '.join(f"{a}-{b_}" if x['g'] == 1 else f"{b_}-{a}" for a, b_ in x.get('manches') or [])
    fav, pf = (x['h'], x['p_h']) if x['p_h'] >= 0.5 else (x['a'], 1 - x['p_h'])
    ep = str(x.get('epreuve') or '')
    ep_l = epreuve_l(ep, L)
    quand = date_l(x['t'], L)
    trn = tournoi_fr(x.get('tournoi'), ep_l)
    tour = (' · ' + e(x['tour'])) if x.get('tour') else ''
    det = (' (' + e(manches) + ')') if manches else ''
    jh, ja = _lien_joueur(x['h'], J, L), _lien_joueur(x['a'], J, L)
    pct = round(100 * pf)
    if fr:
        verdict = '<span class="ok">✅ vainqueur trouvé</span>' if x.get('bon') else '<span class="ko">❌ vainqueur manqué</span>'
        corps = f"""<h1>{e(x['h'])} – {e(x['a'])} : pronostic et résultat</h1>
<p class="sub">Badminton · {e(trn)}{tour} · {e(quand)}</p>
<div class="panel"><p><b>Résultat :</b> {e(gagnant)} bat {e(perdant)} {e(sc)}{det}.</p>
<p><b>L'algo avant le match :</b> {e(fav)} gagnant à {pct} % — {verdict}.</p>
<p><small>Le pronostic est figé à l'heure prévue du match, puis comparé au résultat : tous les matchs, erreurs comprises.</small></p></div>
<p>Les joueurs : {jh} · {ja}</p>{_lien_tournoi(x, T, L)}
<div class="panel"><p>Le % de victoire de chaque match du jour des circuits BWF, simples et doubles.</p><a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a>{BOUTON_PARTAGE}</div>"""
        titre = f"{x['h']} – {x['a']} : pronostic de l'algo et résultat (badminton, {ep})"
        desc = f"{x['h']} contre {x['a']}, {trn}, {quand} : l'algo donnait {fav} à {pct} %. Résultat : {gagnant} {sc}."
    else:
        verdict = '<span class="ok">✅ winner found</span>' if x.get('bon') else '<span class="ko">❌ winner missed</span>'
        corps = f"""<h1>{e(x['h'])} vs {e(x['a'])}: prediction and result</h1>
<p class="sub">Badminton · {e(trn)}{tour} · {e(quand)}</p>
<div class="panel"><p><b>Result:</b> {e(gagnant)} beat {e(perdant)} {e(sc)}{det}.</p>
<p><b>The algo before the match:</b> {e(fav)} to win at {pct}% — {verdict}.</p>
<p><small>The prediction is locked at the scheduled time of the match, then compared with the result: every match, mistakes included.</small></p></div>
<p>The players: {jh} · {ja}</p>{_lien_tournoi(x, T, L)}
<div class="panel"><p>The win % for every match of the day on the BWF circuits, singles and doubles.</p><a class="cta" href="{accueil(L)}">See today’s predictions</a>{BOUTON_SHARE}</div>"""
        titre = f"{x['h']} vs {x['a']}: algo prediction and result (badminton, {ep_l})"
        desc = f"{x['h']} vs {x['a']}, {trn}, {quand}: the algo gave {fav} {pct}%. Result: {gagnant} {sc}."
    ld = [{'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{x['h']} – {x['a']}", 'sport': 'Badminton',
           'startDate': dt.datetime.fromtimestamp(int(x['t']), dt.timezone.utc).isoformat(),
           'competitor': [{'@type': 'Person', 'name': n} for n in joueurs(x['h']) + joueurs(x['a'])],
           'url': f"{SITE}{b}/match/{x['id']}"}]
    return page(titre, desc, f"{b}/match/{x['id']}", corps, ld, image=image, L=L)


def page_joueur(k, j, L='fr'):
    fr = L != 'en'
    b = base(L)
    n, v = j['n'], j['v']
    bons = j['bons']
    li = []
    for m in j['derniers']:
        ok = "✅" if m["bon"] else "❌"
        quand = e(jour(m["t"], L))
        if fr:
            res = '<span class="ok">V</span>' if m['v'] else '<span class="ko">D</span>'
            avec = f" (avec {e(m['avec'])})" if m.get('avec') else ''
            li.append(f'<li>{res} <a href="{b}/match/{m["id"]}">contre {e(m["adv"])}</a>{avec} — {e(m["sc"])} · {quand}'
                      f'<br><small>L\'algo lui donnait {m["p"]} % · {ok}</small></li>')
        else:
            res = '<span class="ok">W</span>' if m['v'] else '<span class="ko">L</span>'
            avec = f" (with {e(m['avec'])})" if m.get('avec') else ''
            li.append(f'<li>{res} <a href="{b}/match/{m["id"]}">vs {e(m["adv"])}</a>{avec} — {e(m["sc"])} · {quand}'
                      f'<br><small>The algo gave them {m["p"]}% · {ok}</small></li>')
    eps = ' · '.join(sorted(epreuve_l(x, L) for x in (j.get('epreuves') or [])))
    nom_j = j['nom']
    s_txt = SUIVRE_TXT if fr else SUIVRE_TXT_EN
    suivre = (f'<div class="panel"><p><button class="fav" type="button" data-fav-joueur="{e(nom_j)}" data-cle="bad:{e(nom_j)}" '
              f'aria-pressed="false" hidden></button> <span class="fav-msg" role="status"></span></p><p><small>{e(s_txt)}</small></p></div>')
    pct = round(100 * bons / n)
    if fr:
        corps = f"""<h1>{e(nom_j)}</h1>{suivre}<p class="sub">Badminton · {e(eps)} · {n} matchs suivis par l'algo</p>
<div class="panel"><p><b>{v} victoire{'s' if v > 1 else ''} – {n - v} défaite{'s' if n - v > 1 else ''}</b> sur ces matchs.</p>
<p>L'algo a trouvé le vainqueur de <b>{bons} de ses {n} matchs</b> ({pct} %), erreurs comprises.</p></div>
<h2>Ses derniers matchs</h2><ul class="l">{''.join(li)}</ul>
<div class="panel"><p>Son prochain match, avec le % de l'algo, est sur la page du jour.</p><a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a>{BOUTON_PARTAGE}</div>
<p><a href="{b}/joueurs">Tous les joueurs</a></p>"""
        titre = f"{nom_j} : pronostics et résultats de l'algo (badminton)"
        desc = f"{nom_j} (badminton, {eps}) : {v} victoires et {n - v} défaites sur {n} matchs suivis ; l'algo a trouvé {bons} vainqueurs sur {n}."
    else:
        corps = f"""<h1>{e(nom_j)}</h1>{suivre}<p class="sub">Badminton · {e(eps)} · {n} matches followed by the algo</p>
<div class="panel"><p><b>{v} win{'s' if v != 1 else ''} – {n - v} loss{'es' if n - v != 1 else ''}</b> in these matches.</p>
<p>The algo picked the winner in <b>{bons} of their {n} matches</b> ({pct}%), mistakes included.</p></div>
<h2>Latest matches</h2><ul class="l">{''.join(li)}</ul>
<div class="panel"><p>Their next match, with the algo’s %, is on today’s page.</p><a class="cta" href="{accueil(L)}">See today’s predictions</a>{BOUTON_SHARE}</div>
<p><a href="{b}/joueurs">All players</a></p>"""
        titre = f"{nom_j}: algo predictions and results (badminton)"
        desc = f"{nom_j} (badminton, {eps}): {v} wins and {n - v} losses in {n} matches followed; the algo found {bons} winners out of {n}."
    ld = [{'@context': 'https://schema.org', '@type': 'Person', 'name': nom_j, 'url': f"{SITE}{b}/joueur/{k}"}]
    return page(titre, desc, f"{b}/joueur/{k}", corps, ld, L=L)


def _periode(t, L):
    du, au = jour(t['debut'], L), jour(t['fin'], L)
    if du == au:
        return du
    return f"du {du} au {au}" if L != 'en' else f"{du} – {au}"


def page_tournoi(k, t, L='fr'):
    """547 : un tournoi (nom + année) : le % de l'algo et le résultat de ses matchs jugés, le compte par épreuve."""
    fr = L != 'en'
    b = base(L)
    n, bons, nom = t['n'], t['bons'], t['nom']
    per = _periode(t, L)
    eps = sorted((t.get('epreuves') or {}).items(), key=lambda kv: (-kv[1][0], kv[0]))
    if fr:
        l_ep = ''.join(f'<li>{e(epreuve_l(ep, L))} : vainqueur trouvé {c[1]} fois sur {c[0]}</li>' for ep, c in eps)
    else:
        l_ep = ''.join(f'<li>{e(epreuve_l(ep, L))}: winner found in {c[1]} of {c[0]}</li>' for ep, c in eps)
    li = []
    for m in t['derniers']:
        w = m['h'] if m['g'] == 1 else m['a']
        fav = m['h'] if m['f'] == 1 else m['a']
        ok = "✅" if m["bon"] else "❌"
        q = e(jour(m['t'], L))
        epl = e(epreuve_l(m.get('ep'), L))
        if fr:
            li.append(f'<li><a href="{b}/match/{m["id"]}">{e(m["h"])} – {e(m["a"])}</a> — {e(w)} gagne {e(m["sc"])} · {q}'
                      f'<br><small>{epl} · l\'algo : {e(fav)} à {m["p"]} % · {ok}</small></li>')
        else:
            li.append(f'<li><a href="{b}/match/{m["id"]}">{e(m["h"])} vs {e(m["a"])}</a> — {e(w)} wins {e(m["sc"])} · {q}'
                      f'<br><small>{epl} · the algo: {e(fav)} at {m["p"]}% · {ok}</small></li>')
    pct = round(100 * bons / n) if n else 0
    plus = len(t['derniers']) < n
    if fr:
        corps = f"""<h1>{e(nom)} : pronostics et résultats de l'algo</h1><p class="sub">Badminton · {e(per)} · {n} matchs jugés</p>
<div class="panel"><p>L'algo a trouvé le vainqueur de <b>{bons} des {n} matchs</b> ({pct} %), erreurs comprises.</p><ul class="l">{l_ep}</ul>
<p><small>Chaque pronostic est figé à l'heure prévue du match, puis comparé au résultat. Un tournoi seul ne suffit pas à juger l'algo : trop peu de matchs.</small></p></div>
<h2>{'Les derniers matchs' if plus else 'Les matchs'}</h2><ul class="l">{''.join(li)}</ul>
<div class="panel"><p>Le % de victoire de chaque match du jour des circuits BWF, simples et doubles.</p><a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a>{BOUTON_PARTAGE}</div>
<p><a href="{b}/tournois">Tous les tournois</a></p>"""
        titre = f"{nom} : pronostics et résultats de l'algo (badminton)"
        desc = f"{nom} ({per}) : le % de l'algo avant chaque match et le résultat ; vainqueur trouvé {bons} fois sur {n} matchs."
    else:
        corps = f"""<h1>{e(nom)}: algo predictions and results</h1><p class="sub">Badminton · {e(per)} · {n} matches judged</p>
<div class="panel"><p>The algo picked the winner in <b>{bons} of {n} matches</b> ({pct}%), mistakes included.</p><ul class="l">{l_ep}</ul>
<p><small>Each prediction is locked at the scheduled time of the match, then compared with the result. One tournament is not enough to judge the algo: too few matches.</small></p></div>
<h2>{'Latest matches' if plus else 'Matches'}</h2><ul class="l">{''.join(li)}</ul>
<div class="panel"><p>The win % for every match of the day on the BWF circuits, singles and doubles.</p><a class="cta" href="{accueil(L)}">See today’s predictions</a>{BOUTON_SHARE}</div>
<p><a href="{b}/tournois">All tournaments</a></p>"""
        titre = f"{nom}: algo predictions and results (badminton)"
        desc = f"{nom} ({per}): the algo’s win % before each match and the result; winner found in {bons} of {n} matches."
    ld = [{'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': nom, 'sport': 'Badminton',
           'startDate': dt.datetime.fromtimestamp(int(t['debut']), dt.timezone.utc).isoformat(),
           'endDate': dt.datetime.fromtimestamp(int(t['fin']), dt.timezone.utc).isoformat(), 'url': f"{SITE}{b}/tournoi/{k}"}]
    return page(titre, desc, f"{b}/tournoi/{k}", corps, ld, L=L)


def index_matchs(recents, L='fr'):
    b = base(L)
    if L != 'en':
        li = ''.join(f'<li><a href="{b}/match/{m["id"]}">{e(m["titre"])}</a> <small>{e(date_l(m["t"], L))}</small></li>' for m in recents)
        corps = f'<h1>Matchs de badminton terminés</h1><p class="sub">Les {len(recents)} derniers matchs jugés : le % de l\'algo, le résultat, le verdict.</p><ul class="l">{li}</ul>'
        return page('Badminton : matchs terminés et pronostics de l\'algo', 'Les derniers matchs de badminton jugés '
                    '(circuits BWF) : le % de l\'algo avant le match et le résultat.', f'{b}/matchs', corps)
    li = ''.join(f'<li><a href="{b}/match/{m["id"]}">{e(m["titre"])}</a> <small>{e(date_l(m["t"], L))}</small></li>' for m in recents)
    corps = f'<h1>Finished badminton matches</h1><p class="sub">The latest {len(recents)} judged matches: the algo’s %, the result, the verdict.</p><ul class="l">{li}</ul>'
    return page('Badminton: finished matches and algo predictions', 'The latest judged badminton matches (BWF circuits): '
                'the algo’s % before the match and the result.', f'{b}/matchs', corps, L=L)


def index_joueurs(J, L='fr'):
    b = base(L)
    Lj = sorted(((k, j) for k, j in J.items() if j['n'] >= MIN_JOUEUR), key=lambda kv: (-kv[1]['n'], kv[1]['nom']))
    mot = 'matchs' if L != 'en' else 'matches'
    li = ''.join(f'<li><a href="{b}/joueur/{k}">{e(j["nom"])}</a> <small>{j["n"]} {mot}</small></li>' for k, j in Lj[:2000])
    if L != 'en':
        corps = f'<h1>Joueurs de badminton</h1><p class="sub">{len(Lj)} joueurs avec au moins {MIN_JOUEUR} matchs jugés.</p><ul class="l">{li}</ul>'
        return page('Badminton : les joueurs suivis par l\'algo', 'Les joueurs de badminton suivis par l\'algo '
                    '(circuits BWF, simples et doubles) : bilan et derniers matchs.', f'{b}/joueurs', corps)
    corps = f'<h1>Badminton players</h1><p class="sub">{len(Lj)} players with at least {MIN_JOUEUR} judged matches.</p><ul class="l">{li}</ul>'
    return page('Badminton: the players followed by the algo', 'The badminton players followed by the algo '
                '(BWF circuits, singles and doubles): record and latest matches.', f'{b}/joueurs', corps, L=L)


def index_tournois(T, L='fr'):
    """547 : les tournois qui ont leur page, du plus récent au plus ancien."""
    b = base(L)
    Lt = sorted(((k, t) for k, t in T.items() if t['n'] >= MIN_TOURNOI), key=lambda kv: (-kv[1]['fin'], kv[1]['nom']))
    mot = 'matchs' if L != 'en' else 'matches'
    li = ''.join(f'<li><a href="{b}/tournoi/{k}">{e(t["nom"])}</a> <small>{t["n"]} {mot} · {e(_periode(t, L))}</small></li>' for k, t in Lt)
    if L != 'en':
        corps = f'<h1>Tournois de badminton</h1><p class="sub">{len(Lt)} tournois : le % de l\'algo et le résultat de chaque match jugé.</p><ul class="l">{li}</ul>'
        return page('Badminton : les tournois et les pronostics de l\'algo', 'Les tournois de badminton (circuits BWF) : '
                    'le % de l\'algo avant chaque match et le résultat.', f'{b}/tournois', corps)
    corps = f'<h1>Badminton tournaments</h1><p class="sub">{len(Lt)} tournaments: the algo’s % and the result of every judged match.</p><ul class="l">{li}</ul>'
    return page('Badminton: tournaments and algo predictions', 'Badminton tournaments (BWF circuits): '
                'the algo’s % before each match and the result.', f'{b}/tournois', corps, L=L)


def sitemap(chemins):
    l = ''.join(f"  <url><loc>{e(SITE + c)}</loc><lastmod>{d}</lastmod></url>\n" for c, d in chemins)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{l}</urlset>\n'


def _html(cf, cle, texte):
    cf.put(cle, texte.encode('utf-8'), content_type='text/html; charset=utf-8')


def _deux(cf, nom, faire):
    """547 : la page en français et en anglais (faire(L) -> html)."""
    for L in LANGUES:
        _html(cf, f"{prefixe(L)}{nom}.html", faire(L))


def _mois(maintenant):
    a, m = DEBUT
    fin = (maintenant.year, maintenant.month)
    while (a, m) <= fin:
        yield f'{a:04d}-{m:02d}'
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)


def _rattrapage(cf, E, maintenant, cle_archive, cle='rattrapage', fini='rattrapage_fini', lot=None):
    """Les matchs archivés pas encore passés en pages (au plus lot) ; marque la fin quand tout est rattrapé.
    547 : le même rattrapage, avec son propre curseur, pour les tournois et les pages en anglais."""
    lot = lot or RATTRAPAGE
    fait = E.setdefault(cle, {})
    out = []
    for mois in _mois(maintenant):
        brut = cf.get(cle_archive.format(mois=mois)) or b''
        L = [l for l in brut.decode('utf-8').splitlines() if l.strip()]
        d = fait.get(mois, 0)
        pris = L[d:d + lot - len(out)]
        out += [json.loads(l) for l in pris]
        fait[mois] = d + len(pris)
        if len(out) >= lot:
            return out
    E[fini] = True
    return out


def _carte(cf, x, carte, maintenant):
    """539 : image de partage du match (fournie par le passage horaire : scripts/images_partage.py), envoyée à R2 pour
    les matchs des JOURS_CARTE derniers jours ; sinon (ou en cas d'échec) l'image générique. Le % est public (match jugé)."""
    if carte is None or int(x.get('t') or 0) < maintenant.timestamp() - JOURS_CARTE * 86400:
        return None
    try:
        png = carte(x['h'], x['a'], f"{tournoi_fr(x.get('tournoi'), str(x.get('epreuve') or ''))} · {date_fr(x['t'])}", float(x['p_h']), x.get('g'), 'BADMINTON · ' + str(x.get('epreuve') or ''))
        if not png:
            return None
        cf.put(f"site/algo/partage/bad/{x['id']}.png", png, content_type='image/png')
        return f"/partage/bad/{x['id']}.png"
    except Exception:  # noqa: BLE001 — une image ratée ne bloque jamais la page
        return None


def _tournoi(T, x):
    """547 : ajoute le match jugé à son tournoi (nom + année) ; la clé du tournoi, ou None (déjà compté, sans nom)."""
    nom = nom_tournoi(x)
    k = slug_tournoi(nom)
    if not k:
        return None
    t = T.setdefault(k, {'nom': nom, 'n': 0, 'bons': 0, 'debut': int(x['t']), 'fin': int(x['t']), 'epreuves': {}, 'derniers': []})
    if any(m['id'] == x['id'] for m in t['derniers']):
        return None
    sh, sa = score(x)
    bon = bool(x.get('bon'))
    t['n'] += 1
    t['bons'] += int(bon)
    t['debut'], t['fin'] = min(t['debut'], int(x['t'])), max(t['fin'], int(x['t']))
    ep = str(x.get('epreuve') or '')
    if ep:
        c = t['epreuves'].setdefault(ep, [0, 0])
        c[0] += 1
        c[1] += int(bon)
    f = 1 if x['p_h'] >= 0.5 else 2
    d = {'id': x['id'], 't': int(x['t']), 'h': x['h'], 'a': x['a'], 'g': x['g'], 'f': f, 'bon': bon, 'ep': ep,
         'sc': f"{sh}-{sa}" if x['g'] == 1 else f"{sa}-{sh}", 'p': round(100 * (x['p_h'] if f == 1 else 1 - x['p_h']))}
    t['derniers'] = sorted([d] + t['derniers'], key=lambda m: -m['t'])[:TOURNOI_MATCHS]
    return k


def _valides(L):
    return [x for x in L if 'p_h' in x and x.get('g') in (1, 2)]


def publier(cf, juges, maintenant, cle_archive=None, journal=print, signaler=None, carte=None):
    """juges : matchs jugés à ce passage (déjà archivés). Tant que le rattrapage n'est pas fini, on lit l'archive
    (qui contient déjà ces matchs) au lieu de juges. Met à jour les pages, en français et en anglais (547).
    547 : un état déjà rempli avant les tournois et l'anglais relit l'archive une seconde fois, par lots de
    RATTRAPAGE_547, pour les tournois et les pages match des deux langues ; les pages joueur anglaises suivent par lots
    de LOT_JOUEURS_EN. Pendant ce rattrapage, les tournois ne comptent que l'archive (rien deux fois)."""
    brut = cf.get(CLE_ETAT)
    E = json.loads(brut) if brut else {}
    if not brut:                                               # 547 : état neuf, tout passe par le rattrapage principal
        E.update({'tournois_ok': True, 'en_joueurs_ok': True})
    if cle_archive and not E.get('rattrapage_fini'):
        juges = _rattrapage(cf, E, maintenant, cle_archive)
    juges = _valides(juges)
    J = E.setdefault('joueurs', {})
    R = E.setdefault('matchs', [])
    T = E.setdefault('tournois', {})
    changes = set()
    for x in juges:
        sh, sa = score(x)
        for camp, nom, adv in (('h', x['h'], x['a']), ('a', x['a'], x['h'])):
            noms = joueurs(nom)
            for qui in noms:                                    # en double : chacun des deux joueurs (comme l'Elo)
                k = cle_joueur(qui)
                j = J.setdefault(k, {'nom': qui, 'n': 0, 'v': 0, 'bons': 0, 'epreuves': [], 'derniers': []})
                if any(m['id'] == x['id'] for m in j['derniers']):
                    continue
                gagne = (x['g'] == 1) == (camp == 'h')
                j['n'] += 1
                j['v'] += int(gagne)
                j['bons'] += int(bool(x.get('bon')))
                if x.get('epreuve') and x['epreuve'] not in j['epreuves']:
                    j['epreuves'].append(x['epreuve'])
                p = x['p_h'] if camp == 'h' else 1 - x['p_h']
                sc = f"{sh}-{sa}" if camp == 'h' else f"{sa}-{sh}"
                d = {'id': x['id'], 't': x['t'], 'adv': adv, 'v': gagne, 'p': round(100 * p), 'bon': bool(x.get('bon')), 'sc': sc}
                if len(noms) == 2:
                    d['avec'] = noms[1] if qui == noms[0] else noms[0]
                j['derniers'] = ([d] + j['derniers'])[:DERNIERS]
                changes.add(k)
        if not any(m['id'] == x['id'] for m in R[:500]):
            R.insert(0, {'id': x['id'], 't': x['t'], 'titre': f"{x['h']} – {x['a']}", 'date': date_fr(x['t'])})
    R.sort(key=lambda m: -m['t'])
    del R[20000:]
    # 547 : les tournois — depuis les matchs jugés, ou depuis l'archive tant que le second rattrapage n'est pas fini
    if E.get('tournois_ok') or not cle_archive:
        E['tournois_ok'] = True
        source = juges
    else:
        source = _valides(_rattrapage(cf, E, maintenant, cle_archive, 'rattrapage_547', 'tournois_ok', RATTRAPAGE_547))
    t_changes = set()
    for x in source:
        k = _tournoi(T, x)
        if k:
            t_changes.add(k)
    jour_ = maintenant.astimezone(dt.timezone.utc).date().isoformat()
    nouvelles = []                                             # 529 : les adresses à signaler (IndexNow)
    a_faire = {}
    for x in juges + source:
        a_faire.setdefault(x['id'], x)
    for x in a_faire.values():                                 # après les joueurs : les liens vers leurs pages existent
        img = _carte(cf, x, carte, maintenant)
        _deux(cf, f"match/{x['id']}", lambda L, x=x, img=img: page_match(x, J, image=img, L=L, T=T))
        nouvelles += [f"{SITE}{base(L)}/match/{x['id']}" for L in LANGUES]
    n_j = 0
    for k in changes:
        if J[k]['n'] >= MIN_JOUEUR:
            _deux(cf, f"joueur/{k}", lambda L, k=k: page_joueur(k, J[k], L))
            J[k]['maj'] = jour_                                # 529 : la vraie date de mise à jour (plan du site)
            nouvelles += [f"{SITE}{base(L)}/joueur/{k}" for L in LANGUES]
            n_j += 1
    if not E.get('en_joueurs_ok'):                             # 547 : les pages joueur déjà là, en anglais (et le lien)
        cles = sorted(k for k, j in J.items() if j['n'] >= MIN_JOUEUR)
        i = int(E.get('en_joueurs_i') or 0)
        lot = [k for k in cles[i:i + LOT_JOUEURS_EN] if k not in changes]
        for k in lot:
            _deux(cf, f"joueur/{k}", lambda L, k=k: page_joueur(k, J[k], L))
            nouvelles.append(f"{SITE}{base('en')}/joueur/{k}")
        E['en_joueurs_i'] = i + LOT_JOUEURS_EN
        if E['en_joueurs_i'] >= len(cles):
            E['en_joueurs_ok'] = True
    n_t = 0
    for k in t_changes:
        if T[k]['n'] >= MIN_TOURNOI:
            _deux(cf, f"tournoi/{k}", lambda L, k=k: page_tournoi(k, T[k], L))
            T[k]['maj'] = jour_
            nouvelles += [f"{SITE}{base(L)}/tournoi/{k}" for L in LANGUES]
            n_t += 1
    if juges or t_changes or E.get('index_le') != jour_ or not E.get('index_547'):
        for L in LANGUES:
            nouvelles += [f"{SITE}{base(L)}/matchs", f"{SITE}{base(L)}/joueurs", f"{SITE}{base(L)}/tournois"]
        _deux(cf, 'matchs', lambda L: index_matchs(R[:INDEX_MATCHS], L))
        _deux(cf, 'joueurs', lambda L: index_joueurs(J, L))
        _deux(cf, 'tournois', lambda L: index_tournois(T, L))
        limite = maintenant.timestamp() - SITEMAP_JOURS * 86400
        paire = lambda c, d: [(c, d), ('/en' + c, d)]  # noqa: E731
        ch = [(BASE, jour_)]
        for n in ('matchs', 'joueurs', 'tournois'):
            ch += paire(f'{BASE}/{n}', jour_)
        for k, t in sorted(T.items(), key=lambda kv: -kv[1]['fin']):
            if t['n'] >= MIN_TOURNOI:
                ch += paire(f"{BASE}/tournoi/{k}", t.get('maj') or jour_)
        for k, j in J.items():
            if j['n'] >= MIN_JOUEUR:
                ch += paire(f"{BASE}/joueur/{k}", j.get('maj') or jour_)
        for m in R:                                            # du plus récent au plus ancien : le plafond coupe les plus vieux
            if m['t'] >= limite:
                ch += paire(f"{BASE}/match/{m['id']}", dt.datetime.fromtimestamp(m['t'], dt.timezone.utc).date().isoformat())
        cf.put(CLE_SITEMAP, sitemap(ch[:PLAFOND_PLAN]).encode('utf-8'), content_type='application/xml; charset=utf-8')
        E['index_le'] = jour_
        E['index_547'] = True
    cf.put(CLE_ETAT, json.dumps(E, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type='application/json')
    journal(f"  pages : {len(a_faire)} matchs, {n_j} joueurs, {n_t} tournois mis à jour (français et anglais), "
            f"{sum(1 for j in J.values() if j['n'] >= MIN_JOUEUR)} pages joueur, "
            f"{sum(1 for t in T.values() if t['n'] >= MIN_TOURNOI)} pages tournoi en tout"
            + ('' if E.get('rattrapage_fini') else ' (rattrapage en cours)')
            + ('' if E.get('tournois_ok') else ' (rattrapage tournois et anglais en cours)')
            + ('' if E.get('en_joueurs_ok') else ' (joueurs en anglais en cours)'))
    if signaler and nouvelles:                                 # 529 : Bing et les autres moteurs (IndexNow) ; Google lit le plan
        try:
            signaler(nouvelles[:10000])
        except Exception:  # noqa: BLE001 — jamais bloquant
            journal('  pages : signalement IndexNow impossible ce passage')
    return {'matchs': len(a_faire), 'joueurs': n_j, 'tournois': n_t, 'signalees': len(nouvelles)}
