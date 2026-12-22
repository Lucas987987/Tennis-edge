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
import os
import sys
import unicodedata

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import seo_qualite as SQ  # noqa: E402  (1065 : les pages minces hors de Google — la règle unique indexable())

SITE = 'https://gamesetalgo.com'
BASE = '/badminton'
CLE_ETAT = 'prive/badminton/pages.json'
PREFIXE = 'site/algo/badminton/'
CLE_RECHERCHE = 'site/algo/bad_joueurs.json'   # 549 : nom → fiche, pour la recherche de joueur (/recherche)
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
# 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site ») —
# scripts/seo_qualite.py, règle R4 : un match de badminton TERMINÉ (score et une ligne « l'algo donnait X à N % ») reçoit
# « noindex, follow » et sort du plan ; les matchs À VENIR restent indexés. Les pages déjà publiées sont marquées par
# lots de LOT_NOINDEX matchs par passage (la page reste identique, seule la balise robots est ajoutée).
LOT_NOINDEX = 300
A_VENIR_JOURS = 3                 # 548 : un match à venir resté sans résultat : page « pas de résultat » (non indexée)
CARTES_VENIR = 60                 # 548 : images de partage « Qui va gagner ? » faites au plus par passage
CHAMPS_VENIR = ('id', 't', 'tournoi', 'tour', 'epreuve', 'h', 'a')   # 548 : tout ce qu'une page à venir peut lire (jamais un %)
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


TITRE_MAX, DESC_MAX = 62, 155                    # 1061 : ce que Google affiche sans couper (environ)


def ajuster(candidats, n=TITRE_MAX):
    """1061 (17/12/2026, Lucas : « améliorer titres et descriptions des pages Google ») : le premier texte qui tient en n
    caractères, sinon le plus court — les candidats vont du plus complet au plus court."""
    for c in candidats:
        if len(c) <= n:
            return c
    return min(candidats, key=len)


