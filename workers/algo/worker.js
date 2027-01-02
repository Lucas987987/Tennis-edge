// Worker « algo » (23/10/2026) — deux rôles, sur une adresse qui ne mène pas au dépôt GitHub :
//
// 1. SITE PUBLIC : https://algo.tennis-edge.workers.dev sert la page publique de l'algorithme (algo/index.html et
//    algo/donnees.json, relus sur GitHub Pages et gardés 60 s en cache). C'est l'adresse affichée dans les vidéos.
//
// 2. COFFRE PRIVÉ : /prive/<fichier> renvoie un fichier du coffre (R2, préfixe prive/ : journaux H18/H19/H20,
//    verdicts H19/H20, pronostic complet du jour) — SEULEMENT avec la clé privée (en-tête X-Cle = secret
//    CLE_PRIVEE du worker). Le Lab la lit via Tennis_Edge_Lab/prive.js. Sans clé : 401, et rien ne fuit.
//
// 4. SCORES EN DIRECT : /live (voir plus bas).
// 5. STATISTIQUES EN DIRECT : /live/stats?id= (voir plus bas).
// 6. DÉROULÉ POINT PAR POINT EN DIRECT : /live/points?id= (voir plus bas).
//
// 7. SITE PRIVÉ (22/11/2026, paquet 334) : le Lab (/lab/…) et l'ancien tableau de bord (/tableau/…), autrefois publics
//    sur GitHub Pages, sont lus dans R2 (prive/site/, envoyés par scripts/publier_r2.py) et servis SEULEMENT sur
//    l'adresse workers.dev, jamais sur gamesetalgo.com, après connexion (/connexion, clé CLE_PRIVEE ; cookie de
//    session signé, valable un an). Le site public est lui aussi lu dans R2 d'abord (site/algo/), GitHub Pages ne
//    servant plus que de secours.
//
// Déployé par .github/workflows/deploy_algo.yml (secrets CLE_PRIVEE, GH_TOKEN et RAPIDAPI_KEY posés depuis les
// secrets GitHub).

// 8. COMPTES DES ABONNÉS (23/11/2026, paquet 377) : /compte/api/… (inscription, connexion, e-mails par Brevo) et
//    /compte/admin (workers.dev + clé privée : donner un accès Plus à la main). Données réservées : /site.json et
//    /donnees.json ne sont servis complets qu'à un abonné (ou avec la clé privée) ; les autres reçoivent
//    site_libre.json (le match du jour complet, les autres matchs sans aucun pronostic). Voir comptes.js.
import { adminAnnonces, envoiAnnonces, stopAnnonces } from './annonces.js';   // 640 : annonce du concours par e-mail
import { adminHebdo, envoiHebdo } from './hebdo.js';   // 888 : la lettre du lundi
import { adminMatin, envoiMatin, stopMatin } from './matin.js';   // 1036 : l'e-mail du matin (sur demande)
import { adminEntrees, adminDecalages } from './entrees.js';   // 1043 : matchs absents du site, sols donnés à la main
import { widget, WIDGET, INTEGRER } from './widget.js';   // 903 : le widget à intégrer
import { ticket, TICKET_MATCHS, TICKET_CALCUL } from './ticket.js';   // 1129 : « Passe ton ticket à l'algo »
import { apiBankroll, cronBankroll } from './bankroll.js';   // 1142 : suivi bankroll et concours de bankroll (fictif)
import { retour } from './retours.js';   // 863 : « Que te manque-t-il de TennisExplorer ? »
import { lire as lireCompte } from './comptes.js';   // 1245
import { servirAgenda } from './agenda.js';   // 1245
import { apiCompte, adminComptes, utilisateur, abonne, estAdmin, memeOrigine, essaiFondateurs, finsOffert, routeGoogle, relancesVerif, balayageQuotidien, telegramSite } from './comptes.js';   // 971 : balayageQuotidien   // 615 : essaiFondateurs ; 620 : fins d'accès offert
import { webhookStripe } from './stripe.js';   // 554
import { pageRenouvellement, quotidienRenouvellement } from './renouvellement.js';   // 1107 : résiliation en 3 clics, carte, rappels avant échéance
import { routeEtude, PAGE_KALSHI } from './etudes.js';   // 1100 : étude Kalshi vendue à l'unité (page de vente / rapport complet)
import { apiArena, quotidienArena, quotidienProj } from './arena.js';
import { jourDefi, concoursDuJour } from './concours.js';   // 1001 : la journée de l'Open (vidéo du jour)
import { reveilOpen } from './open.js';   // 1001 : le réveil de l'Open (notification et e-mail du matin)   // 556 : Arena « Défie l'algo »
import { compterVisite, quotidien, poulsVisites, compterEvenements, compterOuverture, relancesDemandes, annulationsDemandes } from './ventes.js';
import { finPage, resumeHebdoVentes } from './entonnoir.js';   // 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre ») : visites par jour et par source, sans identifiant ; résumé du lundi
import { notifsDirect, notifsMatin, notifsTT, notifsBad, notifsOfferts } from './notifs.js';   // 642 : + matchs offerts du jour   // 483 ; 510 : tennis de table ; 521 : badminton
import { notifsFoot, notifsButsFoot } from './notifs.js';   // 961 : alertes des équipes suivies au foot ; 995 : buts des matchs de coupe
import { notifsBasket, notifsBasketMatchs, notifsProjections } from './notifs.js';   // 854 : alertes des équipes et joueurs suivis au basket ; 925 : projections qui bougent

const ORIGINE = 'https://lucas987987.github.io/Tennis-edge/algo/';
const LAB = 'https://lucas987987.github.io';
export const PUBLICS = { '/': 'index.html', '/index.html': 'index.html', '/donnees.json': 'donnees.json',
  '/basket_jeux.json': 'basket_jeux.json', '/nba_jeux.json': 'nba_jeux.json',   // 942 : l'historique des joueurs du basket, à part
  // 21/11/2026 (paquet 328) : site plus léger (site.json d'abord, site_plus.json ensuite), éditeur des mentions
  // légales, image d'aperçu des liens partagés et polices servies par le site lui-même (plus aucun appel à Google)
  '/site.json': 'site.json', '/site_plus.json': 'site_plus.json', '/editeur.json': 'editeur.json', '/partage.png': 'partage.png', '/partage-ticket.png': 'partage-ticket.png',
  // 22/11/2026 (paquet 329) : la page « Comment ça marche »
  '/methode.html': 'methode.html', '/comment-ca-marche': 'methode.html',
  // 25/11/2026 (paquet 437) : nom du joueur → adresse de sa page (liens depuis la fiche d'un match)
  '/joueurs_pages.json': 'joueurs_pages.json',
  // 25/11/2026 (paquet 440) : l'algo sur chaque joueur (Demande à l'algo)
  '/joueurs_perf.json': 'joueurs_perf.json',
  // 866 : les pages joueurs « résultats seulement » (recherche, comparateur), l'identité des joueurs du jour (fiche d'un
  // match) ; et moments.json (837), lu par l'appli mais jamais servi jusqu'ici
  '/joueurs_tous.json': 'joueurs_tous.json', '/identites.json': 'identites.json', '/moments.json': 'moments.json',
  '/cles.json': 'cles.json',   // 870 : « Les clés du match » des matchs à venir, mises en avant dans la fiche
  // 22/11/2026 (paquet 330) : la page « Qui sommes-nous »
  '/apropos.html': 'apropos.html', '/qui-sommes-nous': 'apropos.html', '/notre-projet': 'apropos.html',   // 442 : « Notre projet »
  // 23/11/2026 (paquet 391) : le site s'installe comme une appli (manifeste, service worker, icônes)
  '/manifest.webmanifest': 'manifest.webmanifest', '/sw.js': 'sw.js', '/icone-192.png': 'icone-192.png', '/badge-96.png': 'badge-96.png',   // 484 : icône des notifications
  '/profils_saison.json': 'profils_saison.json',   // 487 : profil de la saison (descriptif)
  // 27/11/2026 (paquet 499) : la page du tennis de table (indépendante pour le moment) ; ses données : /tt.json (RESERVES)
  '/tennis-de-table': 'tennis-de-table.html', '/tennis-de-table.html': 'tennis-de-table.html', '/table-tennis': 'tennis-de-table.html',
  // 27/11/2026 (paquet 520) : la page du badminton (indépendante) ; ses données : /bad.json (RESERVES)
  '/badminton': 'badminton.html', '/badminton.html': 'badminton.html',
  // 07/12/2026 (paquet 752) : le basket (EuroLeague, EuroCup) ; LANCÉ le 08/12/2026 (paquet 761) : /basket.json complet
  // pour l'accès Plus, sinon la version libre (deux matchs offerts par jour, les autres matchs à venir verrouillés)
  '/basket': 'basket.html', '/basket.html': 'basket.html',
  // 13/12/2026 (paquet 950, Lucas : « le foot, la même méthode que le tennis et le basket ») : la page du foot ; ses
  // données : /foot.json (RESERVES, LIBRES, COMPTES), écrites au coffre par foot/previsions_foot.py
  '/foot': 'foot.html', '/foot.html': 'foot.html',
  '/pourquoi-plus': 'pourquoi-plus.html', '/pourquoi-plus.html': 'pourquoi-plus.html',   // 1135 : pourquoi prendre Plus
  '/ticket': 'ticket.html', '/ticket.html': 'ticket.html',   // 1129 : « Passe ton ticket à l'algo » (calcul : ticket.js)
  '/bankroll': 'bankroll.html', '/bankroll.html': 'bankroll.html',   // 1142 : suivi bankroll et concours (calcul : bankroll.js)
  // 28/11/2026 (paquet 549) : la recherche de joueur (trois sports) et les listes des fiches du ping et du badminton
  '/recherche': 'recherche.html', '/en/recherche': 'recherche.html', '/recherche.html': 'recherche.html',
  '/arena': 'arena.html', '/en/arena': 'arena.html', '/arena.html': 'arena.html',   // 556 : Arena « Défie l'algo »
  // 03/12/2026 (paquet 657) : les tops de la saison (scripts/tops.py → tops.json, descriptif)
  '/top': 'top.html', '/en/top': 'top.html', '/top.html': 'top.html', '/tops.json': 'tops.json',
  // 04/12/2026 (paquet 679) : les joueurs et l'algo (scripts/algo_joueurs.py → algo_joueurs.json, descriptif)
  '/joueurs-algo': 'algo_joueurs.html', '/en/joueurs-algo': 'algo_joueurs.html', '/algo_joueurs.html': 'algo_joueurs.html',
  '/algo_joueurs.json': 'algo_joueurs.json',
  '/tt_joueurs.json': 'tt_joueurs.json', '/bad_joueurs.json': 'bad_joueurs.json',
  '/icone-512.png': 'icone-512.png', '/icone-maskable-512.png': 'icone-maskable-512.png', '/apple-touch-icon.png': 'apple-touch-icon.png',
  '/video_tuto.jpg': 'video_tuto.jpg', '/video_tuto_en.jpg': 'video_tuto_en.jpg',   // 735 : images de la vidéo « Comment utiliser le site »
  // 30/11/2026 (paquet 597) : pronostics scellés — les empreintes publiques (scripts/sceau.py, publiées par pages.yml)
  '/sceaux.json': 'sceaux.json' };
// ------------------------------------------------------------------ 1112 : l'appli en anglais à sa propre adresse
// 1112 (22/12/2026, Lucas : « Oui fais-le ») — les pages de l'appli en anglais n'avaient pas d'adresse à elles (servies
// en ?lang=en, canonical vers la page française) : l'anglais n'était jamais indexé à part. Chaque page de l'appli a
// maintenant son adresse anglaise PROPRE, sur la convention des pages Google déjà en /en/… (le chemin français, préfixé
// /en ; sans « .html ») :
//   — le worker sert la même page, mise en anglais CÔTÉ SERVEUR (versionAnglaise) : <html lang="en">, titre,
//     description et aperçus anglais, canonical vers elle-même, textes fixes en anglais (dictionnaire de la page,
//     modèles <template data-en-pour="id">), liens internes vers les pages anglaises ; hreflang fr / en / x-default
//     écrits dans chaque page française, réciproques (les deux versions portent les mêmes) ;
//   — ?lang=en sur une page de l'appli → 301 vers son adresse /en/… (les autres paramètres gardés : source, p, utm_*…) ;
//     ?lang=fr sur une adresse /en/… → 301 vers la française (avec lang=fr, pour forcer le français) ; les anciennes
//     variantes anglaises (/en, /en/methode.html, /en/table-tennis…) → 301 vers l'adresse propre ;
//   — les fichiers lus en chemin relatif par une page servie sous /en/ (polices, site.json, app-….js…) sont servis par
//     EXACTEMENT la même route qu'à la racine (requête réécrite au tout début de fetch) : aucune donnée ni règle (accès
//     Plus, comptes, % de l'algo) ne dépend de l'adresse.
// La page française ne change pas (même fichier, même canonical) ; une 301 n'est jamais comptée (entonnoir 1108 : seule
// la page d'arrivée, en 2xx, compte une visite — une seule fois, avec sa source).
export const APPLI_EN = Object.freeze({
  '/en/': { f: 'index.html', fr: '/',
    titre: 'Game Set Algo: tennis, football and basketball predictions by algorithm',
    desc: "Tennis, football and basketball predictions: every match's win % from an independent algorithm. Published before the match, public record, misses included.",
    ogt: 'Tennis, football and basketball predictions by algorithm', ogd: 'The win % of every match, published before it starts. Public track record, misses included.' },
  '/en/basket': { f: 'basket.html', fr: '/basket',
    titre: 'NBA, EuroLeague and EuroCup predictions by algorithm · Game Set Algo',
    desc: "Basketball predictions by algorithm: for every NBA, EuroLeague and EuroCup match, the win %, the expected score and each player's expected stats. Public track record.",
    ogt: 'NBA, EuroLeague and EuroCup basketball predictions by algorithm',
    ogd: "Basketball predictions by algorithm: for every NBA, EuroLeague and EuroCup match, the win %, the expected score and each player's expected stats. Public track record." },
  '/en/foot': { f: 'foot.html', fr: '/foot',
    titre: 'Football predictions by algorithm · Premier League, Ligue 1, La Liga, Serie A, Bundesliga · Game Set Algo',
    desc: 'Football predictions by algorithm: win, draw, over 2.5 goals, both teams to score. Ligue 1, Premier League, Bundesliga, Serie A, La Liga, Ligue 2, Championship. An algorithm built on results only, with a public track record.',
    ogt: 'Football predictions by algorithm', ogd: "Win, draw, over 2.5 goals, both teams to score: the algo's % for every match, and its public track record." },
  '/en/pourquoi-plus': { f: 'pourquoi-plus.html', fr: '/pourquoi-plus',
    titre: 'Why get Game Set Algo Plus? Results, benefits and prices',
    desc: 'What the algo gets right, with figures, and what Plus adds: the full scenario of every tennis, football and basketball match. 3 days free, no card needed.',
    ogt: 'Why get Game Set Algo Plus?', ogd: 'What the algo gets right, with figures, and what Plus adds to every match.' },
  '/en/ticket': { f: 'ticket.html', fr: '/ticket',
    titre: 'Run your ticket past the algo: the chance it all comes in · Game Set Algo',
    desc: 'Pick your football, tennis and basketball matches: the algo gives the chance that everything comes true, and the most fragile match. No bookmaker prices, just information.',
    ogt: 'Run your ticket past the algo', ogd: 'Pick your matches: the algo gives the chance that everything comes true.' },
  '/en/tennis-de-table': { f: 'tennis-de-table.html', fr: '/tennis-de-table',
    titre: 'Game Set Algo — table tennis: win % and score of every match',
    desc: 'The table tennis algo: win %, most likely score in games and a public track record for every match (International, Poland).',
    ogt: 'Game Set Algo — table tennis', ogd: 'Win %, most likely score and public track record for every table tennis match.' },
  '/en/badminton': { f: 'badminton.html', fr: '/badminton',
    titre: 'Game Set Algo — badminton: win % for every match',
    desc: 'The badminton algo: win % and public track record for every match on the BWF tours, singles and doubles.',
    ogt: 'Game Set Algo — badminton', ogd: 'Win % and public track record for every badminton match (BWF tours).' },
  '/en/methode': { f: 'methode.html', fr: '/methode.html',
    titre: 'How it works — Game Set Algo',
    desc: 'How Game Set Algo computes its %: two models learned from past matches, 20,000 point-by-point simulations, changes tested before being kept, and a public record of every prediction.',
    ogt: 'How it works — Game Set Algo', ogd: 'Two models, 20,000 point-by-point simulations, a public record of every prediction.' },
  '/en/apropos': { f: 'apropos.html', fr: '/apropos.html',
    titre: 'Our project — Game Set Algo',
    desc: 'Game Set Algo, an independent project born in France: a tennis algorithm that publishes every % before the match and its whole track record, misses included. No sure tips, no promise of winnings.',
    ogt: 'Our project — Game Set Algo', ogd: 'An independent project: every % published before the match, the whole track record, misses included.' },
  '/en/top': { f: 'top.html', fr: '/top',
    titre: 'Season leaders · Game Set Algo',
    desc: 'The tennis season leaders (ATP, WTA, Challenger): aces, aces conceded, serve, return, break points, wins, tie-breaks. Real match statistics, updated every day.',
    ogt: 'Season leaders · Game Set Algo', ogd: 'Aces, aces conceded, serve, return, break points, wins: the ATP, WTA and Challenger season leaders.' },
  '/en/joueurs-algo': { f: 'algo_joueurs.html', fr: '/joueurs-algo',
    titre: 'Players and the algo · Game Set Algo',
    desc: 'Players and the algo (ATP, WTA, Challenger): the most readable player for the algo, the longest run of right predictions, the player who proves the algo wrong most often, the biggest upsets. Our published predictions, updated every day.',
    ogt: 'Players and the algo · Game Set Algo', ogd: 'The most readable player for the algo, the longest run of right predictions, the biggest upsets.' },
  '/en/arena': { f: 'arena.html', fr: '/arena',
    titre: 'Arena · Beat the algo · Game Set Algo',
    desc: 'Every day, pick the winner of 5 tennis matches and take on the Game Set Algo algorithm. Free, no stake: beat the algo over the month and win a week of Plus access.',
    ogt: 'Arena · Beat the algo', ogd: 'Pick the winner of 5 matches a day and beat the algo over the month. Free, no stake.' },
  '/en/recherche': { f: 'recherche.html', fr: '/recherche', noindex: true,   // page de recherche : noindex dans les deux langues, hors plan
    titre: 'Find a player · Game Set Algo', desc: 'Find the page of a tennis, table tennis or badminton player on Game Set Algo.' },
});
for (const [en, x] of Object.entries(APPLI_EN)) PUBLICS[en] = x.f;   // 1112 : servies comme les autres pages publiques
// adresse française (et ses variantes servies) → adresse anglaise propre
export const APPLI_FR_EN = Object.freeze(Object.fromEntries([
  ['/', '/en/'], ['/index.html', '/en/'], ['/basket', '/en/basket'], ['/basket.html', '/en/basket'], ['/foot', '/en/foot'], ['/foot.html', '/en/foot'], ['/pourquoi-plus', '/en/pourquoi-plus'], ['/pourquoi-plus.html', '/en/pourquoi-plus'], ['/ticket', '/en/ticket'], ['/ticket.html', '/en/ticket'],
  ['/tennis-de-table', '/en/tennis-de-table'], ['/tennis-de-table.html', '/en/tennis-de-table'], ['/table-tennis', '/en/tennis-de-table'],
  ['/badminton', '/en/badminton'], ['/badminton.html', '/en/badminton'],
  ['/methode.html', '/en/methode'], ['/comment-ca-marche', '/en/methode'],
  ['/apropos.html', '/en/apropos'], ['/qui-sommes-nous', '/en/apropos'], ['/notre-projet', '/en/apropos'],
  ['/top', '/en/top'], ['/top.html', '/en/top'], ['/joueurs-algo', '/en/joueurs-algo'], ['/algo_joueurs.html', '/en/joueurs-algo'],
  ['/arena', '/en/arena'], ['/arena.html', '/en/arena'], ['/recherche', '/en/recherche'], ['/recherche.html', '/en/recherche']]));
// anciennes variantes anglaises → adresse anglaise propre (301, quels que soient les paramètres)
export const APPLI_EN_VARIANTES = Object.freeze(Object.fromEntries(Object.entries(APPLI_FR_EN)
  .map(([fr, en]) => ['/en' + fr, en]).filter(([v, en]) => v !== en && !(v in APPLI_EN))
  .concat([['/en', '/en/']])));
// pages rendues pour les vidéos (adresse technique) : jamais redirigées
const RENDU_LANGUE = /[?&](video|export3d)=/;
// 1112 : la redirection de langue d'une page de l'appli (gamesetalgo.com), ou null — Location relative, paramètres gardés
export function redirectionLangue(url) {
  const p = url.pathname;
  if (RENDU_LANGUE.test(url.search)) return null;
  const q = new URLSearchParams(url.search), l = q.get('lang');
  const variante = APPLI_EN_VARIANTES[p], en = APPLI_EN[p] ? p : variante, frEn = APPLI_FR_EN[p];
  let cible = null;
  if (en) {                                                     // une adresse anglaise
    if (l !== null && l !== 'en') cible = APPLI_EN[en].fr;      // ?lang=fr → la page française (lang=fr gardé : français forcé)
    else if (variante || l === 'en') { cible = en; q.delete('lang'); }
  } else if (frEn && l === 'en') { cible = frEn; q.delete('lang'); }   // ?lang=en → l'adresse anglaise propre
  if (!cible) return null;
  const s = q.toString();
  return cible + (s ? '?' + s : '');
}
// 1112 : un fichier demandé sous /en/ par une page anglaise (chemin relatif) → le même chemin à la racine, ou null.
// Les images de partage anglaises (/en/partage/…) sont de vrais fichiers à part : non réécrites.
export function fichierSousEn(chemin) {
  const m = /^\/en(\/(?!partage\/)[^?#]*\.(?!html$)[a-z0-9]{1,12})$/i.exec(chemin);
  return m ? m[1] : null;
}
const escHtml = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const VIDES = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr']);
// remplace le contenu de chaque élément dont la balise ouvrante vérifie « ouvre » (regex globale, groupe 1 = nom de la
// balise) par f(m) (null : inchangé) ; les éléments imbriqués du même nom sont comptés
function remplacerInterieurs(h, ouvre, f) {
  let out = '', pos = 0, m;
  ouvre.lastIndex = 0;
  while ((m = ouvre.exec(h))) {
    const tag = m[1].toLowerCase(), debut = m.index + m[0].length;
    if (VIDES.has(tag) || m.index < pos) continue;
    const r = new RegExp(`<(/?)${tag}\\b[^>]*>`, 'gi');
    r.lastIndex = debut;
    let n = 1, x, fin = -1;
    while ((x = r.exec(h))) { n += x[1] ? -1 : 1; if (!n) { fin = x.index; break; } }
    if (fin < 0) continue;
    const v = f(m);
    if (v == null) continue;
    out += h.slice(pos, debut) + v;
    pos = fin;
    ouvre.lastIndex = fin;
  }
  return out + h.slice(pos);
}
// lien interne d'une page anglaise → sa version anglaise quand elle existe (pages de l'appli, pages Google en /en/…)
export function lienAnglais(href) {
  const m = /^(\/[^?#]*)([?#].*)?$/.exec(href);
  if (!m || m[1].startsWith('/en/') || m[1] === '/en') return href;
  const p = m[1], suite = m[2] || '';
  if (APPLI_FR_EN[p]) {                                         // une page de l'appli : son adresse propre, sans ?lang=
    const [q, h] = suite.startsWith('?') ? [suite.slice(1).split('#')[0], suite.includes('#') ? suite.slice(suite.indexOf('#')) : ''] : ['', suite];
    const Q = new URLSearchParams(q); Q.delete('lang');
    const s = Q.toString();
    return APPLI_FR_EN[p] + (s ? '?' + s : '') + h;
  }
  const e = '/en' + p;
  return (e in INDEX_SEO || PAGES_SEO.test(e) || PAGES_BASKET.test(e) || PAGES_NBA.test(e) || PAGES_FOOT.test(e)) ? e + suite : href;
}
// 1112 : la page de l'appli servie à son adresse anglaise, mise en anglais côté serveur (le HTML de départ que lisent
// les robots). Seul le texte hors des scripts est touché (les scripts de la page font le reste dans le navigateur).
export function versionAnglaise(html, chemin) {
  const P = APPLI_EN[chemin];
  if (!P) return html;
  let h = String(html);
  const url = SITE_OFFICIEL + chemin;
  // dictionnaire des textes fixes de l'accueil (script d'avant affichage, paquet 656 : var E={…})
  let E = null;
  try { const m = /var E=(\{.*?\});document\.documentElement\.lang='en';/s.exec(h); E = m ? JSON.parse(m[1]) : null; } catch (e) { E = null; }
  // modèles anglais écrits dans la page : <template data-en-pour="id">…</template> (retirés de la version anglaise)
  const modeles = {};
  h = h.replace(/<template data-en-pour="([a-z0-9_-]+)">([\s\S]*?)<\/template>\n?/gi, (_, id, x) => { modeles[id] = x; return ''; });
  const morceaux = h.split(/(<script\b[^>]*>[\s\S]*?<\/script>)/i);
  for (let i = 0; i < morceaux.length; i += 2) {
    let s = morceaux[i];
    {                                                           // l'en-tête (chaque balise n'y est qu'une fois, hors des scripts)
      s = s.replace(/<html lang="fr"/, '<html lang="en"')
        .replace(/<title>[^<]*<\/title>/, `<title>${escHtml(P.titre)}</title>`)
        .replace(/<meta name="description" content="[^"]*">/, `<meta name="description" content="${escHtml(P.desc)}">`)
        .replace(/<link rel="canonical" href="[^"]*">/, `<link rel="canonical" href="${url}">`)
        .replace(/<meta property="og:url" content="[^"]*">/, `<meta property="og:url" content="${url}">`)
        .replace('<meta property="og:locale" content="fr_FR">', '<meta property="og:locale" content="en_GB">')
        .replace('<meta property="og:locale:alternate" content="en_GB">', '<meta property="og:locale:alternate" content="fr_FR">');
      // l'appli installée reste UNE seule appli (manifeste lu à la racine : même portée, même identité qu'en français)
      s = s.replace('<link rel="manifest" href="manifest.webmanifest', '<link rel="manifest" href="/manifest.webmanifest');
      if (P.ogt) s = s.replace(/<meta property="og:title" content="[^"]*">/, `<meta property="og:title" content="${escHtml(P.ogt)}">`);
      if (P.ogd) s = s.replace(/<meta property="og:description" content="[^"]*">/, `<meta property="og:description" content="${escHtml(P.ogd)}">`);
    }
    if (modeles.seo) s = s.replace('html[lang="en"] #seo{display:none}', '');   // le bloc lisible sans script est déjà en anglais
    for (const [id, x] of Object.entries(modeles))
      s = remplacerInterieurs(s, new RegExp(`<([a-z][a-z0-9]*)\\b[^>]*\\sid="${id}"[^>]*>`, 'gi'), () => x);
    if (E) s = remplacerInterieurs(s, /<([a-z][a-z0-9]*)\b[^>]*\sdata-t="([a-z0-9_]+)"[^>]*>/gi,
      m => (Object.prototype.hasOwnProperty.call(E, m[2]) && typeof E[m[2]] === 'string' ? escHtml(E[m[2]]) : null));
    // liens internes : absolus (/…), ou relatifs vers une page de la racine (methode.html#fiables : la page française est à la racine)
    s = s.replace(/(<a\b[^>]*?\shref=")(\/[^"]*|[a-z0-9_-]+\.html(?:[?#][^"]*)?)"/gi,
      (_, a, href) => `${a}${lienAnglais((href[0] === '/' ? '' : '/') + href.replace(/&amp;/g, '&')).replace(/&/g, '&amp;')}"`);
    morceaux[i] = s;
  }
  // dans le navigateur : un lien écrit plus tard par les scripts vers une page de l'appli mène lui aussi à l'anglais
  const aide = `<script>/* 1112 : adresse anglaise — les liens vers une page de l'appli mènent à sa version anglaise */(function(){var M=${JSON.stringify(APPLI_FR_EN)};`
    + "document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[href]'):null;if(!a)return;"
    + "var h=a.getAttribute('href'),m=/^(\\/[^?#]*)(\\?[^#]*)?(#.*)?$/.exec(h||'');if(!m||!M[m[1]])return;"
    + "var q=new URLSearchParams((m[2]||'').slice(1));q.delete('lang');var s=q.toString();a.setAttribute('href',M[m[1]]+(s?'?'+s:'')+(m[3]||''));},true);})();</script>";
  const out = morceaux.join(''), k = out.lastIndexOf('</body>');
  return k < 0 ? out + aide : out.slice(0, k) + aide + out.slice(k);
}
export const POLICES = /^\/polices\/[a-z0-9-]{3,40}\.woff2$/;
// 597 : une journée de sceaux révélée (tous ses matchs commencés) : le texte scellé, que chacun peut revérifier
export const SCEAUX = /^\/sceaux\/20\d\d-\d\d-\d\d\.json\.gz$/;
// 29/11/2026 (paquet 561) : la mascotte « Algo » (scripts/mascotte.py → algo/mascotte/, publiée par pages.yml)
export const LECTEUR = /^\/lecteur\/[a-z0-9][a-z0-9.-]{2,60}\.(?:js|gz)$/;   // 1142 : le lecteur de tickets embarqué (photo lue sur le téléphone), installé par lecteur_tickets.yml
export const MASCOTTE = /^\/mascotte\/[a-z]{3,20}(?:-[a-z]{3,20})?\.svg$/;   // 847 : + logo-duo, logo-basket (un tiret)
// 24/11/2026 (paquet 418) : une page par match terminé et par joueur (scripts/pages_seo.py, publiées par pages.yml)
export const PAGES_SEO = /^\/(?:(?:en\/)?(?:match\/[a-z0-9_-]{5,140}|joueur\/[a-z0-9-]{1,90}|tournoi\/[a-z0-9-]{1,140}|bilan\/\d{4}-s\d{2}|grand-chelem\/[a-z0-9-]{3,80}(?:\/[a-z0-9-]{2,90})?|actu\/[a-z0-9-]{3,120}|tableau\/[a-z0-9-]{3,80}|face-a-face\/[a-z0-9-]{3,200}|itf\/tournoi\/[a-z0-9-]{3,140}|itf\/jour\/20\d\d-\d\d-\d\d)|(?:en\/)?(?:tennis-de-table|badminton)\/(?:match\/\d{1,14}|joueur\/[a-z0-9-]{1,100}|tournoi\/[a-z0-9-]{1,100}))$/;   // 1049 : + itf/tournoi, itf/jour (résultats et calendrier ITF, sans aucun %) ; 639 : + tableau (tableaux simulés des 1000) ; 521 : + badminton ; 540 : + grand-chelem ; 547 : + anglais et compétitions (tennis de table, badminton) ; 550 : + face-à-face
// 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site ») — les
// familles retirées que l'adresse suffit à reconnaître : les pages ITF d'un tournoi et d'un jour (scripts/seo_qualite.py,
// règle R3 ; seules /itf et /resultats-itf restent dans Google). Servies comme avant, avec l'en-tête
// « X-Robots-Tag: noindex, follow » en plus de la balise de la page (effet immédiat, même avant la régénération).
// Les autres familles retirées (face-à-face de moins de 3 matchs, joueurs « résultats seulement », matchs terminés de
// ping et de badminton sans faits suffisants — règle R4 réécrite par le paquet 1111) ne se reconnaissent pas à l'adresse :
// leur page porte la balise, et elles sont hors des plans.
export const RETIREES_GOOGLE = /^\/(?:en\/)?itf\/(?:tournoi|jour)\//;
// 1125 (26/12/2026, Lucas : « travaille sur le référencement ») — LE GRAND TRI (scripts/seo_qualite.py, R8) : une page générée en
// masse absente du plan de son sport reçoit « X-Robots-Tag: noindex, follow », même si elle n'est plus jamais reconstruite.
// Le plan est lu au coffre et gardé 10 minutes ; une page absente fait relire un plan de plus d'une minute (page toute
// neuve). Plan illisible ou presque vide : on n'ajoute RIEN (jamais tout le site hors de Google par une panne).
const FAMILLES_MASSE = [
  [/^\/(?:en\/)?(?:match|joueur|tournoi|face-a-face)\//, 'sitemap.xml'],
  [/^\/(?:en\/)?tennis-de-table\/(?:match|joueur|tournoi)\//, 'sitemap-tt.xml'],
  [/^\/(?:en\/)?badminton\/(?:match|joueur|tournoi)\//, 'sitemap-bad.xml'],
  [/^\/(?:en\/)?basket\/(?:match|joueur|equipe)\//, 'sitemap-basket.xml'],
  [/^\/(?:en\/)?nba\/(?:match|joueur|equipe)\//, 'sitemap-nba.xml'],
  [/^\/(?:en\/)?foot\/(?:match|equipe)\//, 'sitemap-foot.xml']];
const PLAN_MIN = 20;                                              // moins d'adresses : plan douteux, on ne touche à rien
const plansLus = new Map();
export function oublierPlans() { plansLus.clear(); }             // pour les tests
async function lirePlan(env, nom, ageMax) {
  const p = plansLus.get(nom);
  if (p && Date.now() - p.le < ageMax) return p.s;
  let s = null;
  try {
    const o = await depuisR2(env, 'site/algo/' + nom);
    const t = o ? await new Response(o.body).text() : '';
    s = new Set([...t.matchAll(/<loc>https:\/\/gamesetalgo\.com([^<]*)<\/loc>/g)].map(m => m[1]));
    if (s.size < PLAN_MIN) s = null;
  } catch (e) { s = null; }
  plansLus.set(nom, { le: Date.now(), s });
  return s;
}
export async function horsPlan(env, chemin) {
  const f = FAMILLES_MASSE.find(([r]) => r.test(chemin));
  if (!f) return false;
  let s = await lirePlan(env, f[1], 600000);
  if (s && !s.has(chemin)) s = await lirePlan(env, f[1], 60000);
  return !!s && !s.has(chemin);
}
// 28/11/2026 (paquet 537) : image de partage d'un match (pages_seo.py ; tennis de table, badminton : leurs scripts).
// Absente (match trop ancien) : l'image générique. Cache court : l'image d'un match à venir change quand il est joué.
// 10/12/2026 (paquet 856) : la vidéo du jour posée par scripts/publier_instagram.py (site/algo/reels/), que l'API
// Instagram vient chercher à cette adresse publique pour en faire un Reel. Jamais en cache.
export const PROFILS_MATCHS = /^\/pm\/[a-z0-9]\.json$/;   // 884 : le profil des matchs de chaque joueur (public, résultats seulement)
export const REELS = /^\/reels\/(?:tennis|basket|joueur|question|foot|vestiaire)\.mp4$/;   // 857 : + la carte joueur du jour ; 995 : + foot (l'affiche de Ligue des champions) et la vidéo question (909, oubliée ici)
export const PARTAGE_IMG = /^\/(?:en\/)?partage\/(?:match|tt|bad|saison|basket|nba|foot)\/[a-z0-9_-]{1,140}\.png$/;   // 1236 : + saison (cartes « Saison » des joueurs)   // 853 : + basket, nba ; 970 : + foot
// 27/11/2026 (paquet 514) : tennis de table — une page par match terminé et par joueur (tennis_de_table/pages_tt.py,
// envoyées à R2 par le workflow horaire), leurs index et leur plan /sitemap-tt.xml
export const INDEX_SEO = Object.fromEntries(['', '/en'].flatMap(p =>
  ['matchs', 'joueurs', 'tournois', 'bilans', 'face-a-face', 'tennis-predictions-today', 'accuracy', 'bilan-saison', 'actus', 'alternative-tennisexplorer', 'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris'].map(n => [`${p}/${n}`, `${p.slice(1)}${p ? '/' : ''}${n}.html`]))   // 550 : + face-à-face ; 862 : + alternative-tennisexplorer ; 863 : + resultats-tennis ; 866 : + comparer ; 868 : + classement-algo ; 869 : + records ; 881 : + tranches-favoris
  .concat(['', '/en'].flatMap(p => ['classements', 'calendrier'].map(n => [`${p}/${n}`, `${p.slice(1)}${p ? '/' : ''}${n}.html`])))   // 1234 : outils gratuits, sans compte
  .concat(['', '/en'].flatMap(p => ['tennis-de-table', 'badminton'].flatMap(sp => ['matchs', 'joueurs', 'tournois', 'methode']   // 551 : + méthode
    .map(n => [`${p}/${sp}/${n}`, `${p.slice(1)}${p ? '/' : ''}${sp}/${n}.html`])))));   // 514 ; 521 ; 547 : + anglais, compétitions
// 1049 (16/12/2026, Lucas : « ITF : résultats et calendrier, sans aucun % ») — /itf (les tournois ITF de la semaine) et
// /resultats-itf (les résultats ITF du jour), écrits par scripts/pages_itf.py ; ajoutés à part : la liste ci-dessus reste telle quelle
for (const p of ['', '/en']) for (const n of ['itf', 'resultats-itf']) INDEX_SEO[`${p}/${n}`] = `${p.slice(1)}${p ? '/' : ''}${n}.html`;
INDEX_SEO['/es'] = 'es/index.html'; INDEX_SEO['/es/pronosticos-tenis-hoy'] = 'es/pronosticos-tenis-hoy.html'; INDEX_SEO['/es/clasificaciones-atp-wta'] = 'es/clasificaciones-atp-wta.html';   // 1247 : les pages en espagnol
// 08/12/2026 (paquet 766) : basket — une page par match, par équipe et par joueur de la saison (basket/pages_basket.py,
// envoyées à R2 par le workflow du basket, jamais au dépôt), leurs index et leur plan /sitemap-basket.xml
// 777 : les mêmes pages en anglais sous /en/basket/… (coffre : site/algo/en/basket/…, comme /en/match/… au tennis)
export const PAGES_BASKET = /^\/(?:en\/)?basket\/(?:match\/[eu]20\d\d-\d{1,4}|equipe\/(?:euroleague|eurocup)-[a-z0-9-]{1,80}|joueur\/[a-z0-9-]{1,90}|equipes|matchs|joueurs|euroleague|eurocup|curiosites|bilan-tranches|comparer|(?:euroleague|eurocup)\/(?:projection|classement-algo|stats-avancees|equipe-type|defense-par-poste|meilleurs-[a-z0-9-]{1,30}))$/;   // 940 : + equipe-type, defense-par-poste   // 894 : + comparer   // 889 : + curiosites, bilan-tranches   // 872 : + projection, classement de l'algo, stats avancées ; 775 : + une page par compétition ; 777 : + anglais
// 391 : le script et la feuille de style de la page, sortis à la publication (scripts/decouper_page.py) ; leur nom
// contient l'empreinte de leur contenu : gardés un an par le navigateur
export const EMPREINTES = /^\/(app-[0-9a-f]{12}\.js|style-[0-9a-f]{12}\.css|js-[0-9a-f]{12}\.js)$/;   // 885 : + scripts communs des pages Google
const TYPES = { json: 'application/json; charset=utf-8', html: 'text/html; charset=utf-8', png: 'image/png', woff2: 'font/woff2',
  js: 'text/javascript; charset=utf-8', css: 'text/css; charset=utf-8', webmanifest: 'application/manifest+json', svg: 'image/svg+xml',
  gz: 'application/gzip' };   // 597 : journées de sceaux révélées
TYPES.mp4 = 'video/mp4';   // 856 : la vidéo du jour pour Instagram (Reels)
// DOIT correspondre à scripts/coffre.py (SERVIS)
export const PRIVES = new Set(['h18_signal_log.jsonl', 'h18_signal_state.json', 'h19_signal_log.jsonl',
  'h19_signal_state.json', 'h20_signal_log.jsonl', 'h20_signal_state.json', 'h20.json', 'pronostics.json',
  'valeur.json', 'delai_alertes.json']);

const SECURITE = {
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Frame-Options': 'DENY',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
};
// 382 : Cloudflare Turnstile (anti-robots des comptes) — son script et son cadre ; 730 : le lecteur YouTube sans cookies (vidéo tutoriel)
const CSP = "default-src 'self'; script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; "
  + "font-src 'self'; img-src 'self' data:; connect-src 'self' wss://gamesetalgo.com wss://algo.tennis-edge.workers.dev; frame-src https://challenges.cloudflare.com https://www.youtube-nocookie.com; "
  + "base-uri 'none'; form-action 'none'; frame-ancestors 'none'";

// 334 : lecture dans R2 (bucket du coffre) ; null si absent, vide ou en erreur (le secours GitHub Pages prend le relais)
async function depuisR2(env, cle, min = 1) {
  if (!env || !env.COFFRE) return null;
  try {
    const o = await env.COFFRE.get(cle);
    if (!o) return null;
    if (o.size !== undefined && o.size < min) { if (o.body && o.body.cancel) await o.body.cancel(); return null; }
    return o;
  } catch (e) { return null; }
}

function egal(a, b) {
  // comparaison à temps constant (ne révèle pas, par la durée, combien de caractères sont justes)
  const x = new TextEncoder().encode(String(a || '')), y = new TextEncoder().encode(String(b || ''));
  let d = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] || 0) ^ (y[i] || 0);
  return d === 0;
}

function cors(req) {
  const o = req.headers.get('Origin');
  return o === LAB ? { 'Access-Control-Allow-Origin': LAB, 'Access-Control-Allow-Headers': 'X-Cle',
    'Access-Control-Allow-Methods': 'GET, OPTIONS', 'Access-Control-Max-Age': '86400', Vary: 'Origin' } : { Vary: 'Origin' };
}

export async function prive(req, env, nom) {
  const h = { ...SECURITE, ...cors(req), 'Cache-Control': 'private, no-store' };
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
  if (!env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return new Response('Coffre fermé (clé non configurée).', { status: 503, headers: h });
  if (!egal(req.headers.get('X-Cle'), env.CLE_PRIVEE)) return new Response('Clé requise.', { status: 401, headers: h });
  if (!PRIVES.has(nom)) return new Response('Inconnu.', { status: 404, headers: h });
  const obj = await env.COFFRE.get('prive/' + nom);
  if (!obj) return new Response('Absent du coffre.', { status: 404, headers: h });
  return new Response(obj.body, { headers: { ...h, 'Content-Type': 'application/json; charset=utf-8' } });
}

// 377 : fichiers réservés à l'accès Plus ; sans accès, la version libre (jamais le fichier complet, même en secours)
export const RESERVES = Object.freeze({ '/site.json': 'site.json', '/donnees.json': 'donnees.json', '/site_admin.json': 'site_admin.json',
  '/tt.json': 'tt.json',   // 499 : tennis de table (tennis_de_table/pronostics_tt.py, envoyé directement à R2)
  '/bad.json': 'bad.json',   // 520 : badminton (badminton/pronostics_badminton.py, envoyé directement à R2)
  '/tableau_ao.json': 'tableau_ao.json',   // 573 (suite ci-dessous)
  '/nba.json': 'nba_plus.json',   // 802 : NBA (basket/nba/previsions_nba.py, quand PUBLIER_NBA est vrai) ; accès Plus ; 942 : sans l'historique des joueurs
  '/foot.json': 'foot.json',   // 949 : foot (foot/previsions_foot.py) ; complet = accès Plus
  '/basket.json': 'basket_plus.json',   // 752 : basket (basket/previsions.py, envoyé à R2) ; 761 : lancé, complet = accès Plus ; 942 : idem
  // 1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent ») : la fiche joueur (occasions de
  // rebond, face-à-face sur longue période, profil de l'adversaire, saison précédente), chargée à la demande par
  // algo/basket.html (basket/fiche_plus.py) ; même contrôle d'accès que /nba.json et /basket.json
  '/nba_fiche.json': 'nba_fiche.json', '/basket_fiche.json': 'basket_fiche.json',
  '/selection.json': 'selection_admin.json' });   // 599 : « Confiance du jour » (simulateur/selection_du_jour.py), administrateur seul
// 573 : l'Open d'Australie simulé en entier (simulateur/tableau_tournoi.py)
// 499 : version libre de chaque fichier réservé (par défaut celle du tennis) ; 573 : tableau, top 3 seulement
export const LIBRES = Object.freeze({ '/tt.json': 'tt_libre.json', '/bad.json': 'bad_libre.json', '/tableau_ao.json': 'tableau_ao_libre.json',
  '/nba.json': 'nba_libre.json',   // 802 : NBA, deux matchs offerts par jour
  '/foot.json': 'foot_libre.json',   // 949 : foot, deux matchs offerts par jour
  '/basket.json': 'basket_libre.json',   // 761 : basket, deux matchs offerts par jour
  '/nba_fiche.json': 'nba_fiche_libre.json', '/basket_fiche.json': 'basket_fiche_libre.json' });   // 1067 : les joueurs des seuls matchs ouverts (offerts ou commencés)
// 846 (10/12/2026, Lucas : « comme le tennis ») : un compte gratuit CONFIRMÉ reçoit le % de chaque match de basket
// (EuroLeague, EuroCup, NBA) ; le score attendu, les joueurs et la Demande restent à l'accès Plus
export const COMPTES = Object.freeze({ '/basket.json': 'basket_compte.json', '/nba.json': 'nba_compte.json', '/foot.json': 'foot_compte.json' });   // 949 : foot, le % principal de chaque match
// 942 : tant que le fichier allégé n'existe pas encore au coffre (premier passage après la mise à jour), le complet
export const REPLIS = Object.freeze({ 'basket_plus.json': 'basket.json', 'nba_plus.json': 'nba.json' });
// 631 : tableaux simulés des Grands Chelems et des 1000 (simulateur/tableau_tournoi.py) — /tableau_<tournoi>.json :
// complet pour un abonné Plus, version libre (top 3, chances de titre) pour les autres
export const TABLEAU_JSON = /^\/tableau_[a-z0-9]+(?:-[a-z0-9]+)*\.json$/;
export async function accesPlus(req, env) {
  if (await autorise(req, env)) return true;
  const u = await utilisateur(req, env);
  return !!u && abonne(u);
}
// 380 : administrateur = clé privée (Lab, workers.dev) ou compte « admin » : seul à voir les sections internes
export async function accesAdmin(req, env) {
  if (await autorise(req, env)) return true;
  return estAdmin(await utilisateur(req, env));
}
async function reserve(req, chemin, env) {
  const tableau = TABLEAU_JSON.test(chemin);
  const admin = chemin !== '/site.json' && chemin !== '/tt.json' && chemin !== '/bad.json' && !tableau && await accesAdmin(req, env);
  const plus = admin || await accesPlus(req, env);
  // /donnees.json complet (avec les sections internes) : administrateur seulement ; un abonné reçoit site.json
  // 599 : la sélection privée, comme les sections internes, n'est servie qu'à l'administrateur (jamais aux abonnés)
  // 697 (Lucas : « que les personnes créent des comptes pour avoir les % ») : un compte gratuit CONFIRMÉ reçoit le % de
  // chaque match (site_compte.json) ; sans compte, la version libre (le % seulement une fois le match commencé)
  let compte = false;
  if (!plus && (chemin === '/site.json' || chemin === '/donnees.json' || chemin in COMPTES)) { const u = await utilisateur(req, env); compte = !!(u && u.verifie); }
  const f = chemin === '/site_admin.json' || chemin === '/selection.json' ? (admin ? RESERVES[chemin] : null)
    : compte ? (COMPTES[chemin] || 'site_compte.json')
    : !plus ? (LIBRES[chemin] || (tableau ? chemin.slice(1, -5) + '_libre.json' : 'site_libre.json'))
      : (chemin === '/donnees.json' && !admin ? 'site.json' : RESERVES[chemin] || (tableau ? chemin.slice(1) : null));
  if (!f) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie', 'X-Acces': plus ? 'plus' : compte ? 'compte' : 'libre' };
  const o = (await depuisR2(env, 'site/algo/' + f)) || (compte ? await depuisR2(env, 'site/algo/' + (LIBRES[chemin] || 'site_libre.json')) : null)   // 697 : avant le premier passage
    || (REPLIS[f] ? await depuisR2(env, 'site/algo/' + REPLIS[f]) : null);   // 942
  if (o) return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
  if (plus) {
    const r = await fetch(ORIGINE + f, { cf: { cacheTtl: 60, cacheEverything: true } });
    if (r.ok) return new Response(r.body, { headers: h });
  }
  return new Response('Indisponible, réessayer dans un instant.', { status: 503, headers: SECURITE });
}

// 30/11/2026 (paquet 588) — redirections des anciennes pages joueurs (scripts/pages_seo.py → redirections.json), relues
// au plus toutes les 10 minutes
let REDIR = { t: 0, m: null };
export async function redirection(env, chemin, maintenant = Date.now()) {
  if (!REDIR.m || maintenant - REDIR.t > 600e3) {
    let m = {};
    try { const o = await depuisR2(env, 'site/algo/redirections.json'); if (o) m = await o.json(); } catch (e) { m = {}; }
    REDIR = { t: maintenant, m: m && typeof m === 'object' ? m : {} };
  }
  const c = REDIR.m[chemin];
  return typeof c === 'string' && PAGES_SEO.test(c) && c !== chemin ? c : null;
}
export const viderRedirections = () => { REDIR = { t: 0, m: null }; };

// 806 (Lucas : « les pages Google NBA, comme l'Europe ») : les pages de la NBA (basket/nba/pages_nba.py, envoyées à R2 par le
// workflow de la collecte NBA) — /nba/match/…, /nba/equipe/…, /nba/joueur/…, leurs index, en anglais sous /en/nba/… et leur
// plan /sitemap-nba.xml. /nba tout court n'est pas une page : il mène à l'appli du basket filtrée sur la NBA (NBA_APPLI).
export const PAGES_NBA = /^\/(?:en\/)?nba\/(?:match\/[a-z0-9-]{1,80}|equipe\/[a-z0-9-]{1,80}|joueur\/[a-z0-9-]{1,90}|equipes|matchs|joueurs|projection|classement-algo|stats-avancees|meilleurs-[a-z0-9-]{1,30}|curiosites|comparer|bilan-projections|equipe-type|defense-par-poste)$/;   // 932, 940   // 894 : + /nba/comparer ; 889 : + /nba/curiosites ; 873 : + /nba/projection ; 874 : classement de l'algo, stats avancées, meilleurs joueurs
export const NBA_APPLI = { '/nba': '/basket?comp=N', '/en/nba': '/basket?lang=en&comp=N' };

// 951 : les pages Google du foot (foot/pages_foot.py, envoyées à R2 par le workflow du foot, jamais au dépôt) — un match,
// un championnat, le bilan ; leur plan /sitemap-foot.xml
// 955 : + une page par équipe (/foot/equipe/<championnat>-<équipe>) et les mêmes pages en anglais sous /en/foot/…
// 1123 : + /foot/pronostics-aujourd-hui, les matchs du jour
// 988 : + les pages des Coupes d'Europe — la coupe (/foot/ligue-des-champions, /foot/ligue-europa, /foot/conference-league),
// un match de coupe (/foot/match/<coupe>-<date>-…) et un club connu seulement par les coupes (/foot/equipe/europe-<club>)
export const PAGES_FOOT = /^\/(?:en\/)?foot\/(?:match\/(?:ligue-1|premier-league|bundesliga|serie-a|liga|ligue-2|championship|ligue-des-champions|ligue-europa|conference-league)-20\d\d-\d\d-\d\d-[a-z0-9-]{1,110}|equipe\/(?:ligue-1|premier-league|bundesliga|serie-a|liga|ligue-2|championship|europe)-[a-z0-9-]{1,60}|(?:ligue-1|premier-league|bundesliga|serie-a|liga|ligue-2|championship)(?:\/statistiques)?|ligue-des-champions|ligue-europa|conference-league|bilan|pronostics-aujourd-hui|radar)$/;   // 1111 : + radar (page publique du 1102, liée partout mais servie en 404) ; 970 : + statistiques ; 988 : + coupes

// 766 : une page du basket — au coffre R2 seulement (site/algo/basket/… ; 777 : site/algo/en/basket/… en anglais),
// jamais dans le dépôt : pas de secours GitHub Pages
export async function pageBasket(req, chemin, env) {
  const o = PAGES_BASKET.test(chemin) || PAGES_NBA.test(chemin) || PAGES_FOOT.test(chemin) ? await depuisR2(env, 'site/algo' + chemin + '.html') : null;   // 806 : + NBA (site/algo/nba/…, site/algo/en/nba/…)
  if (!o) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: { ...SECURITE, 'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'public, max-age=300', 'Content-Security-Policy': CSP,
    ...(await horsPlan(env, chemin) ? { 'X-Robots-Tag': 'noindex, follow' } : {}) } });   // 1125 : le grand tri
}

// 875 (11/12/2026, Lucas : « quand tel joueur a une cote de tant, il gagne tant de fois ») : le bilan de chaque joueur
// face à ses cotes de clôture (scripts/bilan_cotes.py, au coffre privé prive/site/bilan_cotes/) — à l'accès Plus seulement
export const BILAN_COTES = /^\/bc\/(?:[a-z0-9]|actuel|circuit|direct)\.json$/;   // 1037 : + direct.json (le prix de chaque joueur en direct, courbe comprise)   // 879 B : + actuel.json (tranche de la cote du moment) ; 881 : + circuit.json (tout le circuit)   // adresse courte : les pages Google ne contiennent pas le mot
// 12/12/2026 (paquet 898, Lucas : « les décalages du jour », maquette validée) — /dc/jour.json : la liste complète à
// l'accès Plus (prive/site/decalages/jour.json) ; à un compte gratuit connecté, la version libre (le décalage offert en
// entier, des autres l'heure, le sens et l'écart : libre.json) ; sans compte : 401 {"compte":false}. Jamais en cache.
export const DECALAGES = '/dc/jour.json';
export async function decalagesJour(req, env, dossier = 'prive/site/decalages/') {   // 977 : le dossier du coffre (tennis par défaut)
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  const plus = await accesPlus(req, env);
  if (!plus && !(await utilisateur(req, env))) return new Response('{"compte":false}', { status: 401, headers: h });
  const o = await depuisR2(env, dossier + (plus ? 'jour.json' : 'libre.json'));
  if (!o) return new Response('{"vide":true}', { status: 404, headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: { ...h, 'X-Acces': plus ? 'plus' : 'compte' } });
}
// 14/12/2026 (paquet 977, Lucas : « quand telle équipe a tel % de chances de gagner, ça se produit réellement ? ») —
// /foot/decalages.json : les décalages du jour du foot (foot/decalages_foot.py, coffre prive/foot/decalages/), servis
// exactement comme ceux du tennis : la liste complète à l'accès Plus (jour.json), la version libre à un compte gratuit
// connecté (libre.json : le décalage offert en entier), sans compte 401 {"compte":false}. Jamais en cache.
export const FOOT_DECALAGES = '/foot/decalages.json';
export const footDecalages = (req, env) => decalagesJour(req, env, 'prive/foot/decalages/');
// 981 (Lucas, 14/12/2026) : rubrique retirée du site — rejeu historique 2023-2026 : 2 074 décalages signalés, l'écart ne
// se retrouve pas ensuite (annoncé 41,1 % / réel 41,7 % dans le sens « plus souvent »). Le calcul et le journal figé
// continuent en privé (prive/foot/decalages/). true pour la rouvrir.
export const FOOT_DECALAGES_PUBLIC = false;
// 982 : de même au tennis — rejeu 2015-2025 (scripts/rejeu_decalages_tennis.py) : 3 898 décalages signalés, « plus
// souvent » annoncé 68,1 % / réel 68,8 %, « moins souvent » 50,7 % / 50,3 %. Journal figé continué en privé.
export const DECALAGES_PUBLIC = false;

// 14/12/2026 (paquet 999, Lucas : « on peut repérer les meilleures choses […] c'est ce cas-là que je veux mettre en avant
// sur le site ») — /surs/jour.json : « Les plus sûrs du jour » (simulateur/plus_surs.py, coffre prive/site/surs/), servis
// sur le modèle des décalages du jour : la liste entière à l'accès Plus (jour.json) ; à un compte gratuit connecté, la
// version libre (libre.json : un pronostic offert en entier, le nombre et les sports des autres) ; sans compte : 401, avec
// le bilan public « Les plus sûrs tiennent-ils ? » quand il existe (visiteur.json, toujours {"compte":false}), jamais un
// pronostic. Jamais en cache. Aucun prix de bookmaker dans ces fichiers : le journal privé reste sous prive/surs/.
export const SURS = '/surs/jour.json';
export const SURS_PUBLIC = true;   // false pour retirer la rubrique du site (le journal figé continue en privé)
export async function sursJour(req, env, dossier = 'prive/site/surs/') {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  const plus = await accesPlus(req, env);
  if (!plus && !(await utilisateur(req, env))) {
    let corps = '{"compte":false}';
    try {
      const v = await depuisR2(env, dossier + 'visiteur.json'), d = v ? await v.json() : null;
      if (d && typeof d === 'object' && !('liste' in d) && !('offert' in d)) corps = JSON.stringify({ ...d, compte: false });
    } catch (e) { corps = '{"compte":false}'; }
    return new Response(req.method === 'HEAD' ? null : corps, { status: 401, headers: h });
  }
  const o = await depuisR2(env, dossier + (plus ? 'jour.json' : 'libre.json'));
  if (!o) return new Response('{"vide":true}', { status: 404, headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: { ...h, 'X-Acces': plus ? 'plus' : 'compte' } });
}

export async function bilanCotes(req, chemin, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  if (!(await accesPlus(req, env))) return new Response('{"plus":false}', { status: 403, headers: h });
  const o = await depuisR2(env, 'prive/site/bilan_cotes/' + chemin.slice(4));
  return o ? new Response(req.method === 'HEAD' ? null : o.body, { headers: h }) : new Response('{}', { status: 404, headers: h });
}
// 1049 (16/12/2026, Lucas : « montrer la courbe sans nom de book sur le match du jour à tout le monde », vitrine de
// l'accès Plus) — /bc/mdj.json : la seule courbe du match du jour (scripts/prix_direct.py → public_mdj : ni tranche, ni
// bilan, ni nom de book, aucun autre match), au coffre prive/site/bilan_cotes/mdj.json, servie à TOUT LE MONDE, sans
// compte, avec un cache court (2 min). Les autres /bc/*.json gardent leur contrôle Plus (bilanCotes, inchangé).
export const BC_MDJ = '/bc/mdj.json';
export async function courbeMdj(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=120' };
  const o = await depuisR2(env, 'prive/site/bilan_cotes/mdj.json');
  if (!o) return new Response(req.method === 'HEAD' ? null : '{"matchs":{}}', { headers: h });   // pas encore écrit : rien à montrer
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}
// 1042 (16/12/2026, Lucas : « la même carte pour le basket », qui « s'allume toute seule ») — /bc/basket.json : le bilan
// de chaque équipe de basket face à ses prix de fin et la tranche du prix du moment (basket/bilan_prix_basket.py, coffre
// privé prive/site/bilan_cotes/basket.json, à côté des fichiers du tennis), à l'accès Plus seulement. Sans accès Plus :
// toujours 403, avec la seule partie « libre » du fichier (pour chaque match du moment, si la carte a quelque chose à
// montrer ; les noms des tranches écrites de chaque équipe) : la page sait ainsi où poser sa ligne d'appel 🔒, sans
// aucun bilan ni aucune tranche du moment. Le tennis (bilanCotes) n'est pas touché.
export const BILAN_BASKET = '/bc/basket.json';
export async function appelBasket(env) {
  try {
    const o = await depuisR2(env, 'prive/site/bilan_cotes/basket.json'), l = o ? (await o.json()).libre : null;
    const objet = x => !!x && typeof x === 'object' && !Array.isArray(x);
    if (objet(l) && objet(l.pret) && objet(l.cases)) return JSON.stringify({ plus: false, pret: l.pret, cases: l.cases });
  } catch (e) { /* fichier absent ou illisible : rien à annoncer */ }
  return '{"plus":false}';
}
export async function bilanBasket(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  if (!(await accesPlus(req, env))) return new Response(req.method === 'HEAD' ? null : await appelBasket(env), { status: 403, headers: h });
  const o = await depuisR2(env, 'prive/site/bilan_cotes/basket.json');
  return o ? new Response(req.method === 'HEAD' ? null : o.body, { headers: h }) : new Response('{}', { status: 404, headers: h });
}
// 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — la courbe du prix de chaque équipe de basket en
// direct (basket/prix_direct_basket.py, coffre privé, à côté des fichiers du tennis) :
//   /bc/basket_direct.json : toutes les courbes des matchs du site, avec la tranche et le mouvement — à l'accès Plus
//     seulement (403 {"plus":false} sinon, jamais en cache), comme /bc/direct.json au tennis ;
//   /bc/basket_mdj.json : les seules courbes des matchs de basket offerts du jour (ni tranche, ni mouvement, ni bilan,
//     ni nom de book, aucun autre match) — servi à TOUT LE MONDE, sans compte, avec un cache court (2 min).
// Le tennis (bilanCotes, courbeMdj) et le bilan du basket (bilanBasket) ne sont pas touchés.
export const BASKET_DIRECT = '/bc/basket_direct.json', BASKET_MDJ = '/bc/basket_mdj.json';
export async function basketPrixDirect(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  if (!(await accesPlus(req, env))) return new Response(req.method === 'HEAD' ? null : '{"plus":false}', { status: 403, headers: h });
  const o = await depuisR2(env, 'prive/site/bilan_cotes/basket_direct.json');
  return o ? new Response(req.method === 'HEAD' ? null : o.body, { headers: h }) : new Response(req.method === 'HEAD' ? null : '{}', { status: 404, headers: h });
}
export async function basketCourbeMdj(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=120' };
  const o = await depuisR2(env, 'prive/site/bilan_cotes/basket_mdj.json');
  if (!o) return new Response(req.method === 'HEAD' ? null : '{"matchs":{}}', { headers: h });   // pas encore écrit : rien à montrer
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}
// 1064 (17/12/2026, Lucas : « les courbes de prix pour le foot, comme au tennis et au basket ») — le prix de référence
// 1 N 2 de chaque match de foot (foot/prix_direct_foot.py, coffre privé, à côté des fichiers du tennis et du basket) :
//   /bc/foot_direct.json : toutes les courbes des matchs du site, avec la tranche et le mouvement — à l'accès Plus
//     seulement (403 {"plus":false} sinon, jamais en cache), le même contrôle que /bc/direct.json au tennis ;
//   /bc/foot_mdj.json : les seules courbes des matchs de foot offerts du jour (ni tranche, ni mouvement, ni nom de
//     source, aucun autre match) — servi à TOUT LE MONDE, sans compte, avec un cache court (2 min).
// Le tennis (bilanCotes, courbeMdj) et le basket (basketPrixDirect, basketCourbeMdj) ne sont pas touchés.
export const FOOT_PRIX_DIRECT = '/bc/foot_direct.json', FOOT_PRIX_MDJ = '/bc/foot_mdj.json';
export async function footPrixDirect(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  if (!(await accesPlus(req, env))) return new Response(req.method === 'HEAD' ? null : '{"plus":false}', { status: 403, headers: h });
  const o = await depuisR2(env, 'prive/site/bilan_cotes/foot_direct.json');
  return o ? new Response(req.method === 'HEAD' ? null : o.body, { headers: h }) : new Response(req.method === 'HEAD' ? null : '{}', { status: 404, headers: h });
}
export async function footCourbeMdj(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=120' };
  const o = await depuisR2(env, 'prive/site/bilan_cotes/foot_mdj.json');
  if (!o) return new Response(req.method === 'HEAD' ? null : '{"matchs":{}}', { headers: h });   // pas encore écrit : rien à montrer
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}

// 1066 (17/12/2026, Lucas : « construire pour de bon, réservé à l'accès Plus, la carte tennis 📈 Match par match ») —
// /bc/mpm_tennis.json : les derniers matchs des joueurs des matchs à venir, leurs statistiques et les % de l'algo
// (scripts/mpm_tennis.py, coffre privé prive/site/bilan_cotes/mpm_tennis.json). EXACTEMENT le contrôle de
// /bc/direct.json : servi par la même fonction (bilanCotes) — 403 {"plus":false} sans accès Plus, jamais en cache.
// Une adresse à part : la règle BILAN_COTES (une lettre, actuel, circuit, direct) ne change pas.
export const MPM_TENNIS = '/bc/mpm_tennis.json';
// 1259 (01/01/2027, Lucas : « il faut qu'on décolle ») — /bc/mpm_tennis_libre.json : la vitrine de la carte, réduite aux
// deux matchs offerts du jour et à leurs joueurs (scripts/mpm_tennis.py → version_libre, coffre prive/site/bilan_cotes/),
// servie à TOUS, sans compte, cache court (2 min), comme la courbe offerte (/bc/mdj.json). /bc/mpm_tennis.json ne change pas.
export const MPM_TENNIS_LIBRE = '/bc/mpm_tennis_libre.json';
export async function mpmLibre(req, env) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=120' };
  const o = await depuisR2(env, 'prive/site/bilan_cotes/mpm_tennis_libre.json');
  if (!o) return new Response(req.method === 'HEAD' ? null : '{"libre":1,"matchs":{},"joueurs":{}}', { headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}

// 1268 (02/01/2027, Lucas : « fais tout ») — LE HOCKEY (NHL), PRÉPARÉ MAIS MASQUÉ. /hockey (algo/hockey.html) et /hockey.json :
// tant que HOCKEY_EN_LIGNE est faux, servis à l'ADMINISTRATEUR SEUL (les autres : 404, comme une page qui n'existe pas) ;
// /hockey.json lui sert alors l'aperçu privé (prive/hockey/apercu.json, hockey/previsions_nhl.py), marqué « X-Hockey:
// apercu ». Le lancement (HOCKEY_EN_LIGNE vrai, et PUBLIER_NHL vrai dans hockey/previsions_nhl.py) est une décision de
// Lucas, dans un paquet : alors accès Plus (ou admin) → hockey_plus.json, les autres → hockey_libre.json (deux matchs
// offerts par jour, les autres verrouillés), jamais en cache partagé. Jamais de lien, de plan du site ni de Google avant.
export const HOCKEY_EN_LIGNE = false;
export const HOCKEY_ROUTES = Object.freeze(['/hockey', '/hockey.html', '/hockey.json']);
export async function hockey(req, chemin, env, enLigne = HOCKEY_EN_LIGNE) {
  const admin = await accesAdmin(req, env);
  if (!enLigne && !admin) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  const tete = req.method === 'HEAD';
  if (chemin !== '/hockey.json') {
    const o = await depuisR2(env, 'site/algo/hockey.html');
    if (!o) return new Response('Indisponible, réessayer dans un instant.', { status: 503, headers: SECURITE });
    const h = { ...SECURITE, 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': CSP,
      'Cache-Control': 'private, no-store', Vary: 'Cookie', ...(enLigne ? {} : { 'X-Robots-Tag': 'noindex, nofollow' }) };
    return new Response(tete ? null : o.body, { headers: h });
  }
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie' };
  let cle;
  if (!enLigne) { cle = 'prive/hockey/apercu.json'; h['X-Hockey'] = 'apercu'; }
  else { const plus = admin || await accesPlus(req, env); cle = 'site/algo/' + (plus ? 'hockey_plus.json' : 'hockey_libre.json'); h['X-Acces'] = plus ? 'plus' : 'libre'; }
  const o = await depuisR2(env, cle);
  if (!o) return new Response(tete ? null : '{"matchs":[],"joues":[],"bilan":{}}', { headers: h });   // pas encore écrit
  return new Response(tete ? null : o.body, { headers: h });
}

// 1111 (22/12/2026, Lucas : « le site de meilleure qualité » ; audit référencement) — /en/top et /en/joueurs-algo servent le
// même fichier que /top et /joueurs-algo, dont la balise canonical (écrite en dur) désignait la page FRANÇAISE : Google
// voyait la page anglaise (annoncée par hreflang="en") se déclarer copie de la française et l'ignorait. La page anglaise
// reçoit sa propre adresse canonique et la langue « en » ; rien d'autre ne change.
export const CANON_EN = Object.freeze({ '/en/top': '/top', '/en/joueurs-algo': '/joueurs-algo' });
export function canonEn(html, chemin) {
  const fr = CANON_EN[chemin];
  if (!fr) return html;
  return String(html).replace(`<link rel="canonical" href="${SITE_OFFICIEL}${fr}">`, `<link rel="canonical" href="${SITE_OFFICIEL}${chemin}">`)
    .replace('<html lang="fr">', '<html lang="en">');
}
export async function publique(req, chemin, env) {
  if (BILAN_COTES.test(chemin)) return bilanCotes(req, chemin, env);   // 875
  if (chemin === MPM_TENNIS_LIBRE) return mpmLibre(req, env);   // 1259 : la vitrine, les deux matchs offerts, à tous
  if (HOCKEY_ROUTES.includes(chemin)) return hockey(req, chemin, env);   // 1268 : le hockey, masqué (administrateur seul)
  if (chemin === MPM_TENNIS) return bilanCotes(req, chemin, env);   // 1066 : « Match par match » du tennis, accès Plus
  if (chemin === BC_MDJ) return courbeMdj(req, env);   // 1049 : la courbe offerte du match du jour, à tous (BILAN_COTES ne la prend pas)
  if (chemin === BILAN_BASKET) return bilanBasket(req, env);   // 1042 : le même bilan, au basket
  if (chemin === BASKET_DIRECT) return basketPrixDirect(req, env);   // 1051 : la courbe du prix de chaque équipe, accès Plus
  if (chemin === BASKET_MDJ) return basketCourbeMdj(req, env);   // 1051 : celle des matchs de basket offerts du jour, à tous
  if (chemin === FOOT_PRIX_DIRECT) return footPrixDirect(req, env);   // 1064 : le prix 1 N 2 de chaque match de foot, accès Plus
  if (chemin === FOOT_PRIX_MDJ) return footCourbeMdj(req, env);   // 1064 : celui des matchs de foot offerts du jour, à tous
  if (chemin === DECALAGES) return DECALAGES_PUBLIC ? decalagesJour(req, env)   // 898 : les décalages du jour
    : new Response('{"vide":true}', { status: 404, headers: { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'no-store' } });   // 982 : retirés du site
  if (chemin === SURS) return SURS_PUBLIC ? sursJour(req, env)   // 999 : les plus sûrs du jour
    : new Response('{"vide":true}', { status: 404, headers: { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'no-store' } });
  if (chemin === FOOT_DECALAGES) return FOOT_DECALAGES_PUBLIC ? footDecalages(req, env)   // 977 : les décalages du jour du foot
    : new Response('{"vide":true}', { status: 404, headers: { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'no-store' } });   // 981 : retirés du site
  if (WIDGET.includes(chemin) || INTEGRER.includes(chemin)) return widget(req, chemin, env);   // 903 : widget à intégrer
  if (chemin === NBA_ABS_ROUTE) return absentsNBA1081(req, env);   // 1081 : la surcouche des absents NBA (même accès que /nba.json)
  if (chemin in RESERVES || TABLEAU_JSON.test(chemin)) return reserve(req, chemin, env);   // 631 : tous les tableaux simulés
  if (PAGES_BASKET.test(chemin) || PAGES_NBA.test(chemin) || PAGES_FOOT.test(chemin)) return pageBasket(req, chemin, env);   // 951 : + foot   // 766 : pages Google du basket ; 806 : et de la NBA
  // 806 : /nba et /en/nba → l'appli du basket, filtre NBA présélectionné (302 : l'adresse reste libre pour une vraie page plus tard)
  if (chemin in NBA_APPLI) return new Response(null, { status: 302, headers: { ...SECURITE, Location: NBA_APPLI[chemin], 'Cache-Control': 'public, max-age=300' } });
  // 777 / 955 : /en/basket et /en/foot redirigeaient vers /basket?lang=en et /foot?lang=en. 1112 : ce sont maintenant les
  // adresses anglaises propres de ces pages (APPLI_EN), servies plus bas comme les autres pages de l'appli.
  const f = PUBLICS[chemin] || (POLICES.test(chemin) || EMPREINTES.test(chemin) || MASCOTTE.test(chemin) || SCEAUX.test(chemin) || LECTEUR.test(chemin) ? chemin.slice(1) : null)
    || INDEX_SEO[chemin] || (PAGES_SEO.test(chemin) ? chemin.slice(1) + '.html' : null)
    || (PARTAGE_IMG.test(chemin) ? chemin.slice(1) : null) || (REELS.test(chemin) ? chemin.slice(1) : null)   // 856 : Reels
    || (PROFILS_MATCHS.test(chemin) ? chemin.slice(1) : null);   // 884
  if (!f) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  const ext = f.split('.').pop(), fixe = ext === 'woff2' || ext === 'png' || LECTEUR.test(chemin), immuable = EMPREINTES.test(chemin), carte = PARTAGE_IMG.test(chemin);
  const type = TYPES[ext] || 'text/html; charset=utf-8';
  const h = { ...SECURITE, 'Content-Type': type,
    'Cache-Control': immuable ? 'public, max-age=31536000, immutable' : f === 'sw.js' ? 'no-cache' : ext === 'mp4' ? 'no-store' : carte ? 'public, max-age=3600' : fixe ? 'public, max-age=604800' : ext === 'svg' ? 'public, max-age=86400' : 'public, max-age=60' };
  if (type.startsWith('text/html')) h['Content-Security-Policy'] = CSP;
  if (RETIREES_GOOGLE.test(chemin) || await horsPlan(env, chemin)) h['X-Robots-Tag'] = 'noindex, follow';   // 1065 : hors de Google, liens suivis
  if (ext === 'svg') h['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'";   // 561 : un dessin, jamais de script
  // 334 : R2 d'abord (site/algo/, publié par pages.yml), GitHub Pages en secours
  const o = await depuisR2(env, 'site/algo/' + f);
  if (o && (CANON_EN[chemin] || APPLI_EN[chemin])) return new Response(req.method === 'HEAD' ? null : versionAnglaise(canonEn(await new Response(o.body).text(), chemin), chemin), { headers: h });   // 1111 ; 1112 : page de l'appli en anglais
  if (o) return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
  if (carte) return publique(req, '/partage.png', env);         // 537 : pas d'image pour ce match → l'image générique
  // 588 : ancienne adresse d'une page joueur (nom réuni, année retirée) → la page actuelle, redirection permanente
  if (PAGES_SEO.test(chemin)) {
    const cible = await redirection(env, chemin);
    if (cible) return new Response(null, { status: 301, headers: { ...SECURITE, Location: cible, 'Cache-Control': 'public, max-age=3600' } });
  }
  const r = await fetch(ORIGINE + f, { cf: { cacheTtl: immuable ? 31536000 : fixe ? 86400 : 60, cacheEverything: true } });
  if (!r.ok) return new Response('Indisponible, réessayer dans un instant.', { status: r.status === 404 ? 404 : 502, headers: SECURITE });
  if (CANON_EN[chemin] || APPLI_EN[chemin]) return new Response(req.method === 'HEAD' ? null : versionAnglaise(canonEn(await r.text(), chemin), chemin), { headers: h });   // 1111 : la page anglaise, sa propre adresse canonique ; 1112 : toute l'appli
  return new Response(r.body, { headers: h });
}

// ------------------------------------------------------------------ 764 : basket, scores en direct
// Lucas (08/12/2026) : « le score en direct pendant les matchs ». Les matchs en cours (début passé depuis moins de 2 h 30)
// sont lus dans basket_libre.json ; leur en-tête officiel (live.euroleague.net, public, gratuit) est relu au plus toutes
// les 30 s (cache du réseau Cloudflare, partagé entre tous les visiteurs). Score, quart-temps, temps restant ; rien d'autre.
export function lireEnTeteBasket(j) {
  if (!j || typeof j !== 'object') return null;
  const n = x => (x === '' || x == null || isNaN(Number(x)) ? null : Number(x));
  const a = n(j.ScoreA), b = n(j.ScoreB);
  if (a == null || b == null) return null;
  return { a, b, q: n(j.Quarter), t: typeof j.RemainingPartialTime === 'string' ? j.RemainingPartialTime.slice(0, 8) : null, live: j.Live === true || j.Live === 'true' };
}
// 786 (Lucas : « plus de détail sur le match en live ») : la feuille de match en direct (même source que la collecte,
// live.euroleague.net/api/Boxscore). Par équipe : points par quart-temps et totaux ; par joueur : ses 18 valeurs dans
// l'ordre des stats du site (minutes en décimal) et s'il est sur le terrain (seulement si son équipe en a exactement 5).
export const CHAMPS_FEUILLE = ['Points', 'FieldGoalsMade2', 'FieldGoalsAttempted2', 'FieldGoalsMade3', 'FieldGoalsAttempted3', 'FreeThrowsMade',
  'FreeThrowsAttempted', 'OffensiveRebounds', 'DefensiveRebounds', 'TotalRebounds', 'Assistances', 'Steals', 'Turnovers', 'BlocksFavour',
  'FoulsCommited', 'FoulsReceived', 'Valuation'];
export function minutesDecimales(x) {
  const m = /^(\d+):(\d+)$/.exec(String(x || '').trim());
  return m ? Math.round((Number(m[1]) + Number(m[2]) / 60) * 10) / 10 : 0;
}
export function lireFeuilleBasket(j, a, b) {
  if (!j || !Array.isArray(j.Stats) || j.Stats.length !== 2) return null;
  const n = x => (x == null || x === '' || isNaN(Number(x)) ? 0 : Number(x));
  let S = j.Stats, Q = Array.isArray(j.ByQuarter) ? j.ByQuarter : [];
  const pts = t => n(t && t.totr && t.totr.Points);
  if (a != null && b != null && a !== b && pts(S[0]) === b && pts(S[1]) === a) { S = [S[1], S[0]]; Q = Q.slice().reverse(); }   // A = domicile
  const quarts = Q.length === 2 ? Object.keys(Q[0]).filter(k => /^(Quarter\d|Extra)/.test(k)).map(k => [n(Q[0][k]), n(Q[1][k])]).filter((q, i) => i < 4 || q[0] + q[1] > 0) : [];
  const eq = S.map(t => CHAMPS_FEUILLE.map(c => n(t.totr && t.totr[c])));
  const joueurs = {};
  S.forEach(t => {
    const P = (t.PlayersStats || []).filter(p => p && p.Player_ID);
    const surTerrain = P.filter(p => Number(p.IsPlaying) === 1).length === 5;
    P.forEach(p => { joueurs[String(p.Player_ID).trim()] = [minutesDecimales(p.Minutes), ...CHAMPS_FEUILLE.map(c => n(p[c])), surTerrain && Number(p.IsPlaying) === 1 ? 1 : 0]; });
  });
  return { quarts, eq, joueurs };
}
// 789 (08/12/2026, Lucas : « on va enlever les jeux de l'algo ») : « Plus ou moins ? » et « Algo Smash » sont retirés.
// Leurs adresses renvoient vers l'accueil (301) et leur API répond 410 (retirée).
export const JEUX_RETIRES = new Set(['/jeux', '/en/jeux', '/jeux.html', '/plus-ou-moins', '/en/plus-ou-moins', '/plus-ou-moins.html',
  '/algo-smash', '/en/algo-smash', '/algo-smash.html', '/jeu_stats.json']);
export function jeuxRetires(url) {
  if (url.pathname.startsWith('/jeux/api/') || url.pathname.endsWith('.json'))
    return new Response(JSON.stringify({ ok: false, erreur: 'retire' }), { status: 410, headers: { ...SECURITE, 'Content-Type': TYPES.json } });
  return new Response(null, { status: 301, headers: { ...SECURITE, Location: url.pathname.startsWith('/en/') ? '/en/' : '/' } });   // 1112 : l'accueil anglais à son adresse
}
// ------------------------------------------------------------------ 805 : NBA, le direct comme l'Europe
// Lucas (08/12/2026) : « le direct NBA comme l'Europe ». Les matchs NBA en cours sont lus dans nba_libre.json (ids
// « N<saison>_<id ESPN> ») ; leur résumé ESPN (la source de la collecte, basket/nba/collecte_nba.py : summary?event=ID,
// public, gratuit) est relu au plus toutes les 30 s (cache du réseau Cloudflare). Rendu dans LA MÊME forme que l'Europe :
// a (domicile), b (extérieur), q (période, 5 et plus = prolongation), t (« mm:ss » restant), live, quarts, eq et joueurs
// dans l'ordre de CHAMPS_FEUILLE. ESPN ne donne ni les fautes provoquées, ni l'évaluation, ni qui est sur le terrain : 0.
export const ESPN_NBA = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba';
export const NBA_DIRECT_MAX = 12;
// étiquettes ESPN des colonnes d'un joueur (courtes, ou noms longs des vieilles feuilles) → nos clés ; « 8-15 » = réussis-tentés
const ETIQUETTES_NBA = { MIN: ['min'], PTS: ['pts'], FG: ['fgm', 'fga'], '3PT': ['tpm', 'tpa'], FT: ['ftm', 'fta'], OREB: ['oreb'], DREB: ['dreb'],
  REB: ['reb'], AST: ['ast'], STL: ['stl'], BLK: ['blk'], TO: ['to'], PF: ['pf'],
  MINUTES: ['min'], POINTS: ['pts'], 'FIELDGOALSMADE-FIELDGOALSATTEMPTED': ['fgm', 'fga'],
  'THREEPOINTFIELDGOALSMADE-THREEPOINTFIELDGOALSATTEMPTED': ['tpm', 'tpa'], 'FREETHROWSMADE-FREETHROWSATTEMPTED': ['ftm', 'fta'],
  OFFENSIVEREBOUNDS: ['oreb'], DEFENSIVEREBOUNDS: ['dreb'], REBOUNDS: ['reb'], TOTALREBOUNDS: ['reb'], ASSISTS: ['ast'], STEALS: ['stl'],
  BLOCKS: ['blk'], TURNOVERS: ['to'], TOTALTURNOVERS: ['to'], FOULS: ['pf'], PERSONALFOULS: ['pf'] };
const ORDRE_ESPN_NBA = ['MIN', 'FG', '3PT', 'FT', 'OREB', 'DREB', 'REB', 'AST', 'STL', 'BLK', 'TO', 'PF', '+/-', 'PTS'];   // ordre habituel
const nbNBA = x => { const v = Number(String(x == null ? '' : x).replace('+', '').trim()); return String(x == null ? '' : x).trim() === '' || isNaN(v) ? 0 : v; };
const objNBA = x => (x && typeof x === 'object' && !Array.isArray(x) ? x : {});
const lstNBA = x => (Array.isArray(x) ? x : []);
function etiquettesNBA(bloc) {
  for (const k of ['labels', 'names', 'keys']) {
    const L = lstNBA(bloc[k]);
    if (L.some(e => ['PTS', 'POINTS'].includes(String(e).toUpperCase()))) return L;
  }
  const a = lstNBA(bloc.athletes).map(x => objNBA(x).stats).find(s => Array.isArray(s) && s.length);
  return a && a.length === ORDRE_ESPN_NBA.length ? ORDRE_ESPN_NBA : [];
}
function valeursNBA(etiquettes, valeurs) {            // → {min, pts, fgm, fga, tpm, …} (0 si absent)
  const v = {};
  lstNBA(etiquettes).forEach((e, i) => {
    const cles = ETIQUETTES_NBA[String(e).toUpperCase()], x = lstNBA(valeurs)[i];
    if (!cles || x == null) return;
    if (cles.length === 2) { const p = String(x).split('-'); v[cles[0]] = nbNBA(p[0]); v[cles[1]] = nbNBA(p[1]); }
    else if (cles[0] === 'min') v.min = /^\d+:\d+$/.test(String(x).trim()) ? minutesDecimales(x) : nbNBA(x);
    else v[cles[0]] = nbNBA(x);
  });
  if (!v.reb && (v.oreb || v.dreb)) v.reb = (v.oreb || 0) + (v.dreb || 0);
  return v;
}
// dans l'ordre de CHAMPS_FEUILLE : points, tirs à 2 (total − 3 points), tirs à 3, lancers, rebonds, passes, interceptions,
// pertes, contres, fautes, fautes provoquées (0), évaluation (0)
const ligneNBA = v => { const g = k => v[k] || 0; return [g('pts'), Math.max(0, g('fgm') - g('tpm')), Math.max(0, g('fga') - g('tpa')), g('tpm'), g('tpa'), g('ftm'), g('fta'),
  g('oreb'), g('dreb'), g('reb'), g('ast'), g('stl'), g('to'), g('blk'), g('pf'), 0, 0]; };
export function chronoNBA(x) {                         // « 5:32 » → « 05:32 » ; « 32.4 » (moins d'une minute) → « 00:32 »
  const s = String(x == null ? '' : x).trim();
  let m = /^(\d{1,2}):(\d{1,2})(?:\.\d+)?$/.exec(s);
  if (m) return m[1].padStart(2, '0') + ':' + m[2].padStart(2, '0');
  m = /^(\d{1,2})(?:\.\d+)?$/.exec(s);
  return m ? '00:' + m[1].padStart(2, '0') : null;
}
export function lireResumeNBA(j) {
  if (!j || typeof j !== 'object') return null;
  const hdr = objNBA(lstNBA(objNBA(j.header).competitions)[0]);
  const cpt = {};
  lstNBA(hdr.competitors).forEach(c => { const o = objNBA(c); if (o.homeAway === 'home' || o.homeAway === 'away') cpt[o.homeAway] = o; });
  if (!cpt.home || !cpt.away) return null;
  const sc = c => (c.score == null || String(c.score).trim() === '' || isNaN(Number(c.score)) ? null : Number(c.score));
  const a = sc(cpt.home), b = sc(cpt.away);
  if (a == null || b == null) return null;
  const st = objNBA(hdr.status), ty = objNBA(st.type), etat = String(ty.state || '').toLowerCase(), nom = String(ty.name || '').toUpperCase();
  if (etat === 'pre') return null;                      // pas commencé : rien, comme l'Europe sans en-tête
  // fini : ESPN le dit (completed, ou STATUS_FINAL) ; un match suspendu ou reporté ne l'est pas
  const fini = ty.completed === true || nom.includes('FINAL') || (etat === 'post' && !nom && ty.completed == null);
  const lignes = c => lstNBA(c.linescores).map(x => { const o = objNBA(x); return nbNBA(o.value != null ? o.value : o.displayValue); });
  const qa = lignes(cpt.home), qb = lignes(cpt.away), nq = Math.max(qa.length, qb.length);
  const quarts = nq ? Array.from({ length: Math.max(4, nq) }, (_, i) => [qa[i] || 0, qb[i] || 0]) : [];
  let q = typeof st.period === 'number' && st.period >= 1 ? Math.floor(st.period) : (nq || null);
  const e = { a, b, q, t: fini ? null : chronoNBA(st.displayClock), live: !fini, quarts };
  // feuille : un bloc par équipe, rangé domicile / extérieur d'après le code (ou l'identifiant) de l'en-tête
  const cote = eq => { const t = objNBA(objNBA(eq).team);
    for (const c of ['home', 'away']) { const h = objNBA(cpt[c].team);
      if ((t.abbreviation && t.abbreviation === h.abbreviation) || (t.id != null && h.id != null && String(t.id) === String(h.id))) return c; }
    return objNBA(eq).homeAway === 'home' || objNBA(eq).homeAway === 'away' ? eq.homeAway : null; };
  const joueurs = {}, sommes = {};
  lstNBA(objNBA(j.boxscore).players).forEach(eq => {
    const bloc = objNBA(lstNBA(objNBA(eq).statistics)[0]), etq = etiquettesNBA(bloc), c = cote(eq);
    if (!etq.length) return;
    lstNBA(bloc.athletes).forEach(x => {
      const o = objNBA(x), id = String(objNBA(o.athlete).id == null ? '' : objNBA(o.athlete).id).trim();
      if (!id || o.didNotPlay || !Array.isArray(o.stats) || !o.stats.length) return;
      const v = valeursNBA(etq, o.stats), L = ligneNBA(v);
      joueurs[id] = [Math.round((v.min || 0) * 10) / 10, ...L, 0];
      if (c) sommes[c] = (sommes[c] || Array(CHAMPS_FEUILLE.length).fill(0)).map((s, i) => s + L[i]);
    });
  });
  if (Object.keys(joueurs).length) e.joueurs = joueurs;
  // totaux d'équipe : ceux d'ESPN (boxscore.teams) quand ils sont lisibles, sinon la somme des joueurs ; points = le score
  const totaux = {};
  lstNBA(objNBA(j.boxscore).teams).forEach(eq => {
    const c = cote(eq), S = lstNBA(objNBA(eq).statistics);
    if (!c || !S.length) return;
    const v = valeursNBA(S.map(s => { const o = objNBA(s); return ETIQUETTES_NBA[String(o.name).toUpperCase()] ? o.name : (o.abbreviation != null ? o.abbreviation : o.label); }),
      S.map(s => objNBA(s).displayValue));
    if (v.fga || v.reb || v.ast) totaux[c] = ligneNBA(v);
  });
  if ((totaux.home || sommes.home) && (totaux.away || sommes.away))
    e.eq = [['home', a], ['away', b]].map(([c, pts]) => { const T = totaux[c], S = sommes[c] || Array(CHAMPS_FEUILLE.length).fill(0);
      const L = CHAMPS_FEUILLE.map((_, i) => (T && T[i] ? T[i] : S[i])); L[0] = pts; return L; });
  return e;
}
async function directNBA(env, maintenant, out) {
  let doc = null;
  try { const o = await depuisR2(env, 'site/algo/nba_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  const enCours = ((doc && doc.matchs) || []).filter(m => m && /^N\d{4}_\d+$/.test(m.id || '') && m.statut !== 'termine' && m.debut && maintenant >= Date.parse(m.debut) && maintenant < Date.parse(m.debut) + 14 * 3600e3).slice(0, NBA_DIRECT_MAX);
  await Promise.all(enCours.map(async m => {
    try {
      const r = await fetch(`${ESPN_NBA}/summary?event=${m.id.split('_')[1]}`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct basket ; lecture seule)' }, cf: { cacheTtl: 30, cacheEverything: true } });
      if (!r || !r.ok) return;
      const j = JSON.parse((await r.text()) || 'null'), e = lireResumeNBA(j);
      if (!e) return;
      // 1079 : le meilleur marqueur de chaque équipe et la série en cours (≥ 8-0), lus dans CE résumé (aucune requête de plus)
      try { const mm = meilleursNBA1079(j); if (mm) e.mm = mm; const se = e.live ? serieEnCours1079(lstNBA(j.plays).map(p => [nbB(objNBA(p).homeScore), nbB(objNBA(p).awayScore)])) : null; if (se) e.se = se; } catch (err) { /* sans ces faits : le direct d'avant */ }
      out[m.id] = e;
    } catch (e) { /* un match sans résumé lisible : rien */ }
  }));
}
export async function basketDirect(env, maintenant = Date.now()) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=20' };
  let doc = null;
  try { const o = await depuisR2(env, 'site/algo/basket_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  const enCours = ((doc && doc.matchs) || []).filter(m => m.statut !== 'termine' && m.debut && maintenant >= Date.parse(m.debut) && maintenant < Date.parse(m.debut) + 14 * 3600e3).slice(0, 16);   // 798 : jusqu'à la mise à jour qui le marque terminé (score final gardé)
  const out = {};
  await Promise.all([directNBA(env, maintenant, out).catch(() => {}), ...enCours.map(async m => {
    const x = /^([EU])(\d{4})_(\d+)$/.exec(m.id || '');
    if (!x) return;
    try {
      const q = `gamecode=${x[3]}&seasoncode=${x[1]}${x[2]}`, cf = { cf: { cacheTtl: 30, cacheEverything: true } };
      const [r, rf] = await Promise.all([fetch(`https://live.euroleague.net/api/Header?${q}`, cf), fetch(`https://live.euroleague.net/api/Boxscore?${q}`, cf).catch(() => null)]);
      if (!r.ok) return;
      const e = lireEnTeteBasket(JSON.parse((await r.text()) || 'null'));
      if (!e) return;
      try { if (rf && rf.ok) { const jf = JSON.parse((await rf.text()) || 'null'), f = lireFeuilleBasket(jf, e.a, e.b); if (f) Object.assign(e, f);
        const mm = meilleursEurope1079(jf, e.a, e.b); if (mm) e.mm = mm; } } catch (err) { /* 786 : sans feuille, le score seul */ }   // 1079 : + le meilleur marqueur de chaque équipe (la même feuille)
      const se = e.live ? serieMemoire1079(m.id, maintenant) : null; if (se) e.se = se;   // 1079 : la série en cours, si le film vient d'être lu (mémoire)
      out[m.id] = e;
    } catch (e) { /* un match sans en-tête : rien */ }
  })]);   // 805 : + la NBA (résumés ESPN)
  return new Response(JSON.stringify({ maj: new Date(maintenant).toISOString(), matchs: out }), { headers: h });
}

// ------------------------------------------------------------------ 1079 : basket, le film du match en direct
// 1079 (18/12/2026, Lucas : « LE FILM DU MATCH en direct sur la fiche d'un match commencé/terminé : chronologie lisible
// (pas les 400 actions brutes) construite depuis le jeu par jeu » ; « sur la carte de la liste, le meilleur marqueur de
// chaque équipe sous le score ») — des FAITS, publics comme le score en direct : rien n'entre dans le % de l'algo, ni
// dans le score attendu (1076), ni dans l'estimation « au moins N » (en test).
// /basket/match.json?m=<id du site> : le film d'UN match commencé (ou terminé depuis moins de 36 h) d'EuroLeague, d'EuroCup
// ou de NBA. Le match est retrouvé dans basket_libre.json (Europe) ou nba_libre.json (NBA) ; la source est celle du
// direct : le jeu par jeu officiel (live.euroleague.net/api/PlayByPlay, même hôte que l'en-tête et la feuille du direct)
// ou le résumé public ESPN du match (summary?event=…, « plays » : LA MÊME adresse et les mêmes en-têtes que le direct NBA,
// donc le même cache du réseau). La route ne relaie jamais une adresse choisie par le visiteur : seul l'identifiant du
// site est lu, vérifié par ID_BASKET, puis cherché dans les documents du site.
// JAMAIS DE RAFALE (comme /foot/match.json, 1077) : (1) le film de chaque match est gardé en mémoire 30 s pendant le
// direct, 1 h une fois terminé, et les demandes simultanées d'un même match attendent la MÊME lecture (une seule
// promesse en vol) ; (2) la réponse est rangée dans le cache d'arête (caches.default) pour la même durée ; (3) la lecture
// de la source porte cf.cacheTtl (30 s, ou 1 h pour un match marqué terminé). Une lecture par match et par période.
// Réponse : {maj, etat: live|fini|pre, q, t, a, b, ev, nb: {lead, egal}, se?}
//   ev : [[période, chrono restant, type, camp ('a' domicile, 'b' extérieur, ''), joueur, détail, score a, score b,
//          temps fort (1/0), second joueur]] dans l'ordre du match ;
//   se : la série en cours [camp, points] quand elle atteint SERIE_MIN points sans réponse (pendant le direct).
// RÈGLES DES TEMPS FORTS (écrites avant le code) — la liste « Tout » garde :
//   p3     chaque panier à 3 points (second = passeur quand la source le donne) ;
//   serie  chaque série d'au moins 8 points sans réponse (« 10-0 »), placée sur son dernier panier ; serie+ si elle dure encore ;
//   lead   chaque changement de leader (une équipe passe devant celle qui menait) ; egal : chaque égalité (après 0-0) ;
//   ecart  le plus gros écart du match de chaque équipe (au moins 5 points), au moment où il est atteint ;
//   fq     chaque fin de période avec le score (la dernière d'un match terminé devient « Fin du match » sur la page) ;
//   tech   faute technique (joueur, entraîneur ou banc) ; anti : antisportive (Europe) ou flagrante (NBA) ;
//   disq   expulsion (faute disqualifiante, 2e faute technique ou antisportive en Europe, « Ejection » en NBA) ;
//   tm     temps mort (les arrêts de la télévision ne comptent pas) ;
//   f5     5e faute d'un joueur (Europe : il sort ; NBA : alerte), 6e faute en NBA (il sort) ;
//   cap    20, 30, 40, 50 points atteints ; double-double, triple-double atteints (points, rebonds, passes, interceptions, contres) ;
//   act    les 2 dernières minutes du 4e quart-temps et de chaque prolongation, quand l'écart est de 6 points ou moins avant
//          l'action : TOUTES les actions (paniers, lancers, tirs manqués, rebonds, pertes, interceptions, contres, fautes).
//   « Temps forts » (fort = 1) : serie, serie+, ecart, fq, anti, disq, f5, cap, act (et les temps morts de la fin serrée),
//   plus le dernier changement de leader d'un match terminé s'il a lieu dans le 4e quart-temps ou en prolongation.
export const BASKET_MATCH = '/basket/match.json';
export const FILM_DIRECT_S = 30, FILM_FINI_S = 3600;
export const FILM_AVANT_MS = 10 * 60e3, FILM_APRES_MS = 36 * 3600e3, FILM_FINI_EU_MS = 4 * 3600e3;
export const SERIE_MIN = 8, SERRE_ECART = 6, SERRE_SECONDES = 120, ECART_MIN = 5, FILM_MAX = 400;
export const ID_BASKET = /^(?:[EU]20\d\d_\d{1,4}|N20\d\d_\d{1,12})$/;
const txtB = (x, n) => (typeof x === 'string' || typeof x === 'number') ? String(x).replace(/\s+/g, ' ').trim().slice(0, n) : '';
const nbB = x => (x === '' || x == null || typeof x === 'boolean' || isNaN(Number(x)) ? null : Number(x));
const motB = s => s.toLowerCase().replace(/(^|[\s\-'’.])(\p{L})/gu, (_, a, b) => a + b.toUpperCase());
// « HEZONJA, MARIO » → « Mario Hezonja » ; un nom déjà écrit en minuscules (NBA) reste tel quel
export function nomBasket1079(n) {
  const s = txtB(n, 80);
  if (!s || /\p{Ll}/u.test(s)) return s;
  const p = s.split(',');
  return p.length > 1 ? (motB(p.slice(1).join(' ').trim()) + ' ' + motB(p[0].trim())).trim() : motB(s);
}
// le nom court de la carte : « HEZONJA, MARIO » → « Hezonja » ; « Jaren Jackson Jr. » → « Jackson Jr. »
export function nomCourt1079(n) {
  const s = txtB(n, 80);
  if (!s) return '';
  if (s.includes(',')) return /\p{Ll}/u.test(s) ? s.split(',')[0].trim() : motB(s.split(',')[0].trim());
  const w = s.split(' '), suf = w.length > 2 && /^(jr\.?|sr\.?|ii|iii|iv|v)$/i.test(w[w.length - 1]);
  return suf ? w.slice(-2).join(' ') : w[w.length - 1];
}
// --- Europe : réponse PlayByPlay → {etat, L : actions dans l'ordre} ou null
const QUARTS_EU = [['FirstQuarter', 1], ['SecondQuarter', 2], ['ThirdQuarter', 3], ['ForthQuarter', 4], ['FourthQuarter', 4], ['ExtraTime', 5]];
const TYPES_EU = { '2FGM': ['p2', 2], '3FGM': ['p3', 3], FTM: ['lf', 1], '2FGA': ['r2'], '3FGA': ['r3'], FTA: ['rlf'], O: ['reb_o'], D: ['reb_d'],
  AS: ['pas'], TO: ['perte'], ST: ['inter'], FV: ['contre'], CM: ['faute'], OF: ['faute'], CMT: ['tech'], CMTI: ['tech'], C: ['tech'], B: ['tech'],
  CMU: ['anti'], CMD: ['disq'], TOUT: ['tm'], EP: ['finq'], EG: ['fin'] };
export function actionsEurope1079(j) {
  if (!j || typeof j !== 'object' || Array.isArray(j)) return null;
  const brut = [];
  for (const [cle, q0] of QUARTS_EU) {
    let q = q0, apresFin = false;
    for (const e of Array.isArray(j[cle]) ? j[cle] : []) {
      if (!e || typeof e !== 'object') continue;
      const ty = txtB(e.PLAYTYPE, 8);
      if (q0 === 5 && apresFin && ty !== 'EG') { q++; apresFin = false; }   // plusieurs prolongations dans le même tableau
      brut.push([q, e]);
      if (q0 === 5 && ty === 'EP') apresFin = true;
    }
  }
  // A = domicile (comme la feuille du direct) : CodeTeamA de la source, sinon l'équipe dont un panier fait monter POINTS_A
  let A = txtB(j.CodeTeamA, 8), B = txtB(j.CodeTeamB, 8), pa = 0, pb = 0;
  if (!A || !B) {
    for (const [, e] of brut) {
      const a = nbB(e.POINTS_A), b = nbB(e.POINTS_B), c = txtB(e.CODETEAM, 8);
      if (c && a != null && a > pa && !A) A = c;
      if (c && b != null && b > pb && !B) B = c;
      if (a != null) pa = a; if (b != null) pb = b;
    }
    const codes = [...new Set(brut.map(([, e]) => txtB(e.CODETEAM, 8)).filter(Boolean))];
    if (A && !B) B = codes.find(c => c !== A) || '';
    if (B && !A) A = codes.find(c => c !== B) || '';
  }
  const L = [];
  let fini = false;
  for (const [q, e] of brut) {
    const ty = TYPES_EU[txtB(e.PLAYTYPE, 8)];
    if (!ty) continue;
    if (ty[0] === 'fin') fini = true;
    const code = txtB(e.CODETEAM, 8), pid = txtB(e.PLAYER_ID, 20), coach = /^CO_/.test(pid) || txtB(e.PLAYTYPE, 8) === 'C';
    const x = { q, t: /^\d{1,2}:\d\d$/.test(txtB(e.MARKERTIME, 8)) ? txtB(e.MARKERTIME, 8).padStart(5, '0') : '', c: code && code === A ? 'a' : code && code === B ? 'b' : '',
      id: coach ? '' : pid, nom: coach ? '' : nomBasket1079(e.PLAYER), k: ty[0], pts: ty[1] || 0 };
    if (ty[0] === 'tech' && (coach || txtB(e.PLAYTYPE, 8) === 'B')) x.qui = coach ? 'coach' : 'banc';
    if (ty[0] === 'disq') x.qui = 'disq';
    const sa = nbB(e.POINTS_A), sb = nbB(e.POINTS_B);
    if (x.pts && sa != null && sb != null) { x.sa = sa; x.sb = sb; }
    L.push(x);
  }
  const vivant = j.Live === true || j.Live === 'true';
  // fini : la fin de match (EG) est dans le jeu par jeu (le document du site peut aussi le dire : voir lireFilmBasket)
  return { etat: fini ? 'fini' : L.length || vivant ? 'live' : 'pre', L, A, B };
}
// --- NBA : résumé ESPN → {etat, L, noms} ou null (lecture défensive, comme lireResumeNBA)
export function actionsNBA1079(j) {
  if (!j || typeof j !== 'object' || Array.isArray(j)) return null;
  const hdr = objNBA(lstNBA(objNBA(j.header).competitions)[0]), camp = {};
  for (const c of lstNBA(hdr.competitors)) {
    const o = objNBA(c), t = objNBA(o.team), k = o.homeAway === 'home' ? 'a' : o.homeAway === 'away' ? 'b' : '';
    if (!k) continue;
    if (t.id != null) camp[String(t.id)] = k;
    if (o.id != null) camp[String(o.id)] = k;
  }
  const noms = {};
  for (const eq of lstNBA(objNBA(j.boxscore).players))
    for (const bloc of lstNBA(objNBA(eq).statistics))
      for (const x of lstNBA(objNBA(bloc).athletes)) { const a = objNBA(objNBA(x).athlete); if (a.id != null) noms[String(a.id)] = txtB(a.displayName || a.shortName, 60); }
  const ty = objNBA(objNBA(hdr.status).type), etatH = String(ty.state || '').toLowerCase(), nomH = String(ty.name || '').toUpperCase();
  const L = [], T = [];   // 1237 : T = les tirs placés [camp, x, y, valeur 2|3, réussi 0|1] (coordonnées ESPN, en pieds)
  let fini = ty.completed === true || nomH.includes('FINAL');
  const autre = c => (c === 'a' ? 'b' : c === 'b' ? 'a' : '');
  for (const p0 of lstNBA(j.plays)) {
    const p = objNBA(p0), q = Math.floor(nbB(objNBA(p.period).number) || nbB(p.period) || 0);
    if (q < 1) continue;
    const t = chronoNBA(objNBA(p.clock).displayValue != null ? objNBA(p.clock).displayValue : p.clock) || '';
    const c = camp[String(objNBA(p.team).id == null ? '' : objNBA(p.team).id)] || '';
    const ids = lstNBA(p.participants).map(x => objNBA(objNBA(x).athlete).id).filter(x => x != null).map(String);
    const tt = txtB(objNBA(p.type).text, 60).toLowerCase(), texte = txtB(p.text, 300), tl = texte.toLowerCase();
    const sa = nbB(p.homeScore), sb = nbB(p.awayScore);
    const x = (k, id = ids[0] || '', cc = c, pts = 0) => ({ q, t, c: cc, id, nom: id ? (noms[id] || '') : '', k, pts });
    const ajout = [];
    const lf = /free throw/.test(tt) || /free throw/.test(tl);
    if (p.shootingPlay === true || lf) {
      const val = lf ? 1 : (nbB(p.pointsAttempted) || (p.scoringPlay ? nbB(p.scoreValue) : 0) || (/three point|3-pt/.test(tl) ? 3 : 2));
      const co = objNBA(p.coordinate), cx = nbB(co.x), cy = nbB(co.y);
      if (!lf && c && (val === 2 || val === 3) && cx != null && cy != null && Math.abs(cx) < 1e4 && Math.abs(cy) < 1e4 && T.length < 400)
        T.push([c, Math.round(cx * 10) / 10, Math.round(cy * 10) / 10, val, p.scoringPlay === true ? 1 : 0, ids[0] ? (noms[ids[0]] || '') : '']);   // 1238 : + le tireur
      if (p.scoringPlay === true) {
        ajout.push(x(lf ? 'lf' : val === 3 ? 'p3' : 'p2', ids[0] || '', c, nbB(p.scoreValue) || val));
        if (!lf && ids[1] && (!tl || /assist/.test(tl))) ajout.push(x('pas', ids[1]));   // participants : [tireur, passeur]
      } else {
        ajout.push(x(lf ? 'rlf' : val === 3 ? 'r3' : 'r2'));
        const m = / blocks /i.test(texte) ? texte.split(/ blocks /i)[0].trim() : '';
        const bl = m ? ids.find(i => noms[i] && noms[i] === m) || ids[1] : '';
        if (bl) ajout.push(x('contre', bl, autre(c)));
      }
    } else if (/eject/.test(tt) || /ejected/.test(tl)) ajout.push({ ...x('disq'), qui: 'eject' });
    else if (/flagrant/.test(tt)) ajout.push({ ...x('anti'), qui: /type 2|flagrant 2/.test(tt + ' ' + tl) ? '2' : '1' });
    else if (/technical|techfoul/.test(tt) && !/3[- ]?sec|three sec|delay/.test(tt)) ajout.push({ ...x('tech'), ...(ids[0] ? {} : { qui: 'banc' }) });
    else if (/timeout/.test(tt)) { if (!/official|tv/.test(tt)) ajout.push(x('tm', '')); }
    else if (/offensive rebound/.test(tt)) { if (ids[0]) ajout.push(x('reb_o')); }
    else if (/defensive rebound/.test(tt)) { if (ids[0]) ajout.push(x('reb_d')); }
    else if (/turnover|traveling/.test(tt)) {
      ajout.push(x('perte'));
      if (ids[1] && /steal/.test(tl)) ajout.push(x('inter', ids[1], autre(c)));
    } else if (/foul|charge/.test(tt)) ajout.push(x('faute'));
    else if (/end game/.test(tt)) { fini = true; ajout.push(x('fin', '')); }
    else if (/end period|end of/.test(tt)) ajout.push(x('finq', ''));
    for (const a of ajout) { if (sa != null && sb != null) { a.sa = sa; a.sb = sb; } L.push(a); }
  }
  return { etat: fini ? 'fini' : etatH === 'pre' ? 'pre' : L.length || etatH === 'in' ? 'live' : 'pre', L, noms, T };
}
// --- 1237 : Europe, la position des tirs du match (live.euroleague.net/api/Points, public, même hôte que le jeu par jeu ;
// la source de la collecte basket/collecte_tirs.py) → [[camp a|b, x, y (cm, panier en 0, 0), valeur, réussi]] ; lancers
// francs exclus ; camp d'après les codes d'équipe du jeu par jeu (A = domicile). null si illisible.
export function tirsEurope1237(j, A, B, noms = {}) {
  const g = (o, k) => o[k] != null ? o[k] : o[k.toLowerCase()] != null ? o[k.toLowerCase()] : null;
  if (!j || typeof j !== 'object' || Array.isArray(j)) return null;
  const rows = g(j, 'Rows');
  if (!Array.isArray(rows)) return null;
  const T = [];
  for (const r of rows) {
    if (!r || typeof r !== 'object' || T.length >= 400) continue;
    const a = String(g(r, 'ID_ACTION') || '').trim().toUpperCase(), code = String(g(r, 'TEAM') || '').trim();
    if (!/^[23]FG[MA]$/.test(a)) continue;
    const x = Number(g(r, 'COORD_X')), y = Number(g(r, 'COORD_Y'));
    const c = code && code === A ? 'a' : code && code === B ? 'b' : '';
    if (!c || !Number.isFinite(x) || !Number.isFinite(y) || Math.abs(x) > 5000 || Math.abs(y) > 5000) continue;
    const pid = String(g(r, 'ID_PLAYER') || '').trim();
    T.push([c, Math.round(x), Math.round(y), Number(a[0]), a.endsWith('M') ? 1 : 0, noms[pid] || nomBasket1079(g(r, 'PLAYER')) || '']);   // 1238 : + le tireur
  }
  return T;
}
const secB = t => { const m = /^(\d{1,2}):(\d\d)$/.exec(String(t || '')); return m ? Number(m[1]) * 60 + Number(m[2]) : null; };
// --- le film : actions → chronologie lisible (règles des temps forts ci-dessus) ; nba : fautes (6) et techniques (hors fautes)
export function filmBasket1079(L, nba = false, finiSource = false) {
  const sortie = [], J = {}, nb = { lead: 0, egal: 0 };
  let sa = 0, sb = 0, q = 0, t = '', mene = 0, leader = '', dernierLead = null, fini = !!finiSource;
  // 1235 (31/12/2026, Lucas : « les statistiques du match en direct ») — le DÉROULÉ : plus grosse série de chaque équipe,
  // temps passé en tête, changements de leader, plus gros écart. Faits du jeu par jeu, ils n'entrent pas dans le %.
  const dr = { serie: { a: 0, b: 0 }, tete: { a: 0, b: 0 }, ecart: { a: 0, b: 0 } }, Lq = nba ? 720 : 600;
  const ecoule = (qq, tt) => { const s_ = secB(tt); if (s_ == null || !qq) return null; return qq <= 4 ? (qq - 1) * Lq + (Lq - s_) : 4 * Lq + (qq - 5) * 300 + (300 - s_); };
  let tPrec = 0, enTete = '';
  const fq = new Set(), max = { a: null, b: null };
  let serie = null;
  const pousse = (cle, e) => sortie.push([cle, e]);
  const ev = (x, type, detail = '', fort = 0, second = '') => [x.q, x.t, type, x.c, x.nom || '', detail, sa, sb, fort, second];
  const finPeriode = (qq, cle) => { if (qq >= 1 && !fq.has(qq)) { fq.add(qq); pousse(cle, [qq, '00:00', 'fq', '', '', String(qq), sa, sb, 1, '']); } };
  const fermer = () => { if (serie && serie.pts >= SERIE_MIN) pousse(serie.cle, [serie.q, serie.t, 'serie', serie.c, '', `${serie.pts}-0`, serie.sa, serie.sb, 1, '']); };
  const joueur = x => (J[x.c + '|' + x.id] = J[x.c + '|' + x.id] || { pts: 0, reb: 0, pas: 0, int: 0, ctr: 0, f: 0, ta: 0, dd: 0, td: 0, out: 0 });
  const doubles = (x, j, i) => {
    const n = [j.pts, j.reb, j.pas, j.int, j.ctr].filter(v => v >= 10).length;
    if (n >= 2 && !j.dd) { j.dd = 1; pousse(i + 0.45, ev(x, 'cap', 'dd', 1)); }
    if (n >= 3 && !j.td) { j.td = 1; pousse(i + 0.46, ev(x, 'cap', 'td', 1)); }
  };
  const passeur = i => { for (let k = i + 1; k < Math.min(L.length, i + 4); k++) { const y = L[k]; if (y && y.k === 'pas' && y.c === L[i].c && y.t === L[i].t) return y.nom || ''; } return ''; };
  for (let i = 0; i < L.length; i++) {
    const x = L[i];
    if (!x || !x.k) continue;
    if (x.q > q) { if (q) finPeriode(q, i - 0.1); q = x.q; }
    if (x.t) t = x.t;
    { const tN = ecoule(x.q, x.t); if (tN != null && tN >= tPrec) { if (enTete) dr.tete[enTete] += tN - tPrec; tPrec = tN; } }   // 1235
    if (x.k === 'finq') { finPeriode(x.q, i); continue; }
    if (x.k === 'fin') { fini = true; continue; }
    const s = secB(x.t), serre = x.q >= 4 && s != null && s <= SERRE_SECONDES && Math.abs(sa - sb) <= SERRE_ECART;
    const avant = [sa, sb];
    if (x.pts && (x.c === 'a' || x.c === 'b')) { if (x.c === 'a') sa += x.pts; else sb += x.pts; }
    if (x.sa != null && x.sb != null && x.sa >= 0 && x.sb >= 0) { sa = x.sa; sb = x.sb; }   // la source fait foi
    const da = sa - avant[0], db = sb - avant[1];
    if (da > 0 || db > 0) {
      const c = da > 0 && db === 0 ? 'a' : db > 0 && da === 0 ? 'b' : '';
      if (c && serie && serie.c === c) Object.assign(serie, { pts: serie.pts + (c === 'a' ? da : db), cle: i + 0.3, q: x.q, t: x.t, sa, sb });
      else { fermer(); serie = c ? { c, pts: c === 'a' ? da : db, cle: i + 0.3, q: x.q, t: x.t, sa, sb } : null; }
      if (serie && serie.pts > dr.serie[serie.c]) dr.serie[serie.c] = serie.pts;
      enTete = sa > sb ? 'a' : sb > sa ? 'b' : '';
      const lead = sa > sb ? 'a' : sb > sa ? 'b' : '';
      if (!lead && mene) { nb.egal++; pousse(i + 0.2, [x.q, x.t, 'egal', '', '', '', sa, sb, serre ? 1 : 0, '']); }
      if (lead && leader && lead !== leader) { nb.lead++; dernierLead = [x.q, x.t, 'lead', lead, '', '', sa, sb, serre ? 1 : 0, '']; pousse(i + 0.2, dernierLead); }
      if (lead) leader = lead;
      mene = lead ? 1 : 0;
      for (const c2 of ['a', 'b']) {
        const e = c2 === 'a' ? sa - sb : sb - sa;
        if (e >= ECART_MIN && (!max[c2] || e > max[c2].v)) max[c2] = { v: e, cle: i + 0.25, q: x.q, t: x.t, sa, sb };
        if (e > dr.ecart[c2]) dr.ecart[c2] = e;
      }
    }
    const j = x.id && (x.c === 'a' || x.c === 'b') ? joueur(x) : null;
    if (j && x.pts) {
      const avantP = j.pts; j.pts += x.pts;
      for (const T of [20, 30, 40, 50]) if (avantP < T && j.pts >= T) pousse(i + 0.4, ev(x, 'cap', String(T), 1));
      doubles(x, j, i);
    }
    if (j && (x.k === 'reb_o' || x.k === 'reb_d')) { j.reb++; doubles(x, j, i); }
    if (j && x.k === 'pas') { j.pas++; doubles(x, j, i); }
    if (j && x.k === 'inter') { j.int++; doubles(x, j, i); }
    if (j && x.k === 'contre') { j.ctr++; doubles(x, j, i); }
    // les événements de la liste
    if (serre && x.k !== 'pas' && x.k !== 'tm' && x.k !== 'tech' && x.k !== 'anti' && x.k !== 'disq') pousse(i, ev(x, 'act', x.k, 1, ['p2', 'p3', 'lf'].includes(x.k) ? passeur(i) : ''));
    else if (x.k === 'p3') pousse(i, ev(x, 'p3', '', 0, passeur(i)));
    if (x.k === 'tm') pousse(i, ev(x, 'tm', '', serre ? 1 : 0));
    if (x.k === 'tech') pousse(i, ev(x, 'tech', x.qui || '', 0));
    if (x.k === 'anti') pousse(i, ev(x, 'anti', x.qui || '', 1));
    if (x.k === 'disq' && !(j && j.out)) { if (j) j.out = 1; pousse(i, ev(x, 'disq', x.qui || 'disq', 1)); }
    // fautes : Europe — personnelles, offensives, techniques, antisportives, disqualifiantes (5 = il sort) ;
    // NBA — personnelles et flagrantes (6 = il sort ; la 5e est signalée), les techniques à part
    if (j && (x.k === 'faute' || x.k === 'anti' || (!nba && (x.k === 'tech' || x.k === 'disq')))) {
      j.f++;
      if (j.f === 5 && !(j.out && !nba)) { pousse(i + 0.5, ev(x, 'f5', '5', 1)); if (!nba) j.out = 1; }
      if (nba && j.f === 6) pousse(i + 0.5, ev(x, 'f5', '6', 1));
    }
    if (j && !nba && (x.k === 'tech' || x.k === 'anti')) {
      j.ta++;
      if (j.ta >= 2 && !j.out) { j.out = 1; pousse(i + 0.55, ev(x, 'disq', 'cumul', 1)); }
    }
  }
  if (serie && serie.pts >= SERIE_MIN && !fini) pousse(serie.cle, [serie.q, serie.t, 'serie+', serie.c, '', `${serie.pts}-0`, serie.sa, serie.sb, 1, '']);
  else fermer();
  for (const c2 of ['a', 'b']) { const m = max[c2]; if (m) pousse(m.cle, [m.q, m.t, 'ecart', c2, '', '+' + m.v, m.sa, m.sb, 1, '']); }
  if (fini && dernierLead && dernierLead[0] >= 4) { dernierLead[8] = 1; dernierLead[5] = 'dernier'; }
  let ev2 = sortie.map((x, k) => [x[0], k, x[1]]).sort((u, v) => u[0] - v[0] || u[1] - v[1]).map(x => x[2]);
  if (fini) ev2 = ev2.filter(e => !(e[2] === 'fq' && e[0] === q));   // la dernière période d'un match fini : « Fin du match » sur la page
  if (ev2.length > FILM_MAX) {   // trop long : tous les temps forts, puis les actions les plus récentes
    let reste = FILM_MAX - ev2.filter(e => e[8]).length;
    const garde = new Set();
    for (let k = ev2.length - 1; k >= 0; k--) { if (ev2[k][8]) garde.add(k); else if (reste > 0) { garde.add(k); reste--; } }
    ev2 = ev2.filter((e, k) => garde.has(k)).slice(-FILM_MAX);
  }
  const out = { q, t, a: sa, b: sb, ev: ev2, nb, fini,
    dr: { serie: dr.serie, tete: dr.tete, ecart: dr.ecart, lead: nb.lead, egal: nb.egal } };   // 1235
  if (!fini && serie && serie.pts >= SERIE_MIN) out.se = [serie.c, serie.pts];
  return out;
}
// la série en cours d'après une suite de scores [[a, b], …] (le résumé NBA du direct : rien à relire) → [camp, points] ou null
export function serieEnCours1079(scores) {
  let c = '', n = 0, pa = 0, pb = 0;
  for (const s of scores || []) {
    if (!Array.isArray(s) || nbB(s[0]) == null || nbB(s[1]) == null) continue;
    const da = s[0] - pa, db = s[1] - pb;
    if (da > 0 && db === 0) { if (c === 'a') n += da; else { c = 'a'; n = da; } }
    else if (db > 0 && da === 0) { if (c === 'b') n += db; else { c = 'b'; n = db; } }
    else if (da !== 0 || db !== 0) { c = ''; n = 0; }
    pa = s[0]; pb = s[1];
  }
  return c && n >= SERIE_MIN ? [c, n] : null;
}
// le meilleur marqueur de chaque équipe pour la carte : [[nom court, points] | null (domicile), idem (extérieur)]
export function meilleursEurope1079(j, a, b) {
  if (!j || !Array.isArray(j.Stats) || j.Stats.length !== 2) return null;
  let S = j.Stats;
  const pts = t => nbB(t && t.totr && t.totr.Points);
  if (a != null && b != null && a !== b && pts(S[0]) === b && pts(S[1]) === a) S = [S[1], S[0]];   // A = domicile (comme lireFeuilleBasket)
  const mm = S.map(t => {
    let m = null;
    for (const p of Array.isArray(t && t.PlayersStats) ? t.PlayersStats : []) {
      const v = nbB(p && p.Points), n = nomCourt1079(p && p.Player);
      if (v != null && v > 0 && n && (!m || v > m[1])) m = [n, v];
    }
    return m;
  });
  return mm[0] || mm[1] ? mm : null;
}
export function meilleursNBA1079(j) {
  const e = lireResumeNBA(j);
  if (!e || !e.joueurs) return null;
  const cote2 = {};
  const hdr = objNBA(lstNBA(objNBA(j.header).competitions)[0]);
  for (const c of lstNBA(hdr.competitors)) { const o = objNBA(c), t = objNBA(o.team); if (o.homeAway === 'home' || o.homeAway === 'away') { if (t.abbreviation) cote2[t.abbreviation] = o.homeAway; if (t.id != null) cote2[String(t.id)] = o.homeAway; } }
  const mm = { home: null, away: null };
  for (const eq of lstNBA(objNBA(j.boxscore).players)) {
    const t = objNBA(objNBA(eq).team), c = cote2[t.abbreviation] || cote2[String(t.id)];
    if (!c) continue;
    for (const x of lstNBA(objNBA(lstNBA(objNBA(eq).statistics)[0]).athletes)) {
      const id = String(objNBA(objNBA(x).athlete).id == null ? '' : objNBA(objNBA(x).athlete).id), v = e.joueurs[id] ? e.joueurs[id][1] : null;
      const a = objNBA(objNBA(x).athlete), n = nomCourt1079(txtB(a.displayName || a.shortName, 60));
      if (v != null && v > 0 && n && (!mm[c] || v > mm[c][1])) mm[c] = [n, v];
    }
  }
  return mm.home || mm.away ? [mm.home, mm.away] : null;
}
// Europe : la série en cours n'est connue que si le film du match vient d'être lu (mémoire, aucune lecture de plus)
function serieMemoire1079(id, maintenant) {
  const v = FILMS_BASKET.get(id);
  return v && v.r && v.exp > maintenant && v.r.code === 200 && v.r.f && v.r.f.etat === 'live' && v.r.f.se ? v.r.f.se : null;
}
// Mémoire de l'isolat : {id: {exp, p, r}} — une promesse par match et par période, partagée par les demandes simultanées.
export const FILMS_BASKET = new Map();
async function lireFilmBasket(env, id, maintenant, lire) {
  const nba = id[0] === 'N';
  let doc = null;
  try { const o = await depuisR2(env, nba ? 'site/algo/nba_libre.json' : 'site/algo/basket_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  const m = ((doc && doc.matchs) || []).find(x => x && x.id === id);
  const t0 = m ? Date.parse(m.debut) : NaN;
  if (!m || !Number.isFinite(t0) || maintenant < t0 - FILM_AVANT_MS || maintenant > t0 + FILM_APRES_MS) return { code: 404, ttl: FILM_DIRECT_S };
  let A = null;
  try {
    if (nba) {
      // même adresse et mêmes en-têtes que directNBA : une seule lecture du résumé pour le direct et le film ; 1 h à la
      // source seulement quand le document du site dit le match terminé (jamais pendant que le direct le relit)
      const r = await lire(`${ESPN_NBA}/summary?event=${id.split('_')[1]}`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct basket ; lecture seule)' }, cf: { cacheTtl: m.statut === 'termine' ? FILM_FINI_S : FILM_DIRECT_S, cacheEverything: true } });
      if (!r || !r.ok) return { code: 502, ttl: FILM_DIRECT_S };
      A = actionsNBA1079(JSON.parse((await r.text()) || 'null'));
    } else {
      const x = /^([EU])(\d{4})_(\d+)$/.exec(id), fin = m.statut === 'termine' || maintenant > t0 + FILM_FINI_EU_MS;
      const cf = { cf: { cacheTtl: fin ? FILM_FINI_S : FILM_DIRECT_S, cacheEverything: true } };
      const [r, rt] = await Promise.all([lire(`https://live.euroleague.net/api/PlayByPlay?gamecode=${x[3]}&seasoncode=${x[1]}${x[2]}`, cf),
        Promise.resolve().then(() => lire(`https://live.euroleague.net/api/Points?gamecode=${x[3]}&seasoncode=${x[1]}${x[2]}`, cf)).catch(() => null)]);
      if (!r || !r.ok) return { code: 502, ttl: FILM_DIRECT_S };
      A = actionsEurope1079(JSON.parse((await r.text()) || 'null'));
      if (A) { try { A.T = rt && rt.ok ? tirsEurope1237(JSON.parse((await rt.text()) || 'null'), A.A, A.B, Object.fromEntries(A.L.filter(a => a.id && a.nom).map(a => [String(a.id).trim(), a.nom]))) : null; } catch (e) { A.T = null; } }   // 1237 : sans les tirs, le film reste
    }
  } catch (e) { return { code: 502, ttl: FILM_DIRECT_S }; }
  if (!A) return { code: 502, ttl: FILM_DIRECT_S };
  const f = filmBasket1079(A.L, nba, A.etat === 'fini' || (m.statut === 'termine' && A.L.length > 0));
  const etat = A.etat === 'pre' && !A.L.length ? 'pre' : f.fini ? 'fini' : 'live';
  const corps = { etat, q: f.q, t: etat === 'fini' ? '' : f.t, a: f.a, b: f.b, ev: etat === 'pre' ? [] : f.ev, nb: f.nb };
  if (f.se && etat === 'live') corps.se = f.se;
  if (etat !== 'pre') { corps.dr = f.dr; if (Array.isArray(A.T) && A.T.length) corps.ti = A.T; }   // 1235 : le déroulé ; 1237 : les tirs placés
  return { code: 200, ttl: etat === 'fini' ? FILM_FINI_S : FILM_DIRECT_S, f: corps };
}
export async function basketMatch(env, url, maintenant = Date.now(), lire = fetch, cache = (typeof caches !== 'undefined' && caches && caches.default) || null) {
  const id = String(url.searchParams.get('m') || '').slice(0, 40);
  const json = (corps, code, ttl) => new Response(corps, { status: code, headers: { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': `public, max-age=${ttl}` } });
  if (!ID_BASKET.test(id)) return json('{}', 400, 60);
  const cle = `${SITE_OFFICIEL}${BASKET_MATCH}?m=${encodeURIComponent(id)}`;
  if (cache) { try { const vu = await cache.match(cle); if (vu) return vu; } catch (e) { /* cache indisponible : la mémoire suffit */ } }
  let v = FILMS_BASKET.get(id);
  if (!v || v.exp <= maintenant) {
    if (FILMS_BASKET.size > 300) for (const [k, x] of FILMS_BASKET) if (x.exp <= maintenant) FILMS_BASKET.delete(k);
    v = { exp: maintenant + FILM_DIRECT_S * 1000, p: null, r: null };
    const w = v;
    w.p = lireFilmBasket(env, id, maintenant, lire).catch(() => ({ code: 502, ttl: FILM_DIRECT_S }))
      .then(x => { w.exp = maintenant + x.ttl * 1000; w.r = x; return x; });
    FILMS_BASKET.set(id, w);
  }
  const x = await v.p;
  const rep = json(x.code === 200 ? JSON.stringify({ maj: new Date(maintenant).toISOString(), ...x.f }) : '{}', x.code, x.ttl);
  if (cache) { try { await cache.put(cle, rep.clone()); } catch (e) { /* rien */ } }
  return rep;
}

// ------------------------------------------------------------------ 953 : foot, scores en direct
// Le tableau ESPN du jour (public, lecture seule, 30 s de cache) de chaque championnat ayant un match commencé dans
// foot_libre.json ; les noms ESPN sont traduits en noms football-data avec la table apprise par foot/espn_foot.py
// (publiée au coffre : site/algo/foot_noms.json). Réponse : {maj, matchs: {id: {a, b, etat, detail}}}, id du site.
export const ESPN_FOOT = 'https://site.api.espn.com/apis/site/v2/sports/soccer';
export const LIGUES_ESPN_FOOT = { F1: 'fra.1', E0: 'eng.1', D1: 'ger.1', I1: 'ita.1', SP1: 'esp.1', F2: 'fra.2', E1: 'eng.2',
  CL: 'uefa.champions', EL: 'uefa.europa', ECL: 'uefa.europa.conf' };   // 988 : + Coupes d'Europe (scores en direct)
// 988 : les matchs de coupe gardent les noms ESPN (foot/previsions_foot.py : id « CL:date:dom:ext ») — pas de table
export const COUPES_FOOT = new Set(['CL', 'EL', 'ECL']);
export function jourLondres(iso) {
  try { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(iso)); } catch (e) { return ''; }
}
export function lireTableauFoot(j, div, noms, ids = null) {   // 1077 : ids (facultatif) reçoit {id du site: id ESPN du match}
  const out = {}, t = (noms && noms[div]) || {}, coupe = COUPES_FOOT.has(div);
  for (const ev of (j && Array.isArray(j.events) ? j.events : [])) {
    const c = ev && Array.isArray(ev.competitions) ? ev.competitions[0] || {} : {};
    const st = ((c.status || ev.status || {}).type) || {};
    const cpt = {};
    for (const x of Array.isArray(c.competitors) ? c.competitors : []) if (x && x.homeAway) cpt[x.homeAway] = x;
    const nom = x => x && x.team ? String(x.team.displayName || x.team.name || '').trim() : '';
    const dom = coupe ? nom(cpt.home) : t[nom(cpt.home)], ext = coupe ? nom(cpt.away) : t[nom(cpt.away)], jour = jourLondres(c.date || ev.date);
    if (!dom || !ext || !jour || !['in', 'post'].includes(st.state)) continue;
    const a = parseInt(cpt.home.score, 10), b = parseInt(cpt.away.score, 10);
    if (!Number.isFinite(a) || !Number.isFinite(b)) continue;
    out[`${div}:${jour}:${dom}:${ext}`] = { a, b, etat: st.state === 'post' ? 'fini' : 'live', detail: String(st.shortDetail || st.detail || '').slice(0, 20) };
    // 1077 (18/12/2026, Lucas : « en direct les buteurs et passeurs ? Cartons etc. ») : les buts et les rouges du tableau
    // (« details », déjà lu : aucune requête de plus) pour la carte de la liste — la clé n'existe que s'il y en a
    const bu = butsTableauFoot(c, cpt, a, b);
    if (bu.length) out[`${div}:${jour}:${dom}:${ext}`].bu = bu;
    if (ids) ids[`${div}:${jour}:${dom}:${ext}`] = String(ev.id || c.id || '');
  }
  return out;
}
// 961 : la lecture (footDirectMatchs) est séparée de la réponse HTTP : les alertes des équipes suivies la relisent
export async function footDirectMatchs(env, maintenant = Date.now()) {
  let doc = null, noms = null;
  try { const o = await depuisR2(env, 'site/algo/foot_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  try { const o = await depuisR2(env, 'site/algo/foot_noms.json'); if (o) noms = await new Response(o.body).json(); } catch (e) { noms = null; }
  const divs = [...new Set(((doc && doc.matchs) || []).filter(m => m.debut && !m.fini && maintenant >= Date.parse(m.debut) && maintenant < Date.parse(m.debut) + 4 * 3600e3).map(m => m.div))]
    .filter(d => LIGUES_ESPN_FOOT[d]);
  const out = {};
  if (noms || divs.some(d => COUPES_FOOT.has(d))) await Promise.all(divs.filter(d => noms || COUPES_FOOT.has(d)).map(async d => {
    try {
      const r = await fetch(`${ESPN_FOOT}/${LIGUES_ESPN_FOOT[d]}/scoreboard`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct foot ; lecture seule)' }, cf: { cacheTtl: 30, cacheEverything: true } });
      if (r && r.ok) Object.assign(out, lireTableauFoot(JSON.parse((await r.text()) || 'null'), d, noms));
    } catch (e) { /* un tableau illisible : rien */ }
  }));
  return out;
}
// 995 : le direct des seules coupes demandées (les buts des équipes suivies, notifs.js : notifsButsFoot), sans lire le coffre
export async function footDirectCoupes(divs) {
  const out = {};
  await Promise.all([...new Set(divs || [])].filter(d => COUPES_FOOT.has(d) && LIGUES_ESPN_FOOT[d]).map(async d => {
    try {
      const r = await fetch(`${ESPN_FOOT}/${LIGUES_ESPN_FOOT[d]}/scoreboard`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct foot ; lecture seule)' }, cf: { cacheTtl: 30, cacheEverything: true } });
      if (r && r.ok) Object.assign(out, lireTableauFoot(JSON.parse((await r.text()) || 'null'), d, null));
    } catch (e) { /* un tableau illisible : rien */ }
  }));
  return out;
}
export async function footDirect(env, maintenant = Date.now()) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=20' };
  return new Response(JSON.stringify({ maj: new Date(maintenant).toISOString(), matchs: await footDirectMatchs(env, maintenant) }), { headers: h });
}

// ------------------------------------------------------------------ 1009 : foot, compositions en direct et équipes
// 14/12/2026 (paquet 1009, Lucas : « compositions, blessés et suspendus, pages équipes ») — des FAITS, publics.
// /foot/equipes.json : effectifs et absents des équipes (site/algo/foot/equipes.json, écrit par foot/previsions_foot.py).
// /foot/compo.json?m=<id du site> : le onze de départ, le système et les remplaçants d'UN match, relus sur le résumé
// public du match (60 s de cache) — seulement pour un match du document du foot qui porte son identifiant de source
// (clé « espn », posée par foot/equipes_foot.py) et qui commence dans moins de 3 h ou a commencé depuis moins de 4 h :
// la route ne relaie jamais une adresse choisie par le visiteur. Un côté sans onze complet : absent de la réponse.
export const FOOT_EQUIPES = '/foot/equipes.json', FOOT_COMPO = '/foot/compo.json';
export const COMPO_AVANT_MS = 3 * 3600e3, COMPO_APRES_MS = 4 * 3600e3;
export function lireCompoFoot(j) {
  const out = {}, txt = (x, n) => (typeof x === 'string' || typeof x === 'number') ? String(x).trim().slice(0, n) : '';
  const ids = {};
  try {
    for (const c of ((((j || {}).header || {}).competitions || [])[0] || {}).competitors || []) {
      const cote = { home: 'dom', away: 'ext' }[c && c.homeAway], id = c && String(c.id || (c.team && c.team.id) || '');
      if (cote && id) ids[id] = cote;
    }
  } catch (e) { /* en-tête illisible : le côté vient de homeAway */ }
  for (const r of (j && Array.isArray(j.rosters) ? j.rosters : [])) {
    if (!r || typeof r !== 'object') continue;
    const cote = { home: 'dom', away: 'ext' }[r.homeAway] || ids[String((r.team && r.team.id) || '')];
    if (!cote || out[cote]) continue;
    const onze = [], banc = [];
    for (const x of Array.isArray(r.roster) ? r.roster : []) {
      const a = (x && x.athlete) || {}, nom = txt(a.displayName || a.fullName || a.shortName, 60);
      if (!nom) continue;
      const ligne = [txt(x.jersey, 3), nom, txt(x.position && x.position.abbreviation, 4)];
      if (x.starter === true) onze.push([parseInt(x.formationPlace, 10), ligne]);
      else if (x.starter === false && banc.length < 15) banc.push(ligne);
    }
    if (onze.length !== 11) continue;
    if (onze.every(t => Number.isFinite(t[0]))) onze.sort((p, q) => p[0] - q[0]);
    const sys = txt(r.formation, 12);
    out[cote] = { sys: /^\d(-\d){1,4}$/.test(sys) ? sys : '', onze: onze.map(t => t[1]), banc };
  }
  return out;
}
export async function footCompo(env, url, maintenant = Date.now(), lire = fetch) {
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'public, max-age=60' };
  const rien = (code) => new Response('{}', { status: code, headers: h });
  const id = String(url.searchParams.get('m') || '').slice(0, 200);
  if (!id) return rien(400);
  let doc = null;
  try { const o = await depuisR2(env, 'site/algo/foot_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  const m = ((doc && doc.matchs) || []).find(x => x && x.id === id);
  const ref = m && Array.isArray(m.espn) ? m.espn : null, t = m ? Date.parse(m.debut) : NaN;
  if (!ref || !/^[a-z0-9._]{3,30}$/.test(String(ref[0])) || !/^\d{1,12}$/.test(String(ref[1])) || !Number.isFinite(t)
    || maintenant < t - COMPO_AVANT_MS || maintenant > t + COMPO_APRES_MS) return rien(404);
  let compo = {};
  try {
    const r = await lire(`${ESPN_FOOT}/${ref[0]}/summary?event=${ref[1]}`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo compositions foot ; lecture seule)' }, cf: { cacheTtl: 60, cacheEverything: true } });
    if (r && r.ok) compo = lireCompoFoot(JSON.parse((await r.text()) || 'null'));
  } catch (e) { compo = {}; }
  return new Response(JSON.stringify({ maj: new Date(maintenant).toISOString(), compo }), { headers: h });
}

// ------------------------------------------------------------------ 1077 : foot, chronologie et statistiques en direct
// 1077 (18/12/2026, Lucas : « Est-ce que l'on peut avoir en direct les buteurs et passeurs ? Cartons etc. Les stats ? »)
// Des FAITS, publics comme le score en direct ; rien n'entre dans le % de l'algo ni dans le bilan.
// /foot/match.json?m=<id du site> : la feuille d'UN match commencé (ou terminé depuis moins de 36 h) des 7 championnats
// et des Coupes d'Europe — relue sur le résumé public du match (« summary?event= » : keyEvents, boxscore, rosters), en
// lecture seule, sans clé. Le match est retrouvé dans le document du foot (foot_libre.json) : son identifiant de source
// (clé « espn », 1009) ou, sinon, le tableau du jour de sa compétition traduit avec la table des noms (953/988, le même
// tableau que /foot/direct.json, même cache). La route ne relaie jamais une adresse choisie par le visiteur ; un match
// non rattaché répond 404 (la fiche n'affiche alors simplement pas la chronologie).
// JAMAIS DE RAFALE : (1) le résultat de chaque match est gardé en mémoire 30 s pendant le direct, 1 h une fois terminé,
// et les demandes simultanées d'un même match attendent la MÊME lecture (une seule promesse en vol) ; (2) la réponse est
// rangée dans le cache d'arête (caches.default) pour la même durée ; (3) la lecture ESPN elle-même porte cf.cacheTtl
// (30 s / 3600 s, comme le tableau). Une lecture ESPN par match et par période de cache, quel que soit le public.
// Réponse : {maj, etat: live|fini|pre, detail, a, b, ev: [[minute, type, côté, joueur, second]], mt?, st?, compo?}
//   type : but (second = passeur décisif quand la source le donne), pen, csc, jaune, jaune2 (2e jaune), rouge,
//   remp (joueur = entrant, second = sortant), var (second = « refuse » pour un but refusé), penrate (penalty manqué),
//   mt (mi-temps : second = score à la pause) ; côté : dom / ext / "".
export const FOOT_MATCH = '/foot/match.json';
export const FEUILLE_DIRECT_S = 30, FEUILLE_FINI_S = 3600;
export const FEUILLE_AVANT_MS = 10 * 60e3, FEUILLE_APRES_MS = 36 * 3600e3, FEUILLE_FINI_MS = 3 * 3600e3;
export const STATS_ESPN_FOOT = { possessionPct: 'possession', totalShots: 'tirs', shotsOnTarget: 'cadres', wonCorners: 'corners',
  foulsCommitted: 'fautes', offsides: 'hors_jeu', yellowCards: 'jaunes', redCards: 'rouges', saves: 'arrets',
  totalPasses: 'passes', accuratePasses: 'passes_reussies' };
const txtFoot = (x, n) => (typeof x === 'string' || typeof x === 'number') ? String(x).replace(/\s+/g, ' ').trim().slice(0, n) : '';
// Un événement du tableau (« details » : athletesInvolved, yellowCard…) ou du résumé (« keyEvents » : participants,
// type.text, text) → [minute, type, côté, joueur, second] ou null (coup d'envoi, fin, tirs au but : ignorés).
export function evenementFoot(x, cotes) {
  if (!x || typeof x !== 'object' || x.shootout) return null;
  const ty = (x.type && typeof x.type === 'object') ? x.type : {};
  const t = `${txtFoot(ty.text, 80)} ${txtFoot(ty.type, 40)}`.toLowerCase(), brut = `${txtFoot(x.text, 400)} ${txtFoot(x.shortText, 120)}`, bl = brut.toLowerCase();
  const nomA = a => a && typeof a === 'object' ? txtFoot(a.displayName || a.fullName || a.shortName, 60) : '';
  let qui = (Array.isArray(x.athletesInvolved) ? x.athletesInvolved : []).map(nomA).filter(Boolean);
  if (!qui.length) qui = (Array.isArray(x.participants) ? x.participants : []).map(p => nomA(p && p.athlete)).filter(Boolean);
  const minute = txtFoot(x.clock && x.clock.displayValue, 8), cote = (cotes || {})[String((x.team && x.team.id) || '')] || '';
  const ev = (type, j = qui[0] || '', s = '') => [minute, type, cote, j, s];
  if (/half ?time|mi-temps/.test(t)) return ['', 'mt', '', '', ''];
  if (/\bvar\b|disallow|no goal|overturn/.test(t)) return ev('var', qui[0] || '', /disallow|no goal/.test(t + ' ' + bl) ? 'refuse' : '');
  if (/penalty/.test(t) && /miss|saved|save\b/.test(t)) return ev('penrate');
  const but = x.scoringPlay === true || ((/\bgoal\b/.test(t) || /penalty - scored/.test(t)) && !/goal ?kick/.test(t));
  if (but) {
    if (x.ownGoal === true || /own goal/.test(t)) return ev('csc');
    if (x.penaltyKick === true || /penalty/.test(t)) return ev('pen');
    let passe = qui[1] || '';
    if (!passe) { const r = brut.match(/Assisted by ([^.,]{2,60}?)(?:\s+(?:with|following|after)\b|[.,]|$)/); if (r) passe = txtFoot(r[1], 60); }
    return ev('but', qui[0] || '', passe);
  }
  if (x.redCard === true || /red[ -]card/.test(t)) return ev(/yellow|second/.test(t) || /second yellow/.test(bl) ? 'jaune2' : 'rouge');
  if (x.yellowCard === true || /yellow[ -]card/.test(t)) return ev('jaune');
  if (/substitution/.test(t)) {
    const r = brut.match(/([^.,!;]{2,60}?) replaces ([^.,!;]{2,60}?)(?:\s+because\b|[.,!;]|$)/);
    return r ? ev('remp', txtFoot(r[1], 60), txtFoot(r[2], 60)) : ev('remp', qui[0] || '', qui[1] || '');
  }
  return null;
}
// La liste mise au propre : 2e jaune reconnu (et le rouge en double de la même minute retiré), côté des buts contre son
// camp vérifié avec le score (on ne devine jamais : seulement si l'inversion fait coller le score), score à la pause.
export function finirEvenementsFoot(L, a, b) {
  const out = [], jaunes = {};
  for (const e of L) {
    if (!e) continue;
    const k = e[2] + '|' + e[3];
    if (e[1] === 'jaune' && e[3]) { if (jaunes[k]) e[1] = 'jaune2'; jaunes[k] = (jaunes[k] || 0) + 1; }
    if (e[1] === 'rouge' && e[3] && out.some(p => p[1] === 'jaune2' && p[2] + '|' + p[3] === k && p[0] === e[0])) continue;
    if (e[1] === 'mt' && out.some(p => p[1] === 'mt')) continue;
    out.push(e);
  }
  const compte = () => { const n = { dom: 0, ext: 0 }; for (const e of out) if (['but', 'pen', 'csc'].includes(e[1]) && n[e[2]] !== undefined) n[e[2]]++; return n; };
  let n = compte();
  if (Number.isFinite(a) && Number.isFinite(b) && (n.dom !== a || n.ext !== b)) {
    const inv = out.map(e => e[1] === 'csc' && (e[2] === 'dom' || e[2] === 'ext') ? [e[0], e[1], e[2] === 'dom' ? 'ext' : 'dom', e[3], e[4]] : e);
    const m = { dom: 0, ext: 0 }; for (const e of inv) if (['but', 'pen', 'csc'].includes(e[1]) && m[e[2]] !== undefined) m[e[2]]++;
    if (m.dom === a && m.ext === b) { out.splice(0, out.length, ...inv); n = m; }
  }
  const s = { dom: 0, ext: 0 };
  for (const e of out) {
    if (['but', 'pen', 'csc'].includes(e[1]) && s[e[2]] !== undefined) s[e[2]]++;
    if (e[1] === 'mt') { e[0] = e[0] || "45'"; e[4] = `${s.dom}-${s.ext}`; }
  }
  return out.slice(0, 160);
}
// Le tableau (une compétition entière, déjà lu pour le score) : les buts et les rouges d'un match, pour la carte.
export function butsTableauFoot(c, cpt, a, b) {
  const cotes = {};
  for (const [ha, cote] of [['home', 'dom'], ['away', 'ext']]) { const x = cpt && cpt[ha]; if (x) cotes[String((x.team && x.team.id) || x.id || '')] = cote; }
  delete cotes[''];
  const L = (Array.isArray(c && c.details) ? c.details : []).map(x => evenementFoot(x, cotes)).filter(e => e && e[1] !== 'mt');
  return finirEvenementsFoot(L, a, b).filter(e => ['but', 'pen', 'csc', 'rouge', 'jaune2'].includes(e[1])).map(e => e.slice(0, 4)).slice(0, 40);
}
// Le résumé d'un match → la feuille (lecture défensive : un champ absent ne donne rien, jamais une erreur).
export function lireResumeFoot(j) {
  const comp = ((((j || {}).header || {}).competitions || [])[0]) || {};
  const cpt = {}, cotes = {};
  for (const c of Array.isArray(comp.competitors) ? comp.competitors : []) {
    const cote = { home: 'dom', away: 'ext' }[c && c.homeAway];
    if (!cote) continue;
    cpt[cote] = c;
    const id = String(c.id || (c.team && c.team.id) || '');
    if (id) cotes[id] = cote;
  }
  const st = ((comp.status || {}).type) || {};
  const a = parseInt(cpt.dom && cpt.dom.score, 10), b = parseInt(cpt.ext && cpt.ext.score, 10);
  const out = { etat: st.state === 'post' || st.completed === true ? 'fini' : st.state === 'in' ? 'live' : 'pre', detail: txtFoot(st.shortDetail || st.detail, 20) };
  if (Number.isFinite(a) && Number.isFinite(b)) { out.a = a; out.b = b; }
  const brut = (j && Array.isArray(j.keyEvents) && j.keyEvents.length) ? j.keyEvents : (Array.isArray(comp.details) ? comp.details : []);
  const ev = finirEvenementsFoot(brut.map(x => evenementFoot(x, cotes)), out.a, out.b);
  out.ev = out.etat === 'pre' ? [] : ev;
  const mt = ev.find(e => e[1] === 'mt');
  if (mt) out.mt = mt[4].split('-').map(Number);
  const val = (x) => { const v = parseFloat(String(x && (x.displayValue != null ? x.displayValue : x.value)).replace('%', '').replace(',', '.')); return Number.isFinite(v) && Math.abs(v) < 1e5 ? v : null; };
  const S = { dom: {}, ext: {} };
  for (const t of (((j || {}).boxscore || {}).teams || [])) {
    const cote = { home: 'dom', away: 'ext' }[t && t.homeAway] || cotes[String((t && t.team && t.team.id) || '')];
    if (!cote) continue;
    for (const x of Array.isArray(t.statistics) ? t.statistics : []) {
      const k = STATS_ESPN_FOOT[x && x.name], v = val(x);
      if (k && v !== null) S[cote][k] = k === 'possession' ? Math.round(v * 10) / 10 : Math.round(v);
    }
  }
  const stats = {};
  for (const k of Object.values(STATS_ESPN_FOOT)) if (k in S.dom && k in S.ext) stats[k] = [S.dom[k], S.ext[k]];
  if (Object.keys(stats).length && out.etat !== 'pre') out.st = stats;
  const compo = lireCompoFoot(j);
  if (compo.dom || compo.ext) out.compo = compo;
  return out;
}
// Mémoire de l'isolat : {id: {exp, p}} — une promesse par match et par période, partagée par les demandes simultanées.
export const FEUILLES_FOOT = new Map();
const ymdFoot = t => new Date(t).toISOString().slice(0, 10).replace(/-/g, '');
async function lireFeuilleFoot(env, id, maintenant, lire) {
  let doc = null;
  try { const o = await depuisR2(env, 'site/algo/foot_libre.json'); if (o) doc = await new Response(o.body).json(); } catch (e) { doc = null; }
  const m = ((doc && doc.matchs) || []).find(x => x && x.id === id);
  const t = m ? Date.parse(m.debut) : NaN;
  if (!m || !LIGUES_ESPN_FOOT[m.div] || !Number.isFinite(t) || maintenant < t - FEUILLE_AVANT_MS || maintenant > t + FEUILLE_APRES_MS) return { code: 404, ttl: FEUILLE_DIRECT_S };
  const ua = { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo feuille de match foot ; lecture seule)' };
  const fini = !!m.fini || maintenant > t + FEUILLE_FINI_MS, ttl = fini ? FEUILLE_FINI_S : FEUILLE_DIRECT_S;
  let ref = Array.isArray(m.espn) && /^[a-z0-9._]{3,30}$/.test(String(m.espn[0])) && /^\d{1,12}$/.test(String(m.espn[1])) ? [String(m.espn[0]), String(m.espn[1])] : null;
  if (!ref) {   // le tableau de la compétition (le même que /foot/direct.json pendant le direct ; celui du jour du match ensuite)
    let noms = null;
    if (!COUPES_FOOT.has(m.div)) {
      try { const o = await depuisR2(env, 'site/algo/foot_noms.json'); if (o) noms = await new Response(o.body).json(); } catch (e) { noms = null; }
      if (!noms) return { code: 404, ttl };
    }
    try {
      const enCours = maintenant < t + 4 * 3600e3;
      const r = await lire(`${ESPN_FOOT}/${LIGUES_ESPN_FOOT[m.div]}/scoreboard${enCours ? '' : '?dates=' + ymdFoot(t)}`, { headers: { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo direct foot ; lecture seule)' }, cf: { cacheTtl: enCours ? 30 : FEUILLE_FINI_S, cacheEverything: true } });
      const ids = {};
      if (r && r.ok) lireTableauFoot(JSON.parse((await r.text()) || 'null'), m.div, noms, ids);
      if (/^\d{1,12}$/.test(ids[id] || '')) ref = [LIGUES_ESPN_FOOT[m.div], ids[id]];
    } catch (e) { ref = null; }
    if (!ref) return { code: 404, ttl: FEUILLE_DIRECT_S };   // non rattaché : rien (nouvel essai à la période suivante)
  }
  try {
    const r = await lire(`${ESPN_FOOT}/${ref[0]}/summary?event=${ref[1]}`, { headers: ua, cf: { cacheTtl: ttl, cacheEverything: true } });
    if (!r || !r.ok) return { code: 502, ttl: FEUILLE_DIRECT_S };
    const f = lireResumeFoot(JSON.parse((await r.text()) || 'null'));
    return { code: 200, ttl: f.etat === 'fini' ? FEUILLE_FINI_S : ttl, f };
  } catch (e) { return { code: 502, ttl: FEUILLE_DIRECT_S }; }
}
export async function footMatch(env, url, maintenant = Date.now(), lire = fetch, cache = (typeof caches !== 'undefined' && caches && caches.default) || null) {
  const id = String(url.searchParams.get('m') || '').slice(0, 200);
  const json = (corps, code, ttl) => new Response(corps, { status: code, headers: { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': `public, max-age=${ttl}` } });
  if (!id || !/^[A-Z0-9]{1,4}:20\d\d-\d\d-\d\d:/.test(id)) return json('{}', 400, 60);
  const cle = `${SITE_OFFICIEL}${FOOT_MATCH}?m=${encodeURIComponent(id)}`;
  if (cache) { try { const vu = await cache.match(cle); if (vu) return vu; } catch (e) { /* cache indisponible : la mémoire suffit */ } }
  let v = FEUILLES_FOOT.get(id);
  if (!v || v.exp <= maintenant) {
    if (FEUILLES_FOOT.size > 300) for (const [k, x] of FEUILLES_FOOT) if (x.exp <= maintenant) FEUILLES_FOOT.delete(k);
    v = { exp: maintenant + FEUILLE_DIRECT_S * 1000, p: null };
    v.p = lireFeuilleFoot(env, id, maintenant, lire).catch(() => ({ code: 502, ttl: FEUILLE_DIRECT_S }))
      .then(x => { v.exp = maintenant + x.ttl * 1000; return x; });
    FEUILLES_FOOT.set(id, v);
  }
  const x = await v.p;
  const rep = json(x.code === 200 ? JSON.stringify({ maj: new Date(maintenant).toISOString(), ...x.f }) : '{}', x.code, x.ttl);
  if (cache) { try { await cache.put(cle, rep.clone()); } catch (e) { /* rien */ } }
  return rep;
}

// ------------------------------------------------------------------ 334 : site privé (Lab, tableau)
export const MARQUES = new Set(['gamesetalgo.com', 'www.gamesetalgo.com']);
// 24/11/2026 (paquet 417, Lucas : « si on tape game set algo on ne trouve pas le site ») — RÉFÉRENCEMENT.
// Une seule adresse officielle (gamesetalgo.com) : www redirige dessus (301) ; l'adresse technique workers.dev (vidéos,
// Lab) n'est jamais indexée (X-Robots-Tag + robots.txt « Disallow: / »). Sur le site : robots.txt (comptes, direct et
// données exclus) et sitemap.xml (les trois pages publiques).
export const SITE_OFFICIEL = 'https://gamesetalgo.com';
export const INDEXNOW_CLE = '46bbd636fd3b0fc7e291244e36a79d7b';   // 444 : même clé que scripts/indexnow.py
export function versSiteOfficiel(req, url) {
  if (req.method !== 'GET') return false;
  if (/[?&](video|export3d)=/.test(url.search)) return false;                      // rendu des vidéos du jour
  const p = url.pathname;
  if (/^\/(lab|tableau|connexion|deconnexion|compte|prive|live|video|vendor|modeles|sons)(\/|$)/.test(p)) return false;
  const page = p === '/' || p.endsWith('.html') || !/\.[a-z0-9]{1,6}$/i.test(p);   // une page, pas un fichier
  return page && (req.headers.get('Accept') || '').includes('text/html');
}
// 432 : l'administrateur connecté au Lab (clé privée) garde le site sur l'adresse technique, avec ses boutons vidéo et X.
export async function redirigerVersOfficiel(req, url, env) {
  return versSiteOfficiel(req, url) && !(await autorise(req, env));
}
function publiqueOuManifeste(req, url, env) {
  // 24/11/2026 (paquet 415, Lucas : « l'adresse est-elle bonne ? ») : l'appli ne s'installe que depuis gamesetalgo.com.
  // Ailleurs (adresse workers.dev, celle des vidéos et du Lab) pas de manifeste : le navigateur ne propose pas
  // d'installer une appli à la mauvaise adresse (compte et réglages seraient séparés de ceux du site).
  if (url.pathname === '/manifest.webmanifest' && !MARQUES.has(url.hostname)) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  return publique(req, url.pathname, env);
}
// 1061 (17/12/2026, Lucas : « doublons http / www dans Search Console ») : l'adresse officielle d'une requête GET/HEAD
// arrivée en http:// ou sur www.gamesetalgo.com (https://gamesetalgo.com + chemin + paramètres), ou null (déjà
// officielle, autre hôte comme l'adresse technique workers.dev, autre méthode, connexion WebSocket).
export function adresseOfficielle(req, url) {
  if (!MARQUES.has(url.hostname)) return null;
  if (req.method !== 'GET' && req.method !== 'HEAD') return null;
  if ((req.headers.get('Upgrade') || '').toLowerCase() === 'websocket') return null;
  if (url.protocol === 'https:' && url.hostname === 'gamesetalgo.com') return null;
  return SITE_OFFICIEL + url.pathname + url.search;
}
export const PAGES_SITEMAP = ['/','/methode.html', '/apropos.html', '/tennis-de-table', '/badminton'];   // 499 : tennis de table ; 520 : badminton
// 1112 : le plan de secours (sitemap.xml absent du coffre) donne aussi les adresses anglaises des pages de l'appli
// indexables (jamais /en/recherche, en noindex) ; le plan complet est écrit par scripts/pages_seo.py (APPLI_PLAN).
PAGES_SITEMAP.push(...PAGES_SITEMAP.map(p => APPLI_FR_EN[p]).filter(e => e && !APPLI_EN[e].noindex));
// 1069 (18/12/2026, Lucas : « être mieux trouvé et cité par les IA ; je ne bloque AUCUN robot ») — robots.txt de
// l'adresse officielle : les mêmes règles qu'avant pour tous (Allow: / ; comptes, direct et administration exclus ; les
// six plans du site), plus un bloc explicite et accueillant pour chaque robot des moteurs et assistants IA. ATTENTION :
// un robot qui a SON bloc ignore le bloc « * » (RFC 9309) — chaque bloc répète donc exactement les mêmes règles
// (ROBOTS_REGLES). Une ligne de commentaire indique /llms.txt (le résumé du site pour les IA). L'adresse technique
// workers.dev reste fermée à tous (« Disallow: / »), inchangée.
export const ROBOTS_REGLES = ['Allow: /', 'Disallow: /compte/', 'Disallow: /live', 'Disallow: /admin'];
export const ROBOTS_IA = ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'Claude-SearchBot', 'Claude-User', 'ClaudeBot',
  'PerplexityBot', 'Perplexity-User', 'Google-Extended', 'Applebot', 'Applebot-Extended', 'Bingbot', 'CCBot',
  'Meta-ExternalAgent', 'Bytespider', 'Amazonbot', 'DuckAssistBot', 'MistralAI-User'];
export const SITEMAPS = ['sitemap.xml', 'sitemap-tt.xml', 'sitemap-bad.xml', 'sitemap-basket.xml', 'sitemap-nba.xml', 'sitemap-foot.xml'];   // 766 : basket ; 806 : NBA ; 951 : foot
export function robotsTxt(officiel) {
  if (!officiel) return 'User-agent: *\nDisallow: /\n';
  const bloc = ua => `User-agent: ${ua}\n${ROBOTS_REGLES.join('\n')}\n`;
  return '# Game Set Algo : tous les robots sont les bienvenus (comptes, direct et administration exceptés).\n'
    + `# Résumé du site pour les assistants IA (llms.txt) : ${SITE_OFFICIEL}/llms.txt\n\n`
    + bloc('*') + '\n'
    + '# Moteurs et assistants IA : bienvenus, avec exactement les mêmes règles que ci-dessus.\n'
    + ROBOTS_IA.map(bloc).join('\n') + '\n'
    + SITEMAPS.map(s => `Sitemap: ${SITE_OFFICIEL}/${s}\n`).join('');
}
// 1069 (18/12/2026, Lucas : « être mieux trouvé et cité par les IA ») — /llms.txt, au format proposé par llmstxt.org
// (titre, résumé en citation, sections de liens absolus commentés) : les pages publiques utiles et indexables, avec
// seulement des faits que le site affiche déjà (méthode, bilan, calibration, sports, accès gratuit, prix de Plus lu dans
// ventes.js : TARIFS.mois = 9,99 €). Servi en texte brut, cache public, sur gamesetalgo.com seulement ; ailleurs 404 et
// noindex. Jamais de pronostic ITF ni de conseil ; le message de prévention repris des pages du site.
// 1112 (22/12/2026) : la section English mène aux adresses anglaises propres des pages de l'appli (/en/, /en/methode…).
// 1159 (29/12/2026, Lucas : « Fais la 3 ») : section « Open d'Australie 2027 » (et ses pages en anglais), pass Open ; le
// renouvellement automatique existe en option depuis 1107 (la ligne « sans renouvellement automatique » n'était plus vraie).
export const LLMS_TXT = `# Game Set Algo

> Game Set Algo (gamesetalgo.com) est un site indépendant, conçu et développé en France, qui publie avant chaque match les pourcentages de victoire calculés par un algorithme (tennis ATP, WTA et Challenger ; basket EuroLeague, EuroCup et NBA ; football ; tennis de table ; badminton), puis compare chaque pourcentage au résultat dans un bilan public, erreurs comprises.

Faits essentiels :

- L'algorithme ne s'appuie que sur les matchs joués, jamais sur des prix extérieurs.
- Tennis : chaque match est simulé 20 000 fois, point par point, à partir d'un classement Elo par surface et d'un modèle service-retour. La même simulation donne le % de victoire, le score set par set, les jeux, la durée, les aces et les breaks.
- Chaque % est publié avant le match, horodaté puis figé. Après le match, il entre dans le bilan public, juste ou faux, sans tri.
- La justesse se contrôle publiquement : calibration tranche par tranche (quand l'algo annonce 70 %, le favori gagne-t-il environ 7 fois sur 10 ?) et score de Brier (0 = parfait, 0,25 = pile ou face).
- Tournois ITF : résultats et calendrier seulement, jamais de pronostic ni de %.
- Accès : le % de l'algo est gratuit sur chaque match avec un compte (une adresse e-mail suffit) ; deux matchs sont offerts en entier chaque jour, même sans compte ; le bilan public est ouvert à tous. L'accès Plus (9,99 € par mois) ouvre le détail de tous les matchs.
- En ligne sur gamesetalgo.com depuis le 20 novembre 2026 ; bilan public des pronostics tennis depuis le 21 octobre 2026.
- Des probabilités, pas des certitudes : ni conseil, ni promesse de gain. Jeux d'argent interdits aux mineurs (18+) ; jouer comporte des risques : endettement, isolement, dépendance. Joueurs Info Service : 09 74 75 13 13 (appel non surtaxé).

## Pages principales

- [Accueil : pronostics tennis du jour](${SITE_OFFICIEL}/): les matchs ATP, WTA et Challenger du jour avec le % de victoire de l'algo, le match du jour et le bilan public.
- [La méthode de l'algo](${SITE_OFFICIEL}/methode.html): données, Elo par surface, modèle service-retour, 20 000 simulations point par point, règle pour garder un changement, bilan en direct.
- [Notre projet](${SITE_OFFICIEL}/apropos.html): qui fait le site, ses principes, ce qui le distingue, et « Game Set Algo en bref ».

## Contrôle public

- [L'algo tient-il ses % ?](${SITE_OFFICIEL}/accuracy): la calibration publique, tranche par tranche et par circuit, sur tous les matchs publiés avant leur début.
- [Bilan de la saison](${SITE_OFFICIEL}/bilan-saison): tous les pronostics tennis publiés avant les matchs, sans tri : vainqueurs trouvés, score de Brier, plus grosses erreurs.
- [Bilans de la semaine](${SITE_OFFICIEL}/bilans): chaque semaine, match par match, erreurs comprises.

## Pronostics par sport

- [Pronostics tennis du jour](${SITE_OFFICIEL}/tennis-predictions-today): les matchs ATP, WTA et Challenger du jour, deux matchs offerts avec le % de victoire, et le bilan de la veille.
- [Basket : EuroLeague et EuroCup](${SITE_OFFICIEL}/basket): le % de victoire, le score attendu et les statistiques de chaque joueur pour chaque match ; bilan public.
- [NBA](${SITE_OFFICIEL}/nba/matchs): les matchs et résultats de la saison NBA avec le % de l'algo, figé avant le match (algo NBA en rodage : il apprend au fil des matchs).
- [Football](${SITE_OFFICIEL}/foot): victoire, nul, plus de 2,5 buts, les deux équipes marquent ; Ligue 1, Premier League, Bundesliga, Serie A, Liga, Ligue 2, Championship et coupes d'Europe.
- [Pronostics foot aujourd'hui](${SITE_OFFICIEL}/foot/pronostics-aujourd-hui): les matchs du jour, deux matchs offerts avec le %, le bilan de la veille.
- [Bilan foot](${SITE_OFFICIEL}/foot/bilan): le % annoncé contre le % réalisé.
- [Tennis de table](${SITE_OFFICIEL}/tennis-de-table): % de victoire, score en manches le plus probable et bilan public de chaque match.
- [Badminton](${SITE_OFFICIEL}/badminton): % de victoire et bilan public de chaque match des circuits BWF, simples et doubles.

## Open d'Australie 2027

- [Open d'Australie 2027 : les pronostics de l'algo](${SITE_OFFICIEL}/grand-chelem/open-australie-2027): dates (qualifications dès le 11 janvier, tableau final du 17 au 31 janvier 2027 à Melbourne Park), tenants du titre, tableau simulé par l'algo (chances de titre, top 3 en accès libre), favoris, résultats et bilan de l'algo match par match.
- [Cette nuit à Melbourne](${SITE_OFFICIEL}/grand-chelem/open-australie-2027/cette-nuit): le programme de la prochaine journée à l'heure française et les deux matchs offerts.
- [Le réveil de l'Open](${SITE_OFFICIEL}/grand-chelem/open-australie-2027/reveil): les résultats de la nuit, les vainqueurs trouvés par l'algo et la plus grosse surprise.
- [Mon tableau de l'Open](${SITE_OFFICIEL}/grand-chelem/open-australie-2027/mon-tableau): remplir son tableau, gratuitement, et se comparer à celui de l'algo.
- Pendant le tournoi : un concours gratuit dans l'Arena et un pass Open d'Australie (4,99 €, tout l'accès Plus jusqu'au 1er février 2027).

## Accès

- [Accès Plus](${SITE_OFFICIEL}/#plus): 9,99 € par mois (aussi 3 mois ou 1 an), renouvellement automatique seulement si on le choisit ; le détail de chaque match : fiabilité, sets, score exact, aces, durée, tie-breaks, « Demande à l'algo » et direct.

## English

> Game Set Algo is an independent site built in France. Before each match it publishes win percentages computed by an algorithm (ATP, WTA and Challenger tennis; EuroLeague, EuroCup and NBA basketball; football; table tennis; badminton), then checks every percentage against the result in a public record, misses included. The algorithm relies only on matches played; every tennis match is simulated 20,000 times, point by point. No forecasts on ITF events.

- [Home: tennis predictions by algorithm](${SITE_OFFICIEL}/en/): today's ATP, WTA and Challenger matches with the algo's win %, the match of the day and the public record.
- [Tennis predictions today](${SITE_OFFICIEL}/en/tennis-predictions-today): today's ATP, WTA and Challenger matches, two free matches with the win %, and yesterday's record.
- [Does the algo keep its %?](${SITE_OFFICIEL}/en/accuracy): public calibration, band by band and tour by tour.
- [Season review](${SITE_OFFICIEL}/en/bilan-saison): every tennis prediction published before the match, unfiltered, with the Brier score.
- [How it works](${SITE_OFFICIEL}/en/methode): the method in plain words.
- [Our project](${SITE_OFFICIEL}/en/apropos): who we are, our principles, Game Set Algo at a glance.
- [Basketball: EuroLeague and EuroCup](${SITE_OFFICIEL}/en/basket): the win %, the expected score and each player's expected stats for every match; public record.
- [Football predictions today](${SITE_OFFICIEL}/en/foot/pronostics-aujourd-hui): today's matches, two free matches with the %, yesterday's record.
- [Football](${SITE_OFFICIEL}/en/foot): win, draw, over 2.5 goals, both teams to score; Ligue 1, Premier League, Bundesliga, Serie A, La Liga, Ligue 2, Championship and European cups.
- [Table tennis](${SITE_OFFICIEL}/en/tennis-de-table): win %, most likely score in games and public record of every match.
- [Badminton](${SITE_OFFICIEL}/en/badminton): win % and public record of every match on the BWF tours, singles and doubles.
- [Australian Open 2027: the algorithm's predictions](${SITE_OFFICIEL}/en/grand-chelem/open-australie-2027): dates (qualifying from 11 January, main draw 17 to 31 January 2027 at Melbourne Park), defending champions, the draw simulated by the algo (title chances, top 3 free), favourites, results and the algo's record match by match.
- [Tonight in Melbourne](${SITE_OFFICIEL}/en/grand-chelem/open-australie-2027/cette-nuit): the next order of play in Melbourne time and GMT, and the two free matches.
- [My Australian Open bracket](${SITE_OFFICIEL}/en/grand-chelem/open-australie-2027/mon-tableau): fill in your bracket for free and compare it with the algo's.
- Access: the algo's % for every match is free with an account; two matches in full every day; Plus access is €9.99 a month; during the Australian Open, a €4.99 pass gives all of Plus until 1 February 2027.

## Optional

- [X @GameSetAlgo](https://x.com/GameSetAlgo)
- [YouTube @GameSetAlgo](https://www.youtube.com/@GameSetAlgo)
- [Instagram gamesetalgo](https://www.instagram.com/gamesetalgo/)
`;
export function llmsTxt(req, officiel) {
  if (!officiel) return new Response('Page introuvable.', { status: 404, headers: { ...SECURITE, 'X-Robots-Tag': 'noindex, nofollow', 'Cache-Control': 'no-store' } });
  return new Response(req.method === 'HEAD' ? null : LLMS_TXT, { headers: { ...SECURITE, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
}
export function sitemapXml(jour) {
  return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + PAGES_SITEMAP.map(p => `  <url><loc>${SITE_OFFICIEL}${p}</loc><lastmod>${jour}</lastmod><changefreq>${['/', '/tennis-de-table', '/badminton', '/en/', '/en/tennis-de-table', '/en/badminton'].includes(p) ? 'hourly' : 'monthly'}</changefreq></url>`).join('\n')   // 1112 : + anglais
    + '\n</urlset>\n';
}
const TYPES_PRIVES = { html: 'text/html; charset=utf-8', js: 'text/javascript; charset=utf-8', css: 'text/css; charset=utf-8',
  json: 'application/json; charset=utf-8', csv: 'text/csv; charset=utf-8', txt: 'text/plain; charset=utf-8',
  md: 'text/plain; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', ico: 'image/x-icon',
  gz: 'application/gzip', webmanifest: 'application/manifest+json', woff2: 'font/woff2' };
const ENTETES_PRIVES = { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'SAMEORIGIN',
  'X-Robots-Tag': 'noindex, nofollow', 'Cache-Control': 'private, no-store' };
const COOKIE = 'te_acces';

async function jeton(env) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(String(env.CLE_PRIVEE)), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const sig = new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode('acces-site-prive-v1')));
  return btoa(String.fromCharCode(...sig)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function lireCookie(req, nom) {
  for (const p of (req.headers.get('Cookie') || '').split(';')) {
    const i = p.indexOf('=');
    if (i > 0 && p.slice(0, i).trim() === nom) return p.slice(i + 1).trim();
  }
  return '';
}
export async function autorise(req, env) {
  if (!env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return false;
  if (egal(req.headers.get('X-Cle'), env.CLE_PRIVEE)) return true;
  const c = lireCookie(req, COOKIE);
  return !!c && egal(c, await jeton(env));
}
function suiteSure(s) {
  if (s === '/') return '/';                                    // 432 : /connexion?suite=/ → le site, en administrateur
  if (s === '/compte/admin') return s;                         // 436 : retour direct à l'administration après la clé
  return /^\/(lab|tableau)\/[A-Za-z0-9_\-./]*$/.test(s || '') && !String(s).includes('..') ? s : '/lab/';
}
function pageConnexion(suite, erreur) {
  const e = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Accès privé</title><style>body{font:16px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;
display:grid;place-items:center;min-height:100vh;margin:0}form{background:#1b1342;padding:24px;border-radius:16px;width:min(340px,90vw)}
input,button{width:100%;box-sizing:border-box;font:inherit;padding:12px;border-radius:10px;border:1px solid #443a7a;margin-top:10px}
input{background:#0e0a24;color:#f4f1ff}button{background:#2ee6ff;color:#0e0a24;font-weight:700;border:0}p{color:#ff4fae;margin:10px 0 0}</style></head>
<body><form method="post" action="/connexion"><b>Accès privé</b><input type="hidden" name="suite" value="${e(suite)}">
<input type="password" name="cle" autocomplete="current-password" placeholder="Clé" required autofocus>
<button type="submit">Entrer</button>${erreur ? '<p>Clé refusée.</p>' : ''}</form></body></html>`;
}
export async function connexion(req, env, url) {
  const h = { ...ENTETES_PRIVES, 'Content-Type': 'text/html; charset=utf-8',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'" };
  if (!env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return new Response('Accès privé fermé (clé non configurée).', { status: 503, headers: h });
  if (req.method === 'POST') {
    let cle = '', suite = '/lab/';
    try { const f = await req.formData(); cle = String(f.get('cle') || ''); suite = suiteSure(String(f.get('suite') || '')); } catch (e) { /* vide */ }
    if (!egal(cle, env.CLE_PRIVEE)) return new Response(pageConnexion(suite, true), { status: 401, headers: h });
    return new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: suite,
      'Set-Cookie': `${COOKIE}=${await jeton(env)}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=31536000` } });
  }
  return new Response(pageConnexion(suiteSure(url.searchParams.get('suite')), false), { headers: h });
}
export async function sitePrive(req, env, url) {
  const p = url.pathname;
  if (p === '/deconnexion') return new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: '/connexion',
    'Set-Cookie': `${COOKIE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0` } });
  if (p === '/lab' || p === '/tableau') return new Response(null, { status: 301, headers: { ...ENTETES_PRIVES, Location: p + '/' } });
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: ENTETES_PRIVES });
  if (!(await autorise(req, env))) {
    const nav = (req.headers.get('Accept') || '').includes('text/html');
    return nav ? new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: '/connexion?suite=' + encodeURIComponent(p) } })
      : new Response('Connexion requise.', { status: 401, headers: ENTETES_PRIVES });
  }
  let rel = p.startsWith('/lab/') ? 'Tennis_Edge_Lab/' + p.slice(5) : p.slice('/tableau/'.length);
  if (rel === '' || rel.endsWith('/')) rel += 'index.html';
  let nom;
  try { nom = decodeURIComponent(rel); } catch (e) { return new Response('Inconnu.', { status: 404, headers: ENTETES_PRIVES }); }
  if (nom.split('/').some(x => x === '..' || x === '.') || nom.includes('\\')) return new Response('Inconnu.', { status: 404, headers: ENTETES_PRIVES });
  const o = await depuisR2(env, 'prive/site/' + nom, 0);
  if (!o) return new Response('Absent.', { status: 404, headers: ENTETES_PRIVES });
  const ext = nom.includes('.') ? nom.split('.').pop().toLowerCase() : '';
  return new Response(req.method === 'HEAD' ? null : o.body,
    { headers: { ...ENTETES_PRIVES, 'Content-Type': TYPES_PRIVES[ext] || 'application/octet-stream' } });
}


// 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment, qui d'après les stats des joueurs […] sortirait tous les
// joueurs qui sont censés performer ») : la rubrique « 🎯 Radar joueurs » de l'administrateur (onglets NBA / Europe),
// écrite au coffre privé par basket/radar_joueurs.py. Servie seulement hors de gamesetalgo.com, avec la clé privée (même
// contrôle que /lab/radar_reperes_nba.html : cookie de session du Lab ou en-tête X-Cle), jamais en cache, sans script.
export const RADAR_JOUEURS = '/lab/radar_joueurs.html', RADAR_JOUEURS_CLE = 'prive/site/Tennis_Edge_Lab/radar_joueurs.html';
export async function radarJoueurs(req, env, url) {
  if (MARQUES.has(url.hostname)) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: ENTETES_PRIVES });
  if (!(await autorise(req, env))) {
    const nav = (req.headers.get('Accept') || '').includes('text/html');
    return nav ? new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: '/connexion?suite=' + encodeURIComponent(RADAR_JOUEURS) } })
      : new Response('Connexion requise.', { status: 401, headers: ENTETES_PRIVES });
  }
  const h = { ...ENTETES_PRIVES, 'Content-Type': 'text/html; charset=utf-8',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" };
  const o = await depuisR2(env, RADAR_JOUEURS_CLE, 0);
  if (!o) return new Response('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
    + '<meta name="viewport" content="width=device-width,initial-scale=1"><title>🎯 Radar joueurs (privé)</title></head>'
    + '<body style="font:15px system-ui,sans-serif;background:#0f1419;color:#e6e9ee;padding:16px"><h1>🎯 Radar joueurs</h1>'
    + '<p>Pas encore de page : elle sera écrite au prochain passage des radars (NBA ou Europe).</p></body></html>', { headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}

// 1102 (21/12/2026, Lucas : « Créer un radar foot sur les meilleurs choix à faire […] Il faut que l'on mette en avant notre
// algo. ») : la partie PRIVÉE du radar foot (« 🎯 Radar foot » : cartes figées face au prix de référence, CLV), écrite au
// coffre privé par foot/radar_foot.py. Même protection que /lab/radar_joueurs.html : jamais sur gamesetalgo.com, clé
// privée seulement (cookie de session du Lab ou en-tête X-Cle), jamais en cache, sans script.
export const RADAR_FOOT = '/lab/radar_foot.html', RADAR_FOOT_CLE = 'prive/site/Tennis_Edge_Lab/radar_foot.html';
export async function radarFoot(req, env, url) {
  if (MARQUES.has(url.hostname)) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: ENTETES_PRIVES });
  if (!(await autorise(req, env))) {
    const nav = (req.headers.get('Accept') || '').includes('text/html');
    return nav ? new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: '/connexion?suite=' + encodeURIComponent(RADAR_FOOT) } })
      : new Response('Connexion requise.', { status: 401, headers: ENTETES_PRIVES });
  }
  const h = { ...ENTETES_PRIVES, 'Content-Type': 'text/html; charset=utf-8',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" };
  const o = await depuisR2(env, RADAR_FOOT_CLE, 0);
  if (!o) return new Response('<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
    + '<meta name="viewport" content="width=device-width,initial-scale=1"><title>🎯 Radar foot (privé)</title></head>'
    + '<body style="font:15px system-ui,sans-serif;background:#0f1419;color:#e6e9ee;padding:16px"><h1>🎯 Radar foot</h1>'
    + '<p>Pas encore de page : elle sera écrite au prochain passage du foot (7 h 41, 13 h 41, 19 h 41).</p></body></html>', { headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}

// V9.3 : passerelle 3D résiliente. Les trois ressources sont publiques et explicitement autorisées.
// Les CDN ne sont contactés que côté Worker : aucune dépendance externe dans la CSP du navigateur.
export const VENDOR_3D = Object.freeze({
  '/vendor/babylon.js': { type: 'application/javascript; charset=utf-8', min: 100000,
    sources: ['https://cdn.jsdelivr.net/npm/babylonjs@7.54.3/babylon.js',
      'https://unpkg.com/babylonjs@7.54.3/babylon.js'] },
  '/vendor/babylonjs.loaders.min.js': { type: 'application/javascript; charset=utf-8', min: 10000,
    sources: ['https://cdn.jsdelivr.net/npm/babylonjs-loaders@7.54.3/babylonjs.loaders.min.js',
      'https://unpkg.com/babylonjs-loaders@7.54.3/babylonjs.loaders.min.js'] },
  '/vendor/Soldier.glb': { type: 'model/gltf-binary', min: 10000,
    sources: ['https://raw.githubusercontent.com/mrdoob/three.js/r164/examples/models/gltf/Soldier.glb'] },
});
// 13/11/2026 (paquet 264) : les modèles des joueurs 3D (CC0, préparés par scripts/modeles_joueurs.py), servis
// depuis la copie GitHub Pages du site et rien d'autre ; gardés 1 jour (le nom de fichier change avec la version).
export const MODELES = Object.freeze({ '/modeles/joueurs3d.bin': { type: 'application/octet-stream', min: 100000 },
  // 25/11/2026 (paquet 428 bis) : les vrais sons enregistrés du direct 3D (CC0, scripts/sons_site.py), même chemin
  '/sons/sons.json': { type: 'application/json; charset=utf-8', min: 50 },
  ...Object.fromEntries(['frappes', 'services', 'rebonds', 'murmure', 'applaudissements', 'ovation', 'ovation2']
    .map(n => [`/sons/${n}.mp3`, { type: 'audio/mpeg', min: 10000 }])) });
export async function modele(req, pathname, env) {
  const cfg = MODELES[pathname];
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: SECURITE });
  // 334 : R2 d'abord (site/algo/modeles/…, publié par pages.yml ; toujours la dernière version publiée)
  const o = await depuisR2(env, 'site/algo' + pathname, cfg.min);
  if (o) return new Response(req.method === 'HEAD' ? null : o.body, { headers: { ...SECURITE, 'Content-Type': cfg.type,
    'Cache-Control': 'public, max-age=86400', 'Cross-Origin-Resource-Policy': 'same-origin' } });
  try {
    // 18/11/2026 (paquet 282) : seules les réponses réussies sont gardées un jour ; une absence (404) n'est jamais
    // mise en cache, sinon le fichier enfin publié resterait invisible jusqu'au lendemain
    // 283 : « ?v=283 » change la clé du cache de Cloudflare, qui gardait l'ancienne réponse « absent » (404) jusqu'à un jour
    // 328 : la version demandée par la page (« ?v=326 ») devient la clé du cache ; sans version, l'ancienne clé 283
    const v = (new URL(req.url).search.match(/^\?v=(\d{1,6})$/) || [])[1] || '283';
    const r = await fetch(ORIGINE + pathname.slice(1) + '?v=' + v, { cf: { cacheTtlByStatus: { '200-299': 86400, '404': 0, '500-599': 0 }, cacheEverything: true } });
    const n = Number(r.headers.get('content-length')) || 0;
    if (r.ok && !(n && n < cfg.min) && !(r.headers.get('content-type') || '').includes('text/html'))
      return new Response(req.method === 'HEAD' ? null : r.body, { headers: { ...SECURITE, 'Content-Type': cfg.type,
        'Cache-Control': 'public, max-age=86400', 'Cross-Origin-Resource-Policy': 'same-origin' } });
    if (r.body) await r.body.cancel();
  } catch (e) { /* plus bas */ }
  return new Response('Modèle indisponible.', { status: 502, headers: { ...SECURITE, 'Cache-Control': 'no-store' } });
}
const VENDOR_CACHE_SECONDS = 300;
function vendorSources(pathname) {
  const name = pathname.slice('/vendor/'.length);
  return [ORIGINE + 'vendor/' + name, ...VENDOR_3D[pathname].sources];
}
async function vendorFetch(source, method = 'GET') {
  // Aucun cache forcé pour les erreurs Pages : un 404 ancien ne doit pas bloquer la correction.
  return fetch(source, { method, redirect: 'follow', headers: { Accept: '*/*' } });
}
export async function vendor3D(req, pathname, env) {
  const cfg = VENDOR_3D[pathname];
  if (!cfg) return new Response('Ressource inconnue.', { status: 404, headers: SECURITE });
  if (req.method !== 'GET' && req.method !== 'HEAD')
    return new Response(null, { status: 405, headers: SECURITE });
  // 334 : R2 d'abord (site/algo/vendor/…, publié par pages.yml)
  const o = await depuisR2(env, 'site/algo' + pathname, cfg.min);
  if (o) return new Response(req.method === 'HEAD' ? null : o.body, { status: 200, headers: { ...SECURITE, 'Content-Type': cfg.type,
    'Cache-Control': `public, max-age=${VENDOR_CACHE_SECONDS}`, 'Cross-Origin-Resource-Policy': 'same-origin',
    'X-Tennis-3D-Source': 'r2', 'X-Tennis-3D-Version': '9.3' } });
  const attempts = [];
  for (const [i, source] of vendorSources(pathname).entries()) {
    try {
      // GET même pour HEAD : certains hébergeurs ne gèrent pas HEAD comme GET.
      const upstream = await vendorFetch(source);
      const length = Number(upstream.headers.get('content-length')) || 0;
      const contentType = (upstream.headers.get('content-type') || '').toLowerCase();
      if (!upstream.ok || contentType.includes('text/html') || (length && length < cfg.min)) {
        attempts.push(`${i === 0 ? 'pages' : 'secours'+i}:${upstream.status}`);
        if (upstream.body) await upstream.body.cancel();
        continue;
      }
      const headers = { ...SECURITE, 'Content-Type': cfg.type,
        'Cache-Control': `public, max-age=${VENDOR_CACHE_SECONDS}`,
        'Cross-Origin-Resource-Policy': 'same-origin',
        'X-Tennis-3D-Source': i === 0 ? 'github-pages' : `fallback-${i}`,
        'X-Tennis-3D-Version': '9.3' };
      return new Response(req.method === 'HEAD' ? null : upstream.body,
        { status: 200, headers });
    } catch (err) { attempts.push(`${i === 0 ? 'pages' : 'secours'+i}:network`); }
  }
  return new Response('Ressource 3D indisponible. ' + attempts.join(', '), {
    status: 502, headers: { ...SECURITE, 'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store', 'X-Tennis-3D-Version': '9.3' },
  });
}
// Diagnostic léger : teste l'accessibilité des sources sans télécharger les modèles complets.
export async function vendorStatus(req) {
  if (req.method !== 'GET' && req.method !== 'HEAD')
    return new Response(null, { status: 405, headers: SECURITE });
  const results = {};
  for (const pathname of Object.keys(VENDOR_3D)) {
    const attempts = [];
    for (const [i, source] of vendorSources(pathname).entries()) {
      try {
        const r = await vendorFetch(source, 'HEAD');
        attempts.push({ source: i === 0 ? 'github-pages' : `fallback-${i}`,
          status: r.status, type: r.headers.get('content-type') || null,
          bytes: r.headers.get('content-length') || null });
        if (r.body) await r.body.cancel();
      } catch (_) { attempts.push({ source: i === 0 ? 'github-pages' : `fallback-${i}`, status: 'network-error' }); }
    }
    results[pathname] = attempts;
  }
  return new Response(req.method === 'HEAD' ? null : JSON.stringify({ ok: true, version: '9.3', files: results }), {
    headers: { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
  });
}

// 3. VIDÉO À LA DEMANDE (04/11/2026, demande de Lucas) : POST /video {uid} lance le workflow « Vidéo — simulation du
//    match du jour » (video_simulation.yml) pour ce match ; la vidéo arrive sur le Telegram PRIVÉ, comme chaque matin.
//    Même clé privée que le coffre (en-tête X-Cle) ; jeton GitHub (secret GH_TOKEN du worker, droit « Actions » en
//    écriture) jamais exposé à la page ; une demande toutes les 3 minutes au plus (horodatage gardé au coffre).
export const UID_VIDEO = /^\d{4}-\d{2}-\d{2}_[a-z0-9_]{3,120}$/;
const DEPOT = 'Lucas987987/Tennis-edge';
const ECART_VIDEO_MS = 3 * 60 * 1000;

export async function video(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return rep(503, { ok: false, message: 'Clé privée non configurée.' });
  if (!egal(req.headers.get('X-Cle'), env.CLE_PRIVEE)) return rep(401, { ok: false, message: 'Clé privée incorrecte.' });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const uid = String(corps.uid || '');
  if (!UID_VIDEO.test(uid)) return rep(400, { ok: false, message: 'Match inconnu.' });
  const dernier = env.COFFRE ? await env.COFFRE.get('prive/video_derniere_demande.json') : null;
  if (dernier) {
    let t = 0;
    try { t = Number(JSON.parse(await dernier.text()).t) || 0; } catch (e) { t = 0; }
    const reste = ECART_VIDEO_MS - (Date.now() - t);
    if (reste > 0) return rep(429, { ok: false, message: `Une vidéo est déjà en route : réessayer dans ${Math.ceil(reste / 60000)} min.` });
  }
  // 20/11/2026 (paquet 308) : mode « resume » → workflow « Vidéo — résumé 3D d'un match terminé » (video_resume.yml)
  const resume = corps.mode === 'resume';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/${resume ? 'video_resume.yml' : 'video_simulation.yml'}/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: resume ? { uid } : { uid, adresse: 'false', seed: '' } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put('prive/video_derniere_demande.json', JSON.stringify({ t: Date.now(), uid }));
  return rep(202, { ok: true, message: resume ? 'Résumé lancé : il arrive sur ton Telegram privé dans 20 à 40 minutes.'
                                              : 'Vidéo lancée : elle arrive sur ton Telegram privé dans 5 à 10 minutes.' });
}

// 10/12/2026 (paquet 851, Lucas : « pouvoir créer la vidéo pour tous les matchs et tous les joueurs en cliquant sur un
// bouton ») — VIDÉOS BASKET À LA DEMANDE : POST /video/basket {type: 'match' | 'joueur', id, langue} depuis basket.html
// (bouton 🎬, administrateur seulement) lance le workflow basket_video.yml (« L'algo rejoue le match » ou la carte
// joueur) ; la vidéo arrive sur le Telegram PRIVÉ. Compte administrateur ou clé privée exigés, même origine ; jeton
// GitHub (GH_TOKEN) jamais exposé ; 20 s au moins entre deux demandes (double clic).
export const VIDEO_BASKET_MATCH = /^[EUN]20\d\d_\d{1,12}$/, VIDEO_BASKET_JOUEUR = /^[EUN]:[A-Za-z0-9_-]{1,24}$/;
export const VIDEO_BASKET_LANGUES = ['fr', 'en', 'les deux'];
const ECART_VIDEO_BASKET_MS = 20 * 1000;
export async function videoBasket(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!memeOrigine(req)) return rep(403, { ok: false, message: 'Origine refusée.' });
  if (!(await accesAdmin(req, env))) return rep(403, { ok: false, message: "Réservé à l'administrateur." });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const type = corps.type === 'joueur' ? 'joueur' : 'match', id = String(corps.id || '');
  if (!(type === 'joueur' ? VIDEO_BASKET_JOUEUR : VIDEO_BASKET_MATCH).test(id)) return rep(400, { ok: false, message: 'Match ou joueur inconnu.' });
  const langue = VIDEO_BASKET_LANGUES.includes(corps.langue) ? corps.langue : 'fr';
  const cle = 'prive/video_basket_derniere.json';
  const dernier = env.COFFRE ? await env.COFFRE.get(cle) : null;
  if (dernier) {
    let o = {};
    try { o = JSON.parse(await dernier.text()) || {}; } catch (e) { o = {}; }
    if (Date.now() - (Number(o.t) || 0) < ECART_VIDEO_BASKET_MS) return rep(429, { ok: false, message: 'Une vidéo vient de partir : réessayer dans quelques secondes.' });
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_video.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: type === 'match' ? id : '', joueur: type === 'joueur' ? id : '', langue } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put(cle, JSON.stringify({ t: Date.now(), type, id }));
  return rep(202, { ok: true, message: 'Vidéo lancée : elle arrive sur ton Telegram privé dans 3 à 6 minutes.' });
}

// 1084 (19/12/2026, Lucas : « des vidéos verticales DUEL pour attirer l'attention sur X / Shorts / Reels ») — LE DUEL DE
// DEUX JOUEURS : POST /video/duel {id, joueur1, joueur2} depuis basket.html (bouton 🥊 Duel sur la fiche d'un match
// terminé, administrateur seulement) lance le workflow basket_duel.yml (basket/video_duel.py : le vrai jeu par jeu rejoué
// en jeu de combat original) ; la vidéo et le brouillon X arrivent sur le Telegram PRIVÉ. Route séparée de /video/basket,
// mêmes garde-fous : même origine, administrateur (clé privée ou compte « admin » : accesAdmin), jeton GitHub (GH_TOKEN)
// jamais exposé, identifiants vérifiés, 20 s au moins entre deux demandes (double clic). Joueurs vides = les meilleurs
// marqueurs de chaque équipe (le script les choisit).
export const VIDEO_DUEL = '/video/duel';
const ECART_VIDEO_DUEL_MS = 20 * 1000;
export async function videoDuel(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!memeOrigine(req)) return rep(403, { ok: false, message: 'Origine refusée.' });
  if (!(await accesAdmin(req, env))) return rep(403, { ok: false, message: "Réservé à l'administrateur." });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const id = String((corps && corps.id) || ''), j1 = String((corps && corps.joueur1) || ''), j2 = String((corps && corps.joueur2) || '');
  if (!VIDEO_BASKET_MATCH.test(id)) return rep(400, { ok: false, message: 'Match inconnu.' });
  for (const j of [j1, j2]) if (j && !VIDEO_BASKET_JOUEUR.test(j)) return rep(400, { ok: false, message: 'Joueur inconnu.' });
  const cle = 'prive/video_duel_derniere.json';
  const dernier = env.COFFRE ? await env.COFFRE.get(cle) : null;
  if (dernier) {
    let o = {};
    try { o = JSON.parse(await dernier.text()) || {}; } catch (e) { o = {}; }
    if (Date.now() - (Number(o.t) || 0) < ECART_VIDEO_DUEL_MS) return rep(429, { ok: false, message: 'Un duel vient de partir : réessayer dans quelques secondes.' });
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_duel.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: id, joueur1: j1, joueur2: j2 } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put(cle, JSON.stringify({ t: Date.now(), id }));
  return rep(202, { ok: true, message: 'Duel lancé : la vidéo arrive sur ton Telegram privé dans 4 à 8 minutes.' });
}

// 18/12/2026 (paquet 1073, Lucas : « dans la partie privée, un bouton Brouillon X des résultats basket, NBA ou Europe,
// avec la date ») — POST /brouillon/basket {zone: 'nba' | 'europe', date: 'AAAA-MM-JJ' ou ''} depuis la page
// d'administration (workers/algo/comptes.js, pageAdmin) lance .github/workflows/basket_brouillon_resultats.yml ; le
// brouillon (basket/brouillon_resultats_x.py) arrive sur le Telegram PRIVÉ. Mêmes garde-fous que /video/basket :
// même origine, administrateur seulement (clé privée ou compte « admin » : accesAdmin), jeton GitHub (GH_TOKEN) jamais
// exposé, 20 s au moins entre deux demandes. Date vide = la veille (le script la calcule, heure de Paris).
export const BROUILLON_ZONES = ['nba', 'europe'], BROUILLON_DATE = /^20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const ECART_BROUILLON_MS = 20 * 1000;
export async function brouillonBasket(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!memeOrigine(req)) return rep(403, { ok: false, message: 'Origine refusée.' });
  if (!(await accesAdmin(req, env))) return rep(403, { ok: false, message: "Réservé à l'administrateur." });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const zone = String((corps && corps.zone) || ''), date = String((corps && corps.date) || '');
  if (!BROUILLON_ZONES.includes(zone)) return rep(400, { ok: false, message: 'Zone inconnue (nba ou europe).' });
  if (date && !BROUILLON_DATE.test(date)) return rep(400, { ok: false, message: 'Date illisible (AAAA-MM-JJ).' });
  const cle = 'prive/brouillon_basket_dernier.json';
  const dernier = env.COFFRE ? await env.COFFRE.get(cle) : null;
  if (dernier) {
    let o = {};
    try { o = JSON.parse(await dernier.text()) || {}; } catch (e) { o = {}; }
    if (Date.now() - (Number(o.t) || 0) < ECART_BROUILLON_MS) return rep(429, { ok: false, message: 'Un brouillon vient de partir : réessayer dans quelques secondes.' });
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_brouillon_resultats.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { zone, date } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put(cle, JSON.stringify({ t: Date.now(), zone, date }));
  return rep(202, { ok: true, message: 'Brouillon lancé : il arrive sur ton Telegram privé dans 1 à 2 minutes.' });
}

// 1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats du foot et d'avoir le taux de
// réussite ») — POST /brouillon/foot {zone, date: 'AAAA-MM-JJ' ou ''} depuis la page d'administration (workers/algo/
// comptes.js, pageAdmin) lance .github/workflows/foot_brouillon_resultats.yml ; le brouillon (foot/brouillon_resultats_x.py :
// résultats, issue la plus probable figée avant le coup d'envoi, ✅/❌, taux de réussite du jour et cumulé) arrive sur
// le Telegram PRIVÉ. Mêmes garde-fous que /brouillon/basket : même origine, administrateur seulement (clé privée ou
// compte « admin » : accesAdmin), jeton GitHub (GH_TOKEN) jamais exposé, zone dans une liste fermée, date vérifiée,
// 20 s au moins entre deux demandes — avec une clé anti double-clic À PART (un brouillon basket ne bloque pas le foot).
export const BROUILLON_FOOT_ZONES = ['tout', 'coupes', 'F1', 'E0', 'D1', 'I1', 'SP1', 'F2', 'E1', 'CL', 'EL', 'ECL'];
export const CLE_BROUILLON_FOOT = 'prive/brouillon_foot_dernier.json';
export async function brouillonFoot(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!memeOrigine(req)) return rep(403, { ok: false, message: 'Origine refusée.' });
  if (!(await accesAdmin(req, env))) return rep(403, { ok: false, message: "Réservé à l'administrateur." });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const zone = String((corps && corps.zone) || ''), date = String((corps && corps.date) || '');
  if (!BROUILLON_FOOT_ZONES.includes(zone)) return rep(400, { ok: false, message: 'Zone inconnue (tout, coupes ou un championnat).' });
  if (date && !BROUILLON_DATE.test(date)) return rep(400, { ok: false, message: 'Date illisible (AAAA-MM-JJ).' });
  const dernier = env.COFFRE ? await env.COFFRE.get(CLE_BROUILLON_FOOT) : null;
  if (dernier) {
    let o = {};
    try { o = JSON.parse(await dernier.text()) || {}; } catch (e) { o = {}; }
    if (Date.now() - (Number(o.t) || 0) < ECART_BROUILLON_MS) return rep(429, { ok: false, message: 'Un brouillon foot vient de partir : réessayer dans quelques secondes.' });
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_brouillon_resultats.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { zone, date } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put(CLE_BROUILLON_FOOT, JSON.stringify({ t: Date.now(), zone, date }));
  return rep(202, { ok: true, message: 'Brouillon foot lancé : il arrive sur ton Telegram privé dans 1 à 2 minutes.' });
}

// 05/12/2026 (paquet 701, Lucas : « il faut passer par Cloudflare, qui est efficace ») — LA VIDÉO DU MATIN lancée par le
// worker, plus par le cron de GitHub (qui a sauté le 05/12). Chaque heure à :07 (et à 07:17 UTC), à partir de 7 h UTC et
// jusqu'à 12 h UTC : si la vidéo du jour n'est pas encore lancée, le worker lance video_simulation.yml (youtube = oui,
// adresse = oui) avec le jeton GH_TOKEN ; une seule fois par jour de Paris (état au coffre : prive/video/auto.json).
// Un refus de GitHub n'est pas noté : l'heure suivante réessaie.
// 14/12/2026 (paquet 996, préparer l'Open d'Australie) — UN MATCH DÉJÀ COMMENCÉ N'A PAS DE VIDÉO DU MATIN. À Melbourne les
// matchs se jouent de 1 h à midi, heure de Paris : à 8 h le match du jour est souvent en cours ou fini, et la vidéo de
// sa « simulation » partait quand même sur YouTube. Règle : si le match du jour commence dans moins de VIDEO_MARGE_MIN
// minutes (ou a commencé), la vidéo se fait sur le second match offert s'il n'a pas commencé ; sinon pas de vidéo
// automatique ce jour-là, et Lucas est prévenu une fois (il peut en lancer une à la main sur un match à venir). Sans
// le fichier du site, ou sans heure connue : comme avant (le match du jour).
// 14/12/2026 (paquet 1001, Lucas : « Je veux tout pour l'Open ») — « CETTE NUIT À MELBOURNE » EN VIDÉO. Pendant l'Open
// d'Australie le match offert bascule à midi (Paris) sur la nuit à venir (simulateur/vitrine.jour_defi) : la vidéo du
// jour attend ce match-là (match_du_jour.jour = la journée ouverte) et part dans l'après-midi, jusqu'à
// VIDEO_HEURE_MAX_OPEN h UTC ; une par journée du tournoi, la première le 16 janvier après midi. Hors tournoi : rien ne change.
export const VIDEO_AUTO = 'prive/video/auto.json', VIDEO_HEURE_MIN = 7, VIDEO_HEURE_MAX = 12, VIDEO_MARGE_MIN = 20, VIDEO_HEURE_MAX_OPEN = 17;
export function choixVideoMatin(site, maintenant = Date.now()) {
  const M = (site && Array.isArray(site.matchs) && site.matchs) || [];
  const debut = (x) => { const m = x && x.uid && M.find((y) => y && y.uid === x.uid), d = String((m && (m.debut_utc || m.debut)) || '');
    const t = d ? Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d : d + 'Z') : NaN; return Number.isFinite(t) ? t : null; };
  const limite = maintenant + VIDEO_MARGE_MIN * 60e3;
  const t1 = debut(site && site.match_du_jour);
  if (t1 === null || t1 > limite) return { uid: null };                 // le match du jour, comme avant
  const t2 = debut(site && site.match_offert);
  if (t2 !== null && t2 > limite) return { uid: site.match_offert.uid };
  return { saute: true };
}
export async function videoDuMatin(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant), h = d.getUTCHours();
  const jd = jourDefi(maintenant), open = !!((concoursDuJour(jd) || {}).ouvre_veille_h);   // 1001 : journée de l'Open
  if (h < VIDEO_HEURE_MIN || h >= (open ? VIDEO_HEURE_MAX_OPEN : VIDEO_HEURE_MAX)) return 'hors_heure';
  const jour = open ? jd : d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(VIDEO_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour) return 'deja';
  let choix = { uid: null }, site = null;                                // 996
  try { const o = await env.COFFRE.get('site/algo/site.json'); if (o) site = JSON.parse(await o.text()); } catch (x) { site = null; }
  if (open && !(site && site.match_du_jour && site.match_du_jour.jour === jd)) return 'attente';   // 1001 : le match de la nuit à venir n'est pas encore choisi
  if (site) choix = choixVideoMatin(site, maintenant);
  if (choix.saute) {
    await env.COFFRE.put(VIDEO_AUTO, JSON.stringify({ jour, t: maintenant, saute: true }));
    try { await telegramSite(env, '🎬 Game Set Algo · pas de vidéo du matin automatique : le match du jour et le second match offert ont déjà commencé (matchs de nuit). Pour une vidéo, lance « Vidéo — simulation du match du jour » avec l’uid d’un match à venir.'); } catch (x) { /* rien */ }
    return 'commence';
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/video_simulation.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { youtube: 'true', adresse: 'true', ...(choix.uid ? { uid: choix.uid } : {}) } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VIDEO_AUTO, JSON.stringify({ jour, t: maintenant, ...(choix.uid ? { uid: choix.uid } : {}) }));
  return 'lancee';
}

// 10/12/2026 (paquet 852, Lucas : « vidéos basket automatiques chaque matin ») — LA VIDÉO BASKET DU MATIN : chaque heure à :07,
// de 9 h à 13 h UTC (10 h 07 → 14 h 07 à Paris en hiver, après le passage basket du matin), si elle n'est pas encore
// lancée ce jour-là, le worker lance basket_video.yml (match vide = le match offert du jour, langue fr, youtube = oui) :
// Telegram privé et Short YouTube. Une seule fois par jour de Paris (état au coffre : prive/video/basket_auto.json).
// Hors saison (juillet → septembre) : rien. Un refus de GitHub n'est pas noté : l'heure suivante réessaie.
export const VIDEO_BASKET_AUTO = 'prive/video/basket_auto.json', VIDEO_BASKET_HEURE_MIN = 9, VIDEO_BASKET_HEURE_MAX = 14;
export async function videoBasketMatin(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant), h = d.getUTCHours(), mois = d.getUTCMonth() + 1;
  if (mois >= 7 && mois <= 9) return 'hors_saison';
  if (h < VIDEO_BASKET_HEURE_MIN || h >= VIDEO_BASKET_HEURE_MAX) return 'hors_heure';
  const jour = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(VIDEO_BASKET_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_video.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: '', joueur: '', langue: 'fr', youtube: 'true' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VIDEO_BASKET_AUTO, JSON.stringify({ jour, t: maintenant }));
  return 'lancee';
}

// 18/12/2026 (paquet 1070, Lucas : « la même chose que pour la NBA » pour l'EuroLeague et l'EuroCup) — LES BROUILLONS X DES
// JOUEURS, EUROPE : au passage de :07, de 9 h à 14 h (heure de Paris), le worker lance basket_post_europe.yml tant que
// l'état du jour du script (prive/basket/post_joueurs_europe.json, écrit par basket/post_europe_joueurs.py) n'est pas
// réglé : le matin (avant 12 h) le bilan des joueurs de la veille, à partir de 12 h le post du soir (et le bilan s'il
// n'est pas parti). Le script décide seul (une fois par jour et par brouillon, « attente » si le fichier du jour n'est pas
// là : l'heure suivante réessaie). Hors saison (juillet → septembre) : rien. Un refus de GitHub : l'heure suivante réessaie.
export const POST_EUROPE_ETAT = 'prive/basket/post_joueurs_europe.json', POST_EUROPE_HEURE_MIN = 9, POST_EUROPE_HEURE_MAX = 15,
  POST_EUROPE_SOIR = 12;
export async function basketPostEurope(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant), mois = d.getUTCMonth() + 1;
  if (mois >= 7 && mois <= 9) return 'hors_saison';
  const h = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (h < POST_EUROPE_HEURE_MIN || h >= POST_EUROPE_HEURE_MAX) return 'hors_heure';
  const jour = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(POST_EUROPE_ETAT); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour && e.bilan && (h < POST_EUROPE_SOIR || e.soir)) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_post_europe.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main' }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  return 'lance';
}

// 12/12/2026 (paquet 909, Lucas : « des vidéos tous les jours avec une question et une réponse », à midi) — le worker lance
// video_question.yml une fois par jour, au passage de :07 à partir de 12 h (heure de Paris) et jusqu'à 15 h si GitHub a
// refusé ; état : prive/video/question_auto.json. Le script lui-même ne publie qu'une fois par jour (son propre état).
export const VIDEO_QUESTION_AUTO = 'prive/video/question_auto.json', VIDEO_QUESTION_HEURE_MIN = 12, VIDEO_QUESTION_HEURE_MAX = 15;
export async function videoQuestion(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant);
  const h = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (h < VIDEO_QUESTION_HEURE_MIN || h >= VIDEO_QUESTION_HEURE_MAX) return 'hors_heure';
  const jour = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(VIDEO_QUESTION_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/video_question.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { essai: 'false' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VIDEO_QUESTION_AUTO, JSON.stringify({ jour, t: maintenant }));
  return 'lancee';
}

// 27/12/2026 (paquet 1136, Lucas : « il faut partager un peu plus de vidéos ») — LE VESTIAIRE DE L'ALGO : à :22 de chaque heure, de
// 9 h à 18 h (heure de Paris), le worker lance vestiaire.yml ; chaque lancement fait une seule vidéo, la prochaine pas encore faite
// (scripts/vestiaire.py : hier, les infos du jour, puis une par match offert). Une fois par heure (état :
// prive/video/vestiaire_auto.json) ; un refus de GitHub n'est pas noté, l'heure suivante réessaie.
export const VESTIAIRE_AUTO = 'prive/video/vestiaire_auto.json', VESTIAIRE_HEURE_MIN = 9, VESTIAIRE_HEURE_MAX = 19, VESTIAIRE_MINUTE = 22;
export async function vestiaireHeure(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant);
  if (d.getUTCMinutes() !== VESTIAIRE_MINUTE) return 'hors_minute';
  const h = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (h < VESTIAIRE_HEURE_MIN || h >= VESTIAIRE_HEURE_MAX) return 'hors_heure';
  const cle = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' }) + ' ' + h;
  let e = null;
  try { const o = await env.COFFRE.get(VESTIAIRE_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.cle === cle) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/vestiaire.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { essai: 'non' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VESTIAIRE_AUTO, JSON.stringify({ cle, t: maintenant }));
  return 'lancee';
}

// 14/12/2026 (paquet 995, Lucas : « la Ligue des champions en vidéo ») — L'AFFICHE DE LIGUE DES CHAMPIONS DU SOIR : les
// jours où le document du foot (site/algo/foot_libre.json) porte un match de Ligue des champions à venir ce jour-là (jour
// de Paris), le worker lance video_question.yml avec le sujet « cl » (foot/video_cl.py), une fois par jour, au passage de
// :07 à partir de 15 h (heure de Paris, après le passage foot de 13 h 41) et jusqu'à 19 h si GitHub a refusé ; état :
// prive/video/foot_cl_auto.json. Un jour sans Ligue des champions : rien n'est lancé ni noté.
// 1059 : n'est plus lancée par le cron (remplacée par videoFootJour, plus bas) ; gardée pour mémoire et pour ses tests.
export const VIDEO_CL_AUTO = 'prive/video/foot_cl_auto.json', VIDEO_CL_HEURE_MIN = 15, VIDEO_CL_HEURE_MAX = 19;
export function matchCLDuJour(doc, maintenant) {
  const jour = new Date(maintenant).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  return ((doc && Array.isArray(doc.matchs)) ? doc.matchs : []).some(m => m && m.div === 'CL' && !m.fini && Number.isFinite(Date.parse(m.debut))
    && Date.parse(m.debut) > maintenant && new Date(Date.parse(m.debut)).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' }) === jour);
}
export async function videoFootCL(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant);
  const h = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (h < VIDEO_CL_HEURE_MIN || h >= VIDEO_CL_HEURE_MAX) return 'hors_heure';
  const jour = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(VIDEO_CL_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour) return 'deja';
  let doc = null;
  try { const o = await env.COFFRE.get('site/algo/foot_libre.json'); doc = o ? JSON.parse(await o.text()) : null; } catch (x) { doc = null; }
  if (!matchCLDuJour(doc, maintenant)) return 'pas_de_cl';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/video_question.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { essai: 'false', sujet: 'cl' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VIDEO_CL_AUTO, JSON.stringify({ jour, t: maintenant }));
  return 'lancee';
}

// 17/12/2026 (paquet 1059, Lucas : « On doit travailler sur les vidéos foot pour les partages ») — LES VIDÉOS FOOT
// « L'ALGO REJOUE LE MATCH » (foot/video_foot.py, workflow foot_video.yml).
// 1. À LA DEMANDE : POST /video/foot {id, youtube} depuis algo/foot.html (bouton 🎬, administrateur seulement, comme
//    /video/basket : même origine, compte administrateur ou clé privée, jeton GitHub GH_TOKEN jamais exposé, 20 s au
//    moins entre deux demandes). La vidéo arrive sur le Telegram PRIVÉ ; en Short YouTube seulement si youtube = true.
// 2. L'AFFICHE DU JOUR, TOUS CHAMPIONNATS : chaque jour où le document du foot (site/algo/foot_libre.json) porte un match
//    pas encore commencé ce jour-là (jour de Paris, coup d'envoi au moins 30 min plus tard), le worker lance
//    foot_video.yml (match vide, youtube = oui : Telegram privé, Short YouTube, Reel Instagram), une fois par jour de
//    Paris, au passage de :37 de la minute (cron « * * * * * ») de 14 h à 18 h (heure de Paris) : après le passage foot de
//    13 h 41, loin de la vidéo basket du matin (10 h 07) et de la question du jour (12 h 07) ; un refus de GitHub n'est
//    pas noté, l'heure suivante réessaie. État : prive/video/foot_auto.json. Un jour sans match : rien lancé ni noté.
//    Elle REMPLACE l'ancienne vidéo du soir de Ligue des champions (videoFootCL, plus appelée par le cron) : un soir de
//    Ligue des champions, l'affiche du jour est la plus belle affiche de Ligue des champions (règle de foot/post_foot.py),
//    au nouveau format, et il n'y a qu'une vidéo foot par jour sur YouTube et Instagram.
export const VIDEO_FOOT_MATCH = /^(?:F1|F2|E0|E1|SP1|I1|D1|CL|EL|ECL):20\d\d-\d\d-\d\d:[\p{L}\p{N} .'’&\/()-]{1,60}:[\p{L}\p{N} .'’&\/()-]{1,60}$/u;
const ECART_VIDEO_FOOT_MS = 20 * 1000;
export async function videoFoot(req, env) {
  const h = { ...SECURITE, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' };
  const rep = (status, o) => new Response(JSON.stringify(o), { status, headers: h });
  if (req.method !== 'POST') return rep(405, { ok: false, message: 'POST attendu.' });
  if (!memeOrigine(req)) return rep(403, { ok: false, message: 'Origine refusée.' });
  if (!(await accesAdmin(req, env))) return rep(403, { ok: false, message: "Réservé à l'administrateur." });
  if (!env.GH_TOKEN) return rep(503, { ok: false, message: 'Jeton GitHub du worker absent (secret GH_TOKEN).' });
  let corps = {};
  try { corps = await req.json(); } catch (e) { corps = {}; }
  const id = String(corps.id || '');
  if (!VIDEO_FOOT_MATCH.test(id) || /\.\./.test(id)) return rep(400, { ok: false, message: 'Match inconnu.' });
  const youtube = corps.youtube === true;
  const cle = 'prive/video_foot_derniere.json';
  const dernier = env.COFFRE ? await env.COFFRE.get(cle) : null;
  if (dernier) {
    let o = {};
    try { o = JSON.parse(await dernier.text()) || {}; } catch (e) { o = {}; }
    if (Date.now() - (Number(o.t) || 0) < ECART_VIDEO_FOOT_MS) return rep(429, { ok: false, message: 'Une vidéo vient de partir : réessayer dans quelques secondes.' });
  }
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_video.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: id, youtube: youtube ? 'true' : 'false' } }),
  });
  if (r.status !== 204) return rep(502, { ok: false, message: `GitHub a refusé (HTTP ${r.status}).` });
  if (env.COFFRE) await env.COFFRE.put(cle, JSON.stringify({ t: Date.now(), id, youtube }));
  return rep(202, { ok: true, message: youtube ? 'Vidéo lancée : Telegram privé et Short YouTube dans 3 à 6 minutes.' : 'Vidéo lancée : elle arrive sur ton Telegram privé dans 3 à 6 minutes.' });
}
export const VIDEO_FOOT_AUTO = 'prive/video/foot_auto.json', VIDEO_FOOT_HEURE_MIN = 14, VIDEO_FOOT_HEURE_MAX = 19, VIDEO_FOOT_MINUTE = 37, VIDEO_FOOT_MARGE_MIN = 30;
export function matchFootDuJour(doc, maintenant) {
  const jour = new Date(maintenant).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  return ((doc && Array.isArray(doc.matchs)) ? doc.matchs : []).some(m => m && !m.fini && !m.attente && Number.isFinite(Date.parse(m.debut))
    && Date.parse(m.debut) > maintenant + VIDEO_FOOT_MARGE_MIN * 60e3
    && new Date(Date.parse(m.debut)).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' }) === jour);
}
export async function videoFootJour(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const d = new Date(maintenant);
  if (d.getUTCMinutes() !== VIDEO_FOOT_MINUTE) return 'hors_minute';
  const h = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (h < VIDEO_FOOT_HEURE_MIN || h >= VIDEO_FOOT_HEURE_MAX) return 'hors_heure';
  const jour = d.toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  let e = null;
  try { const o = await env.COFFRE.get(VIDEO_FOOT_AUTO); e = o ? JSON.parse(await o.text()) : null; } catch (x) { e = null; }
  if (e && e.jour === jour) return 'deja';
  let doc = null;
  try { const o = await env.COFFRE.get('site/algo/foot_libre.json'); doc = o ? JSON.parse(await o.text()) : null; } catch (x) { doc = null; }
  if (!matchFootDuJour(doc, maintenant)) return 'pas_de_match';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_video.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: '', youtube: 'true' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(VIDEO_FOOT_AUTO, JSON.stringify({ jour, t: maintenant }));
  return 'lancee';
}

// 1087 (19/12/2026, Lucas : « un réel duel », « que tu puisses choisir par rapport aux stats les bons duels », puis
// l'EuroLeague « et le reste des matchs ») — LE DUEL DE LA SOIRÉE, LANCÉ PAR LE WORKER (Lucas veut le worker comme
// déclencheur, pas le cron de GitHub). Appelée par le cron de la minute ; ne fait quelque chose qu'aux minutes :01 et :31
// (heure de Paris) dans deux créneaux :
//   - nba    : de 8 h 31 à 11 h 31 (après la nuit NBA) ; soirée = le jour de Paris ; matchs NBA (site/algo/nba.json)
//              dont le début + 12 h tombe ce jour-là ;
//   - europe : de 23 h 31 à 1 h 31 (les matchs d'EuroLeague et d'EuroCup sont finis) ; soirée = le jour de Paris 6 h
//              plus tôt ; matchs E et U (site/algo/basket.json) qui commencent ce jour-là.
// Le workflow basket_duel.yml part (auto: nba | europe, soiree) dès que TOUS les matchs de la soirée sont terminés, ou au
// dernier créneau s'il y en a au moins un ; sinon on réessaie 30 minutes plus tard. UNE SEULE FOIS PAR SOIRÉE ET PAR
// COMPÉTITION : l'état est au coffre (prive/duel_auto.json), écrit seulement si GitHub accepte (204). Le choix du duel,
// le rendu et l'envoi sur le Telegram privé sont faits par le workflow (basket/choix_duel.py, basket/video_duel.py).
export const DUEL_AUTO = 'prive/duel_auto.json';
export const DUEL_AUTO_CRENEAUX = { nba: [8 * 60 + 31, 11 * 60 + 31], europe: [23 * 60 + 31, 1 * 60 + 31] };
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
export function zoneDuelAuto(maintenant) {
  const d = new Date(maintenant);
  const mn = d.getUTCMinutes();
  if (mn !== 1 && mn !== 31) return null;
  const hm = (Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false })) % 24) * 60 + mn;
  const [n0, n1] = DUEL_AUTO_CRENEAUX.nba, [e0, e1] = DUEL_AUTO_CRENEAUX.europe;
  if (hm >= n0 && hm <= n1) return { zone: 'nba', dernier: hm === n1, soiree: jourParis(maintenant) };
  if (hm >= e0 || hm <= e1) return { zone: 'europe', dernier: hm === e1, soiree: jourParis(maintenant - 6 * 3600 * 1000) };
  return null;
}
export function matchsSoireeDuel(doc, zone, soiree) {
  const comps = zone === 'nba' ? ['N'] : ['E', 'U'];
  return ((doc && doc.matchs) || []).filter((m) => {
    if (!m || !comps.includes(m.comp)) return false;
    const t = Date.parse(m.debut || '');
    if (!Number.isFinite(t)) return false;
    return jourParis(t + (zone === 'nba' ? 12 * 3600 * 1000 : 0)) === soiree;
  });
}
export async function videoDuelAuto(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const z = zoneDuelAuto(maintenant);
  if (!z) return 'hors_creneau';
  let e = {};
  try { const o = await env.COFFRE.get(DUEL_AUTO); e = (o ? JSON.parse(await o.text()) : {}) || {}; } catch (x) { e = {}; }
  if (e[z.zone] && e[z.zone].soiree === z.soiree) return 'deja';
  let doc = null;
  try { const o = await env.COFFRE.get(z.zone === 'nba' ? 'site/algo/nba.json' : 'site/algo/basket.json'); doc = o ? JSON.parse(await o.text()) : null; } catch (x) { doc = null; }
  const M = matchsSoireeDuel(doc, z.zone, z.soiree);
  if (!M.length) return 'pas_de_match';
  const finis = M.filter((m) => m.statut === 'termine').length;
  if (!finis) return 'pas_fini';
  if (finis < M.length && !z.dernier) return 'attente';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_duel.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { match: '', joueur1: '', joueur2: '', auto: z.zone, soiree: z.soiree } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[z.zone] = { soiree: z.soiree, t: maintenant };
  await env.COFFRE.put(DUEL_AUTO, JSON.stringify(e));
  return 'lancee';
}

// 1103 (21/12/2026, Lucas : « Il faut que ça se fasse automatiquement mais ça peut s'arrêter du jour au lendemain » ;
// les déclenchements passent par le worker plutôt que par GitHub) — L'ÉTUDE PAYANTE MISE À JOUR CHAQUE SEMAINE : le
// lundi (jour de Paris), de 4 h 41 à 6 h 41, aux minutes qui finissent par 1 (4 h 41, 4 h 51…, un nouvel essai toutes
// les 10 minutes si GitHub refuse), le worker lance etude_kalshi_complete.yml (source les_deux, auto true). UNE SEULE
// FOIS PAR SEMAINE, JAMAIS DEUX : le marqueur au coffre (prive/etudes/auto_hebdo.json, clé = la date du lundi) n'est
// écrit que si GitHub accepte (204) ; s'il porte déjà ce lundi, rien ne part. Le garde-fou des sources arrêtées (édition
// précédente gardée, « Données arrêtées au … ») et le court résumé Telegram sont faits par le workflow et le script.
export const ETUDE_AUTO = 'prive/etudes/auto_hebdo.json';
export const ETUDE_AUTO_CRENEAU = [4 * 60 + 41, 6 * 60 + 41];
export function creneauEtudeAuto(maintenant) {
  const d = new Date(maintenant), mn = d.getUTCMinutes();
  if (mn % 10 !== 1) return null;
  if (d.toLocaleDateString('en-GB', { timeZone: 'Europe/Paris', weekday: 'short' }) !== 'Mon') return null;
  const hm = (Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false })) % 24) * 60 + mn;
  if (hm < ETUDE_AUTO_CRENEAU[0] || hm > ETUDE_AUTO_CRENEAU[1]) return null;
  return { semaine: jourParis(maintenant) };
}
export async function etudeAutoHebdo(env, maintenant = Date.now()) {
  const z = creneauEtudeAuto(maintenant);
  if (!z) return 'hors_creneau';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  let e = {};
  try { const o = await env.COFFRE.get(ETUDE_AUTO); e = (o ? JSON.parse(await o.text()) : {}) || {}; } catch (x) { e = {}; }
  if (e.semaine === z.semaine) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/etude_kalshi_complete.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { source: 'les_deux', auto: 'true' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  await env.COFFRE.put(ETUDE_AUTO, JSON.stringify({ semaine: z.semaine, t: maintenant, precedente: e.semaine || null }));
  return 'lancee';
}

// 10/12/2026 (paquet 842, Lucas : « on peut demander à Cloudflare de déclencher, car GitHub n'est pas fiable ») — LES
// PASSAGES NBA DU SOIR lancés par le worker : à :05 et :35, de 22 h à 3 h UTC (23 h → 4 h 35 à Paris), le worker
// lance basket_nba_collecte.yml (collecte, rapport des blessures, % recalculés) avec le jeton GH_TOKEN. Le % publié,
// le dernier avant le début de chaque match, voit ainsi le dernier rapport paru. Hors saison (juillet → septembre) :
// rien. Un refus de GitHub n'est pas rattrapé : le passage suivant est 30 minutes plus tard.
export const NBA_SOIR_HEURES = [22, 23, 0, 1, 2, 3], NBA_SOIR_MINUTES = [5, 35];
export async function nbaSoir(env, maintenant = Date.now()) {
  const d = new Date(maintenant), mois = d.getUTCMonth() + 1;
  if (mois >= 7 && mois <= 9) return 'hors_saison';
  if (!NBA_SOIR_HEURES.includes(d.getUTCHours()) || !NBA_SOIR_MINUTES.includes(d.getUTCMinutes())) return 'hors_heure';
  if (!env.GH_TOKEN) return 'sans_jeton';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_nba_collecte.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'normal' } }),
  });
  return r.status === 204 ? 'lance' : 'refus_' + r.status;
}

// 12/12/2026 (paquet 894, Lucas : « un joueur incertain, mais on sait qu'il va jouer » → « fais 1 ») — UN PASSAGE NBA
// JUSTE AVANT CHAQUE MATCH, en plus des passages fixes de :05 et :35 : pour chaque heure de début à venir (coffre privé
// prive/nba/debuts.json, écrit par previsions_nba.py à chaque passage), le worker lance basket_nba_collecte.yml entre
// AVANT_MATCH_MIN et AVANT_MATCH_MAX minutes avant le début (le temps que le passage finisse), UNE fois par heure de
// début (état : prive/nba/avant_match.json, gardé 2 jours). Le % publié, le dernier écrit avant le début, voit ainsi
// le dernier rapport des blessures paru. Pas à une minute d'un passage fixe (il ferait doublon : la minute suivante
// est encore dans la fenêtre). Hors saison (juillet → septembre) : rien. Un refus de GitHub n'est pas noté : la minute
// suivante réessaie, tant qu'on est dans la fenêtre.
export const NBA_DEBUTS = 'prive/nba/debuts.json', NBA_AVANT = 'prive/nba/avant_match.json';
export const AVANT_MATCH_MIN = 10, AVANT_MATCH_MAX = 16;
let DEBUTS_MEMO = null;                     // { t, debuts } : relu au plus toutes les 5 minutes
export const viderDebutsMemo = () => { DEBUTS_MEMO = null; };   // tests
export async function nbaAvantMatch(env, maintenant = Date.now()) {
  const d = new Date(maintenant), mois = d.getUTCMonth() + 1;
  if (mois >= 7 && mois <= 9) return 'hors_saison';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  if (NBA_SOIR_HEURES.includes(d.getUTCHours()) && NBA_SOIR_MINUTES.includes(d.getUTCMinutes())) return 'passage_fixe';
  if (!DEBUTS_MEMO || maintenant - DEBUTS_MEMO.t > 5 * 60e3) {
    let L = [];
    try { const o = await env.COFFRE.get(NBA_DEBUTS); L = o ? (JSON.parse(await o.text()).debuts || []) : []; } catch (x) { L = []; }
    DEBUTS_MEMO = { t: maintenant, debuts: L };
  }
  const proche = DEBUTS_MEMO.debuts.find((x) => {
    const m = (Date.parse(x) - maintenant) / 60e3;
    return m >= AVANT_MATCH_MIN && m < AVANT_MATCH_MAX;
  });
  if (!proche) return 'rien';
  let e = {};
  try { const o = await env.COFFRE.get(NBA_AVANT); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[proche]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_nba_collecte.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'normal' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[proche] = new Date(maintenant).toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k) < maintenant - 2 * 86400e3) delete e[k];
  await env.COFFRE.put(NBA_AVANT, JSON.stringify(e));
  return 'lance';
}

// 1081 (18/12/2026, Lucas : « on ne peut pas se fier à GitHub. Il faut passer par le worker. ») — LES ABSENTS NBA
// PRIS EN COMPTE PAR LE WORKER LUI-MÊME. Le soir du 18/12, à 22 h 49 (Paris), une fiche NBA affichait encore le % sans
// un absent annoncé depuis des heures : les passages GitHub (basket_nba_collecte.yml) étaient en retard. Désormais :
//   - SOURCE : la liste des blessures de la ligue chez ESPN (même famille que la collecte, site.api.espn.com, publique,
//     sans clé), UNE lecture par passage pour toute la ligue, gardée 2 minutes au cache du réseau. Secours : le
//     résumé ESPN de chaque match du soir (champ « injuries », celui que lit déjà basket/nba/collecte_nba.py), au plus
//     NBA_ABS_RESUMES matchs. Le PDF officiel reste lu par GitHub (vérité complète) : le lire en JavaScript sans
//     bibliothèque n'est pas fiable (texte mot par mot, polices encodées) et aucun PDF d'essai n'est disponible.
//     Statuts : Out, Doubtful et Suspension = absent (comme le site) ; Questionable et Day-To-Day = incertain (gardé,
//     compté pour moitié comme aujourd'hui) ; un Day-To-Day dont le commentaire ESPN du jour du match dit « ruled out » /
//     « will not play » → absent, « doubtful » → absent, « probable » → rien (seulement si le commentaire est daté du jour
//     du match à New York) ; Probable, Available → rien.
//   - CALCUL : recalerNBA, à partir des entrées que previsions_nba.py écrit à chaque passage au coffre privé
//     (prive/nba/absents_entrees.json) : même formule que Python (modèle « vivant + absences » + correction 914 par les
//     joueurs présents ; absence d'un des 8 joueurs de la rotation qui jouent le plus : rejouée par GitHub). Sans
//     entrées pour un match : rien (on garde le % de GitHub). Un absent déjà retiré par GitHub reste retiré (un retour
//     attend le passage GitHub suivant).
//   - HORAIRES : toutes les 10 minutes (minute 2, 12, 22…) dès 17 h UTC (12 h à New York) et jusqu'au dernier coup
//     d'envoi du soir (un match plus tôt : dès 3 h avant son début), plus chaque minute des 6 dernières minutes avant un
//     début tant que son % n'est pas figé.
//   - SURCOUCHE : site/algo/nba_absents.json (Plus), nba_absents_compte.json (compte confirmé : le % seulement pour un
//     match verrouillé), nba_absents_libre.json (seulement les matchs ouverts de nba_libre.json, ou commencés), servis
//     sous /nba_absents.json selon l'accès, comme /nba.json (absentsNBA1081). L'appli (algo/basket.html) l'applique si elle
//     a été calculée sur le même document (doc = genere_le de nba.json).
//   - % FIGÉ : au premier passage à 6 minutes ou moins du début, le worker fige le % recalé (« fige » : {p, le}) — la
//     PREMIÈRE version figée dans cette fenêtre fait foi, elle n'est jamais réécrite ; si la lecture échoue alors, le
//     dernier % recalé de moins de 45 minutes ; sinon rien (le dernier % de GitHub fait foi, comme avant). GitHub
//     (previsions_nba.suivre) recopie ce % figé dans le bilan public ; les bilans déjà notés ne bougent pas.
//   - ALERTE : un soir de matchs, si aucune source n'a pu être lue de 17 h UTC à 23 h (Paris), un message sur le
//     Telegram privé, une fois par soir.
// Les passages GitHub du soir (nbaSoir, nbaAvantMatch, tâches planifiées) restent : collecte, PDF officiel, radar.
export const NBA_ENTREES = 'prive/nba/absents_entrees.json', NBA_ABS_ETAT = 'prive/nba/absents_etat.json';
export const NBA_ABS = { plus: 'site/algo/nba_absents.json', compte: 'site/algo/nba_absents_compte.json', libre: 'site/algo/nba_absents_libre.json' };
export const NBA_ABS_PAS = 10, NBA_ABS_MINUTE = 2, NBA_ABS_DEBUT_UTC = 17, NBA_ABS_FIGE_MIN = 6, NBA_ABS_RESUMES = 8, NBA_ABS_ALERTE_PARIS = 23;
export const NBA_ABS_SOIR_H = 15, NBA_ABS_AVANT_H = 3, NBA_ABS_GARDE_FIGE_J = 3, NBA_ABS_REPRISE_MIN = 45, NBA_ABS_ENTREES_H = 36;
export const NBA_ABS_PLAFOND = 200 / 48;           // modele_nba._absences : au plus 200 minutes perdues par équipe
export const NBA_ABS_BOUGE = 5;                    // « Edwards absent : 57 % → 49 % » dès 5 points d'écart
const r1_1081 = x => Math.floor(x * 10 + 0.5) / 10;   // arrondi au dixième (le miroir Python, _rond1, fait pareil)

// statut ESPN (+ commentaire du jour du match) → 'Out' | 'Doubtful' | 'Questionable' | null
export function statutESPN1081(x, jourMatch) {
  const o = objNBA(x), t = String(objNBA(o.type).name || '').toUpperCase(), s = String(o.status || objNBA(o.type).description || '').toLowerCase().trim();
  let st = null;
  if (/^out\b/.test(s) || t === 'INJURY_STATUS_OUT') st = 'Out';
  else if (s.startsWith('susp') || t.includes('SUSPENSION')) st = 'Out';
  else if (s.startsWith('doubt') || t.includes('DOUBTFUL')) st = 'Doubtful';
  else if (s.startsWith('quest') || s.startsWith('day') || s.includes('game-time') || t.includes('QUESTIONABLE') || t.includes('DAYTODAY')) st = 'Questionable';
  if (st === 'Questionable' && jourMatch) {
    const d = Date.parse(o.date || ''), c = String(o.shortComment || o.longComment || '').toLowerCase();
    if (Number.isFinite(d) && new Date(d).toLocaleDateString('sv-SE', { timeZone: 'America/New_York' }) === jourMatch) {
      if (/\bruled out\b|\bwill not play\b|\bwon't play\b|\bwill miss\b/.test(c) || /\bdoubtful\b/.test(c)) st = /\bdoubtful\b/.test(c) ? 'Doubtful' : 'Out';
      else if (/\bprobable\b/.test(c)) st = null;
    }
  }
  return st;
}
// identifiant ESPN d'un joueur : athlete.id, sinon l'uid (« …~a:4594268 »), sinon le lien de sa page (« /id/4594268/ »)
export function idESPN1081(a) {
  const o = objNBA(a);
  if (o.id != null && /^\d+$/.test(String(o.id))) return String(o.id);
  const u = /a:(\d+)/.exec(String(o.uid || ''));
  if (u) return u[1];
  for (const l of lstNBA(o.links)) { const m = /\/id\/(\d+)/.exec(String(objNBA(l).href || '')); if (m) return m[1]; }
  return null;
}
// réponse ESPN (liste de la ligue ou résumé d'un match : même forme [{team, injuries: [{athlete, status, …}]}]) →
// {pid: {nom, brut (l'objet ESPN)}} ; null si la forme est illisible
export function lireBlessuresESPN1081(j) {
  const L = lstNBA(objNBA(j).injuries);
  if (!Array.isArray(objNBA(j).injuries)) return null;
  const out = {};
  for (const g of L) for (const x of lstNBA(objNBA(g).injuries)) {
    const a = objNBA(objNBA(x).athlete), id = idESPN1081(a);
    if (id) out[id] = { nom: String(a.displayName || a.fullName || ''), brut: x };
  }
  return out;
}

// LE CALCUL (miroir : basket/nba/previsions_nba.py, recaler_1081) — e : entrées d'un match ; absents, incertains :
// identifiants ESPN → {p : % domicile recalé, p0 : % sans aucun absent (mêmes incertains)} ; null sans entrées
function naif1081(J, c, sans, kp, km, rot) {
  let P = 0, Mi = 0;
  for (const [pid, x] of Object.entries(J)) {
    if (x.c !== c || sans.has(pid) || (rot && !x.rot) || x[km] == null) continue;
    P += x[kp]; Mi += x[km];
  }
  return Mi >= 100 ? P * 240 / Mi : null;
}
function pointsCamp1081(J, c, A, base) {
  if (!base) return naif1081(J, c, A, 'pts0', 'mn0', false);
  const b0 = naif1081(J, c, new Set(), 'pts', 'mn', true);
  if (b0 == null) return null;
  const S = Object.keys(J).filter(pid => J[pid].c === c && A.has(pid) && J[pid].rot && J[pid].mn != null).sort();
  if (!S.length) return b0;
  const R = [];
  for (const pid of Object.keys(J).sort()) {
    const x = J[pid];
    if (x.c !== c || !x.rot || x.eq == null) continue;
    const n = naif1081(J, c, new Set([pid]), 'pts', 'mn', true);
    if (n != null && Math.abs(n - b0) > 1e-9) R.push(Math.min(2, Math.max(0, (x.eq - b0) / (n - b0))));
  }
  R.sort((a, b) => a - b);
  const k = !R.length ? 1 : R.length % 2 ? R[(R.length - 1) / 2] : (R[R.length / 2 - 1] + R[R.length / 2]) / 2;
  let v = b0, ex = 0, na = 0;
  for (const pid of S) {
    const x = J[pid], n = naif1081(J, c, new Set([pid]), 'pts', 'mn', true);
    if (n == null) return null;
    const d = x.eq != null ? x.eq - b0 : k * (n - b0);
    v += d; ex += d; na += n - b0;
  }
  if (S.length > 1 && Math.abs(na) > 1e-9) {     // plusieurs absents : la forme de l'écart direct, à l'échelle des écarts rejoués
    const nS = naif1081(J, c, new Set(S), 'pts', 'mn', true);
    if (nS == null) return null;
    return b0 + (ex / na) * (nS - b0);
  }
  return v;
}
export function recalerNBA(e, absents, incertains, raccourci = true) {
  if (!e || typeof e !== 'object' || typeof e.mu0 !== 'number' || typeof e.pente !== 'number' || !Array.isArray(e.beta)) return null;
  const J = objNBA(e.joueurs), A = new Set([...lstNBA(absents), ...lstNBA(e.absents)].map(String));
  const Q = new Set(lstNBA(incertains).map(String).filter(x => !A.has(x)));
  const un = (A_, Q_, base) => {
    const pertes = { dom: [0, 0, 0], ext: [0, 0, 0] };
    for (const [pid, x] of Object.entries(J)) {
      const w = A_.has(pid) ? 1 : Q_.has(pid) ? 0.5 : 0;
      if (w && Array.isArray(x.a) && pertes[x.c]) for (let k = 0; k < 3; k++) pertes[x.c][k] += w * x.a[k];
    }
    for (const c of ['dom', 'ext']) pertes[c][0] = Math.min(pertes[c][0], NBA_ABS_PLAFOND);
    let mu = e.mu0;
    for (let k = 0; k < 3; k++) mu += (e.beta[k] || 0) * (pertes.ext[k] - pertes.dom[k]);
    // 1251 : le décalage « victoires réelles − attendues » (basket/nba/etude_residu_nba.py), 0 sans verdict retenu
    const d1251 = typeof e.r1251 === 'number' && Number.isFinite(e.r1251) ? e.r1251 : 0;
    const dec1251 = x => {
      if (!d1251) return x;
      const q_ = Math.min(Math.max(x / 100, 1e-6), 1 - 1e-6);
      return r1_1081(100 / (1 + Math.exp(-(Math.log(q_ / (1 - q_)) + d1251))));
    };
    const p = r1_1081(100 / (1 + Math.exp(-e.pente * mu))), ecart = r1_1081(mu), b = e.b914;
    if (b == null) return dec1251(p);
    const pd = pointsCamp1081(J, 'dom', A_, base), pe = pointsCamp1081(J, 'ext', A_, base);
    if (pd == null || pe == null) return dec1251(p);
    const q = Math.min(Math.max(p / 100, 1e-6), 1 - 1e-6);
    return dec1251(r1_1081(100 / (1 + Math.exp(-(Math.log(q / (1 - q)) + b * ((pd - pe) - ecart) / 10)))));
  };
  const memes = (X, L) => X.size === L.length && L.every(x => X.has(x));
  const QG = lstNBA(e.incertains).map(String).filter(x => !A.has(x));
  const p = raccourci && e.avec_absences && typeof e.p === 'number' && memes(A, [...new Set(lstNBA(e.absents).map(String))]) && memes(Q, [...new Set(QG)])
    ? e.p : un(A, Q, true);
  return { p, p0: un(new Set(), Q, false) };
}

// la ligne « Edwards absent : 57 % → 49 % » : les absents de la rotation (qui jouent), du plus de minutes au moins
export function bougeNBA1081(e, A, p, p0) {
  if (p == null || p0 == null || Math.abs(p - p0) < NBA_ABS_BOUGE) return null;
  const J = objNBA(e.joueurs);
  const L = [...A].filter(pid => J[pid] && (J[pid].mn0 != null || J[pid].mn != null))
    .sort((a, b) => (J[b].mn0 || J[b].mn || 0) - (J[a].mn0 || J[a].mn || 0));
  if (!L.length) return null;
  const camps = new Set(L.map(pid => J[pid].c)), c = camps.size === 1 ? [...camps][0] : null;
  return { noms: L.map(pid => J[pid].nom || '').filter(Boolean), camp: c,
    avant: c === 'ext' ? r1_1081(100 - p0) : p0, apres: c === 'ext' ? r1_1081(100 - p) : p };
}

// matchs du soir à suivre : pas commencés, dans la soirée ouverte à 17 h UTC (ou à moins de 3 h du début)
export function matchsSoir1081(entrees, maintenant) {
  const d = new Date(maintenant), h17 = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), NBA_ABS_DEBUT_UTC) - (d.getUTCHours() < NBA_ABS_DEBUT_UTC ? 86400e3 : 0);
  return Object.entries(objNBA(objNBA(entrees).matchs)).filter(([, e]) => {
    const t = Date.parse(objNBA(e).debut || '');
    return Number.isFinite(t) && t > maintenant && (t - h17 <= NBA_ABS_SOIR_H * 3600e3 || t - maintenant <= NBA_ABS_AVANT_H * 3600e3);
  });
}
const soir1081 = maintenant => { const d = new Date(maintenant); const h17 = d.getUTCHours() < NBA_ABS_DEBUT_UTC ? maintenant - 86400e3 : maintenant; return new Date(h17).toISOString().slice(0, 10); };
const lireJSON1081 = async (env, cle) => { try { const o = await env.COFFRE.get(cle); return o ? JSON.parse(await o.text()) : null; } catch (x) { return null; } };
let ENTREES_1081 = null;                          // { t, doc } : relu au plus toutes les 5 minutes
export const viderEntrees1081 = () => { ENTREES_1081 = null; };   // tests

// une lecture des blessures : la ligue d'abord, sinon les résumés des matchs du soir → {source, blessures} ou null
export async function lireBlessuresNBA1081(cibles) {
  const tete = { Accept: 'application/json', 'User-Agent': 'Mozilla/5.0 (GameSetAlgo absents NBA ; lecture seule)' };
  try {
    const r = await fetch(`${ESPN_NBA}/injuries`, { headers: tete, cf: { cacheTtl: 120, cacheEverything: true }, signal: AbortSignal.timeout(8000) });
    if (r && r.ok) { const b = lireBlessuresESPN1081(JSON.parse((await r.text()) || 'null')); if (b) return { source: 'ligue', blessures: b }; }
  } catch (x) { /* secours ci-dessous */ }
  const out = {};
  let lus = 0;
  await Promise.all(cibles.slice(0, NBA_ABS_RESUMES).map(async ([id]) => {
    try {
      const r = await fetch(`${ESPN_NBA}/summary?event=${String(id).split('_')[1]}`, { headers: tete, cf: { cacheTtl: 120, cacheEverything: true }, signal: AbortSignal.timeout(8000) });
      if (!r || !r.ok) return;
      const b = lireBlessuresESPN1081(JSON.parse((await r.text()) || 'null'));
      if (b) { Object.assign(out, b); lus++; }
    } catch (x) { /* ce match : rien */ }
  }));
  return lus ? { source: 'resumes', blessures: out } : null;
}

// /nba_absents.json : la surcouche selon l'accès, comme /nba.json (reserve) — Plus ou administrateur : complète ; compte
// gratuit confirmé : le % recalé seulement pour un match verrouillé ; sans accès : seulement les matchs ouverts (ou commencés)
export const NBA_ABS_ROUTE = '/nba_absents.json';
export async function absentsNBA1081(req, env) {
  const plus = (await accesPlus(req, env)) || (await accesAdmin(req, env));
  let compte = false;
  if (!plus) { const u = await utilisateur(req, env); compte = !!(u && u.verifie); }
  const h = { ...SECURITE, 'Content-Type': TYPES.json, 'Cache-Control': 'private, no-store', Vary: 'Cookie', 'X-Acces': plus ? 'plus' : compte ? 'compte' : 'libre' };
  const o = await depuisR2(env, plus ? NBA_ABS.plus : compte ? NBA_ABS.compte : NBA_ABS.libre);
  if (!o) return new Response('{}', { status: 404, headers: h });
  return new Response(req.method === 'HEAD' ? null : o.body, { headers: h });
}
// le passage (cron « chaque minute ») → 'hors_saison' | 'sans_entrees' | 'rien' | 'lu' | 'echec'
export async function nbaAbsents(env, maintenant = Date.now()) {
  const d = new Date(maintenant), mois = d.getUTCMonth() + 1;
  if (mois >= 7 && mois <= 9) return 'hors_saison';
  if (!env.COFFRE) return 'sans_coffre';
  if (!ENTREES_1081 || maintenant - ENTREES_1081.t > 5 * 60e3) ENTREES_1081 = { t: maintenant, doc: await lireJSON1081(env, NBA_ENTREES) };
  const E = ENTREES_1081.doc;
  if (!E || !E.matchs || !(Date.parse(E.genere_le || '') > maintenant - NBA_ABS_ENTREES_H * 3600e3)) return 'sans_entrees';
  const cibles = matchsSoir1081(E, maintenant);
  if (!cibles.length) return 'rien';
  const pas = d.getUTCMinutes() % NBA_ABS_PAS === NBA_ABS_MINUTE;
  let ancien = null;
  const proches = cibles.filter(([, e]) => Date.parse(e.debut) - maintenant <= NBA_ABS_FIGE_MIN * 60e3);
  if (!pas) {
    if (!proches.length) return 'rien';
    ancien = await lireJSON1081(env, NBA_ABS.plus);
    if (proches.every(([id]) => objNBA(objNBA(objNBA(ancien).matchs)[id]).fige)) return 'rien';
  }
  if (!ancien) ancien = await lireJSON1081(env, NBA_ABS.plus);
  const soir = soir1081(maintenant);
  const etat = (await lireJSON1081(env, NBA_ABS_ETAT)) || {};
  let etatChange = false;
  const hParis = Number(d.toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false })) % 24;
  if (hParis >= NBA_ABS_ALERTE_PARIS && hParis < 24 && etat.ok_soir !== soir && etat.alerte_soir !== soir) {
    etat.alerte_soir = soir; etatChange = true;
    try { await telegramSite(env, `🏀 Game Set Algo · NBA : le worker n'a pu lire aucune source des blessures ce soir (ESPN). Les chiffres NBA restent ceux de GitHub (passages du soir et rapport officiel).`); } catch (x) { /* rien */ }
  }
  const lu = await lireBlessuresNBA1081(cibles);
  if (lu) { etat.ok_soir = soir; etat.ok_le = new Date(maintenant).toISOString(); etat.source = lu.source; etatChange = true; }
  const iso = new Date(maintenant).toISOString();
  const M = {};
  // les % figés déjà là (jamais réécrits), gardés 3 jours
  for (const [id, x] of Object.entries(objNBA(objNBA(ancien).matchs))) {
    const t = Date.parse(objNBA(x).debut || '');
    if (Number.isFinite(t) && t <= maintenant && t > maintenant - NBA_ABS_GARDE_FIGE_J * 86400e3 && objNBA(x).fige) M[id] = { debut: x.debut, fige: x.fige };
  }
  for (const [id, e] of cibles) {
    const avant = objNBA(objNBA(objNBA(ancien).matchs)[id]);
    let x = null;
    if (lu) {
      const jour = new Date(Date.parse(e.debut)).toLocaleDateString('sv-SE', { timeZone: 'America/New_York' });
      const J = objNBA(e.joueurs), A = [], Q = [], liste = { absents: { dom: [], ext: [] }, incertains: { dom: [], ext: [] } };
      for (const [pid, b] of Object.entries(lu.blessures)) {
        if (!J[pid]) continue;                       // pas un joueur de ce match (ou sans rien à compter)
        const st = statutESPN1081(b.brut, jour);
        if (!st) continue;
        (st === 'Questionable' ? Q : A).push(pid);
        liste[st === 'Questionable' ? 'incertains' : 'absents'][J[pid].c].push(['N:' + pid, b.nom || J[pid].nom || '', st]);
      }
      const r = recalerNBA(e, A, Q);
      if (r && r.p != null) {
        const Afin = new Set([...A, ...lstNBA(e.absents).map(String)]);
        x = { debut: e.debut, p: r.p, p0: r.p0, base: e.p, lu: iso, source: lu.source, n_abs: Afin.size, ...liste };
        const bg = bougeNBA1081(e, Afin, r.p, r.p0);
        if (bg) x.bouge = bg;
      }
    } else if (avant.p != null && Date.parse(avant.lu || '') > maintenant - NBA_ABS_REPRISE_MIN * 60e3) {
      x = { ...avant };                               // lecture ratée : le dernier % recalé, s'il est récent
    }
    if (x && avant.fige) x.fige = avant.fige;         // la première version figée fait foi
    else if (x && Date.parse(e.debut) - maintenant <= NBA_ABS_FIGE_MIN * 60e3) x.fige = { p: x.p, le: iso };
    if (x) M[id] = x;
    else if (avant.fige) M[id] = { debut: e.debut, fige: avant.fige };
  }
  const plus = { paquet: 1081, maj: iso, doc: E.doc || null, matchs: M };
  await env.COFFRE.put(NBA_ABS.plus, JSON.stringify(plus));
  // versions sans accès Plus : la règle de nba_libre.json (match ouvert = % présent et non verrouillé), jamais plus
  const libre = await lireJSON1081(env, 'site/algo/nba_libre.json');
  const ouverts = new Set(lstNBA(objNBA(libre).matchs).filter(m => m && m.p_dom != null && !m.verrou).map(m => m.id));
  const Ml = {}, Mc = {};
  for (const [id, x] of Object.entries(M)) {
    const commence = Date.parse(x.debut || '') <= maintenant;
    if (ouverts.has(id) || commence) { Ml[id] = commence ? { debut: x.debut, ...(x.fige ? { fige: x.fige } : {}) } : x; Mc[id] = Ml[id]; }
    else Mc[id] = { debut: x.debut, ...(x.p != null ? { p: x.p, base: x.base, lu: x.lu } : {}), ...(x.fige ? { fige: x.fige } : {}) };
  }
  await env.COFFRE.put(NBA_ABS.compte, JSON.stringify({ ...plus, matchs: Mc }));
  await env.COFFRE.put(NBA_ABS.libre, JSON.stringify({ ...plus, matchs: Ml }));
  if (etatChange) await env.COFFRE.put(NBA_ABS_ETAT, JSON.stringify(etat));
  return lu ? 'lu' : 'echec';
}

// 12/12/2026 (paquet 899, Lucas : « Pourquoi pas pour la collecte ») : COTES DE CLÔTURE DU BASKET, collecte privée.
// scripts/cotes_basket.py (mode programme) écrit au coffre les heures de début des 48 prochaines heures
// (prive/basket/cotes/debuts.json) ; 10 à 16 minutes avant chacune, le worker lance basket_cotes.yml (mode avant), UNE
// fois par heure de début (état : prive/basket/cotes/avant.json, 2 jours). Sans fichier (sonde pas faite), rien.
export const COTES_DEBUTS = 'prive/basket/cotes/debuts.json', COTES_AVANT = 'prive/basket/cotes/avant.json';
let COTES_MEMO = null;
export function viderCotesMemo() { COTES_MEMO = null; }
export async function basketCotesAvant(env, maintenant = Date.now()) {
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  if (!COTES_MEMO || maintenant - COTES_MEMO.t > 5 * 60e3) {
    let L = [];
    try { const o = await env.COFFRE.get(COTES_DEBUTS); L = o ? (JSON.parse(await o.text()).debuts || []) : []; } catch (x) { L = []; }
    COTES_MEMO = { t: maintenant, debuts: L };
  }
  const proche = COTES_MEMO.debuts.find((x) => {
    const m = (Date.parse(x) - maintenant) / 60e3;
    return m >= AVANT_MATCH_MIN && m < AVANT_MATCH_MAX;
  });
  if (!proche) return 'rien';
  let e = {};
  try { const o = await env.COFFRE.get(COTES_AVANT); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[proche]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_cotes.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'avant' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[proche] = new Date(maintenant).toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k) < maintenant - 2 * 86400e3) delete e[k];
  await env.COFFRE.put(COTES_AVANT, JSON.stringify(e));
  return 'lance';
}

// 17/12/2026 (paquet 1054, la course des vraies lignes joueurs NBA prévue à 22 h 07 UTC est partie à 02 h 16 : les
// tâches planifiées de GitHub prennent parfois des heures de retard, et à 02 h tous les matchs avaient commencé, donc
// 0 ligne relevée). Le worker lance lui-même basket_cotes.yml (mode lignes_nba) à 15 h 45 et 21 h 45 UTC, une fois par
// créneau et par jour (état : prive/basket/cotes/lignes_lance.json, 3 jours), avant le radar des repères (22 h 35).
// Les tâches planifiées du workflow restent en secours : un match déjà relevé ne coûte plus aucune requête.
export const LIGNES_NBA_UTC = [15, 21], LIGNES_NBA_MIN = 45, COTES_LIGNES = 'prive/basket/cotes/lignes_lance.json';
export async function basketLignesNBA(env, maintenant = Date.now()) {
  const d = new Date(maintenant), h = d.getUTCHours();
  if (!LIGNES_NBA_UTC.includes(h) || d.getUTCMinutes() < LIGNES_NBA_MIN) return 'rien';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const cle = d.toISOString().slice(0, 13);
  let e = {};
  try { const o = await env.COFFRE.get(COTES_LIGNES); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[cle]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_cotes.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'lignes_nba' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[cle] = d.toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k + ':00:00Z') < maintenant - 3 * 86400e3) delete e[k];
  await env.COFFRE.put(COTES_LIGNES, JSON.stringify(e));
  return 'lance';
}

// 17/12/2026 (paquet 1055, Lucas : « oui, fais pareil » pour les courbes du basket) : chaque heure, à la 35e minute, si
// un match de basket commence dans plus de 20 minutes et moins de 4 heures (prive/basket/cotes/debuts.json), le worker
// lance basket_cotes.yml (mode proche : UNE requête, les matchs proches), une fois par heure (état :
// prive/basket/cotes/proche_lance.json, 2 jours). Le mode avant (10 à 16 minutes avant) prend la suite.
export const PROCHE_MIN = 35, PROCHE_H = 4, COTES_PROCHE = 'prive/basket/cotes/proche_lance.json';
export async function basketCotesProche(env, maintenant = Date.now()) {
  const d = new Date(maintenant);
  if (d.getUTCMinutes() !== PROCHE_MIN) return 'rien';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  let L = [];
  try { const o = await env.COFFRE.get(COTES_DEBUTS); L = o ? (JSON.parse(await o.text()).debuts || []) : []; } catch (x) { L = []; }
  const proche = L.some((x) => { const m = (Date.parse(x) - maintenant) / 60e3; return m > 20 && m <= PROCHE_H * 60; });
  if (!proche) return 'aucun_match';
  const cle = d.toISOString().slice(0, 13);
  let e = {};
  try { const o = await env.COFFRE.get(COTES_PROCHE); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[cle]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/basket_cotes.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'proche' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[cle] = d.toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k + ':00:00Z') < maintenant - 2 * 86400e3) delete e[k];
  await env.COFFRE.put(COTES_PROCHE, JSON.stringify(e));
  return 'lance';
}

// 1072 (18/12/2026, Lucas : « Ok revois le quota oddspapi » ; collecte foot acceptée au paquet 1061) : LE RELEVÉ
// D'AVANT-MATCH DU FOOT. foot/suivi_prix_foot.py (mode suivi, 4 fois par jour) écrit au coffre les coups d'envoi des 48 h
// des matchs dont la fiche chez le fournisseur est connue (prive/foot/cotes/debuts_op.json). Chaque heure, à la minute 50,
// si un coup d'envoi tombe dans 40 à 100 minutes, le worker lance foot_prix.yml (mode avant : UNE requête, tous les matchs
// proches), une fois par heure (état : prive/foot/cotes/avant_lance.json, 2 jours). Rien avant le 26/12/2026 (date du
// renouvellement du quota), rien sans fichier (sonde pas faite). Le quota commun (poste foot) est vérifié côté collecte.
export const FOOT_PRIX_DEBUTS = 'prive/foot/cotes/debuts_op.json', FOOT_PRIX_LANCE = 'prive/foot/cotes/avant_lance.json';
export const FOOT_PRIX_MIN = 50, FOOT_PRIX_FENETRE = [40, 100], FOOT_PRIX_DEPUIS = Date.parse('2026-12-26T00:00:00Z');
export async function footPrixAvant(env, maintenant = Date.now()) {
  const d = new Date(maintenant);
  if (d.getUTCMinutes() !== FOOT_PRIX_MIN) return 'rien';
  if (maintenant < FOOT_PRIX_DEPUIS) return 'inactif';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  let L = [];
  try { const o = await env.COFFRE.get(FOOT_PRIX_DEBUTS); L = o ? (JSON.parse(await o.text()).debuts || []) : []; } catch (x) { L = []; }
  const proche = L.some((x) => { const m = (Date.parse(x) - maintenant) / 60e3; return m > FOOT_PRIX_FENETRE[0] && m <= FOOT_PRIX_FENETRE[1]; });
  if (!proche) return 'aucun_match';
  const cle = d.toISOString().slice(0, 13);
  let e = {};
  try { const o = await env.COFFRE.get(FOOT_PRIX_LANCE); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[cle]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_prix.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'avant' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[cle] = d.toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k + ':00:00Z') < maintenant - 2 * 86400e3) delete e[k];
  await env.COFFRE.put(FOOT_PRIX_LANCE, JSON.stringify(e));
  return 'lance';
}

// 1105 (21/12/2026, Lucas : « Creuse ces pistes ») : LES COMPOSITIONS OFFICIELLES DU FOOT, LUES AVANT LE COUP D'ENVOI,
// pour l'archive sans fuite (foot/archive_donnees_match_foot.py). À chaque passage de foot_quotidien.yml, l'archive écrit au
// coffre les coups d'envoi des 36 h des matchs du site reliés à ESPN (prive/foot/archive/debuts.json). Toutes les 15 minutes
// (minutes 7, 22, 37 et 52), si un coup d'envoi tombe dans 45 à 60 minutes (la feuille officielle sort vers H−60) ou dans
// 15 à 30 minutes (second essai pour une feuille tardive), le worker lance foot_compos.yml (mode avant : les résumés ESPN
// publics et gratuits des seuls matchs proches sans composition officielle archivée, 1 s entre deux lectures), une fois
// par quart d'heure (état : prive/foot/archive/compos_lance.json, 2 jours). Rien sans fichier. Aucun cron GitHub.
export const FOOT_COMPOS_DEBUTS = 'prive/foot/archive/debuts.json', FOOT_COMPOS_LANCE = 'prive/foot/archive/compos_lance.json';
export const FOOT_COMPOS_MINUTE = 7, FOOT_COMPOS_FENETRES = [[45, 60], [15, 30]];
export async function footComposAvant(env, maintenant = Date.now()) {
  const d = new Date(maintenant);
  if (d.getUTCMinutes() % 15 !== FOOT_COMPOS_MINUTE) return 'rien';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  let L = [];
  try { const o = await env.COFFRE.get(FOOT_COMPOS_DEBUTS); L = o ? (JSON.parse(await o.text()).debuts || []) : []; } catch (x) { L = []; }
  const proche = (Array.isArray(L) ? L : []).some((x) => {
    const m = (Date.parse(x) - maintenant) / 60e3;
    return Number.isFinite(m) && FOOT_COMPOS_FENETRES.some(([a, b]) => m > a && m <= b);
  });
  if (!proche) return 'aucun_match';
  const cle = d.toISOString().slice(0, 16);
  let e = {};
  try { const o = await env.COFFRE.get(FOOT_COMPOS_LANCE); e = o ? JSON.parse(await o.text()) : {}; } catch (x) { e = {}; }
  if (e[cle]) return 'deja';
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_compos.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode: 'avant' } }),
  });
  if (r.status !== 204) return 'refus_' + r.status;
  e[cle] = d.toISOString();
  for (const k of Object.keys(e)) if (Date.parse(k + ':00Z') < maintenant - 2 * 86400e3) delete e[k];
  await env.COFFRE.put(FOOT_COMPOS_LANCE, JSON.stringify(e));
  return 'lance';
}

// 1106 (21/12/2026, Lucas : « oui active la sonde » — il veut que ça se lance tout seul, sans cliquer ; les déclenchements
// passent par le worker plutôt que par le cron de GitHub) — L'HISTORIQUE DES COMPOSITIONS DU FOOT EN AUTOMATIQUE
// (foot_rattrapage_compos.yml, paquet 1105). Appelée par le cron de la minute ; ne fait quelque chose qu'aux minutes en :x3
// (un nouvel essai toutes les 10 minutes si GitHub refuse). État du worker au coffre : prive/foot/archive/rattrapage_auto.json
// (écrit seulement quand GitHub accepte un lancement, ou quand un message Telegram est parti) ; avancement écrit par les
// scripts : prive/foot/archive/rattrapage_avancement.json (sections sonde, lot, etude : fin, compteurs, message).
//   1. SONDE : UNE SEULE FOIS, tout de suite (première minute en :x3 après le déploiement) — 25 requêtes ESPN publiques
//      au plus, lecture seule, ~1 minute, aucun fichier commun avec les autres workflows du foot : aucun risque à la lancer
//      en journée, et le premier lot peut ainsi partir dès la nuit suivante. Déjà faite à la main : pas relancée.
//   2. LOTS, seulement si la sonde a lu des compositions complètes (sonde.ok) : UN À LA FOIS (verrou « en cours », levé
//      par le compte rendu du lot ou au bout de 90 minutes — le workflow s'arrête à 75), départs de 21 h 03 à 5 h 13 UTC
//      (22 h → 6 h 13 à Paris l'hiver : après foot_prix 19 h 23 UTC, foot_quotidien 18 h 41 UTC et les derniers coups
//      d'envoi ; fini avant foot_prix 6 h 23 et foot_quotidien 6 h 41 UTC), 6 lots au plus par nuit, jusqu'à ce que le
//      lot dise « terminé » (plus rien à lister ni à lire depuis 2022-23). 3 lots de suite sans rien lu (ou sans compte
//      rendu) : arrêt, Lucas prévenu une fois.
//   3. ÉTUDE : une seule fois, au créneau suivant la fin du rattrapage.
//   TELEGRAM PRIVÉ (TELEGRAM_CHAT_ID), de 8 h à 22 h (Paris) seulement : le résultat de la sonde (une fois ; échec
//   compris), un message par jour au plus pendant le rattrapage (progression, couverture xG des 7 derniers jours), le
//   résultat de l'étude (ou « pas encore assez de données ») ; sonde ou étude sans compte rendu au bout de 3 h : prévenu
//   une fois. INTERRUPTEUR : variable FOOT_RATTRAPAGE_AUTO = "0" dans wrangler.toml (ou "arret": true dans l'état au
//   coffre) ; le lancement à la main du workflow reste possible.
export const RATTRAPAGE_AUTO = 'prive/foot/archive/rattrapage_auto.json';
export const RATTRAPAGE_AVANCEMENT = 'prive/foot/archive/rattrapage_avancement.json';
export const RATTRAPAGE_MINUTE = 3, RATTRAPAGE_LOTS_NUIT = 6, RATTRAPAGE_VIDES_MAX = 3;
export const RATTRAPAGE_FENETRE_LOTS = [21 * 60, 5 * 60 + 13];          // minutes UTC (passe minuit)
export const RATTRAPAGE_VERROU_MS = 90 * 60e3, RATTRAPAGE_ALERTE_MS = 3 * 3600e3;
export const RATTRAPAGE_MESSAGES = [8, 22];                              // heures de Paris
export const nuitRattrapage = (t) => new Date(t + 3 * 3600e3).toISOString().slice(0, 10);   // 21 h → 5 h 13 UTC : une nuit
export function fenetreLots(t) {
  const d = new Date(t), hm = d.getUTCHours() * 60 + d.getUTCMinutes();
  return hm >= RATTRAPAGE_FENETRE_LOTS[0] || hm <= RATTRAPAGE_FENETRE_LOTS[1];
}
export function heureMessage(t) {
  const h = Number(new Date(t).toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false })) % 24;
  return h >= RATTRAPAGE_MESSAGES[0] && h < RATTRAPAGE_MESSAGES[1];
}
// le Telegram PRIVÉ (celui des rapports) — pas le canal du site
export async function telegramPrive(env, texte) {
  if (!env.TELEGRAM_TOKEN || !env.TELEGRAM_CHAT_ID) return false;
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: AbortSignal.timeout(3000),
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID, text: texte, disable_web_page_preview: true }),
    });
    return !!(r && r.ok);
  } catch (x) { return false; }
}
async function lireObjet(env, cle) {
  try { const o = await env.COFFRE.get(cle); const v = o ? JSON.parse(await o.text()) : {}; return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch (x) { return {}; }
}
async function lancerRattrapage(env, mode) {
  const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/workflows/foot_rattrapage_compos.yml/dispatches`, {
    method: 'POST',
    headers: { Accept: 'application/vnd.github+json', Authorization: `Bearer ${env.GH_TOKEN}`,
               'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'tennis-edge-algo', 'Content-Type': 'application/json' },
    body: JSON.stringify({ ref: 'main', inputs: { mode, lot: '1500', depuis: '2022', auto: 'true' } }),
  });
  return r.status;
}
const ok2xx = (s) => s >= 200 && s < 300;
// le compte rendu `sec` (section de l'avancement) est-il celui d'un lancement fait à t0 ? (fin à la minute près)
const apresLancement = (sec, t0) => !!(sec && Number.isFinite(Date.parse(sec.fin || '')) && Date.parse(sec.fin) >= t0 - 60e3);
export function messageProgression(e, L, maintenant) {
  const c = (L && L.cumul) || {}, x = (L && L.couverture_xg_7j) || {};
  const nuit = (e.nuits || {})[nuitRattrapage(maintenant)] || 0;
  return `⚽ Foot · rattrapage des compositions : ${e.lots || 0} lot(s) lancé(s), dont ${nuit} cette nuit · `
    + `${c.lus || 0} matchs lus, ${c.avec || 0} avec composition`
    + (c.abandons ? ` · ${c.abandons} saison(s) sans compositions chez ESPN` : '')
    + `\nDernier lot : ${L.resumes || 0} résumés, ${L.avec_xg || 0} avec xG ESPN · encore à lire (déjà listés) : ${L.reste_a_lire || 0}`
    + `\nxG des matchs du site (7 derniers jours) : ${x.avec_xg || 0}/${x.termines || 0} matchs terminés archivés`
    + (Array.isArray(x.xg_noms_f) && x.xg_noms_f.length ? ` (champ du fournisseur : ${x.xg_noms_f.join(', ')})` : '')
    + ((e.expires || 0) ? `\n⚠️ ${e.expires} lot(s) sans compte rendu (verrou expiré)` : '')
    + `\nLa suite part seule la nuit (6 lots au plus), puis l'étude.`;
}
export async function rattrapageComposAuto(env, maintenant = Date.now()) {
  if (new Date(maintenant).getUTCMinutes() % 10 !== RATTRAPAGE_MINUTE) return 'rien';
  if (String(env.FOOT_RATTRAPAGE_AUTO ?? '').trim() === '0') return 'coupe';
  if (!env.GH_TOKEN || !env.COFFRE) return 'sans_jeton';
  const e = await lireObjet(env, RATTRAPAGE_AUTO);
  if (e.arret === true) return 'coupe';
  if (e.msg_etude) return 'fini';
  const av = await lireObjet(env, RATTRAPAGE_AVANCEMENT);
  const calme = heureMessage(maintenant), jour = jourParis(maintenant);
  let change = false;
  const sauver = async () => { await env.COFFRE.put(RATTRAPAGE_AUTO, JSON.stringify(e)); change = false; };
  const prevenir = async (cle, texte) => {           // un message, une seule fois (noté seulement s'il est parti)
    if (e[cle] || !calme) return false;
    if (!(await telegramPrive(env, texte))) return false;
    e[cle] = maintenant; change = true; return true;
  };
  // 1. la sonde, une seule fois
  if (!e.sonde) {
    if (av.sonde && Number.isFinite(Date.parse(av.sonde.fin || ''))) { e.sonde = { t: Date.parse(av.sonde.fin), deja: true }; change = true; }
    else {
      const st = await lancerRattrapage(env, 'sonde');
      if (!ok2xx(st)) return 'refus_' + st;
      e.sonde = { t: maintenant };
      await sauver();
      return 'sonde_lancee';
    }
  }
  const S = apresLancement(av.sonde, e.sonde.t) ? av.sonde : null;
  if (!S) {
    if (maintenant - e.sonde.t > RATTRAPAGE_ALERTE_MS)
      await prevenir('alerte_sonde', '⚽ Foot · sonde des compositions : aucun compte rendu 3 h après son lancement (workflow « Foot - historique des compositions » à vérifier). Rien d\'autre ne part.');
    if (change) await sauver();
    return 'attente_sonde';
  }
  const sondeDite = !!e.msg_sonde || await prevenir('msg_sonde', S.message || `⚽ Foot · sonde des compositions : ${S.ok ? 'compositions trouvées' : 'aucune composition complète'}.`);
  if (!S.ok) { if (change) await sauver(); return 'sonde_vide'; }
  // 2. les lots, un à la fois
  const L = av.lot && av.lot.fin ? av.lot : null;
  if (e.verrou) {
    if (L && apresLancement(L, e.verrou.t)) { e.verrou = null; change = true; }
    else if (maintenant >= e.verrou.expire) { e.verrou = null; e.vides = (e.vides || 0) + 1; e.expires = (e.expires || 0) + 1; change = true; }
  }
  if (L && L.fin !== e.lot_vu) {                     // un nouveau compte rendu : a-t-il lu quelque chose ?
    e.lot_vu = L.fin;
    e.vides = ((L.resumes || 0) + (L.matchs_listes || 0)) > 0 ? 0 : (e.vides || 0) + 1;
    change = true;
  }
  if (L && L.refus) {
    await prevenir('alerte_bloque', '⚽ Foot · rattrapage des compositions refusé par le script (sonde non confirmée pour 2022 et après). Arrêt de l\'automatique.');
    if (change) await sauver();
    return 'refus_lot';
  }
  if ((e.vides || 0) >= RATTRAPAGE_VIDES_MAX) {
    await prevenir('alerte_bloque', `⚽ Foot · rattrapage des compositions arrêté : ${e.vides} lots de suite sans rien lu ou sans compte rendu. Relance à la main (mode lot) quand ESPN répond de nouveau.`);
    if (change) await sauver();
    return 'bloque';
  }
  if (!(L && L.termine)) {
    let res = e.verrou ? 'en_cours' : 'hors_fenetre';
    if (!e.verrou && fenetreLots(maintenant)) {
      const nuit = nuitRattrapage(maintenant);
      e.nuits = e.nuits && typeof e.nuits === 'object' ? e.nuits : {};
      if ((e.nuits[nuit] || 0) >= RATTRAPAGE_LOTS_NUIT) res = 'plafond';
      else {
        const st = await lancerRattrapage(env, 'lot');
        if (ok2xx(st)) {
          e.verrou = { t: maintenant, expire: maintenant + RATTRAPAGE_VERROU_MS };
          e.nuits[nuit] = (e.nuits[nuit] || 0) + 1;
          e.lots = (e.lots || 0) + 1;
          const garde = nuitRattrapage(maintenant - 10 * 86400e3);
          for (const k of Object.keys(e.nuits)) if (k < garde) delete e.nuits[k];
          change = true;
          res = 'lot_lance';
        } else res = 'refus_' + st;
      }
    }
    // un message de progression par jour au plus (après celui de la sonde, s'il y a du neuf depuis le dernier)
    if (sondeDite && L && (e.lots || 0) > 0 && e.msg_jour !== jour && L.fin !== e.msg_lot_vu && calme) {
      if (await telegramPrive(env, messageProgression(e, L, maintenant))) { e.msg_jour = jour; e.msg_lot_vu = L.fin; change = true; }
    }
    if (change) await sauver();
    return res;
  }
  // 3. l'étude, une seule fois
  if (!e.etude) {
    if (e.verrou || !fenetreLots(maintenant)) { if (change) await sauver(); return e.verrou ? 'en_cours' : 'hors_fenetre'; }
    const st = await lancerRattrapage(env, 'etude');
    if (!ok2xx(st)) { if (change) await sauver(); return 'refus_' + st; }
    e.etude = { t: maintenant };
    await sauver();
    return 'etude_lancee';
  }
  const E = apresLancement(av.etude, e.etude.t) ? av.etude : null;
  if (!E) {
    if (maintenant - e.etude.t > RATTRAPAGE_ALERTE_MS)
      await prevenir('alerte_etude', '⚽ Foot · étude des compositions : aucun compte rendu 3 h après son lancement (workflow « Foot - historique des compositions », mode etude, à relancer à la main).');
    if (change) await sauver();
    return 'attente_etude';
  }
  const c = L.cumul || {};
  if (await prevenir('msg_etude', `${E.message || '⚽ Foot · étude des compositions faite.'}\nRattrapage terminé : ${e.lots || 0} lot(s) · ${c.lus || 0} matchs lus, ${c.avec || 0} avec composition.`)) e.msg_jour = jour;
  if (change) await sauver();
  return e.msg_etude ? 'fini' : 'attente_message';
}

// 4. SCORES EN DIRECT (06/11/2026, demande de Lucas) : GET /live → les matchs de simple en cours (TennisApi,
//    /api/tennis/events/live), compactés : score par set, points du jeu, serveur. Une seule requête TennisApi par
//    période de fraîcheur, quel que soit le nombre de visiteurs : réponse gardée en mémoire et au coffre R2 (le cache
//    HTTP de Cloudflare ne marche pas sur *.workers.dev). Clé : secret RAPIDAPI_KEY du worker, jamais exposée.
//    Aucune cote, aucun pronostic : la page relie elle-même les matchs à ses % figés.
// 13/11/2026 (paquet 256, demande de Lucas : « en direct », 2 ou 3 s si ça rentre dans la limite) : fraîcheur
//    ADAPTÉE AU QUOTA au lieu de 30 s fixes. Chaque réponse TennisApi donne le quota restant du jour et le délai
//    avant renouvellement (en-têtes x-ratelimit-requests-remaining / -reset). On garde LIVE_RESERVE requêtes
//    (3 000 par défaut : collecte habituelle ≈ 1 000 par jour + réserve de 1 500 des feuilles de match) et on étale
//    le reste jusqu'au renouvellement : fraîcheur = délai restant ÷ (restant − réserve), bornée à [3 s ; 60 s].
//    Consommation relevée du 06 au 13/11 : 800 à 1 800 requêtes par jour sur 15 000 → 3 s presque toute la
//    journée ; si le direct est très regardé, la fraîcheur s'allonge seule et la collecte n'est jamais privée.
//    Statistiques et point par point : en plus de leur plafond, elles s'arrêtent dès que le quota lu passe sous la
//    réserve (le dernier relevé fait foi ; il se remet à jour à chaque réponse de TennisApi).
//    Retrait : remettre LIVE_TTL_MIN_MS à 30 s (ou LIVE_RESERVE très haut dans wrangler.toml).
const HOTE_TENNIS = 'tennisapi1.p.rapidapi.com';
export const LIVE_TTL_MS = 10 * 1000;          // quota inconnu (en-têtes absents) : 10 s
export const LIVE_TTL_MIN_MS = 3 * 1000;
export const LIVE_TTL_MAX_MS = 60 * 1000;
// Dernier quota TennisApi lu (scores ou fiches) : les statistiques et le point par point s'arrêtent aussi sous la réserve.
export const QUOTA_VU = { restant: NaN };
function lireQuota(r) {
  const v = r && r.headers && r.headers.get('x-ratelimit-requests-remaining');
  if (v != null && v !== '' && Number.isFinite(Number(v))) QUOTA_VU.restant = Number(v);
}
const reserveLive = env => { const x = parseInt(env.LIVE_RESERVE, 10); return Number.isFinite(x) ? x : 3000; };
export function fraicheurLive(restant, resetS, reserve = 3000) {
  if (!Number.isFinite(restant) || !Number.isFinite(resetS) || resetS < 0) return LIVE_TTL_MS;
  const dispo = restant - reserve;
  if (dispo <= 0) return LIVE_TTL_MAX_MS;
  return Math.min(LIVE_TTL_MAX_MS, Math.max(LIVE_TTL_MIN_MS, Math.round(resetS * 1000 / dispo)));
}
const LIVE_R2 = 'live/en_cours.json';
let LIVE_MEMOIRE = null;
export const viderLiveMemoire = () => { LIVE_MEMOIRE = null; };   // tests

function scoreSets(s) {
  s = s || {};
  const sets = [], tb = [];
  for (let i = 1; i <= 5; i++) {
    if (s['period' + i] == null) break;
    sets.push(s['period' + i]);
    tb.push(s['period' + i + 'TieBreak'] ?? null);
  }
  return { sets, tb, gagnes: s.current ?? null, point: s.point ?? null };
}

export function compacterLive(events) {
  return (events || []).filter(e => {
    const h = e.homeTeam || {}, a = e.awayTeam || {};
    // 06/11/2026 (soir) : en simple, TennisApi envoie « subTeams: [] » — un tableau vide est VRAI en JavaScript :
    // le premier filtre (!h.subTeams) écartait donc TOUS les matchs. On compte les éléments, comme est_simple() en Python.
    const equipes = t => Array.isArray(t.subTeams) ? t.subTeams.length > 0 : !!t.subTeams;
    return !equipes(h) && !equipes(a) && !String((h.name || '') + (a.name || '')).includes('/');
  }).map(e => ({
    id: e.id, debut: e.startTimestamp || null,
    categorie: ((e.tournament || {}).category || {}).name || null, tournoi: (e.tournament || {}).name || null,
    home: (e.homeTeam || {}).name || '', away: (e.awayTeam || {}).name || '',
    statut: { type: (e.status || {}).type || null, texte: (e.status || {}).description || null },
    // firstToServe = serveur du jeu en cours/dernier jeu (vérifié le 05/11/2026 sur 9 304 matchs : 93 %)
    serveur: e.firstToServe === 1 ? 'home' : e.firstToServe === 2 ? 'away' : null,
    score_home: scoreSets(e.homeScore), score_away: scoreSets(e.awayScore),
  }));
}

// 23/11/2026 (paquet 388, Lucas : « trouver les résultats dès la fin du match ») — MATCHS TERMINÉS : un match qui
// disparaît du flux en direct est vérifié une fois (/api/tennis/event/{id}, 1 requête) ; s'il est fini, son score final
// et son vainqueur sont gardés 36 h et renvoyés avec le direct (« termines »). La page les affiche aussitôt, sans
// attendre la résolution des résultats de la chaîne (toutes les 2 h). 6 vérifications au plus par rafraîchissement ;
// les autres attendent le suivant (3 essais au plus par match).
export const TERMINES_H = 36, TERMINES_MAX = 800, VERIFS_MAX = 6;
export function finDeMatch(e) {
  if (!e || !e.id) return null;
  const st = e.status || {}, type = st.type || null;
  if (type !== 'finished') return null;
  const [x] = compacterLive([e]);
  if (!x) return null;
  return { ...x, gagnant: e.winnerCode === 1 ? 'home' : e.winnerCode === 2 ? 'away' : null, fin: Date.now() };
}
// 25/11/2026 (paquet 427, Lucas : « les matchs live commencés doivent rester dans les lives tant qu'ils ne sont pas
// finis ; là ça donne comme si c'était un nouveau match ») — MATCHS INTERROMPUS (pluie, nuit) : sortis du flux en
// direct, ils sont gardés avec leur dernier score et leur statut (« Interrompu ») et renvoyés avec le direct jusqu'à la
// reprise (retour dans le flux), la fin (→ terminés), l'annulation ou 72 h. Revérifiés au plus toutes les 10 minutes,
// un par rafraîchissement (1 requête).
export const INTERROMPUS_H = 72, VERIF_INTERROMPU_MS = 10 * 60e3, STATUTS_INTERROMPUS = ['interrupted', 'suspended', 'delayed'];
export function interrompuDe(e) {
  if (!e || !e.id || !STATUTS_INTERROMPUS.includes((e.status || {}).type)) return null;
  const [x] = compacterLive([e]);
  return x ? { ...x, interrompu: true } : null;
}
export async function suivreTermines(env, avant, apres, demander) {
  const maintenant = Date.now(), ids = new Set((apres.matchs || []).map(x => x.id));
  const doc = { termines: (avant && avant.termines) || [], a_verifier: (avant && avant.a_verifier) || [] };
  doc.termines = doc.termines.filter(x => maintenant - (x.fin || 0) < TERMINES_H * 3600e3).slice(-TERMINES_MAX);
  const connus = new Set(doc.termines.map(x => x.id));
  // interrompus : de retour dans le flux (reprise) ou trop vieux → retirés
  const interrompus = new Map(((avant && avant.interrompus) || [])
    .filter(x => !ids.has(x.id) && !connus.has(x.id) && maintenant - (x.depuis || 0) < INTERROMPUS_H * 3600e3).map(x => [x.id, x]));
  const attente = new Map((doc.a_verifier || []).filter(x => !ids.has(x.id) && !connus.has(x.id)).map(x => [x.id, x]));
  for (const x of (avant && avant.matchs) || []) if (!ids.has(x.id) && !connus.has(x.id) && !attente.has(x.id)) attente.set(x.id, { id: x.id, essais: 0 });
  let n = 0;
  for (const v of attente.values()) {
    if (n >= VERIFS_MAX) break;
    n++; v.essais = (v.essais || 0) + 1;
    try {
      const e = await demander(v.id);
      const f = finDeMatch(e), ir = interrompuDe(e);
      if (f) { doc.termines.push(f); attente.delete(v.id); }
      else if (ir) { interrompus.set(v.id, { ...ir, depuis: maintenant, verifie: maintenant }); attente.delete(v.id); }
      else if (e && e.status && ['canceled', 'postponed', 'notstarted'].includes(e.status.type)) attente.delete(v.id);
    } catch (err) { /* réessayé au rafraîchissement suivant */ }
    if (attente.has(v.id) && v.essais >= 3) attente.delete(v.id);
  }
  // une revérification d'interrompu par rafraîchissement, la plus ancienne, au plus toutes les 10 minutes
  const aRevoir = [...interrompus.values()].filter(x => maintenant - (x.verifie || 0) >= VERIF_INTERROMPU_MS)
    .sort((a, b) => (a.verifie || 0) - (b.verifie || 0))[0];
  if (aRevoir && n < VERIFS_MAX) {
    try {
      const e = await demander(aRevoir.id), f = finDeMatch(e), ir = interrompuDe(e);
      if (f) { doc.termines.push(f); interrompus.delete(aRevoir.id); }
      else if (ir) interrompus.set(aRevoir.id, { ...ir, depuis: aRevoir.depuis, verifie: maintenant });
      else if (e && e.status && ['canceled', 'postponed'].includes(e.status.type)) interrompus.delete(aRevoir.id);
      else aRevoir.verifie = maintenant;                         // en cours : il revient dans le flux au rafraîchissement suivant
    } catch (err) { aRevoir.verifie = maintenant; }
  }
  doc.a_verifier = [...attente.values()];
  doc.interrompus = [...interrompus.values()];
  return doc;
}

// 25/11/2026 (paquet 434, Lucas : « je ne vois pas la bande passante » sur RapidAPI) — MESURE PRIVÉE de ce que le worker
//    reçoit de TennisApi : requêtes et octets par jour (UTC), pour le direct (liste des matchs + vérifications des
//    matchs finis) et pour les fiches (statistiques, point par point). Taille du texte reçu, décompressé : c'est un
//    plafond (RapidAPI compte peut-être moins s'il compte la version compressée). Lecture : /compte/admin, carte
//    « TennisApi ». Rien n'est renvoyé aux visiteurs. La collecte des données (GitHub Actions) n'est pas comptée ici.
export const tailleOctets = t => (t ? new TextEncoder().encode(t).length : 0);
export const CONSO_R2 = 'prive/tennisapi_conso.json';
export function cumulerConso(avant, appels, octets, jour = new Date().toISOString().slice(0, 10)) {
  const b = avant && avant.jour === jour ? avant : { jour, requetes: 0, octets: 0 };
  return { jour, requetes: (b.requetes || 0) + appels, octets: (b.octets || 0) + octets };
}
async function archiverConso(env, c) {
  if (!env.COFFRE || !c || !c.jour) return;
  try {
    let h = { direct: [] };
    const x = await env.COFFRE.get(CONSO_R2);
    if (x) { try { h = JSON.parse(await x.text()) || h; } catch (e) { /* repart à vide */ } }
    h.direct = (h.direct || []).filter(d => d.jour !== c.jour).concat([{ jour: c.jour, requetes: c.requetes, octets: c.octets }]).slice(-60);
    await env.COFFRE.put(CONSO_R2, JSON.stringify(h));
  } catch (e) { /* la mesure ne bloque jamais le direct */ }
}

// /live : le direct seul (appelé toutes les 3 s) ; /live/termines : les matchs terminés seuls (la page les lit à
// l'ouverture puis toutes les 30 s) — la liste des terminés ne pèse pas sur chaque rafraîchissement du direct.
export async function live(req, env, vue = 'direct') {
  const h = { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': `public, max-age=${vue === 'termines' ? 20 : 2}` };
  const rep = o => new Response(JSON.stringify(vue === 'termines' ? { ok: o.ok, maj: o.maj, termines: o.termines || [] }
    : { ...o, matchs: [...(o.matchs || []), ...(o.interrompus || [])], termines: undefined, a_verifier: undefined, interrompus: undefined, conso: undefined }), { headers: h });
  const frais = o => o && Date.now() - (o.maj || 0) < (o.ttl || LIVE_TTL_MS);
  if (frais(LIVE_MEMOIRE)) return rep(LIVE_MEMOIRE);
  if (vue === 'termines') {                       // jamais de requête TennisApi : la liste tenue par le direct
    let doc = LIVE_MEMOIRE;
    if (env.COFFRE) { try { const obj = await env.COFFRE.get(LIVE_R2); if (obj) { const o2 = JSON.parse(await obj.text()); if (!doc || (o2.maj || 0) > (doc.maj || 0)) doc = o2; } } catch (e) { /* mémoire */ } }
    return rep(doc || { ok: false, maj: Date.now(), termines: [] });
  }
  let avant = LIVE_MEMOIRE;
  if (env.COFFRE) {
    try {
      const obj = await env.COFFRE.get(LIVE_R2);
      if (obj) { const o = JSON.parse(await obj.text()); if (frais(o)) { LIVE_MEMOIRE = o; return rep(o); } if (!avant || (o.maj || 0) > (avant.maj || 0)) avant = o; }
    } catch (e) { /* on interroge TennisApi */ }
  }
  let o, octets = 0, appels = 0;
  if (!env.RAPIDAPI_KEY) o = { ok: false, maj: Date.now(), message: 'Scores en direct : clé TennisApi du worker absente.', matchs: [] };
  else {
    try {
      const r = await fetch(`https://${HOTE_TENNIS}/api/tennis/events/live`, {
        headers: { 'X-RapidAPI-Key': env.RAPIDAPI_KEY, 'X-RapidAPI-Host': HOTE_TENNIS, Accept: 'application/json' } });
      // brut : nombre de matchs reçus de TennisApi avant le filtre (simples seulement) — pour vérifier d'un coup d'œil
      const texte = r.ok ? await r.text() : '';
      octets = tailleOctets(texte); appels = 1;
      const doc = r.ok ? JSON.parse(texte) : null;
      const ev = doc ? (doc.events || []) : [];
      const en = k => { const v = r.headers && r.headers.get(k); return v == null || v === '' ? NaN : Number(v); };
      lireQuota(r);
      const ttl = fraicheurLive(en('x-ratelimit-requests-remaining'), en('x-ratelimit-requests-reset'), reserveLive(env));
      o = r.ok ? { ok: true, maj: Date.now(), ttl, brut: ev.length, matchs: compacterLive(ev) }
               : { ok: false, maj: Date.now(), ttl: LIVE_TTL_MAX_MS, message: `TennisApi : HTTP ${r.status}`, matchs: [] };
      if (o.ok) {
        const demander = async (id) => {
          const rr = await fetch(`https://${HOTE_TENNIS}/api/tennis/event/${id}`, {
            headers: { 'X-RapidAPI-Key': env.RAPIDAPI_KEY, 'X-RapidAPI-Host': HOTE_TENNIS, Accept: 'application/json' } });
          lireQuota(rr); appels++;
          if (!rr.ok) return null;
          const t = await rr.text(); octets += tailleOctets(t);
          return (JSON.parse(t) || {}).event || null;
        };
        Object.assign(o, await suivreTermines(env, avant, o, demander));
      }
    } catch (e) {
      o = { ok: false, maj: Date.now(), ttl: LIVE_TTL_MS, message: 'TennisApi injoignable.', matchs: [] };
    }
  }
  if (!o.termines && avant) { o.termines = avant.termines || []; o.a_verifier = avant.a_verifier || []; o.interrompus = avant.interrompus || []; }   // panne : rien de perdu
  o.termines = o.termines || [];
  o.conso = cumulerConso(avant && avant.conso, appels, octets);               // 434 : mesure privée (jamais renvoyée)
  if (avant && avant.conso && avant.conso.jour !== o.conso.jour) await archiverConso(env, avant.conso);
  LIVE_MEMOIRE = o;
  if (env.COFFRE) { try { await env.COFFRE.put(LIVE_R2, JSON.stringify(o)); } catch (e) { /* mémoire seule */ } }
  return rep(o);
}

// 7. DIRECT EN CONTINU (25/11/2026, paquet 433, Lucas : « les points en direct comme sur Sofascore », plan Workers Paid
//    pris le jour même). GET /live/flux (WebSocket) → un seul objet « DirectLive » (Durable Object) garde les téléphones
//    connectés et leur POUSSE le direct dès qu'il change, au lieu que chaque téléphone redemande /live toutes les 3 s.
//    · Une seule source : l'objet appelle live() — même cache, même quota TennisApi, même réponse que GET /live.
//    · Il se réveille juste après la fin de fraîcheur du direct (maj + ttl), au plus tôt 1 s, au plus tard 60 s après.
//    · Personne de connecté → plus aucun réveil (aucun coût). Les « ping » des téléphones reçoivent « pong » sans
//      réveiller l'objet (réponse automatique de Cloudflare). Les envois vers les téléphones ne sont pas facturés.
//    · Garde-fous : 45 000 réveils par jour (UTC) au plus — au-delà, les téléphones repassent d'eux-mêmes à la
//      redemande toutes les 3 s jusqu'au lendemain — et 5 000 connexions simultanées au plus.
//    Retrait : supprimer la route /live/flux (la page retombe seule sur /live toutes les 3 s).
export const FLUX_PAS_MIN_MS = 1000;
export const FLUX_PAS_MAX_MS = 60 * 1000;
export const FLUX_MAX_TOURS_JOUR = 45000;
export const FLUX_MAX_CONNEXIONS = 5000;
export function prochainTour(o, maintenant = Date.now()) {
  const fin = o && Number.isFinite(o.maj) ? o.maj + (o.ttl || LIVE_TTL_MS) + 150 : maintenant + LIVE_TTL_MS;
  return Math.min(maintenant + FLUX_PAS_MAX_MS, Math.max(maintenant + FLUX_PAS_MIN_MS, fin));
}
// Ce qui compte pour les téléphones : les matchs (score, serveur, points) — pas l'heure de la mise à jour.
const empreinte = o => JSON.stringify((o && o.matchs) || []) + '|' + (o && o.ok);
export class DirectLive {
  constructor(ctx, env) {
    this.ctx = ctx; this.env = env; this.dernier = null; this.jour = ''; this.tours = 0;
    try { ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong')); } catch (e) { /* hors Cloudflare */ }
  }
  async instantane() {
    const r = await live(new Request('https://interne/live'), this.env);
    const texte = await r.text();
    return { texte, o: JSON.parse(texte) };
  }
  async fetch(req) {
    if ((req.headers.get('Upgrade') || '').toLowerCase() !== 'websocket') return new Response('WebSocket attendu.', { status: 426, headers: SECURITE });
    if (this.ctx.getWebSockets().length >= FLUX_MAX_CONNEXIONS || this.tours > FLUX_MAX_TOURS_JOUR)
      return new Response('Direct en continu complet : redemande classique.', { status: 503, headers: SECURITE });
    const paire = new WebSocketPair();
    const [client, serveur] = [paire[0], paire[1]];
    this.ctx.acceptWebSocket(serveur);
    try { const { texte } = await this.instantane(); serveur.send(texte); } catch (e) { /* le prochain tour enverra */ }
    if ((await this.ctx.storage.getAlarm()) == null) await this.ctx.storage.setAlarm(Date.now() + FLUX_PAS_MIN_MS);
    return new Response(null, { status: 101, webSocket: client });
  }
  async alarm() {
    const ws = this.ctx.getWebSockets();
    if (!ws.length) { this.dernier = null; return; }                     // personne n'écoute : on s'arrête là
    const j = new Date().toISOString().slice(0, 10);
    if (j !== this.jour) { this.jour = j; this.tours = 0; }
    if (++this.tours > FLUX_MAX_TOURS_JOUR) {                             // garde-fou : retour à la redemande classique
      for (const s of ws) { try { s.close(4000, 'pause'); } catch (e) { /* déjà fermée */ } }
      this.dernier = null; return;
    }
    let o = null;
    try {
      const x = await this.instantane(); o = x.o;
      const e = empreinte(o);
      if (e !== this.dernier) { this.dernier = e; for (const s of ws) { try { s.send(x.texte); } catch (er) { /* fermée */ } } }
    } catch (e) { /* TennisApi ou R2 en panne : on réessaie au prochain tour */ }
    await this.ctx.storage.setAlarm(prochainTour(o));
  }
  async webSocketMessage() { /* « ping » → « pong » sans réveil ; le reste est ignoré */ }
  async webSocketClose(ws, code) { try { ws.close(code === 1005 ? 1000 : code, 'fin'); } catch (e) { /* déjà fermée */ } }
  async webSocketError(ws) { try { ws.close(1011, 'erreur'); } catch (e) { /* déjà fermée */ } }
}
// 483 : le direct tel que le voient les visiteurs (même cache, même quota), avec les matchs terminés, pour les notifications
export async function directPourNotifs(env) {
  const d = await (await live(new Request('https://interne/live'), env)).json();
  const t = await (await live(new Request('https://interne/live/termines'), env, 'termines')).json();
  return { ok: !!d.ok, matchs: d.matchs || [], termines: t.termines || [] };
}
async function flux(req, env) {
  if (!env.DIRECT) return new Response('Direct en continu non configuré.', { status: 503, headers: SECURITE });
  return env.DIRECT.get(env.DIRECT.idFromName('direct')).fetch(req);
}

// 5. STATISTIQUES EN DIRECT (06/11/2026) : GET /live/stats?id=<id TennisApi> → la feuille du match en cours
//    (/api/tennis/event/{id}/statistics, période « ALL »), gardée 60 s par match en mémoire et au coffre : 100 visiteurs
//    sur la même fiche = 1 requête par minute. La page ne la demande que pour la fiche ouverte d'un match en cours.
//    Plafond de requêtes TennisApi par jour (UTC) : variable LIVE_STATS_PLAFOND du worker, 6 000 par défaut ;
//    au-delà, la dernière feuille connue est renvoyée avec plafond: true jusqu'au lendemain (les scores continuent).
export const STATS_TTL_MS = 60 * 1000;
const STATS_MEMOIRE = new Map();
const COMPTEUR = { jour: null, n: 0, o: 0 };

export function compacterStats(doc) {
  for (const p of (doc && doc.statistics) || []) {
    if (String(p.period || 'ALL') !== 'ALL') continue;
    const out = {};
    for (const g of p.groups || []) for (const it of g.statisticsItems || []) {
      const k = it.key || it.name;
      if (k) out[k] = [it.homeValue ?? null, it.homeTotal ?? null, it.awayValue ?? null, it.awayTotal ?? null];
    }
    return Object.keys(out).length ? out : null;
  }
  return null;
}

async function compter(env) {
  const jour = new Date().toISOString().slice(0, 10), cle = `live/compteur/${jour}.json`;
  if (COMPTEUR.jour !== jour) {
    COMPTEUR.jour = jour; COMPTEUR.n = 0; COMPTEUR.o = 0;
    if (env.COFFRE) { try { const o = await env.COFFRE.get(cle); if (o) { const x = JSON.parse(await o.text()); COMPTEUR.n = x.n || 0; COMPTEUR.o = x.o || 0; } } catch (e) { /* 0 */ } }
  }
  return { jour, cle };
}

// 6. DÉROULÉ POINT PAR POINT EN DIRECT (06/11/2026, paquet 210) : GET /live/points?id= → [[set, jeu, serveur, « HAHA… »,
//    vainqueur du jeu ou null]] (/api/tennis/event/{id}/point-by-point), même cache de 60 s et même plafond que les stats.
//    La page en tire la courbe du % jeu après jeu et les moments clés (breaks, sets).
const VALEURS_PT = { '0': 0, '15': 1, '30': 2, '40': 3, 'A': 4, 'AD': 4 };
function valeurPt(x) {
  const s = String(x ?? '').trim().toUpperCase();
  if (s in VALEURS_PT) return VALEURS_PT[s];
  const n = parseInt(s, 10);
  return Number.isFinite(n) ? n : null;
}
export function suiteDesPoints(points, gagnant) {
  // même lecture que scripts/points_match.py (suite_des_points)
  const out = [];
  let ph = 0, pa = 0;
  for (const pt of points || []) {
    const h = valeurPt(pt.homePoint), a = valeurPt(pt.awayPoint);
    if (h === null || a === null) return null;
    if (h > ph || (a < pa && h >= ph)) out.push('H');
    else if (a > pa || (h < ph && a >= pa)) out.push('A');
    else return null;
    ph = h; pa = a;
  }
  if ((gagnant === 1 || gagnant === 2) && out.length) out.push(gagnant === 1 ? 'H' : 'A');
  return out.join('');
}
export function compacterPoints(doc) {
  const sets = (doc || {}).pointByPoint;
  if (!Array.isArray(sets)) return null;
  const jeux = [];
  for (const s of sets) for (const g of s.games || []) {
    const sc = g.score || {};
    const seq = suiteDesPoints(g.points, sc.scoring);
    if (seq === null || (sc.serving !== 1 && sc.serving !== 2)) continue;
    jeux.push([s.set, g.game, sc.serving, seq, sc.scoring === 1 || sc.scoring === 2 ? sc.scoring : null]);
  }
  jeux.sort((x, y) => (x[0] - y[0]) || (x[1] - y[1]));
  return jeux.length ? jeux : null;
}

const DETAILS = {
  stats: { chemin: id => `/api/tennis/event/${id}/statistics`, compacter: compacterStats, champ: 'stats' },
  points: { chemin: id => `/api/tennis/event/${id}/point-by-point`, compacter: compacterPoints, champ: 'jeux' },
};

// 24/11/2026 (paquet 411, Lucas : « toutes les statistiques après le match ») — un match TERMINÉ (dans la liste des
// terminés tenue par /live) a une feuille définitive : la première réponse complète est gardée 24 h (une seule requête
// TennisApi par match terminé, quel que soit le nombre de visiteurs), marquée final: true.
export const STATS_FINAL_TTL_MS = 24 * 3600 * 1000;
async function estTermine(env, id) {
  const dans = o => !!(o && Array.isArray(o.termines) && o.termines.some(x => String(x.id) === String(id)));
  if (dans(LIVE_MEMOIRE)) return true;
  if (!env.COFFRE) return false;
  try { const o = await env.COFFRE.get(LIVE_R2); return o ? dans(JSON.parse(await o.text())) : false; } catch (e) { return false; }
}
export const ttlDetail = (genre, connu) => connu && connu.final ? STATS_FINAL_TTL_MS : (genre === 'points' ? 30 * 1000 : STATS_TTL_MS);
async function liveDetail(req, env, url, genre) {
  const D = DETAILS[genre];
  const h = { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=30' };
  const rep = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: h });
  const id = url.searchParams.get('id') || '';
  if (!/^\d{1,12}$/.test(id)) return rep({ ok: false, message: 'id invalide' }, 400);
  const cleR2 = `live/${genre}/${id}.json`, cleM = `${genre}:${id}`;
  // 06/11/2026 (paquet 215) : le point par point de la fiche ouverte se rafraîchit toutes les 30 s (stats : 60 s)
  let connu = STATS_MEMOIRE.get(cleM) || null;
  if (connu && Date.now() - connu.maj < ttlDetail(genre, connu)) return rep(connu);
  if (env.COFFRE) {
    try { const o = await env.COFFRE.get(cleR2); if (o) { const x = JSON.parse(await o.text()); if (!connu || x.maj > connu.maj) connu = x; } } catch (e) { /* rien */ }
    if (connu && Date.now() - connu.maj < ttlDetail(genre, connu)) { STATS_MEMOIRE.set(cleM, connu); return rep(connu); }
  }
  const plafond = parseInt(env.LIVE_STATS_PLAFOND, 10) || 6000;
  const { cle } = await compter(env);
  if (COMPTEUR.n >= plafond || QUOTA_VU.restant <= reserveLive(env))
    return rep({ ...(connu || { ok: false, [D.champ]: null }), plafond: true });
  if (!env.RAPIDAPI_KEY) return rep({ ok: false, message: 'clé TennisApi absente', [D.champ]: null });
  let o;
  try {
    COMPTEUR.n++;
    const r = await fetch(`https://${HOTE_TENNIS}${D.chemin(id)}`, {
      headers: { 'X-RapidAPI-Key': env.RAPIDAPI_KEY, 'X-RapidAPI-Host': HOTE_TENNIS, Accept: 'application/json' } });
    lireQuota(r);
    const texte = r.ok ? await r.text() : '';
    COMPTEUR.o += tailleOctets(texte);                                         // 434 : octets reçus (fiches)
    if (env.COFFRE) { try { await env.COFFRE.put(cle, JSON.stringify({ n: COMPTEUR.n, o: COMPTEUR.o })); } catch (e) { /* mémoire seule */ } }
    o = r.ok ? { ok: true, id: +id, maj: Date.now(), [D.champ]: D.compacter(JSON.parse(texte)) }
      // 404 = pas encore de données (début de match) : on le garde 60 s comme une réponse normale
             : { ok: r.status === 404, id: +id, maj: Date.now(), [D.champ]: connu ? connu[D.champ] : null, message: `TennisApi : HTTP ${r.status}` };
  } catch (e) {
    o = { ok: false, id: +id, maj: Date.now(), [D.champ]: connu ? connu[D.champ] : null, message: 'TennisApi injoignable.' };
  }
  if (o.ok && o[D.champ] && await estTermine(env, id)) o.final = true;       // 411 : feuille définitive
  STATS_MEMOIRE.set(cleM, o);
  if (STATS_MEMOIRE.size > 300) STATS_MEMOIRE.delete(STATS_MEMOIRE.keys().next().value);
  if (env.COFFRE) { try { await env.COFFRE.put(cleR2, JSON.stringify(o)); } catch (e) { /* mémoire seule */ } }
  return rep(o);
}
export const liveStats = (req, env, url) => liveDetail(req, env, url, 'stats');
// 519 : la feuille de stats d'un match pour le % des notifications de fin de set — la même que la page (/live/stats)
export async function statsPourNotifs(env, id) {
  const u = new URL(`https://gamesetalgo.com/live/stats?id=${encodeURIComponent(id)}`);
  const o = await (await liveStats(new Request(u), env, u)).json();
  return (o && o.stats) || null;
}
export const livePoints = (req, env, url) => liveDetail(req, env, url, 'points');

export default {
  // 386 : chaque jour (wrangler.toml, [triggers]) : rappels de fin d'accès payé, totaux des visites de la veille
  // 478 : chaque heure (« 7 * * * * ») le pouls des visites ; chaque matin (« 17 7 * * * ») le reste, dont le bilan
  // 483 : « * * * * * » = notifications des favoris (direct) ; « 17 7 * * * » = quotidien + « tes favoris jouent aujourd'hui »
  async scheduled(event, env, ctx) {
    const c = event && event.cron;
    if (c === '* * * * *') {
      // 510 : le tennis de table toutes les 5 minutes (sa page n'est refaite qu'une fois par heure ; rien si rien de neuf)
      const mn_ = new Date((event && event.scheduledTime) || Date.now()).getUTCMinutes() % 5;
      const tt = mn_ === 2 ? notifsTT(env).catch(() => null) : mn_ === 4 ? notifsBad(env).catch(() => null) : null;   // 521 : badminton
      return ctx.waitUntil(Promise.all([notifsDirect(env, () => directPourNotifs(env), Date.now(), (id) => statsPourNotifs(env, id)).catch(() => null), tt,
        nbaSoir(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 842 : passages NBA du soir
        nbaAvantMatch(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 894 : passage d'avant-match
        nbaAbsents(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1081 : absents NBA lus et % recalé par le worker
        basketCotesAvant(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 899 : clôtures basket
        basketLignesNBA(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1054 : vraies lignes joueurs NBA
        basketCotesProche(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1055 : un point par heure avant les matchs de basket
        footPrixAvant(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1072 : le relevé d'avant-match du foot (dès le 26/12/2026)
        footComposAvant(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1105 : compositions officielles du foot vers H−50 (archive sans fuite)
        rattrapageComposAuto(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1106 : historique des compositions du foot en automatique (sonde une fois, lots la nuit un par un, puis l'étude)
        videoFootJour(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1059 : la vidéo foot du jour (affiche tous championnats), à :37 de 14 h à 18 h (Paris)
        vestiaireHeure(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1136 : une vidéo par heure dans « Le vestiaire de l'algo », de 9 h à 18 h (Paris)
        videoDuelAuto(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1087 : le duel de la soirée (NBA le matin, Europe le soir), une fois par soirée
        cronBankroll(env, (event && event.scheduledTime) || Date.now(), async () => ((await (await live(new Request('https://interne/live/termines'), env, 'termines')).json()).termines || [])).catch(() => null),   // 1142 : tickets de bankroll jugés toutes les 10 minutes, gagnant du concours le 1er
        etudeAutoHebdo(env, (event && event.scheduledTime) || Date.now()).catch(() => null),   // 1103 : l'étude payante (les_deux, auto) le lundi de 4 h 41 à 6 h 41 (Paris), une seule fois par semaine
        notifsButsFoot(env, (divs) => footDirectCoupes(divs)).catch(() => null)]));   // 995 : buts des matchs de coupe des équipes suivies
    }
    if (c === '7 * * * *') return ctx.waitUntil(Promise.all([poulsVisites(env), relancesDemandes(env).catch(() => null)   // 579 : relance à 48 h
      .then(() => annulationsDemandes(env)).catch(() => null), essaiFondateurs(env).catch(() => null), finsOffert(env).catch(() => null), reveilOpen(env).catch(() => null) /* 1001 : le réveil de l'Open d'Australie */, relancesVerif(env).catch(() => null), balayageQuotidien(env).catch(() => null) /* 971 : comptes à adresse jetable, une fois par jour (le premier tout de suite) */, envoiAnnonces(env).catch(() => null), envoiHebdo(env).catch(() => null), envoiMatin(env).catch(() => null) /* 1036 */, resumeHebdoVentes(env).catch(() => null) /* 1108 : résumé ventes et sources, le lundi matin, une fois */, notifsOfferts(env).catch(() => null), videoDuMatin(env).catch(() => null), videoBasketMatin(env).catch(() => null), notifsBasket(env).catch(() => null), notifsBasketMatchs(env, async () => ((await (await basketDirect(env)).json()) || {}).matchs).catch(() => null) /* 1239 : début et fin des matchs suivis */, notifsFoot(env, () => footDirectMatchs(env)).catch(() => null) /* 961 : favoris du foot */, notifsProjections(env).catch(() => null), quotidienProj(env).catch(() => null), /* 1059 : videoFootCL (995) n'est plus appelée, remplacée par videoFootJour (cron de la minute) */ basketPostEurope(env).catch(() => null) /* 1070 : brouillons X des joueurs, Europe */, videoQuestion(env).catch(() => null)]));   // 925   // 909 : vidéo question du jour   // 854 : alertes des favoris du basket   // 852 : vidéo basket du matin   // 701 : vidéo du matin   // 642 : matchs offerts, chaque matin   // 640 : annonces   // 624 : confirmation relancée une fois (20-48 h)   // 620 : e-mail la veille de la fin d'un accès offert          // 602 : annulation 4 j après ; 615 : essai des fondateurs (une fois)
    ctx.waitUntil(Promise.all([quotidien(env), notifsMatin(env).catch(() => null), quotidienArena(env).catch(() => null), videoDuMatin(env).catch(() => null),
      quotidienRenouvellement(env).catch(() => null)]));   // 1107 : rappels avant échéance (1 an : 45 j, 3 mois : 15 j), résiliations à relancer, échéances dépassées   // 701   // 556 : gagnant Arena du mois ; 558 : archive de la foule, bilan de la veille
  },
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    // 1061 (17/12/2026, Lucas : « Search Console montre des adresses http:// et https://www. ») : une seule adresse
    // officielle, AVANT toute autre route — http://… et www.… partent en 301 vers https://gamesetalgo.com (chemin et
    // paramètres gardés). Seulement GET et HEAD (un POST redirigé perdrait son corps) et jamais une connexion WebSocket.
    const canon = adresseOfficielle(req, url);
    if (canon) return new Response(null, { status: 301, headers: { ...SECURITE, Location: canon, 'Cache-Control': 'public, max-age=86400' } });
    // 1112 (22/12/2026, Lucas : « Oui fais-le ») : un fichier lu en chemin relatif par une page servie sous /en/ (polices,
    // site.json, app-….js, sw.js…) suit EXACTEMENT la route du même chemin à la racine (mêmes contrôles d'accès, mêmes
    // compteurs) : la requête est réécrite ici, avant toute autre route.
    const sousEn = fichierSousEn(url.pathname);
    if (sousEn) { url.pathname = sousEn; req = new Request(url.toString(), req); }
    // 386 : entonnoir privé — une ouverture de la page publique (site.json) sur gamesetalgo.com, sans cookie
    if (url.pathname === '/site.json' && req.method === 'GET' && MARQUES.has(url.hostname) && ctx && ctx.waitUntil)
      ctx.waitUntil(compterVisite(req, env).catch(() => {}));
    // 479 : compteurs anonymes envoyés par la page (au plus une fois par minute) — gamesetalgo.com seulement
    if (url.pathname === '/retour') return retour(req, env, MARQUES.has(url.hostname));   // 863
    if (url.pathname === TICKET_MATCHS || url.pathname === TICKET_CALCUL) return ticket(req, env, url, await autorise(req, env));   // 1129
    if (url.pathname.startsWith('/bankroll/api/')) return (await apiBankroll(req, env, url, async () => ((await (await live(new Request('https://interne/live/termines'), env, 'termines')).json()).termines || []), Date.now(), await autorise(req, env))) || new Response('Introuvable.', { status: 404, headers: SECURITE });   // 1142
    if (url.pathname === '/stats/evt' && req.method === 'POST') {
      if (!MARQUES.has(url.hostname)) return new Response(null, { status: 204 });
      let b = null; try { b = JSON.parse((await req.text()).slice(0, 4000)); } catch (e) { b = null; }
      if (ctx && ctx.waitUntil) ctx.waitUntil(compterEvenements(req, env, b).catch(() => {}));
      return new Response(null, { status: 204, headers: { 'Cache-Control': 'no-store' } });
    }
    // 479 : pages match / joueur / tournoi / bilan ouvertes (totaux du jour)
    if (req.method === 'GET' && MARQUES.has(url.hostname) && PAGES_SEO.test(url.pathname) && ctx && ctx.waitUntil) {
      const m_ = url.pathname.match(/^\/(?:en\/)?(tennis-de-table\/|badminton\/)?(match|joueur|tournoi|bilan|face-a-face)\//);   // 550 : + face-à-face   // 547 : + /en/ du tennis de table et du badminton
      const t_ = m_ && (m_[2] + (m_[1] === 'tennis-de-table/' ? '_tt' : m_[1] === 'badminton/' ? '_bad' : ''));
      // 536 : ouverture brute (robots compris), à part ; la page elle-même envoie « page_… » après un signe humain
      if (t_) ctx.waitUntil(compterOuverture(req, env, 'page_' + t_).catch(() => {}));
    }
    if (url.pathname === '/vendor/status') return vendorStatus(req);
    if (url.pathname in VENDOR_3D) return vendor3D(req, url.pathname, env);
    if (url.pathname in MODELES) return modele(req, url.pathname, env);
    if (url.pathname === '/live/stats') return liveStats(req, env, url);
    if (url.pathname === '/live/points') return livePoints(req, env, url);
    // 444 : clé IndexNow (publique par nature : le protocole demande qu'elle soit lisible sur le site)
    if (url.pathname === '/' + INDEXNOW_CLE + '.txt') return new Response(INDEXNOW_CLE, { headers: { ...SECURITE, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=86400' } });
    if (url.pathname === '/basket/direct.json') return basketDirect(env);   // 764 : scores du basket en direct
    if (url.pathname === BASKET_MATCH) return basketMatch(env, url);   // 1079 : le film d'un match de basket (jeu par jeu), en direct
    if (url.pathname === '/foot/direct.json') return footDirect(env);   // 953 : scores du foot en direct (ESPN)
    if (url.pathname === FOOT_COMPO) return footCompo(env, url);   // 1009 : la composition d'un match, en direct
    if (url.pathname === FOOT_MATCH) return footMatch(env, url);   // 1077 : la feuille d'un match (chronologie, statistiques), en direct
    if (url.pathname === FOOT_EQUIPES) {                           // 1009 : effectifs et absents (public : des faits)
      const o = await depuisR2(env, 'site/algo/foot/equipes.json');
      return o ? new Response(o.body, { headers: { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } })
        : new Response('{}', { status: 404, headers: { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8' } });
    }
    if (url.pathname === '/basket/profils.json') {                // 889 : le profil des matchs des équipes (public : des résultats seulement)
      const o = await depuisR2(env, 'site/algo/basket/profils.json');
      return o ? new Response(o.body, { headers: { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } })
        : new Response('{}', { status: 404, headers: { ...SECURITE, 'Content-Type': 'application/json; charset=utf-8' } });
    }
    if (url.pathname === '/live/flux') return flux(req, env);              // 433 : direct poussé (WebSocket)
    if (url.pathname === '/live') return live(req, env);
    if (url.pathname === '/live/termines') return live(req, env, 'termines');
    if (url.pathname === '/video/basket') return videoBasket(req, env);   // 851
    if (url.pathname === VIDEO_DUEL) return videoDuel(req, env);   // 1084 : bouton 🥊 Duel de la fiche d'un match terminé
    if (url.pathname === '/brouillon/basket') return brouillonBasket(req, env);   // 1073 : bouton de la page d'administration
    if (url.pathname === '/brouillon/foot') return brouillonFoot(req, env);       // 1101 : brouillon X des résultats foot (administrateur)
    if (url.pathname === '/video/foot') return videoFoot(req, env);   // 1059 : bouton 🎬 de la page foot
    if (url.pathname === '/video') return video(req, env);
    if (url.pathname.startsWith('/prive/')) return prive(req, env, decodeURIComponent(url.pathname.slice(7)));
    if (url.pathname === '/stripe/webhook' && req.method === 'POST') return webhookStripe(req, env);
    if (JEUX_RETIRES.has(url.pathname) || url.pathname.startsWith('/jeux/api/')) return jeuxRetires(url);   // 789 : jeux d'Algo retirés
    if (url.pathname.startsWith('/arena/api/'))                                                     // 556 ; 557 : notés en direct
      return apiArena(req, env, url, async () => ((await (await live(new Request('https://interne/live/termines'), env, 'termines')).json()).termines || []));   // 554 : paiement carte confirmé (signé)
    if (url.pathname === '/compte/google' || url.pathname === '/compte/google/retour') return routeGoogle(req, env, url);   // 624 : connexion avec Google
    if (url.pathname === '/compte/stop-annonces') return stopAnnonces(req, env, url);   // 640 : désinscription des annonces
    if (url.pathname === '/compte/stop-matin') return stopMatin(req, env, url);   // 1036 : désinscription de l'e-mail du matin
    // 1107 (21/12/2026, Lucas : « résiliation en 3 clics ») : page de résiliation et mise à jour de la carte (session ou lien signé)
    if (url.pathname === '/compte/resilier' || url.pathname === '/compte/carte') return pageRenouvellement(req, env, url);
    if (url.pathname.startsWith('/compte/api/')) return apiCompte(req, env, url, await autorise(req, env));
    if (url.pathname === '/compte/admin' || url.pathname.startsWith('/compte/admin/')) {
      // 377 : jamais sur gamesetalgo.com ; clé privée exigée (cookie du Lab ou en-tête X-Cle)
      if (MARQUES.has(url.hostname)) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
      if (!(await autorise(req, env))) return new Response(null, { status: 303, headers: { ...ENTETES_PRIVES, Location: '/connexion?suite=' + encodeURIComponent('/compte/admin') } });
      return (await adminAnnonces(req, env, url)) || (await adminHebdo(req, env, url)) || (await adminMatin(req, env, url)) || (await adminEntrees(req, env, url)) || (await adminDecalages(req, env, url)) || adminComptes(req, env, url);   // 1036   // 640 ; 888 : lettre du lundi
    }
    if (url.pathname === RADAR_JOUEURS) return radarJoueurs(req, env, url);   // 1076 : rubrique 🎯 Radar joueurs (clé privée seulement)
    if (url.pathname === RADAR_FOOT) return radarFoot(req, env, url);   // 1102 : rubrique 🎯 Radar foot (clé privée seulement)
    // 334 : site privé, seulement hors de gamesetalgo.com (adresse workers.dev)
    if (!MARQUES.has(url.hostname)) {
      if (url.pathname === '/connexion') return connexion(req, env, url);
      if (url.pathname === '/deconnexion' || url.pathname === '/lab' || url.pathname === '/tableau'
        || url.pathname.startsWith('/lab/') || url.pathname.startsWith('/tableau/')) return sitePrive(req, env, url);
    }
    if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: SECURITE });
    // 417 : référencement — une seule adresse officielle, robots.txt et sitemap.xml
    const officiel = MARQUES.has(url.hostname);
    if (url.hostname === 'www.gamesetalgo.com') return new Response(null, { status: 301, headers: { Location: SITE_OFFICIEL + url.pathname + url.search } });
    if (url.pathname === '/robots.txt') return new Response(robotsTxt(officiel), { headers: { ...SECURITE, 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
    { const ag = /^\/agenda\/([A-Za-z0-9_-]{32,64})\.ics$/.exec(url.pathname);   // 1245 : l'agenda des favoris (lien personnel)
      if (ag && req.method === 'GET') return servirAgenda(env, ag[1], lireCompte); }
    if (url.pathname === '/llms.txt') return llmsTxt(req, officiel);   // 1069 : le résumé du site pour les IA (gamesetalgo.com seulement)
    if (url.pathname === '/sitemap.xml' && officiel) {   // 418 : le plan complet (pages des matchs et des joueurs) s'il est publié
      const o = await depuisR2(env, 'site/algo/sitemap.xml');
      return new Response(o ? o.body : sitemapXml(new Date().toISOString().slice(0, 10)), { headers: { ...SECURITE, 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
    }
    if ((url.pathname === '/sitemap-basket.xml' || url.pathname === '/sitemap-nba.xml' || url.pathname === '/sitemap-foot.xml' || url.pathname === '/sitemap-retraits.xml') && officiel) {   // 951 : + foot   // 766 : le plan des pages du basket (basket/pages_basket.py) ; 806 : celui de la NBA (basket/nba/pages_nba.py)
      const o = await depuisR2(env, 'site/algo' + url.pathname);
      if (!o) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
      return new Response(o.body, { headers: { ...SECURITE, 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
    }
    if ((url.pathname === '/sitemap-tt.xml' || url.pathname === '/sitemap-bad.xml') && officiel) {   // 514 ; 521 : badminton
      const o = await depuisR2(env, 'site/algo' + url.pathname);
      if (!o) return new Response('Page introuvable.', { status: 404, headers: SECURITE });
      return new Response(o.body, { headers: { ...SECURITE, 'Content-Type': 'application/xml; charset=utf-8', 'Cache-Control': 'public, max-age=3600' } });
    }
    // 25/11/2026 (paquet 431, Lucas : « l'adresse n'est pas la bonne, worker dev apparaît encore ») : une PAGE ouverte
    // sur l'adresse technique part vers gamesetalgo.com. Restent sur workers.dev : le Lab et la connexion (plus haut),
    // les données lues par les vidéos (donnees.json…), le direct, les fichiers, et le rendu des vidéos (?video=1).
    // 432 (Lucas : « je n'ai plus accès au compte admin, je ne peux plus demander les vidéos ») : avec la clé privée
    // (session du Lab), on reste sur l'adresse technique — c'est là que vit cette session.
    // 1112 : ?lang=en sur une page de l'appli → son adresse anglaise propre (301, autres paramètres gardés) ; ?lang=fr sur
    // une adresse anglaise → la française ; anciennes variantes anglaises → l'adresse propre. Jamais comptée (pas de 2xx).
    const versLangue = officiel ? redirectionLangue(url) : null;
    if (versLangue) return new Response(null, { status: 301, headers: { ...SECURITE, Location: versLangue, 'Cache-Control': 'public, max-age=3600' } });
    if (!officiel && await redirigerVersOfficiel(req, url, env)) return new Response(null, { status: 302, headers: { ...SECURITE, Location: SITE_OFFICIEL + url.pathname + url.search, 'Cache-Control': 'no-store' } });
    // 1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis ») : page de vente sans accès,
    // rapport complet avec accès (achat, abonnement 3 mois ou 1 an en cours, admin/illimité ; clé du Lab sur l'adresse
    // technique), images par une route protégée (403 sans accès). Jamais en cache. Voir etudes.js.
    if (officiel && (url.pathname === PAGE_KALSHI || url.pathname === PAGE_KALSHI + '/'))   // 1108 : la page de l'étude comptée (gamesetalgo.com)
      return finPage(req, url, env, ctx, await routeEtude(req, env, url, false));
    if (url.pathname === PAGE_KALSHI || url.pathname === PAGE_KALSHI + '/' || url.pathname.startsWith(PAGE_KALSHI + '/img/'))
      return routeEtude(req, env, url, !officiel && await autorise(req, env));
    if (!officiel) {                                   // adresse technique : servie, jamais indexée
      const r = await publiqueOuManifeste(req, url, env);
      const h = new Headers(r.headers); h.set('X-Robots-Tag', 'noindex, nofollow');
      return new Response(r.body, { status: r.status, headers: h });
    }
    return finPage(req, url, env, ctx, await publiqueOuManifeste(req, url, env));   // 1108 : une page HTML ouverte = un compteur du jour (source, page), cookie gsa_source d'un lien marqué
  },
};