def jour_titre(t, L='fr'):
    """1061 : la date courte d'un titre (heure de Paris) — « 17/12/2026 » · « Dec 17, 2026 » (un même duel se rejoue
    souvent : la date rend chaque titre unique)."""
    d = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).astimezone(PARIS)
    return f"{MONTHS[d.month - 1][:3]} {d.day}, {d.year}" if L == 'en' else f"{d.day:02d}/{d.month:02d}/{d.year}"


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
footer{color:var(--dim);font-size:.8rem;margin-top:24px}
header{flex-wrap:wrap;row-gap:8px}.ch{flex:1 1 100%}.ch input{width:100%;font:inherit;font-size:.95rem;padding:9px 14px;border-radius:999px;border:1px solid var(--line);background:rgba(255,255,255,.04);color:inherit}
/* 29/11/2026 (paquet 566, Lucas : « fais la même pour toutes les fiches et tous les sports ») : la fiche joueur */
.fj-id{margin:6px 0 12px;border-radius:20px;padding:16px;color:#F4F1FF;background:radial-gradient(130% 150% at 0% 0%,#2B1F78 0%,#140F3A 55%,#0E0A24 100%);border:1px solid rgba(255,255,255,.1);position:relative;overflow:hidden}
.fj-id:after{content:'';position:absolute;right:-40px;top:-40px;width:150px;height:150px;border-radius:50%;border:14px solid rgba(212,255,58,.14);pointer-events:none}
.fj-k{font-weight:700;font-size:.76rem;letter-spacing:.12em;text-transform:uppercase;color:#D4FF3A;margin:0;position:relative}
.fj-id h1{margin:4px 0 12px;color:#fff;position:relative}
.fj-kpi{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;position:relative}
.fj-kpi div{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:8px 10px}
.fj-kpi b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:1.12rem;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fj-kpi span{font-size:.76rem;color:#C9C3EA;line-height:1.25;display:block}
.fj-suivre{margin-top:12px;display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;position:relative}
.fj-suivre .fav{background:#D4FF3A;color:#141225;border:0;font-weight:600;border-radius:999px;padding:8px 16px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fj-suivre .fav[aria-pressed="true"]{background:#141225;color:#D4FF3A;box-shadow:inset 0 0 0 1px #D4FF3A}
.fj-suivre small{color:#C9C3EA;font-size:.76rem;flex:1 1 170px}.fj-suivre .fav-msg{color:#D4FF3A;font-size:.85rem}
.fj-t{font-weight:700;font-size:.74rem;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);margin:0 0 6px}.fj-t span{font-weight:400;letter-spacing:0;text-transform:none}
.fj-forme{display:flex;gap:5px;flex-wrap:wrap;margin:0 0 6px}
.fj-p{font-style:normal;width:26px;height:26px;border-radius:8px;display:inline-grid;place-items:center;font-weight:700;font-size:.8rem;color:#fff;background:var(--ok);flex:none}
.fj-p.d{background:var(--ko)}.fj-p.n{background:rgba(127,127,160,.55)}
.fj-duo{display:grid;grid-template-columns:72px 1fr 50px;gap:8px;align-items:center;margin:8px 0;font-size:.92rem}.fj-duo b{text-align:right}
.fj-barre{height:12px;border-radius:6px;background:rgba(127,127,160,.14);border:1px solid var(--line);overflow:hidden}.fj-barre i{display:block;height:100%;border-radius:6px}
.fj-a i{background:linear-gradient(90deg,#2EE6FF,#0A7FA3)}.fj-r i{background:linear-gradient(90deg,#FF7AC0,#C21F78)}
.fj-verdict{margin:8px 0 0;padding:8px 12px;border-radius:10px;font-weight:600;font-size:.92rem;background:rgba(127,127,160,.1)}
.fj-verdict.ok{background:rgba(62,224,138,.12)}.fj-verdict.ko{background:rgba(255,107,125,.12)}
.fj-surf{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:12px 0 4px}
.fj-surf div{border-radius:12px;padding:10px 6px;border:1px solid var(--line);text-align:center}
.fj-surf .n{display:block;font-weight:700;font-size:.72rem;letter-spacing:.08em;text-transform:uppercase}
.fj-surf b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:1.05rem;margin:4px 0 2px}.fj-surf small{font-size:.76rem}
.fj-dur{background:rgba(31,127,209,.1)}.fj-dur .n{color:#3C8FE0}.fj-terre{background:rgba(217,105,43,.1)}.fj-terre .n{color:#E07A3C}
.fj-gazon{background:rgba(62,154,74,.12)}.fj-gazon .n{color:#4DB35C}
.fj-prof{display:grid;gap:10px}.fj-li .l{display:flex;justify-content:space-between;gap:10px;font-size:.92rem}.fj-li .l b{white-space:nowrap}
.fj-sb{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:8px;margin-top:3px}.fj-sb div{font-size:.72rem;color:var(--dim)}
.fj-sb .top{color:var(--ink);font-weight:700}.fj-sb .bb{height:6px;border-radius:3px;background:rgba(127,127,160,.14);overflow:hidden;margin-top:2px}.fj-sb .bb i{display:block;height:100%}
.fj-sb .Hard i{background:#1F7FD1}.fj-sb .Clay i{background:#D9692B}.fj-sb .Grass i{background:#3E9A4A}.fj-sb .Carpet i{background:#8C6BD6}
.fj-plus{margin-top:10px}.fj-plus summary{cursor:pointer;color:var(--dim);font-size:.88rem}
ul.fj-l{list-style:none;padding:0;margin:0}ul.fj-l li{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line);margin:0}
ul.fj-l a{color:var(--ink);text-decoration:none;font-weight:600}ul.fj-l small{display:block;font-size:.78rem}ul.fj-l small a{font-weight:400;color:var(--dim)}
.fj-pc{text-align:right;font-size:.78rem;color:var(--dim);white-space:nowrap}.fj-pc b{display:block;font-family:Bungee,system-ui;font-weight:400;font-size:.98rem;color:var(--ink)}
.fj-face{display:flex;gap:8px;flex-wrap:wrap}.fj-face a{border:1px solid var(--line);border-radius:999px;padding:7px 12px;font-size:.9rem;text-decoration:none;color:var(--ink);background:rgba(127,127,160,.08)}"""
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


def completer_evenement(x, desc, image):
    """29/11/2026 (paquet 552, Lucas : Search Console « Données structurées Événements » : champs description, endDate,
    performer, image manquants) — complète chaque SportsEvent avec ce que la page sait vraiment : sa description, son
    image de partage, les joueurs (performer = competitor), la fin (au plus tôt le début : l'heure de fin n'est pas
    connue), le statut et la présence sur place. Pas d'« offers » : aucun billet n'est vendu, on n'en invente pas."""
    if not isinstance(x, dict) or x.get('@type') != 'SportsEvent':
        return x
    x = dict(x)
    x.setdefault('description', desc)
    x.setdefault('image', [SITE + (image or '/partage.png')])
    if x.get('competitor'):
        x.setdefault('performer', x['competitor'])
    if x.get('startDate'):
        x.setdefault('endDate', x['startDate'])
    x.setdefault('eventStatus', 'https://schema.org/EventScheduled')
    x.setdefault('eventAttendanceMode', 'https://schema.org/OfflineEventAttendanceMode')
    return x


def page(titre, desc, chemin, corps, ld=None, indexer=True, image=None, L='fr'):
    fr = L != 'en'
    c_fr, c_en = alternes(chemin)
    b, acc = base(L), accueil(L)
    cherche = (f'<form class="ch" action="{"/recherche" if fr else "/en/recherche"}" role="search"><input type="search" name="q" '
               f'placeholder="{"🔍 Chercher un joueur" if fr else "🔍 Find a player"}" aria-label="{"Chercher un joueur" if fr else "Find a player"}" '
               'enterkeyhint="search" autocomplete="off"></form>')   # 549 : la recherche de joueur (trois sports)
    # 1111 (22/12/2026, audit mobile) : texte d'aide raccourci, il était coupé à 390 px (l'étiquette aria-label reste complète)
    lds = ''.join(f'<script type="application/ld+json">{json.dumps(completer_evenement(x, desc, image), ensure_ascii=False)}</script>'
                  for x in (ld or []))   # 552 : événements complets
    alt = (f'<link rel="alternate" hreflang="fr" href="{SITE}{e(c_fr)}"><link rel="alternate" hreflang="en" href="{SITE}{e(c_en)}">'
           f'<link rel="alternate" hreflang="x-default" href="{SITE}{e(c_fr)}">')
    if fr:
        nav = (f'<a href="{acc}">Les pronostics du jour</a> · <a href="{b}/matchs">Matchs terminés</a> · <a href="{b}/joueurs">Joueurs</a>'
               f' · <a href="{b}/tournois">Tournois</a> · <a href="{b}/methode">Comment l\'algo calcule</a> · <a href="/">Tennis</a> · <a href="{e(c_en)}" hreflang="en" lang="en">English</a>')
    else:
        nav = (f'<a href="{acc}">Today’s predictions</a> · <a href="{b}/matchs">Finished matches</a> · <a href="{b}/joueurs">Players</a>'
               f' · <a href="{b}/tournois">Tournaments</a> · <a href="{b}/methode">How the algo computes</a> · <a href="/?lang=en">Tennis</a> · <a href="{e(c_fr)}" hreflang="fr" lang="fr">Français</a>')
    return f"""<!doctype html>
<html lang="{'fr' if fr else 'en'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titre)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{SITE}{e(chemin)}">{alt}
{'' if indexer else '<meta name="robots" content="noindex, follow">'}<meta name="theme-color" content="#0E0A24">
<meta property="og:title" content="{e(titre)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{SITE}{e(chemin)}">
<meta property="og:site_name" content="Game Set Algo"><meta property="og:locale" content="{'fr_FR' if fr else 'en_GB'}"><meta property="og:image" content="{SITE}{e(image or '/partage.png')}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/icone-192.png">{lds}
<style>{CSS}</style></head><body><div class="w">
<header><img class="bm" src="/mascotte/logo-duo.svg" alt="" width="30" height="30" style="width:30px;height:30px;margin:-6px -2px -6px -4px;flex:none"><a href="{acc}">Game Set Algo · badminton</a>{cherche}</header>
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


def page_match(x, J, image=None, L='fr', T=None, indexer=None):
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
    sc_t = (' ' + e(sc)) if sh + sa else ''                  # 1111 : sans manches connues, pas de « 0-0 » inventé
    jh, ja = _lien_joueur(x['h'], J, L), _lien_joueur(x['a'], J, L)
    pct = round(100 * pf)
    if fr:
        verdict = '<span class="ok">✅ vainqueur trouvé</span>' if x.get('bon') else '<span class="ko">❌ vainqueur manqué</span>'
        corps = f"""<h1>{e(x['h'])} – {e(x['a'])} : pronostic et résultat</h1>
<p class="sub">Badminton · {e(trn)}{tour} · {e(quand)}</p>
<div class="panel"><p data-fait="score"><b>Résultat :</b> {e(gagnant)} bat {e(perdant)}{sc_t}{det}.</p>
<p data-fait="algo"><b>L'algo avant le match :</b> {e(fav)} gagnant à {pct} % — {verdict}.</p>
<p><small>Le pronostic est figé à l'heure prévue du match, puis comparé au résultat : tous les matchs, erreurs comprises.</small></p></div>
{bloc_faits(x, J, L) or f'<p>Les joueurs : {jh} · {ja}</p>'}{_lien_tournoi(x, T, L)}
<div class="panel"><p>Le % de victoire de chaque match du jour des circuits BWF, simples et doubles.</p><a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a>{BOUTON_PARTAGE}</div>"""
        jt = jour_titre(x['t'], L)                               # 1061 : « X – Y : pronostic et résultat (17/12/2026, badminton) »
        titre = ajuster([f"{x['h']} – {x['a']} : pronostic et résultat ({jt}, badminton)", f"{x['h']} – {x['a']} : pronostic et résultat ({jt})",
                         f"{x['h']} – {x['a']} : pronostic et score ({jt})", f"{x['h']} – {x['a']} : résultat ({jt})", f"{x['h']} – {x['a']} : pronostic et résultat"])
        desc = f"{x['h']} contre {x['a']}, {trn}, {quand} : l'algo donnait {fav} à {pct} %. Résultat : {gagnant}{(' ' + sc) if sh + sa else ''}."
    else:
        verdict = '<span class="ok">✅ winner found</span>' if x.get('bon') else '<span class="ko">❌ winner missed</span>'
        corps = f"""<h1>{e(x['h'])} vs {e(x['a'])}: prediction and result</h1>
<p class="sub">Badminton · {e(trn)}{tour} · {e(quand)}</p>
<div class="panel"><p data-fait="score"><b>Result:</b> {e(gagnant)} beat {e(perdant)}{sc_t}{det}.</p>
<p data-fait="algo"><b>The algo before the match:</b> {e(fav)} to win at {pct}% — {verdict}.</p>
<p><small>The prediction is locked at the scheduled time of the match, then compared with the result: every match, mistakes included.</small></p></div>
{bloc_faits(x, J, L) or f'<p>The players: {jh} · {ja}</p>'}{_lien_tournoi(x, T, L)}
<div class="panel"><p>The win % for every match of the day on the BWF circuits, singles and doubles.</p><a class="cta" href="{accueil(L)}">See today’s predictions</a>{BOUTON_SHARE}</div>"""
        jt = jour_titre(x['t'], L)                               # 1061
        titre = ajuster([f"{x['h']} vs {x['a']} prediction and result ({jt}, badminton)", f"{x['h']} vs {x['a']} prediction and result ({jt})",
                         f"{x['h']} vs {x['a']} prediction & result ({jt})", f"{x['h']} vs {x['a']} result ({jt})", f"{x['h']} vs {x['a']} prediction and result"])
        desc = f"{x['h']} vs {x['a']}, {trn}, {quand}: the algo gave {fav} {pct}%. Result: {gagnant}{(' ' + sc) if sh + sa else ''}."
    ld = [{'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{x['h']} – {x['a']}", 'sport': 'Badminton',
           'startDate': dt.datetime.fromtimestamp(int(x['t']), dt.timezone.utc).isoformat(),
           'competitor': [{'@type': 'Person', 'name': n} for n in joueurs(x['h']) + joueurs(x['a'])],
           'url': f"{SITE}{b}/match/{x['id']}", 'location': {'@type': 'Place', 'name': nom_tournoi(x) or 'BWF'}}]   # 552
    if indexer is None:                                       # 1111 : R4 jugée sur la page française réelle
        indexer = match_indexable(x, J, T) if not fr else None
    html_ = page(titre, desc, f"{b}/match/{x['id']}", corps, ld, image=image, L=L, indexer=True if indexer is None else indexer)
    if indexer is None and not SQ.indexable('bad_match_fini', SQ.faits_match_fini(html_)):
        html_ = SQ.marquer_noindex(html_)                    # 1111 : faits insuffisants → hors de Google, comme avant
    return html_


# 1111 (22/12/2026, Lucas : « rétablis l'indexation des matchs terminés de ping et de badminton qui ont un contenu
# suffisant ») — le bloc de faits d'une page de match terminé (règle R4 de scripts/seo_qualite.py, point c) : ce que le
# site a vraiment suivi des joueurs — le bilan de chacun (s'il a au moins MIN_JOUEUR matchs jugés : sa page existe ; en
# double, chacun des quatre joueurs) et les autres face-à-face suivis des deux camps. Sans ces faits, aucun bloc.
def bloc_faits(x, J, L='fr'):
    fr = L != 'en'
    lignes = []
    for camp in (x['h'], x['a']):
        for nom in joueurs(camp):
            j = J.get(cle_joueur(nom)) or {}
            n = int(j.get('n') or 0)
            if n >= MIN_JOUEUR:
                v, bons = int(j.get('v') or 0), int(j.get('bons') or 0)
                lien = _lien_joueur(nom, J, L)
                lignes.append(f"{lien} : {n} matchs suivis, {v} victoire{'s' if v > 1 else ''} ; l'algo a trouvé le vainqueur {bons} fois sur {n}."
                              if fr else f"{lien}: {n} matches followed, {v} win{'s' if v != 1 else ''}; the algo found the winner {bons} times out of {n}.")
    ff = [m for m in (J.get(cle_joueur(joueurs(x['h'])[0])) or {}).get('derniers') or []
          if m.get('adv') == x['a'] and str(m.get('id')) != str(x['id'])]
    if ff:
        vh = sum(1 for m in ff if m.get('v'))
        der = max(ff, key=lambda m: int(m.get('t') or 0))
        sc_ = str(der.get('sc') or '') if str(der.get('sc') or '') not in ('', '0-0') else ''   # sans manches connues : pas de score
        lignes.append((f"Leurs autres face-à-face suivis : {len(ff)} — {e(x['h'])} {vh}, {e(x['a'])} {len(ff) - vh}. "
                       f"Le plus récent : {e(jour(der['t'], L))}, {e(x['h'])} {'gagne' if der.get('v') else 'perd'}{(' ' + e(sc_)) if sc_ else ''}.")
                      if fr else (f"Their other meetings followed: {len(ff)} — {e(x['h'])} {vh}, {e(x['a'])} {len(ff) - vh}. "
                                  f"Most recent: {e(jour(der['t'], L))}, {e(x['h'])} {'won' if der.get('v') else 'lost'}{(' ' + e(sc_)) if sc_ else ''}."))
    if not lignes:
        return ''
    t = 'Les joueurs chez nous' if fr else 'The players on Game Set Algo'
    return f'<div class="panel" data-fait="bloc"><p class="fj-t">{t}</p><ul class="l">' + ''.join(f'<li>{l}</li>' for l in lignes) + '</ul></div>\n'


def match_indexable(x, J, T=None):
    """1111 : la décision R4 d'un match terminé, mesurée sur sa page FRANÇAISE réelle (la page anglaise suit)."""
    return SQ.indexable('bad_match_fini', SQ.faits_match_fini(page_match(x, J, L='fr', T=T, indexer=None)))


def page_joueur(k, j, L='fr'):
    """566 (Lucas : « fais la même pour toutes les fiches et tous les sports ») : la fiche en bandeau (compétitions,
    bilan, vainqueurs trouvés, bouton Suivre), la forme en pastilles, ce que l'algo annonçait (deux barres), les
    derniers matchs en lignes. Le prochain match reste sur la page du jour (avec le % de l'algo)."""
    fr = L != 'en'
    b = base(L)
    n, v = j['n'], j['v']
    bons = j['bons']
    # 577 (Lucas : « un lien qui redirige vers le prochain match du joueur ») : son prochain match (page sans %), sinon
    # la page du jour comme avant
    px = j.get('prochain')
    if px:
        prochain = (f'<div class="panel"><p class="fj-t">{"Prochain match" if fr else "Next match"}</p>'
                    f'<p style="margin:0 0 10px"><b>{"contre" if fr else "vs"} {e(str(px["adv"]))}</b> <small>— {e(px.get("tournoi") or "")}'
                    f'{", " if px.get("tournoi") else ""}{e(date_l(px["t"], L))}</small></p>'
                    f'<a class="cta" href="{b}/match/{e(str(px["id"]))}">{"Voir le match →" if fr else "See the match →"}</a>{BOUTON_PARTAGE if fr else BOUTON_SHARE}</div>')
    elif fr:
        prochain = f'<div class="panel"><p>Son prochain match, avec le % de l\'algo, est sur la page du jour.</p><a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a>{BOUTON_PARTAGE}</div>'
    else:
        prochain = f'<div class="panel"><p>Their next match, with the algo’s %, is on today’s page.</p><a class="cta" href="{accueil(L)}">See today’s predictions</a>{BOUTON_SHARE}</div>'
    D = j['derniers']
    V_, D_ = ('V', 'D') if fr else ('W', 'L')
    li = []
    for m in D:
        ok = "✅" if m["bon"] else "❌"
        res = f'<i class="fj-p">{V_}</i>' if m['v'] else f'<i class="fj-p d">{D_}</i>'
        avec = (f" ({'avec' if fr else 'with'} {e(m['avec'])})" if m.get('avec') else '')
        li.append(f'<li>{res}<div><a href="{b}/match/{m["id"]}">{"contre" if fr else "vs"} {e(m["adv"])}</a>{avec}'
                  f'<small>{e(m["sc"])} · {e(jour(m["t"], L))}</small></div>'
                  f'<div class="fj-pc"><b>{m["p"]}{" %" if fr else "%"}</b>{"annoncé" if fr else "announced"} {ok}</div></li>')
    pastilles = ''.join(f'<i class="fj-p{"" if m["v"] else " d"}">{V_ if m["v"] else D_}</i>' for m in D[:10])
    eps = ' · '.join(sorted(epreuve_l(x, L) for x in (j.get('epreuves') or [])))
    lg = eps
    nom_j = j['nom']
    s_txt = SUIVRE_TXT if fr else SUIVRE_TXT_EN
    suivre = (f'<div class="fj-suivre"><button class="fav" type="button" data-fav-joueur="{e(nom_j)}" data-cle="bad:{e(nom_j)}" '
              f'aria-pressed="false" hidden></button><span class="fav-msg" role="status"></span><small>{e(s_txt)}</small></div>')
    pct = round(100 * bons / n)
    k_d = len(D)
    a_moy = sum(m['p'] for m in D) / (100 * k_d) if k_d else 0
    r_d = sum(1 for m in D if m['v']) / k_d if k_d else 0
    ev = sum(1 for m in D if m['v']) - sum(m['p'] for m in D) / 100

    def barre(lib, x, cl):
        return (f'<div class="fj-duo {cl}"><span>{lib}</span><div class="fj-barre"><i style="width:{100 * x:.1f}%"></i></div>'
                f'<b>{round(100 * x)}{" %" if fr else "%"}</b></div>')
    ecart = f"{abs(ev):.1f}".replace('.', ',') if fr else f"{abs(ev):.1f}"
    if abs(ev) < 0.05:
        verdict, cl_v = ("= autant de victoires que prévu" if fr else "= as many wins as expected"), ''
    elif fr:
        verdict, cl_v = f"{'▲' if ev > 0 else '▼'} {ecart} victoire{'s' if abs(ev) >= 2 else ''} {'de plus' if ev > 0 else 'de moins'} que prévu", ('ok' if ev > 0 else 'ko')
    else:
        verdict, cl_v = f"{'▲' if ev > 0 else '▼'} {ecart} win{'s' if abs(ev) >= 2 else ''} {'more' if ev > 0 else 'fewer'} than expected", ('ok' if ev > 0 else 'ko')
    kpis = ''.join(f'<div><b>{x}</b><span>{y}</span></div>' for x, y in (
        (f'{v}-{n - v}', 'matchs suivis' if fr else 'matches followed'),
        (f'{bons}/{n}', 'vainqueurs trouvés' if fr else 'winners found'),
        (f'{round(100 * a_moy)}{" %" if fr else "%"}', 'annoncé en moyenne' if fr else 'average announced')))
    if fr:
        corps = f"""<div class="fj-id"><p class="fj-k">🏸 Badminton · {e(lg)}</p><h1>{e(nom_j)}</h1><div class="fj-kpi">{kpis}</div>{suivre}</div>
<p class="sub">Badminton · {e(lg)} · {n} matchs suivis par l'algo</p>
<div class="panel"><p class="fj-t">Forme récente <span>· du plus récent au plus ancien</span></p><div class="fj-forme">{pastilles}</div>
<p style="margin:0"><b>{v} victoire{'s' if v > 1 else ''} – {n - v} défaite{'s' if n - v > 1 else ''}</b> sur ces matchs.</p></div>
<h2>Ce que l'algo annonçait</h2><p class="sub">Pour {e(nom_j)}, contre ce qui est arrivé — ses {k_d} derniers matchs.</p>
<div class="panel">{barre('Annoncé', a_moy, 'fj-a')}{barre('Réel', r_d, 'fj-r')}<p class="fj-verdict {cl_v}">{verdict}</p>
<p style="margin:10px 0 0">L'algo a trouvé le vainqueur de <b>{bons} de ses {n} matchs</b> ({pct} %), erreurs comprises.</p></div>
<h2>Ses derniers matchs</h2><ul class="fj-l">{''.join(li)}</ul>
{prochain}
<p><a href="{b}/joueurs">Tous les joueurs</a></p>"""
        titre = f"{nom_j} : pronostics et résultats de l'algo (badminton)"
        desc = f"{nom_j} (badminton, {eps}) : {v} victoires et {n - v} défaites sur {n} matchs suivis ; l'algo a trouvé {bons} vainqueurs sur {n}."
    else:
        corps = f"""<div class="fj-id"><p class="fj-k">🏸 Badminton · {e(lg)}</p><h1>{e(nom_j)}</h1><div class="fj-kpi">{kpis}</div>{suivre}</div>
<p class="sub">Badminton · {e(lg)} · {n} matches followed by the algo</p>
<div class="panel"><p class="fj-t">Recent form <span>· most recent first</span></p><div class="fj-forme">{pastilles}</div>
<p style="margin:0"><b>{v} win{'s' if v != 1 else ''} – {n - v} loss{'es' if n - v != 1 else ''}</b> in these matches.</p></div>
<h2>What the algo announced</h2><p class="sub">For {e(nom_j)}, against what happened — last {k_d} matches.</p>
<div class="panel">{barre('Announced', a_moy, 'fj-a')}{barre('Actual', r_d, 'fj-r')}<p class="fj-verdict {cl_v}">{verdict}</p>
<p style="margin:10px 0 0">The algo picked the winner in <b>{bons} of their {n} matches</b> ({pct}%), mistakes included.</p></div>
<h2>Latest matches</h2><ul class="fj-l">{''.join(li)}</ul>
{prochain}
<p><a href="{b}/joueurs">All players</a></p>"""
        titre = f"{nom_j}: algo predictions and results (badminton)"
        desc = f"{nom_j} (badminton, {eps}): {v} wins and {n - v} losses in {n} matches followed; the algo found {bons} winners out of {n}."
    ld = [{'@context': 'https://schema.org', '@type': 'Person', 'name': nom_j, 'url': f"{SITE}{b}/joueur/{k}"}]
    return page(titre, desc, f"{b}/joueur/{k}", corps, ld, L=L, indexer=SQ.indexable('bad_joueur', {'n': n}))   # 1065 : R7


def page_a_venir(m, J, L='fr', T=None, image=None, sans_resultat=False):
    """548 : la page d'un match À VENIR (même adresse que sa future page de résultat) : les joueurs, la compétition,
    l'heure, et l'invitation à voir le % sur la page du jour. JAMAIS le %, le favori ni le score probable : elle ne lit
    que CHAMPS_VENIR. sans_resultat : le match n'a jamais été jugé (reporté, abandonné) — page non indexée."""
    m = {k: m[k] for k in CHAMPS_VENIR if k in m}
    fr = L != 'en'
    b = base(L)
    h, a = m['h'], m['a']
    quand = date_l(m['t'], L)
    j = jour(m['t'], L)
    tour = (' · ' + e(m['tour'])) if m.get('tour') else ''
    ep_l = epreuve_l(m.get('epreuve'), L)
    trn = tournoi_fr(m.get('tournoi'), ep_l)
    sous = f"Badminton · {e(trn)}{tour} · {e(quand)}"
    jh, ja = _lien_joueur(h, J, L), _lien_joueur(a, J, L)
    cible = f"{accueil(L)}#match={e(str(m['id']))}"
    if sans_resultat:
        if fr:
            corps = (f'<h1>{e(h)} – {e(a)}</h1><p class="sub">{sous}</p><div class="panel"><p>Ce match n\'a pas de résultat jugé '
                     f'(reporté, abandonné ou non joué) : il ne compte pas dans le bilan de l\'algo.</p>'
                     f'<a class="cta" href="{accueil(L)}">Voir les pronostics du jour</a></div><p>Les joueurs : {jh} · {ja}</p>')
            titre = f"{h} – {a} : pas de résultat"
        else:
            corps = (f'<h1>{e(h)} vs {e(a)}</h1><p class="sub">{sous}</p><div class="panel"><p>This match has no judged result '
                     f'(postponed, retired or not played): it does not count in the algo’s record.</p>'
                     f'<a class="cta" href="{accueil(L)}">See today’s predictions</a></div><p>The players: {jh} · {ja}</p>')
            titre = f"{h} vs {a}: no result"
        return page(titre, titre, f"{b}/match/{m['id']}", corps, None, indexer=False, L=L)
    if fr:
        corps = f"""<h1>{e(h)} – {e(a)} : pronostic</h1>
<p class="sub">{sous}</p>
<div class="panel"><h2 style="margin-top:0">Qui va gagner ?</h2><p>L'algo a calculé le % de victoire de chaque joueur pour ce match. Il est publié avant le début sur la page du jour, puis jugé ici après le match : le % annoncé, le résultat et le verdict.</p>
<a class="cta" href="{cible}">Voir le % de l'algo</a>{BOUTON_PARTAGE}<p><small>Réservé aux abonnés Plus ; le match du jour est offert à tous.</small></p></div>
<p>Les joueurs : {jh} · {ja}</p>{_lien_tournoi(m, T, L)}
<p><a href="{b}/matchs">Tous les matchs</a></p>"""
        jt = jour_titre(m['t'], L)                               # 1061 : « X – Y : pronostic de l'algo (17/12/2026, badminton) »
        titre = ajuster([f"{h} – {a} : pronostic de l'algo ({jt}, badminton)", f"{h} – {a} : pronostic ({jt}, badminton)",
                         f"{h} – {a} : pronostic ({jt})", f"{h} – {a} : pronostic"])
        desc = f"{h} contre {a}, {trn}, {quand} : qui va gagner ? Le % de victoire de l'algo est publié avant le match, puis jugé après le résultat."
    else:
        corps = f"""<h1>{e(h)} vs {e(a)}: prediction</h1>
<p class="sub">{sous}</p>
<div class="panel"><h2 style="margin-top:0">Who will win?</h2><p>The algo has computed each player’s win % for this match. It is published before the start on today’s page, then judged here after the match: the announced %, the result and the verdict.</p>
<a class="cta" href="{cible}">See the algo’s %</a>{BOUTON_SHARE}<p><small>For Plus subscribers; the match of the day is free for everyone.</small></p></div>
<p>The players: {jh} · {ja}</p>{_lien_tournoi(m, T, L)}
<p><a href="{b}/matchs">All matches</a></p>"""
        jt = jour_titre(m['t'], L)                               # 1061
        titre = ajuster([f"{h} vs {a} prediction ({jt}, badminton)", f"{h} vs {a} prediction ({jt})", f"{h} vs {a} prediction"])
        desc = f"{h} vs {a}, {trn}, {quand}: who will win? The algo’s win % is published before the match, then judged after the result."
    ld = [{'@context': 'https://schema.org', '@type': 'SportsEvent', 'name': f"{h} – {a}", 'sport': 'Badminton',
           'startDate': dt.datetime.fromtimestamp(int(m['t']), dt.timezone.utc).isoformat(),
           'eventStatus': 'https://schema.org/EventScheduled',
           'competitor': [{'@type': 'Person', 'name': n} for n in joueurs(h) + joueurs(a)],
           'url': f"{SITE}{b}/match/{m['id']}", 'location': {'@type': 'Place', 'name': nom_tournoi(m) or 'BWF'}}]   # 552
    return page(titre, desc, f"{b}/match/{m['id']}", corps, ld, image=image, L=L)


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
           'endDate': dt.datetime.fromtimestamp(int(t['fin']), dt.timezone.utc).isoformat(), 'url': f"{SITE}{b}/tournoi/{k}",
           'location': {'@type': 'Place', 'name': nom}}]   # 552
    return page(titre, desc, f"{b}/tournoi/{k}", corps, ld, L=L)


# 28/11/2026 (paquet 551, Lucas : « une page « Comment l'algo calcule » … en mots simples ») 
METHODE = {
    'fr': {
        'titre': "Badminton : comment l'algo calcule le % de victoire", 'h1': "Comment l'algo calcule",
        'desc': "Le % de victoire et le score en manches de chaque match de badminton (circuits BWF), expliqués simplement : "
                "un Elo propre au badminton, appris sur plus de 65 000 matchs, jugé sur chaque match.",
        'sub': 'Badminton · circuits BWF, simples et doubles',
        'blocs': [
            ("Ce que l'algo donne", ["Pour chaque match du jour : le % de victoire de chaque joueur (ou de chaque paire), et le score en manches le plus probable."]),
            ("D'où vient le %", ["Chaque joueur a une note, comme aux échecs (un « Elo »). Gagner contre un joueur mieux noté fait monter davantage ; perdre contre un joueur moins bien noté fait baisser davantage. L'écart entre les deux notes donne le % de victoire.",
                                 "Cette note propre au badminton a été apprise sur plus de 65 000 matchs des circuits BWF collectés depuis 2021, et elle est mise à jour après chaque match.",
                                 "Elle compte la part des points gagnés, pas seulement le vainqueur : gagner 21-19 ou 21-5, ce n'est pas pareil.",
                                 "En double, chaque joueur a sa propre note : une paire nouvelle profite du passé de ses deux joueurs."]),
            ("Le score le plus probable", ["Il vient du % de victoire, recalé sur la fréquence réelle des matchs en 3 manches dans chaque épreuve."]),
            ("Comment on vérifie", ["Chaque réglage a été appris sur 2021–2022, puis jugé une seule fois de 2023 à novembre 2026 : 71 % de bons vainqueurs.",
                                    "Le pronostic n'est plus modifié à l'heure prévue du match : c'est lui qui est jugé, puis publié avec le résultat sur la page du match. Tous les matchs comptent, erreurs comprises."]),
            ("Ce qui est gratuit", ["Les résultats, le verdict de l'algo et les pages des matchs, des joueurs et des tournois sont publics. Le % des matchs à venir est réservé aux abonnés Plus ; le match du jour est offert à tous."]),
        ],
        'fin': "L'algo est indépendant. Il ne donne aucun conseil de pari.",
    },
    'en': {
        'titre': 'Badminton: how the algo computes the win %', 'h1': 'How the algo computes',
        'desc': 'The win % and the game score of every badminton match (BWF circuits), explained simply: a badminton Elo '
                'learned on more than 65,000 matches, judged on every match.',
        'sub': 'Badminton · BWF circuits, singles and doubles',
        'blocs': [
            ('What the algo gives', ['For every match of the day: each player’s (or each pair’s) win %, and the most likely game score.']),
            ('Where the % comes from', ['Each player has a rating, as in chess (an “Elo”). Beating a higher-rated player raises it more; losing to a lower-rated player lowers it more. The gap between the two ratings gives the win %.',
                                        'This badminton rating was learned on more than 65,000 BWF matches collected since 2021, and it is updated after every match.',
                                        'It counts the share of points won, not just the winner: winning 21-19 or 21-5 is not the same.',
                                        'In doubles, each player has their own rating: a new pair benefits from both players’ history.']),
            ('The most likely score', ['It comes from the win %, recalibrated on how often matches really go to three games in each event.']),
            ('How we check', ['Every setting was learned on 2021–2022, then judged once from 2023 to November 2026: 71% of winners found.',
                              'The prediction is frozen at the scheduled time of the match: that is the one we judge, then publish with the result on the match page. Every match counts, mistakes included.']),
            ('What is free', ['Results, the algo’s verdict and the match, player and tournament pages are public. The % of upcoming matches is for Plus subscribers; the match of the day is free for everyone.']),
        ],
        'fin': 'The algorithm is independent. It gives no betting advice.',
    },
}


def page_methode(L='fr'):
    """551 : « Comment l'algo calcule », en mots simples (les mêmes faits que la page du jour)."""
    M = METHODE['en' if L == 'en' else 'fr']
    b = base(L)
    blocs = ''.join(f'<h2>{e(t)}</h2>' + ''.join(f'<p>{e(x)}</p>' for x in ps) for t, ps in M['blocs'])
    voir = "Voir les pronostics du jour" if L != 'en' else "See today’s predictions"
    corps = (f'<h1>{e(M["h1"])}</h1><p class="sub">{e(M["sub"])}</p><div class="panel">{blocs}<p><small>{e(M["fin"])}</small></p></div>'
             f'<div class="panel"><a class="cta" href="{accueil(L)}">{voir}</a>{BOUTON_PARTAGE if L != "en" else BOUTON_SHARE}</div>')
    ld = [{'@context': 'https://schema.org', '@type': 'Article', 'headline': M['titre'], 'inLanguage': 'en' if L == 'en' else 'fr',
           'url': f"{SITE}{b}/methode"}]
    return page(M['titre'], M['desc'], f"{b}/methode", corps, ld, L=L)


def index_matchs(recents, L='fr', venir=()):
    b = base(L)
    vl = ''.join(f'<li><a href="{b}/match/{m["id"]}">{e(m["h"])} {"–" if L != "en" else "vs"} {e(m["a"])}</a> '
                 f'<small>{e(date_l(m["t"], L))}</small></li>' for m in venir)
    if vl:                                                     # 548 : les matchs à venir, sans aucun %
        vl = (f'<h2>Matchs à venir</h2><p class="sub">Le % de l\'algo est sur la page du jour ; le résultat arrive ici après le match.</p><ul class="l">{vl}</ul><h2>Matchs terminés</h2>'
              if L != 'en' else f'<h2>Upcoming matches</h2><p class="sub">The algo’s % is on today’s page; the result comes here after the match.</p><ul class="l">{vl}</ul><h2>Finished matches</h2>')
    if L != 'en':
        li = ''.join(f'<li><a href="{b}/match/{m["id"]}">{e(m["titre"])}</a> <small>{e(date_l(m["t"], L))}</small></li>' for m in recents)
        corps = f'<h1>Matchs de badminton terminés</h1><p class="sub">Les {len(recents)} derniers matchs jugés : le % de l\'algo, le résultat, le verdict.</p>{vl}<ul class="l">{li}</ul>'
        return page('Badminton : matchs terminés et pronostics de l\'algo', 'Les derniers matchs de badminton jugés '
                    '(circuits BWF) : le % de l\'algo avant le match et le résultat.', f'{b}/matchs', corps)
    li = ''.join(f'<li><a href="{b}/match/{m["id"]}">{e(m["titre"])}</a> <small>{e(date_l(m["t"], L))}</small></li>' for m in recents)
    corps = f'<h1>Finished badminton matches</h1><p class="sub">The latest {len(recents)} judged matches: the algo’s %, the result, the verdict.</p>{vl}<ul class="l">{li}</ul>'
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


def _carte_venir(cf, m, carte):
    """548 : l'image « Qui va gagner ? » d'un match à venir — aucun chiffre (p_h None). La même adresse reçoit l'image
    du résultat une fois le match jugé."""
    if carte is None:
        return None
    try:
        png = carte(m['h'], m['a'], f"{tournoi_fr(m.get('tournoi'), str(m.get('epreuve') or ''))} · {date_fr(m['t'])}", None, None, 'BADMINTON · ' + str(m.get('epreuve') or ''))
        if not png:
            return None
        cf.put(f"site/algo/partage/bad/{m['id']}.png", png, content_type='image/png')
        return f"/partage/bad/{m['id']}.png"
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


def _retirer_anciennes(cf, E, R, maintenant, lot=None):
    """1111 : plus appelée (remplacée par _reindexer : la règle des faits R4). Gardée pour l'historique du paquet 1065.
    1065 : les pages de match terminé publiées AVANT ce paquet reçoivent « noindex, follow » (R4), au plus lot matchs
    par passage, du plus ancien au plus récent (curseur dans l'état). La page est relue au coffre et réécrite avec la
    seule balise robots en plus : rien d'autre ne change pour le visiteur. Les pages faites depuis l'ont déjà."""
    lot = lot or LOT_NOINDEX
    debut = E.setdefault('noindex_1065_debut', int(maintenant.timestamp()))
    cur = tuple(E.get('noindex_1065_cur') or (0, ''))
    suite = sorted((m for m in R if int(m['t']) <= debut and (int(m['t']), str(m['id'])) > cur), key=lambda m: (int(m['t']), str(m['id'])))
    n = 0
    for m in suite[:lot]:
        for L in LANGUES:
            cle = f"{prefixe(L)}match/{m['id']}.html"
            brut = cf.get(cle)
            if brut:
                texte = brut.decode('utf-8')
                if not SQ.est_noindex(texte):
                    _html(cf, cle, SQ.marquer_noindex(texte))
                    n += 1
        cur = (int(m['t']), str(m['id']))
    E['noindex_1065_cur'] = list(cur)
    if len(suite) <= lot:
        E['noindex_1065_ok'] = True
    return n


LOT_REINDEX = 800                 # 1111 : pages de match terminé refaites par passage (rattrapage de la règle des faits)


def _reindexer(cf, E, J, T, R, maintenant, cle_archive, jour_, lot=None):
    """1111 (22/12/2026) : comme tennis_de_table/pages_tt._reindexer — les pages de match terminé déjà publiées sont
    refaites depuis l'archive (curseur rattrapage_1111), avec le bloc de faits et la décision R4 mesurée sur la page
    réelle, notée dans le suivi pour le plan. Renvoie (pages refaites, pages indexables), ou None quand tout est fait."""
    if E.get('reindex_1111_ok'):
        return None
    lot_ = _valides(_rattrapage(cf, E, maintenant, cle_archive, 'rattrapage_1111', 'reindex_1111_ok', lot or LOT_REINDEX))
    RI = {str(m['id']): m for m in R}
    n = n_ix = 0
    for x in lot_:
        ix = match_indexable(x, J, T)
        img = f"/partage/bad/{x['id']}.png"
        _deux(cf, f"match/{x['id']}", lambda L, x=x, ix=ix, img=img: page_match(x, J, image=img, L=L, T=T, indexer=ix))
        if str(x['id']) in RI:
            RI[str(x['id'])].update({'ix': ix, 'maj': jour_})
        n += 1
        n_ix += int(ix)
    if lot_:
        E['plan_1065'] = False                                 # le plan est refait au passage suivant (nouvelles adresses)
    return n, n_ix


def _valides(L):
    return [x for x in L if 'p_h' in x and x.get('g') in (1, 2)]


def publier(cf, juges, maintenant, cle_archive=None, journal=print, signaler=None, carte=None, a_venir=None):
    """juges : matchs jugés à ce passage (déjà archivés). Tant que le rattrapage n'est pas fini, on lit l'archive
    (qui contient déjà ces matchs) au lieu de juges. Met à jour les pages, en français et en anglais (547).
    547 : un état déjà rempli avant les tournois et l'anglais relit l'archive une seconde fois, par lots de
    548 : a_venir (les matchs pas encore commencés, CHAMPS_VENIR seulement) : leur page sans aucun %, à la même
    adresse que leur future page de résultat ; refaite seulement si l'heure ou le tour change.
    RATTRAPAGE_547, pour les tournois et les pages match des deux langues ; les pages joueur anglaises suivent par lots
    de LOT_JOUEURS_EN. Pendant ce rattrapage, les tournois ne comptent que l'archive (rien deux fois)."""
    brut = cf.get(CLE_ETAT)
    E = json.loads(brut) if brut else {}
    if not brut:                                               # 547 : état neuf, tout passe par le rattrapage principal
        E.update({'tournois_ok': True, 'en_joueurs_ok': True, 'reindex_1111_ok': True})   # 1111 : déjà avec la règle des faits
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
    RI = {str(m['id']): m for m in R}                          # 1111 : la décision R4 de chaque match, gardée pour le plan
    n_ix = 0
    for x in a_faire.values():                                 # après les joueurs : les liens vers leurs pages existent
        img = _carte(cf, x, carte, maintenant)
        ix = match_indexable(x, J, T)                          # 1111 : R4 réécrite — les faits de la page décident
        _deux(cf, f"match/{x['id']}", lambda L, x=x, img=img, ix=ix: page_match(x, J, image=img, L=L, T=T, indexer=ix))
        if str(x['id']) in RI:
            RI[str(x['id'])]['ix'] = ix
        n_ix += int(ix)
        # 1069 (18/12/2026, Lucas : « être mieux trouvé ») : un match retiré de Google n'est jamais signalé à IndexNow ;
        # 1111 : un match terminé qui passe la règle des faits (R4) l'est (la règle unique seo_qualite.indexable() décide)
        if ix:
            nouvelles += [f"{SITE}{base(L)}/match/{x['id']}" for L in LANGUES]
    # 548 : les matchs à venir — une page sans %, puis la page du résultat la remplace (même adresse)
    V = E.setdefault('a_venir', {})
    for i in a_faire:
        V.pop(str(i), None)
    ts = maintenant.timestamp()
    n_v = n_img = 0
    for m in sorted(a_venir or [], key=lambda m: (m.get('t') or 0, str(m.get('id')))):
        m = {k: m[k] for k in CHAMPS_VENIR if k in m}
        if not all(m.get(k) for k in ('id', 't', 'h', 'a')) or int(m['t']) <= ts or m['id'] in a_faire:
            continue
        m['t'] = int(m['t'])
        if V.get(str(m['id'])) == m:
            continue
        V[str(m['id'])] = m
        img = None
        if n_img < CARTES_VENIR:
            img = _carte_venir(cf, m, carte)
            n_img += int(bool(img))
        _deux(cf, f"match/{m['id']}", lambda L, m=m, img=img: page_a_venir(m, J, L, T, image=img))
        nouvelles += [f"{SITE}{base(L)}/match/{m['id']}" for L in LANGUES]
        n_v += 1
    for i, m in list(V.items()):
        if m['t'] < ts - A_VENIR_JOURS * 86400:                # jamais jugé : la page le dit, sans être indexée
            _deux(cf, f"match/{m['id']}", lambda L, m=m: page_a_venir(m, J, L, T, sans_resultat=True))
            del V[i]
    venir = sorted((m for m in V.values() if m['t'] > ts), key=lambda m: (m['t'], str(m['id'])))
    # 577 : le prochain match de chaque joueur (le plus proche) ; sa page est refaite quand il change ou qu'il est passé
    proch = {}
    for m in venir:
        for nom, adv in ((m['h'], m['a']), (m['a'], m['h'])):
            proch.setdefault(cle_joueur(nom), {'id': m['id'], 't': m['t'], 'adv': adv, 'tournoi': nom_tournoi(m) or None})
    for k, j in J.items():
        if j.get('n', 0) < MIN_JOUEUR:
            continue
        nv = proch.get(k)
        if (j.get('prochain') or {}).get('id') != (nv or {}).get('id'):
            if nv:
                j['prochain'] = nv
            else:
                j.pop('prochain', None)
            changes.add(k)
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
    if juges or t_changes or n_v or E.get('index_le') != jour_ or not E.get('index_547') or not E.get('plan_1065'):   # 1065 : plan refait une fois
        for L in LANGUES:
            nouvelles += [f"{SITE}{base(L)}/matchs", f"{SITE}{base(L)}/joueurs", f"{SITE}{base(L)}/tournois"]
        _deux(cf, 'matchs', lambda L: index_matchs(R[:INDEX_MATCHS], L, venir[:300]))
        _deux(cf, 'joueurs', lambda L: index_joueurs(J, L))
        _deux(cf, 'tournois', lambda L: index_tournois(T, L))
        _deux(cf, 'methode', page_methode)                    # 551
        rech = {j['nom']: k for k, j in J.items() if j['n'] >= MIN_JOUEUR}   # 549 : les fiches, pour la recherche
        cf.put(CLE_RECHERCHE, json.dumps(rech, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8'),
               content_type='application/json; charset=utf-8')
        limite = maintenant.timestamp() - SITEMAP_JOURS * 86400
        paire = lambda c, d: [(c, d), ('/en' + c, d)]  # noqa: E731
        ch = [(BASE, jour_)]
        for n in ('matchs', 'joueurs', 'tournois', 'methode'):   # 551 : + méthode
            ch += paire(f'{BASE}/{n}', jour_)
        # 1065 : seulement les pages indexables (seo_qualite.indexable) et au plus le plafond de chaque famille
        # (seo_qualite.PLAFONDS, par langue) : jamais un match terminé (R4) ; les matchs à venir, les joueurs, les compétitions
        plaf = SQ.Plafonds(journal=journal)
        for m in venir:                                       # 548 : les matchs à venir (page sans %)
            if SQ.indexable('bad_match_a_venir') and plaf.accepter('bad_match_a_venir'):
                ch += paire(f"{BASE}/match/{m['id']}", jour_)
        for k, t in sorted(T.items(), key=lambda kv: -kv[1]['fin']):
            if t['n'] >= MIN_TOURNOI and SQ.indexable('bad_tournoi') and plaf.accepter('bad_tournoi'):
                ch += paire(f"{BASE}/tournoi/{k}", t.get('maj') or jour_)
        for k, j in sorted(J.items(), key=lambda kv: -kv[1]['n']):
            if j['n'] >= MIN_JOUEUR and SQ.indexable('bad_joueur', {'n': j['n']}) and plaf.accepter('bad_joueur'):
                ch += paire(f"{BASE}/joueur/{k}", j.get('maj') or jour_)
        for m in R:                                            # du plus récent au plus ancien : le plafond coupe les plus vieux
            # 1111 : seulement les matchs dont la page a passé la règle des faits (R4, 'ix' noté à sa construction) ; la
            # date est celle de la dernière construction de la page (relue par Google après le retrait du noindex)
            if m['t'] >= limite and m.get('ix') and plaf.accepter('bad_match_fini'):
                d_ = dt.datetime.fromtimestamp(m['t'], dt.timezone.utc).date().isoformat()
                ch += paire(f"{BASE}/match/{m['id']}", max(d_, str(m.get('maj') or d_)))
        cf.put(CLE_SITEMAP, sitemap(ch[:PLAFOND_PLAN]).encode('utf-8'), content_type='application/xml; charset=utf-8')
        E['index_le'] = jour_
        E['index_547'] = True
        E['plan_1065'] = True
    # 1111 : les pages de match terminé déjà publiées (marquées « noindex » par le paquet 1065) sont refaites par lots
    # depuis l'archive, avec le bloc de faits et la règle R4 réécrite ; l'ancien marquage par lots (1065) s'arrête.
    E['noindex_1065_ok'] = True
    r_ix = _reindexer(cf, E, J, T, R, maintenant, cle_archive, jour_) if cle_archive and E.get('rattrapage_fini') else None
    cf.put(CLE_ETAT, json.dumps(E, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), content_type='application/json')
    if r_ix:
        journal(f"  pages : {r_ix[0]} pages de match terminé refaites (1111), {r_ix[1]} réindexées (règle des faits R4), "
                f"{r_ix[0] - r_ix[1]} gardées hors de Google" + ('' if E.get('reindex_1111_ok') else ', suite au prochain passage'))
    if a_faire:
        journal(f"  pages : {n_ix} des {len(a_faire)} matchs terminés de ce passage indexables (règle des faits R4, 1111)")
    journal(f"  pages : {len(a_faire)} matchs, {n_v} à venir, {n_j} joueurs, {n_t} tournois mis à jour (français et anglais), "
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
    return {'matchs': len(a_faire), 'a_venir': n_v, 'joueurs': n_j, 'tournois': n_t, 'signalees': len(nouvelles)}
