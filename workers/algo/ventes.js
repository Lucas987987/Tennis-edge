// Ventes Game Set Algo : entonnoir, virements reçus et factures, rappels de fin d'accès (23/11/2026, paquet 386,
// Lucas : « 4-1-2 »).
//
// 1. ENTONNOIR (privé, /compte/admin) : visiteurs → comptes → confirmés → fondateurs → Plus payé. Un visiteur = un
//    chargement de /site.json sur gamesetalgo.com (le navigateur l'appelle à chaque ouverture de la page ; les robots
//    qui ne lancent pas le JavaScript ne comptent pas). Sans cookie : une empreinte du jour (HMAC de l'adresse IP et du
//    navigateur avec une clé qui change chaque jour) sert à compter les visiteurs uniques de la journée ; le lendemain,
//    la liste d'empreintes est effacée et seuls les totaux restent. Compte approché (deux visites à la même milliseconde
//    peuvent n'en faire qu'une).
// 2. VIREMENT REÇU (/compte/admin) : l'accès est donné (marqué « payé »), une facture numérotée sans trou
//    (F2026-0001, F2026-0002…) est créée et envoyée par e-mail. Identité du vendeur : secret FACTURE_VENDEUR du worker
//    (JSON : nom, adresse, siret, mention_tva) ; absent → aucune facture possible (refus). Les factures restent 10 ans
//    (obligation comptable), même si le compte est supprimé.
// 3. RAPPEL (tous les jours à 7 h 17 UTC) : un accès PAYÉ qui finit dans 3 jours ou moins reçoit un e-mail, une seule
//    fois par échéance, avec la référence de virement (et les coordonnées bancaires du secret VIREMENT s'il existe).
import { lire, ecrire, rep, memeOrigine, corps, utilisateur, envoyerMail, alerte, alerteAdmin, masquer, donnerAcces, listeComptes,
  referenceVirement, idCompte, normaliser, ESC, abonne, base, estAdmin, telegramSite, cadreMail, MAIL_P, MAIL_FORT, MAIL_BOITE, MAIL_LISTE, MAIL_VEDETTE,
  ANNULE_J, relanceDe, FORMULES, GRACE_ECHEC_J } from './comptes.js';   // 1107 : FORMULES, GRACE_ECHEC_J (renouvellement automatique)
// coordonnees(), PLACES_FONDATEUR et PRIX_FONDATEUR sont définis plus bas (fonctions et constantes du module)
import { noter, sourceValide, sourceDOrigine } from './entonnoir.js';   // 1108 : un virement validé compte comme abonnement « unique » de la source du compte

const PAYANTES = { semaine: '1 semaine', mois: '1 mois', trimestre: '3 mois', annee: '1 an', pass_open: 'pass Open d’Australie 2027 (jusqu’au 1er février 2027)' };   // 1157
// 24/11/2026 (paquet 407, Lucas : 14,99 €/mois ; semaine, mois, trimestre, année) — prix TTC, un seul endroit : le site
// les reçoit de /compte/api/moi, la demande d'abonnement et l'e-mail les reprennent. Semaine, trimestre et année : choisis
// par Claude (≈ −11 % au trimestre, ≈ −28 % à l'année), à confirmer par Lucas.
// 26/11/2026 (paquet 475, Lucas) : grille avant l'ouverture — mois 19,99 € ; fondateurs (100 premiers comptes) 9,99 € à vie
// 16/12/2026 (paquet 1043, Lucas : « on fait ta grille et on supprime le prix à la semaine ») — mois 9,99 € pour tous,
// 3 mois 24,99 €, 1 an 69,99 € ; plus de formule à la semaine (elle reste pour les codes et le parrainage) ; offre de
// lancement : 1 an à 49,99 € pour tous jusqu'au 31/01/2027 inclus (heure de Paris) ; fondateurs (place active) : prix
// garanti à vie (la grille peut monter, pas leur prix) et 1 an à 49,99 € à CHAQUE achat.
export const TARIFS = Object.freeze({ mois: 9.99, trimestre: 24.99, annee: 69.99 });
export const LANCEMENT = Object.freeze({ annee: 49.99, jusqu_au: '2027-01-31T22:59:59Z' });
export const lancementActif = (t = Date.now()) => t <= Date.parse(LANCEMENT.jusqu_au);
// 01/12/2026 (paquet 608, Lucas : « des promos fondateurs sur les abonnements 3 mois et 1 an » ; prix et règle choisis :
// 24,99 € et 89,99 €, PREMIER ACHAT SEULEMENT) — pour une place fondateur (100 premières, tarif pas perdu), une seule fois
// par compte (u.promo_longue, posé au paiement) ; ensuite le prix normal. Le mois fondateur à 9,99 € ne change pas.
export const PROMO_FONDATEUR = Object.freeze({ annee: 49.99 });   // 1043 : l'année à 49,99 €, à chaque achat (plus seulement le premier)
// 1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis en paiement unique à 19,99 € ») —
// ACHATS À L'UNITÉ : un produit payé une fois, gardé sur le compte (u.achats[produit]), qui n'ouvre ni ne prolonge
// JAMAIS l'accès Plus (u.acces n'est pas touché). Prix TTC fixé ICI, jamais par le navigateur ; libellé de la facture.
export const PRODUITS = Object.freeze({
  etude_kalshi: Object.freeze({ prix: 19.99, designation: 'Étude Kalshi vs Pinnacle — rapport complet',
    nom_public: { fr: 'Étude Kalshi au tennis — rapport complet', en: 'Kalshi tennis study — full report' }, page: '/etudes/kalshi' }) });
const RAPPEL_J = 3;
const jourUtc = (t = Date.now()) => new Date(t).toISOString().slice(0, 10);
const eur = (x) => Number(x).toFixed(2).replace('.', ',') + ' €';
const hex = (u8) => [...u8].map((x) => x.toString(16).padStart(2, '0')).join('');

// --------------------------------------------------------------------------------------------- 1. entonnoir
export async function empreinteJour(env, req, jour) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(String(env.CLE_PRIVEE) + '|visites|' + jour),
    { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const ip = req.headers.get('CF-Connecting-IP') || '', ua = req.headers.get('User-Agent') || '';
  return hex(new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(ip + '|' + ua)))).slice(0, 12);
}
export const ROBOT = /bot|crawl|spider|slurp|preview|facebookexternalhit|headless|lighthouse|curl|wget|python|scrapy|axios|node-fetch|go-http|java\/|okhttp|httpclient|phantom|selenium|puppeteer|playwright/i;   // 536 : + outils d'aspiration
// 741 : réseaux d'hébergeurs (centres de données) — un visiteur qui en vient n'est pas un humain chez lui : robot,
// aspirateur, navigateur automatique. Les relais de confidentialité (iCloud Private Relay : Cloudflare 13335, Akamai
// 36183, Fastly 54113) ne sont PAS dans la liste : ce sont de vrais utilisateurs de Safari.
export const ASN_HEBERGEURS = new Set([16509, 14618, 8987, 15169, 396982, 19527, 8075, 8068, 14061, 24940, 213230, 16276, 35540,
  63949, 20473, 45102, 37963, 132203, 45090, 136907, 55990, 31898, 12876, 51167, 9009, 212238, 60781, 28753, 30633, 46606, 36352,
  53667, 62567, 202425, 211252, 208091, 49981, 197540, 43350, 47583, 400618, 401115, 398101, 26496, 19318, 64267, 39572,
  138915, 7941]);
export function hebergeur(req) {
  const n = Number((req && req.cf && req.cf.asn) || 0);
  return ASN_HEBERGEURS.has(n);
}
export async function compterVisite(req, env) {
  if (!env.COFFRE || !env.CLE_PRIVEE || ROBOT.test(req.headers.get('User-Agent') || '')) return;
  const jour = jourUtc(), cle = `stats/visites/${jour}.json`, h = await empreinteJour(env, req, jour);
  for (let essai = 0; essai < 3; essai++) {
    const o = await env.COFFRE.get(cle);
    let x = { jour, vues: 0, u: [] };
    try { if (o) x = JSON.parse(await o.text()); } catch (e) { /* repart de zéro */ }
    x.vues = (x.vues || 0) + 1;
    if (Array.isArray(x.u) && !x.u.includes(h) && x.u.length < 50000) x.u.push(h);
    x.uniques = Array.isArray(x.u) ? x.u.length : x.uniques;
    const r = await env.COFFRE.put(cle, JSON.stringify(x), o ? { onlyIf: { etagMatches: o.etag } } : {});
    if (r) return;
  }
}
// 26/11/2026 (paquet 479, Lucas : « un maximum d'informations sur ce qui se passe sur le site, de façon anonyme pour
// ne pas tracer les gens ») — ÉVÉNEMENTS ANONYMES : la page envoie, au plus une fois par minute, des COMPTEURS (fiches
// ouvertes, simulations, direct 3D, Demande à l'algo, favoris…) et une minute de présence si l'onglet est visible. Aucun
// cookie, aucun identifiant : la même empreinte du jour que les visites (effacée le lendemain) sert seulement à compter
// les visiteurs actifs et à ne compter qu'une fois par visiteur l'appareil, le pays (Cloudflare), la langue et la
// provenance (nom de domaine seul). Ne sont gardés que des totaux par jour. Liste fermée d'événements, valeurs bornées.
export const EVENEMENTS = Object.freeze(['fiche', 'simulation', 'direct_3d', 'demande_algo', 'demande_algo_direct', 'favori',
  'filtre_favoris', 'filtre_circuit', 'inscription_ouverte', 'section_plus_vue', 'bilan_vu', 'fiche_verrouillee', 'langue_changee',
  'page_match', 'page_joueur', 'page_tournoi', 'page_bilan', 'notifs_activees',   // 483 : + notifications activées
  'page_match_tt', 'page_joueur_tt', 'page_match_bad', 'page_joueur_bad',   // 514 : pages du tennis de table ; 521 : badminton
  'page_tournoi_tt', 'page_tournoi_bad',   // 547 : pages compétition (tennis de table) et tournoi (badminton)
  'accueil', 'accueil_tt', 'accueil_bad', 'partage', 'page_grand-chelem', 'page_actu', 'suivre', 'suivre_ok', 'recherche', 'page_face-a-face', 'page_tableau', 'offert2', 'arena', 'arena_choix', 'jeux', 'jeu_pom', 'jeu_smash', 'jeu_partage', 'parrain_lien', 'parrain_partage', 'vitesse_rapide', 'vitesse_moyenne', 'vitesse_lente', 'vitesse_tres_lente', 'cta_preuve', 'arena_defi', 'arena_defi_ouvert', 'arena_journee', 'google', 'tops', 'tops_cat', 'tops_image', 'algo_joueurs', 'algo_joueurs_cat', 'algo_joueurs_image', 'qa_accueil', 'trouve', 'trouve_ouvert', 'trouve_plus', 'nav_matchs', 'nav_qa', 'nav_dc', 'dc_match', 'dc_compte', 'dc_plus', 'dc_foot', 'dc_haut', 'dc_menu', 'dc_hero', 'surs_match', 'surs_compte', 'surs_plus', 'surs_page', 'surs_menu', 'arena_image', 'plus_avantages', 'nav_plus', 'nav_bilan', 'nav_arena', 'hier', 'verrou_inscription', 'arena_ligue_creee', 'arena_ligue_rejointe', 'arena_ligue_quittee', 'arena_ligue_partage', 'arena_ligue_ouverte',
  'oj_tennis', 'oj_foot', 'oj_basket', 'oj_tout', 'tuile_matchs', 'tuile_surs', 'tuile_plus', 'tuile_bilan',   // 1020 : accueil (matchs offerts par sport, tuiles)
  'onb_ouvert', 'onb_toast', 'onb_fini', 'onb_alertes', 'matin_on', 'matin_off', 'agenda_lien',   // 1245 : lien d'agenda
    // 1036 : e-mail du matin
  'pdx_vu', 'pdx_cta', 'pdx_joueur',   // 1042 : carte « Son passé à ce prix », appel Plus de la carte, courbe de la page joueur
  'nav_accueil', 'nav_foot', 'nav_basket', 'tuile_arena', 'oj_onglet', 'acc_plus',
  'nh_accueil', 'nh_tennis', 'nh_foot', 'nh_basket', 'nh_arena', 'nh_bilan', 'nh_plus',   // 1027 : menu du haut (ordinateur)   // 1025 : barre du bas commune, tuile Arena, onglets de sport   // 1023 : « Qui veux-tu suivre ? »   // 696 : ligues privées   // 685 : Trouve-moi des matchs ; barre du bas   // 683 : bouton « Demande à l'algo » de l'accueil   // 624 : « Continuer avec Google » touché   // 621 : défis et journées partagés   // 617 : bouton du haut de page   // 573 : parrainage ; vitesse de l'accueil (4 tranches)   // 568 : jeux d'Algo   // 556 : Arena   // 550 : pages face-à-face   // 549 : fiche ouverte depuis la recherche   // 546 : « Suivre ce joueur »   // 537 : + « Partager » ; 540 : pages Grand Chelem   // 536 : page d'accueil (tennis, tennis de table, badminton) ouverte par un humain
  'ticket', 'ticket_calcul', 'ticket_image', 'pp_vu', 'pp_essai', 'pp_formules', 'vestiaire',   // 1135 : page « Pourquoi prendre Plus » ; 1129 : « Passe ton ticket à l'algo »
  'nv_ouvert', 'nv_suivant', 'nv_passer', 'nv_plus']);   // 1053 (16/12/2026, Lucas : « parcours "Nouveau ici ?" ») : ouvert, écran suivant (ou fin), passé, vers Plus
const UID_OK = /^[a-z0-9_-]{5,140}$/, DOM_OK = /^[a-z0-9.-]{3,80}$/;
const appareil = (ua) => /Mobi|Android|iPhone|iPad/i.test(ua || '') ? 'mobile' : 'ordinateur';
export function nettoyerEvenements(b) {
  const out = { e: {}, f: {}, m: 0, r: null, l: null, h: false };
  if (!b || typeof b !== 'object') return out;
  for (const [k, v] of Object.entries(b.e || {}).slice(0, 30)) if (EVENEMENTS.includes(k)) out.e[k] = Math.max(0, Math.min(50, Math.floor(Number(v) || 0)));
  for (const [k, v] of Object.entries(b.f || {}).slice(0, 20)) if (UID_OK.test(k)) out.f[k] = Math.max(0, Math.min(20, Math.floor(Number(v) || 0)));
  out.m = Math.max(0, Math.min(2, Math.floor(Number(b.m) || 0)));
  if (typeof b.r === 'string') { const d = b.r.toLowerCase().replace(/^www\./, ''); if (DOM_OK.test(d)) out.r = d; }
  // 684 : provenance marquée dans le lien (?source=appli / partage / x…) : elle passe avant le nom de domaine d'origine
  if (typeof b.s === 'string' && /^[a-z0-9-]{1,20}$/.test(b.s)) out.r = '#' + b.s;
  if (b.l === 'fr' || b.l === 'en') out.l = b.l;
  out.h = b.h === 1 || b.h === true;
  return out;
}
// 28/11/2026 (paquet 536, Lucas : « nettoyer les statistiques ») — SEULS LES HUMAINS COMPTENT : la page n'envoie ses
// compteurs qu'après un signe humain (toucher, clic, touche, défilement réels, ou 20 s d'onglet visible ; jamais un
// navigateur piloté) et les marque h:1. Sans ce signe, l'envoi est seulement compté comme « écarté ». Les pages ouvertes
// côté serveur (robots compris) vont dans « bruts », à part : elles ne font plus ni visiteurs actifs, ni pays, ni
// appareils, ni provenance. Toujours sans cookie ni identifiant.
async function majJour(env, jour, f) {
  const cle = `stats/evenements/${jour}.json`;
  for (let essai = 0; essai < 4; essai++) {
    const o = await env.COFFRE.get(cle);
    let s = { jour, e: {}, f: {}, minutes: 0, u: [], actifs: 0, appareils: {}, pays: {}, langues: {}, sources: {} };
    try { if (o) s = { ...s, ...JSON.parse(await o.text()) }; } catch (e) { /* repart de zéro */ }
    f(s);
    const r = await env.COFFRE.put(cle, JSON.stringify(s), o ? { onlyIf: { etagMatches: o.etag } } : {});
    if (r) return true;
  }
  return false;
}
export async function compterOuverture(req, env, type) {
  if (!env.COFFRE || !EVENEMENTS.includes(type)) return false;
  const robot = ROBOT.test(req.headers.get('User-Agent') || '');
  return majJour(env, jourUtc(), (s) => {
    s.bruts = s.bruts || {};
    s.bruts[type] = (s.bruts[type] || 0) + 1;
    if (robot) s.bruts_robots_declares = (s.bruts_robots_declares || 0) + 1;
  });
}
export async function compterEvenements(req, env, brut) {
  if (!env.COFFRE || !env.CLE_PRIVEE || ROBOT.test(req.headers.get('User-Agent') || '')) return false;
  const x = nettoyerEvenements(brut);
  if (!Object.keys(x.e).length && !Object.keys(x.f).length && !x.m) return false;
  if (!x.h) { await majJour(env, jourUtc(), (s) => { s.ecartes = (s.ecartes || 0) + 1; }); return false; }   // 536
  if (hebergeur(req)) { await majJour(env, jourUtc(), (s) => { s.ecartes_hebergeurs = (s.ecartes_hebergeurs || 0) + 1; }); return false; }   // 741
  const jour = jourUtc(), cle = `stats/evenements/${jour}.json`, h = await empreinteJour(env, req, jour);
  const pays = String((req.cf && req.cf.country) || '').toUpperCase().slice(0, 2) || null, dev = appareil(req.headers.get('User-Agent'));
  for (let essai = 0; essai < 4; essai++) {
    const o = await env.COFFRE.get(cle);
    let s = { jour, e: {}, f: {}, minutes: 0, u: [], actifs: 0, appareils: {}, pays: {}, langues: {}, sources: {} };
    try { if (o) s = { ...s, ...JSON.parse(await o.text()) }; } catch (e) { /* repart de zéro */ }
    for (const [k, v] of Object.entries(x.e)) s.e[k] = (s.e[k] || 0) + v;
    for (const [k, v] of Object.entries(x.f)) s.f[k] = (s.f[k] || 0) + v;
    s.minutes = (s.minutes || 0) + x.m;
    if (Array.isArray(s.u) && !s.u.includes(h) && s.u.length < 50000) {          // une fois par visiteur et par jour
      s.u.push(h); s.actifs = s.u.length;
      s.appareils[dev] = (s.appareils[dev] || 0) + 1;
      if (pays) s.pays[pays] = (s.pays[pays] || 0) + 1;
      if (x.l) s.langues[x.l] = (s.langues[x.l] || 0) + 1;
      const src = x.r || 'direct'; s.sources[src] = (s.sources[src] || 0) + 1;
      const org = String((req.cf && req.cf.asOrganization) || '?').slice(0, 40);        // 741 : réseau (opérateur), pour repérer un robot
      s.reseaux = s.reseaux || {};
      if (s.reseaux[org] || Object.keys(s.reseaux).length < 300) s.reseaux[org] = (s.reseaux[org] || 0) + 1;
    } else if (x.r && Array.isArray(s.u)) {
      // provenance connue plus tard dans la journée : rien (un visiteur = une provenance, la première)
    }
    const r = await env.COFFRE.put(cle, JSON.stringify(s), o ? { onlyIf: { etagMatches: o.etag } } : {});
    if (r) return true;
  }
  return false;
}
// Le lendemain : on ne garde que les totaux (les empreintes du jour sont effacées).
export async function compacterVisites(env) {
  try {                                                         // 479 : événements, mêmes règles
    const l2 = await env.COFFRE.list({ prefix: 'stats/evenements/' });
    for (const o of l2.objects || []) {
      const jour = o.key.slice('stats/evenements/'.length, -5);
      if (jour >= jourUtc()) continue;
      const b = await env.COFFRE.get(o.key);
      try { const x = JSON.parse(await b.text()); if (Array.isArray(x.u)) { x.actifs = x.u.length; delete x.u; await env.COFFRE.put(o.key, JSON.stringify(x)); } } catch (e) { /* laissé */ }
    }
  } catch (e) { /* le lendemain */ }
  const l = await env.COFFRE.list({ prefix: 'stats/visites/' });
  for (const o of l.objects || []) {
    const jour = o.key.slice('stats/visites/'.length, -5);
    if (jour >= jourUtc()) continue;
    const b = await env.COFFRE.get(o.key);
    try {
      const x = JSON.parse(await b.text());
      if (Array.isArray(x.u)) await env.COFFRE.put(o.key, JSON.stringify({ jour, vues: x.vues || 0, uniques: x.u.length }));
    } catch (e) { /* objet illisible : laissé */ }
  }
}
// 25/11/2026 (paquet 434) : ce que le worker reçoit de TennisApi, par jour — direct (live/en_cours.json pour le jour
// en cours, prive/tennisapi_conso.json pour les jours passés) et fiches (live/compteur/<jour>.json : requêtes, octets).
export async function consoTennisApi(env) {
  const lire = async (k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
  const jours = {};
  const ajout = (jour, cle, req, oct) => { if (!jour) return; const j = jours[jour] || (jours[jour] = { jour, direct_req: 0, direct_octets: 0, fiches_req: 0, fiches_octets: 0 });
    j[cle + '_req'] += req || 0; j[cle + '_octets'] += oct || 0; };
  const h = await lire('prive/tennisapi_conso.json');
  for (const d of (h && h.direct) || []) ajout(d.jour, 'direct', d.requetes, d.octets);
  const enCours = await lire('live/en_cours.json');
  if (enCours && enCours.conso && !(h && (h.direct || []).some(d => d.jour === enCours.conso.jour)))
    ajout(enCours.conso.jour, 'direct', enCours.conso.requetes, enCours.conso.octets);
  try {
    const l = await env.COFFRE.list({ prefix: 'live/compteur/' });
    for (const o of (l.objects || []).slice(-60)) {
      const x = await lire(o.key); const jour = o.key.slice('live/compteur/'.length, -5);
      if (x) ajout(jour, 'fiches', x.n, x.o);
    }
  } catch (e) { /* rien */ }
  return Object.values(jours).sort((a, b) => (a.jour < b.jour ? -1 : 1)).slice(-30);
}
// 732 (Lucas : « d'où viennent les visiteurs ») — provenance des visiteurs humains, regroupée par famille pour
// l'entonnoir : la première provenance de chaque visiteur du jour (déjà comptée depuis 479/684), rien de nouveau n'est
// collecté. Un lien marqué (?source=…) passe avant le nom de domaine.
export const FAMILLES_SOURCES = Object.freeze(['moteurs', 'x', 'youtube', 'instagram', 'tiktok', 'facebook', 'partages', 'appli', 'direct', 'autres']);
export function familleSource(k) {
  k = String(k || '').toLowerCase();
  if (!k || k === 'direct') return 'direct';
  if (k.startsWith('#')) {
    const t = k.slice(1);
    return t === 'x' || t === 'twitter' ? 'x' : t === 'youtube' || t === 'yt' ? 'youtube' : t === 'instagram' || t === 'ig' ? 'instagram'
      : t === 'tiktok' ? 'tiktok' : t === 'facebook' || t === 'fb' ? 'facebook' : t === 'appli' ? 'appli'
      : t === 'partage' || t === 'ligue' || t === 'parrain' ? 'partages' : 'autres';
  }
  if (/(^|\.)google\.[a-z.]+$|(^|\.)bing\.com$|duckduckgo\.com$|qwant\.com$|ecosia\.org$|(^|\.)yahoo\.com$|^com\.google\.android\.googlequicksearchbox$/.test(k)) return 'moteurs';
  if (/^(x\.com|t\.co|twitter\.com|mobile\.twitter\.com|mobile\.x\.com)$/.test(k)) return 'x';
  if (/(^|\.)youtube\.com$|^youtu\.be$|^com\.google\.android\.youtube$/.test(k)) return 'youtube';
  if (/(^|\.)instagram\.com$/.test(k)) return 'instagram';
  if (/(^|\.)tiktok\.com$/.test(k)) return 'tiktok';
  if (/(^|\.)facebook\.com$|^fb\.com$|(^|\.)messenger\.com$/.test(k)) return 'facebook';
  return 'autres';
}
export function sommeSources(parJour, depuis) {
  const out = Object.fromEntries(FAMILLES_SOURCES.map((f) => [f, 0])), autres = {};
  for (const [jour, src] of Object.entries(parJour || {})) {
    if (jour < depuis) continue;
    for (const [k, n] of Object.entries(src || {})) {
      const f = familleSource(k), v = Math.max(0, Number(n) || 0); out[f] += v;
      if (f === 'autres') autres[k] = (autres[k] || 0) + v;
    }
  }
  return { ...out, autres_detail: Object.entries(autres).sort((a, b) => b[1] - a[1]).slice(0, 5) };
}
export async function entonnoir(env, maintenant = Date.now()) {
  const comptes = await listeComptes(env);
  const fenetre = (j) => {
    const depuis = jourUtc(maintenant - (j - 1) * 86400e3);
    const dans = (d) => !!d && String(d).slice(0, 10) >= depuis;
    return { depuis, comptes: comptes.filter((c) => dans(c.cree)).length,
      confirmes: comptes.filter((c) => dans(c.cree) && c.verifie).length,
      fondateurs: comptes.filter((c) => dans(c.fondateur)).length };
  };
  const visites = {};
  const l = await env.COFFRE.list({ prefix: 'stats/visites/' });
  for (const o of l.objects || []) {
    const b = await env.COFFRE.get(o.key);
    try { const x = JSON.parse(await b.text()); visites[x.jour] = { vues: x.vues || 0, uniques: x.uniques ?? (x.u || []).length }; } catch (e) { /* ignoré */ }
  }
  const humains = {}, partages = {}, sources = {}, reseaux = {}, hebergeurs = {};   // 741                             // 536 : visiteurs avec un signe humain, par jour ; 541 : partages   // 732 : provenances
  const le = await env.COFFRE.list({ prefix: 'stats/evenements/' });
  for (const o of le.objects || []) {
    const b = await env.COFFRE.get(o.key);
    try { const x = JSON.parse(await b.text()); humains[x.jour] = x.actifs ?? (x.u || []).length; partages[x.jour] = (x.e || {}).partage || 0; sources[x.jour] = x.sources || {}; reseaux[x.jour] = x.reseaux || {}; hebergeurs[x.jour] = x.ecartes_hebergeurs || 0; } catch (e) { /* ignoré */ }
  }
  const out = {};
  for (const j of [1, 7, 30]) {
    const f = fenetre(j);
    const v = Object.entries(visites).filter(([d]) => d >= f.depuis);
    out[j] = { ...f, visiteurs: v.reduce((a, [, x]) => a + x.uniques, 0), vues: v.reduce((a, [, x]) => a + x.vues, 0),
      humains: Object.entries(humains).filter(([d]) => d >= f.depuis).reduce((a, [, n]) => a + (n || 0), 0),
      partages: Object.entries(partages).filter(([d]) => d >= f.depuis).reduce((a, [, n]) => a + (n || 0), 0),
      sources: sommeSources(sources, f.depuis),
      reseaux: Object.entries(Object.entries(reseaux).filter(([d]) => d >= f.depuis).reduce((o, [, r]) => { for (const [k, n] of Object.entries(r)) o[k] = (o[k] || 0) + n; return o; }, {})).sort((a, b) => b[1] - a[1]).slice(0, 6),
      hebergeurs: Object.entries(hebergeurs).filter(([d]) => d >= f.depuis).reduce((a, [, n]) => a + (n || 0), 0) };
  }
  return { fenetres: out, tennisapi: await consoTennisApi(env), total: { comptes: comptes.length, confirmes: comptes.filter((c) => c.verifie).length,
    fondateurs: comptes.filter((c) => c.fondateur).length, plus_payes: comptes.filter((c) => c.abonne && c.paye_reel).length,
    plus_tous: comptes.filter((c) => c.abonne && !c.admin).length },
  jours: Object.entries(visites).sort().slice(-30).map(([jour, x]) => ({ jour, ...x })) };
}

// --------------------------------------------------------------------------------------------- 2. virements et factures
function vendeur(env) {
  try {
    const v = JSON.parse(env.FACTURE_VENDEUR || 'null');
    return v && v.nom && v.adresse && v.siret ? { nom: String(v.nom), adresse: String(v.adresse), siret: String(v.siret),
      mention_tva: String(v.mention_tva || 'TVA non applicable, art. 293 B du CGI') } : null;
  } catch (e) { return null; }
}
async function numeroSuivant(env, annee) {
  const cle = `factures/compteur-${annee}.json`;
  for (let essai = 0; essai < 5; essai++) {
    const o = await env.COFFRE.get(cle);
    let n = 0;
    try { if (o) n = Number(JSON.parse(await o.text()).n) || 0; } catch (e) { n = 0; }
    const r = await env.COFFRE.put(cle, JSON.stringify({ n: n + 1 }), o ? { onlyIf: { etagMatches: o.etag } } : {});
    if (r) return `F${annee}-${String(n + 1).padStart(4, '0')}`;
  }
  return null;
}
export async function trouverCompte(env, q) {
  const e = normaliser(q);
  if (e) return lire(env, await idCompte(e));
  const ref = String(q || '').trim().toUpperCase();
  if (!/^GSA-[0-9A-F]{6}$/.test(ref)) return null;
  const l = await env.COFFRE.list({ prefix: 'comptes/u/' + ref.slice(4).toLowerCase() });
  const o = (l.objects || [])[0];
  return o ? lire(env, o.key.slice('comptes/u/'.length, -5)) : null;
}
export async function virementRecu(env, b, req) {
  const v = vendeur(env);
  // 26/11/2026 (paquet 471, Lucas : « désactive le blocage facture vendeur temporairement pour que je teste ») : TANT QUE
  // le secret FACTURE_VENDEUR est absent, la case « test sans facture » de l'administration ouvre l'accès sans créer de
  // facture ni consommer de numéro. Dès que FACTURE_VENDEUR existe, la case est ignorée : facture obligatoire.
  const sansFacture = !v && b.test_sans_facture === true;
  if (!v && !sansFacture) return { ok: false, erreur: 'vendeur_absent' };
  if (!(b.formule in PAYANTES)) return { ok: false, erreur: 'formule' };
  const montant = Math.round(Number(String(b.montant || '').replace(',', '.')) * 100) / 100;
  if (!(montant > 0 && montant < 10000)) return { ok: false, erreur: 'montant' };
  const u = await trouverCompte(env, b.compte);
  if (!u) return { ok: false, erreur: 'inconnu' };
  if (b.fondateur && fondateurPerdu(u)) return { ok: false, erreur: 'fondateur_perdu' };     // 412
  // 474 : deux validations en moins de 10 minutes pour le même compte = sans doute un double appui : refus, sauf confirmation
  if (u.dernier_virement && Date.now() - Date.parse(u.dernier_virement) < 10 * 60e3 && b.confirmer_doublon !== true)
    return { ok: false, erreur: 'doublon', le: u.dernier_virement };
  // 403 : sans demande d'accès immédiat, refus sauf case « sans renonciation » (le client garde alors ses 14 jours)
  const ri = u.acces_immediat && u.acces_immediat.le ? u.acces_immediat : null;
  if (!ri && b.sans_renonciation !== true) return { ok: false, erreur: 'sans_renonciation' };
  const paye_le = /^\d{4}-\d{2}-\d{2}$/.test(b.date || '') ? b.date : jourUtc();
  if (sansFacture) return virementSansFacture(env, u, b, montant, !!ri, req);
  const num = await numeroSuivant(env, new Date().getUTCFullYear());
  if (!num) return { ok: false, erreur: 'numero' };
  const carte = b.moyen === 'carte';                                 // 554 : paiement par carte (Stripe), même chemin
  const r = await donnerAcces(env, u.email, b.formule, null, (carte ? 'carte ' : 'virement ') + num);
  if (!r.ok) return r;
  const u2 = await lire(env, u.id);
  const fondateur = !!b.fondateur;
  const f = { numero: num, emise_le: new Date().toISOString(), vendeur: v, client: { email: u2.email, reference: referenceVirement(u2) },
    designation: `Accès Plus Game Set Algo, ${PAYANTES[b.formule]}${fondateur ? ' (tarif fondateur)' : ''}${b.auto ? ', abonnement à renouvellement automatique' : ''}`,   // 1107
    periode: { du: jourUtc(), au: String(u2.acces.jusqu_au || '').slice(0, 10) }, quantite: 1, prix_unitaire: montant, total: montant,
    paiement: { moyen: carte ? 'carte bancaire (Stripe)' : 'virement bancaire', le: paye_le,
      ...(carte && b.ref_paiement ? { reference: String(b.ref_paiement).slice(0, 80) } : {}) },
    retractation: ri ? { renonciation_le: ri.le, version: ri.version } : { delai_jours: 14 } };
  await env.COFFRE.put(`factures/${num}.json`, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' } });
  u2.acces = { ...u2.acces, paye: true, montant, formule_payee: b.formule, fondateur_tarif: fondateur };
  if (fondateur && b.formule in PROMO_FONDATEUR && !u2.promo_longue) u2.promo_longue = { le: new Date().toISOString(), formule: b.formule };   // 608
  if (u2.demande) {                                                  // 407 : la demande d'abonnement est honorée
    u2.historique = [...(u2.historique || []).slice(-19), { le: new Date().toISOString(), demande: 'payee ' + num }];
    u2.demande = null;
  }
  u2.factures = [...(u2.factures || []), num];
  u2.dernier_virement = new Date().toISOString();
  u2.rappel_fin = null;
  await ecrire(env, u2);
  const lienF = `${base(req, env)}/compte/api/facture?n=${num}`;
  const corps_ = mailAccesOuvert({ jusquau: f.periode.au, formule: b.formule, montant, fondateur, url: env.SITE_URL || base(req, env), carte, auto: b.auto || null,   // 1107
    facture: htmlFacture(f, true) + `<p style="color:#666;font-size:13px;margin:8px 0">Elle reste disponible dans « Mon compte » : ${ESC(lienF)}</p>` });
  const m = await envoyerMail(env, u2.email, { sujet: `Ton accès Plus est ouvert · facture ${num} · Game Set Algo`, html: corps_.html,
    texte: `${corps_.texte}\nFacture ${num} : ${eur(montant)}.\n${lienF}` });
  await alerteAdmin(env, `${carte ? '💳 paiement carte reçu' : 'virement reçu'} ${eur(montant)} (${PAYANTES[b.formule]}) : ${masquer(u2.email)} · facture ${num}`, u2.email);
  return { ok: true, numero: num, mail: m.ok, jusqu_au: u2.acces.jusqu_au, renonciation: !!ri };
}
// 26/11/2026 (paquet 473, Lucas : « un mail plus joli qui reprend le thème du site ») — e-mail « accès Plus ouvert »
// aux couleurs du site (nuit #0E0A24, panneau #1B1342, balle #D4FF3A, cyan #2EE6FF, rose #FF4FAE). Tableaux et styles en
// ligne : seule mise en page fiable dans les messageries (Gmail, Outlook, Hotmail). Aucune cote, aucune promesse de gain.
// 1107 (21/12/2026, Lucas : « le renouvellement automatique ») : auto = { prochaine, montant, lien } quand la case
// « Renouveler automatiquement » a été cochée — le pied dit alors la date et le montant du prochain prélèvement et donne le
// lien direct de résiliation (au lieu de « Rien ne se renouvelle tout seul »).
export function mailAccesOuvert({ jusquau, formule, montant, fondateur, url, facture, carte = false, auto = null }) {
  const site = String(url || 'https://gamesetalgo.com').replace(/\/$/, '');
  const inclus = ['Le % de victoire de tous les matchs, avant le match', 'La note de fiabilité de chaque pronostic',
    'Les sets et les scores probables', 'Les statistiques prévues (aces, 1re balle, breaks…)',
    'Le direct, la simulation rejouable et « Demande à l’algo » en direct',
    '🏀 Le basket : EuroLeague, EuroCup et NBA (en rodage) — le % de l’algo, le score attendu et les stats prévues de chaque joueur',   // 818
    '⚽ Le foot : Ligue des champions, Ligue Europa, Conference League et 7 championnats — le % de l’algo, les buts attendus, les scores probables, plus ou moins de buts et les deux équipes marquent'];   // 980 ; 981
  const detail = [formule ? PAYANTES[formule] : null, montant ? eur(montant) : null, fondateur ? 'tarif fondateur' : null].filter(Boolean).join(' · ');
  const html = cadreMail({ surtitre: carte ? 'Paiement bien reçu' : 'Virement bien reçu', titre: 'Ton accès Plus est ouvert 🎾🏀⚽', site,
    corps: `<p style="margin:0 0 18px;color:#ABA3D6;font-size:15px;line-height:1.5">Merci&nbsp;! Tout l’algo est à toi, sur tous les matchs ATP, WTA et Challenger, au basket (EuroLeague, EuroCup, NBA) et au foot (Coupes d’Europe et 7 championnats).</p>`
      + MAIL_VEDETTE('Accès ouvert jusqu’au', ESC(dateFr(jusquau)), detail ? ESC(detail) : '')
      + `<p style="margin:6px 0 8px;color:#F4F1FF;font-size:15px;font-weight:bold">Ce qui est maintenant débloqué</p>` + MAIL_LISTE(inclus.map(ESC)),
    bouton: { lib: 'Voir les matchs du jour', url: site + '/' },
    apres: facture ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td bgcolor="#FFFFFF" style="background:#FFFFFF;border-radius:14px;padding:6px 12px">${facture}</td></tr></table>` : '',
    pied: auto ? [`Renouvellement automatique : prochain prélèvement de ${ESC(eur(auto.montant))} le ${ESC(dateFr(auto.prochaine))}, résiliable à tout moment en 3 clics depuis « Mon compte » (effet à la fin de la période payée).`,
      `<a href="${ESC(auto.lien)}" style="color:#ABA3D6">Résilier mon abonnement</a>`]
      : ['Rien ne se renouvelle tout seul : un e-mail te prévient avant la fin de ton accès.'] });
  const texte = [`Ton accès Plus est ouvert jusqu'au ${dateFr(jusquau)}${detail ? ' (' + detail + ')' : ''}.`, 'Merci ! Tout l’algo est à toi, sur tous les matchs ATP, WTA et Challenger, au basket (EuroLeague, EuroCup, NBA) et au foot (Coupes d’Europe et 7 championnats).',
    ...inclus.map((t) => '- ' + t), `Voir les matchs du jour : ${site}/`,
    auto ? `Renouvellement automatique : prochain prélèvement de ${eur(auto.montant)} le ${dateFr(auto.prochaine)}. Résilier (3 clics) : ${auto.lien}` : 'Rien ne se renouvelle tout seul.'].join('\n');
  return { html, texte };
}
// 471 : test sans facture (FACTURE_VENDEUR absent) — accès ouvert, aucune facture, aucun numéro, marqué sur le compte
async function virementSansFacture(env, u, b, montant, renonciation, req) {
  const carte = b.moyen === 'carte';                                 // 554
  const r = await donnerAcces(env, u.email, b.formule, null, (carte ? 'carte' : 'virement') + ' (test sans facture)');
  if (!r.ok) return r;
  const u2 = await lire(env, u.id);
  const fondateur = !!b.fondateur;
  u2.acces = { ...u2.acces, paye: true, montant, formule_payee: b.formule, fondateur_tarif: fondateur, sans_facture: true };
  if (fondateur && b.formule in PROMO_FONDATEUR && !u2.promo_longue) u2.promo_longue = { le: new Date().toISOString(), formule: b.formule };   // 608
  u2.dernier_virement = new Date().toISOString();
  if (u2.demande) {
    u2.historique = [...(u2.historique || []).slice(-19), { le: new Date().toISOString(), demande: 'payee (test sans facture)' }];
    u2.demande = null;
  }
  u2.rappel_fin = null;
  await ecrire(env, u2);
  const au = String(u2.acces.jusqu_au || '').slice(0, 10);
  const corps_ = mailAccesOuvert({ jusquau: au, formule: b.formule, montant, fondateur, url: env.SITE_URL || base(req, env), carte, auto: b.auto || null });   // 1107
  const m = await envoyerMail(env, u2.email, { sujet: 'Ton accès Plus est ouvert · Game Set Algo', html: corps_.html, texte: corps_.texte });
  await alerteAdmin(env, `${carte ? '💳 paiement carte reçu' : 'virement reçu'} ${eur(montant)} (${PAYANTES[b.formule]}) : ${masquer(u2.email)} · SANS FACTURE (FACTURE_VENDEUR absent)`, u2.email);
  return { ok: true, numero: null, sans_facture: true, mail: m.ok, jusqu_au: u2.acces.jusqu_au, renonciation };
}
// 1107 (21/12/2026, Lucas : « le renouvellement automatique des abonnements Plus, par Stripe ») — RENOUVELLEMENT REÇU
// (appelé par renouvellement.js après vérification de la signature, de l'abonnement et du montant) : l'accès est prolongé
// d'UNE période (FORMULES : 31, 92 ou 366 jours, comme un paiement unique), à partir de l'échéance précédente si l'accès
// n'a pas été coupé (jours de tolérance d'un échec de paiement compris : ils ne sont pas offerts en plus), sinon à partir
// d'aujourd'hui ; facture F2026-… sur le même compteur sans trou, avec la période, la mention de TVA et la ligne de
// renonciation (la demande d'accès immédiat vaut pour « chacun de mes paiements »). Sans FACTURE_VENDEUR : « test sans
// facture » seulement si l'appelant le demande (aucun numéro consommé). L'e-mail et l'alerte partent de renouvellement.js.
export async function renouvellementRecu(env, b, req) {
  void req;
  const v = vendeur(env), sansFacture = !v && b.test_sans_facture === true;
  if (!v && !sansFacture) return { ok: false, erreur: 'vendeur_absent' };
  if (!(b.formule in TARIFS) || !FORMULES[b.formule]) return { ok: false, erreur: 'formule' };
  const montant = Math.round(Number(String(b.montant || '').replace(',', '.')) * 100) / 100;
  if (!(montant > 0 && montant < 10000)) return { ok: false, erreur: 'montant' };
  const u = /^[0-9a-f]{16,128}$/.test(String(b.id || '')) ? await lire(env, b.id) : null;
  if (!u) return { ok: false, erreur: 'inconnu' };
  const num = sansFacture ? null : await numeroSuivant(env, new Date().getUTCFullYear());
  if (!sansFacture && !num) return { ok: false, erreur: 'numero' };
  const t = Date.now(), maintenant = new Date(t).toISOString(), a = u.acces || {};
  const fin = Date.parse(a.jusqu_au || 0) || 0;
  const depart = fin && fin + GRACE_ECHEC_J * 86400e3 >= t ? fin : t;               // sans coupure : à la suite ; sinon aujourd'hui
  const jusqu = new Date(depart + FORMULES[b.formule] * 86400e3).toISOString();
  const illimite = a.formule === 'illimite' || a.formule === 'admin';
  const fondateur = !!b.fondateur;
  u.acces = { ...a, ...(illimite ? {} : { formule: b.formule, jusqu_au: jusqu }), donne_le: maintenant, paye: true, montant, formule_payee: b.formule,
    fondateur_tarif: fondateur, ...(sansFacture ? { sans_facture: true } : {}) };
  if (!sansFacture) delete u.acces.sans_facture;
  const ri = u.acces_immediat && u.acces_immediat.le ? u.acces_immediat : null;
  let f = null;
  if (num) {
    f = { numero: num, emise_le: maintenant, vendeur: v, client: { email: u.email, reference: referenceVirement(u) },
      designation: `Accès Plus Game Set Algo, ${PAYANTES[b.formule]}${fondateur ? ' (tarif fondateur)' : ''}, renouvellement automatique`,
      periode: { du: new Date(depart).toISOString().slice(0, 10), au: jusqu.slice(0, 10) }, quantite: 1, prix_unitaire: montant, total: montant,
      paiement: { moyen: 'carte bancaire (Stripe, prélèvement automatique)', le: jourUtc(), ...(b.ref_paiement ? { reference: String(b.ref_paiement).slice(0, 80) } : {}) },
      retractation: ri ? { renonciation_le: ri.le, version: ri.version } : { delai_jours: 14 } };
    await env.COFFRE.put(`factures/${num}.json`, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' } });
    u.factures = [...(u.factures || []), num];
  }
  u.historique = [...(u.historique || []).slice(-19), { le: maintenant, formule: b.formule, jours: null, origine: `renouvellement ${num || 'sans facture'}` }];
  u.rappel_fin = null;
  await ecrire(env, u);
  return { ok: true, numero: num, sans_facture: sansFacture, facture: f, du: new Date(depart).toISOString(), jusqu_au: illimite ? a.jusqu_au : jusqu };
}
// 1100 (20/12/2026, Lucas : « paiement unique à 19,99 €, pas de droit de rétractation, facture numérotée comme les
// autres paiements ») — ACHAT À L'UNITÉ REÇU (appelé par le webhook Stripe, après vérification de la signature et du
// montant) : facture F2026-… (même compteur sans trou que les abonnements, même mention de TVA, ligne de renonciation),
// produit noté sur le compte (u.achats), e-mail au client, alerte à Lucas. L'accès Plus (u.acces) n'est JAMAIS touché.
// Sans le secret FACTURE_VENDEUR : comme pour l'abonnement (471), « test sans facture » seulement si l'appelant le
// demande (aucun numéro consommé). Un deuxième paiement du même produit (deux onglets) : facturé (l'argent est reçu),
// le produit reste le même, Lucas est prévenu pour rembourser.
export async function achatRecu(env, b, req) {
  const p = PRODUITS[b && b.produit];
  if (!p) return { ok: false, erreur: 'produit' };
  const v = vendeur(env), sansFacture = !v && b.test_sans_facture === true;
  if (!v && !sansFacture) return { ok: false, erreur: 'vendeur_absent' };
  const montant = Math.round(Number(String(b.montant || '').replace(',', '.')) * 100) / 100;
  if (montant !== p.prix) return { ok: false, erreur: 'montant' };                 // le prix du serveur, au centime
  const u = /^[0-9a-f]{16,128}$/.test(String(b.id || '')) ? await lire(env, b.id) : null;
  if (!u) return { ok: false, erreur: 'inconnu' };
  const ri = ((u.achats_renonciation || {})[b.produit]) || null;                  // les deux cases cochées avant de payer
  if (!ri && b.sans_renonciation !== true) return { ok: false, erreur: 'sans_renonciation' };
  const num = sansFacture ? null : await numeroSuivant(env, new Date().getUTCFullYear());
  if (!sansFacture && !num) return { ok: false, erreur: 'numero' };
  const maintenant = new Date().toISOString(), carte = b.moyen !== 'virement';
  const paye_le = /^\d{4}-\d{2}-\d{2}$/.test(b.date || '') ? b.date : jourUtc();
  const u2 = (await lire(env, u.id)) || u;
  const deja = !!((u2.achats || {})[b.produit]);
  if (num) {
    const f = { numero: num, emise_le: maintenant, vendeur: v, client: { email: u2.email, reference: referenceVirement(u2) },
      designation: p.designation, produit: b.produit, quantite: 1, prix_unitaire: montant, total: montant,
      paiement: { moyen: carte ? 'carte bancaire (Stripe)' : 'virement bancaire', le: paye_le,
        ...(b.ref_paiement ? { reference: String(b.ref_paiement).slice(0, 80) } : {}) },
      retractation: ri ? { renonciation_le: ri.le, version: ri.version } : { delai_jours: 14 } };
    await env.COFFRE.put(`factures/${num}.json`, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' } });
    u2.factures = [...(u2.factures || []), num];
  }
  u2.achats = { ...(u2.achats || {}) };
  if (!deja) u2.achats[b.produit] = { le: maintenant, montant, numero: num, moyen: carte ? 'carte' : 'virement',
    ...(b.ref_paiement ? { reference: String(b.ref_paiement).slice(0, 80) } : {}), ...(sansFacture ? { sans_facture: true } : {}) };
  else u2.achats[b.produit] = { ...u2.achats[b.produit], doublons: [...(u2.achats[b.produit].doublons || []), { le: maintenant, numero: num }].slice(-5) };
  if (u2.achat_en_cours && u2.achat_en_cours.produit === b.produit) delete u2.achat_en_cours;
  u2.historique = [...(u2.historique || []).slice(-19), { le: maintenant, achat: `${b.produit} ${num || 'sans facture'}${deja ? ' (doublon)' : ''}` }];
  await ecrire(env, u2);
  const site = String(env.SITE_URL || (req ? base(req, env) : 'https://gamesetalgo.com')).replace(/\/$/, '');
  const f_ = num ? JSON.parse(await (await env.COFFRE.get(`factures/${num}.json`)).text()) : null;
  const lienF = num ? `${site}/compte/api/facture?n=${num}` : null;
  const m = mailAchat({ produit: p, montant, url: site, lang: u2.lang === 'en' ? 'en' : 'fr',
    facture: f_ ? htmlFacture(f_, true) + `<p style="color:#666;font-size:13px;margin:8px 0">Elle reste disponible dans « Mon compte » : ${ESC(lienF)}</p>` : '' });
  const envoi = await envoyerMail(env, u2.email, { sujet: `${m.sujet}${num ? ' · facture ' + num : ''} · Game Set Algo`, html: m.html,
    texte: `${m.texte}${num ? `\nFacture ${num} : ${eur(montant)}.\n${lienF}` : ''}` });
  await alerteAdmin(env, `💳 achat à l'unité ${eur(montant)} (${p.designation}) : ${masquer(u2.email)} · ${num ? 'facture ' + num : 'SANS FACTURE (FACTURE_VENDEUR absent)'}${deja ? ' · DÉJÀ ACHETÉ : deuxième paiement, à rembourser' : ''}`, u2.email);
  return { ok: true, numero: num, sans_facture: sansFacture, deja, mail: envoi.ok };
}
// 1100 : e-mail « ton étude est disponible » (thème du site) ; le texte ne cite ni cote ni book (seule la facture jointe porte
// le libellé demandé par Lucas, comme sur la page « Mon compte »)
export function mailAchat({ produit, montant, url, facture = '', lang = 'fr' }) {
  const site = String(url || 'https://gamesetalgo.com').replace(/\/$/, ''), fr = lang !== 'en';
  const nom = produit.nom_public[fr ? 'fr' : 'en'], lien = site + produit.page + (fr ? '' : '?lang=en');
  const sujet = fr ? 'Ton étude est disponible' : 'Your study is ready';
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Paiement bien reçu' : 'Payment received', titre: sujet + ' 📊', site,
    // 1103 (21/12/2026, Lucas : « ça peut s'arrêter du jour au lendemain ») : même promesse que la page, sans engagement de durée
    corps: MAIL_P(ESC(fr ? `Merci ! ${nom} : ${eur(montant)}, paiement unique. Le rapport est ouvert sur ton compte ; il se met à jour automatiquement chaque semaine tant que les données sont collectées (date de la dernière édition affichée).`
      : `Thank you! ${nom}: ${eur(montant).replace(',', '.')}, one-off payment. The report is open on your account; it updates automatically every week while the data is being collected (date of the latest edition shown).`))
      + MAIL_P(ESC(fr ? 'Pour le garder hors ligne : bouton « Télécharger en PDF » en haut du rapport.' : 'To keep it offline: “Download as PDF” button at the top of the report.')),
    bouton: { lib: fr ? 'Ouvrir le rapport' : 'Open the report', url: lien },
    apres: facture ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td bgcolor="#FFFFFF" style="background:#FFFFFF;border-radius:14px;padding:6px 12px">${facture}</td></tr></table>` : '',
    pied: [fr ? 'Paiement unique : rien ne se renouvelle. Cet achat n’ouvre pas d’accès Plus.' : 'One-off payment: nothing renews. This purchase does not open Plus access.'] });
  return { sujet, html, texte: `${sujet}.\n${nom} : ${eur(montant)}.\n${fr ? 'Ouvrir le rapport' : 'Open the report'} : ${lien}` };
}
const dateFr = (d) => String(d || '').slice(0, 10).split('-').reverse().join('/');
// 403 : la facture dit ce qu'il en est du droit de rétractation (anciennes factures : rien)
export function ligneRetractation(f) {
  const r = f.retractation;
  if (!r) return '';
  const t = r.renonciation_le
    ? `Accès immédiat demandé par le client le ${dateFr(r.renonciation_le)}, avec renonciation au droit de rétractation (Code de la consommation, art. L221-28).`
    : `Droit de rétractation : ${r.delai_jours || 14} jours à compter du paiement.`;
  return `<p style="margin:6px 0 0;color:#555;font-size:13px">${ESC(t)}</p>`;
}
// 1100 (20/12/2026, Lucas : « vendre l'étude Kalshi en paiement unique ») : un achat à l'unité n'a pas de période
// (f.periode absent) : la ligne « du … au … » n'est alors pas écrite.
export function htmlFacture(f, mail = false) {
  const v = f.vendeur, l = (t) => ESC(t).replace(/\n/g, '<br>');
  const td = 'style="padding:8px;border-bottom:1px solid #ddd"';
  return `<div style="font-family:Arial,sans-serif;color:#14102e;${mail ? '' : 'max-width:720px;margin:24px auto;padding:24px'}">
<h2 style="margin:0 0 4px">Facture ${ESC(f.numero)}</h2><p style="margin:0;color:#555">Émise le ${ESC(dateFr(f.emise_le))}</p>
<table style="width:100%;margin:18px 0;border-collapse:collapse"><tr><td style="vertical-align:top;width:50%"><b>Vendeur</b><br>${l(v.nom)}<br>${l(v.adresse)}<br>SIRET ${ESC(v.siret)}</td>
<td style="vertical-align:top"><b>Client</b><br>${ESC(f.client.email)}<br><span style="color:#555">Réf. ${ESC(f.client.reference)}</span></td></tr></table>
<table style="width:100%;border-collapse:collapse"><tr style="background:#f1eefc"><th ${td} align="left">Désignation</th><th ${td}>Qté</th><th ${td} align="right">Prix unitaire</th><th ${td} align="right">Total</th></tr>
<tr><td ${td}>${ESC(f.designation)}${f.periode ? `<br><small style="color:#555">du ${ESC(dateFr(f.periode.du))} au ${ESC(dateFr(f.periode.au))}</small>` : ''}</td><td ${td} align="center">${f.quantite}</td><td ${td} align="right">${eur(f.prix_unitaire)}</td><td ${td} align="right">${eur(f.total)}</td></tr>
<tr><td colspan="3" ${td} align="right"><b>Total à payer</b></td><td ${td} align="right"><b>${eur(f.total)}</b></td></tr></table>
<p style="margin:14px 0 0">${ESC(v.mention_tva)}</p><p style="margin:6px 0 0">Payée par ${ESC(f.paiement.moyen)} le ${ESC(dateFr(f.paiement.le))}.</p>${ligneRetractation(f)}</div>`;
}
async function lireFacture(env, n) {
  if (!/^F\d{4}-\d{4,6}$/.test(String(n || ''))) return null;
  const o = await env.COFFRE.get(`factures/${n}.json`);
  try { return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; }
}
export function pageFacture(f) {
  return new Response(`<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Facture ${ESC(f.numero)}</title><style>@media print{button{display:none}}body{background:#fff;margin:0}</style></head><body>
${htmlFacture(f)}<p style="text-align:center"><button onclick="print()" style="font:16px Arial;padding:10px 16px">Imprimer / enregistrer en PDF</button></p></body></html>`,
  { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex',
    'X-Frame-Options': 'DENY', 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'" } });
}
// Le client voit ses factures (cookie) ; l'administration voit toutes.
export async function factureClient(req, env, url) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const n = url.searchParams.get('n');
  if (!(u.factures || []).includes(n)) return rep({ ok: false, erreur: 'inconnu' }, 404);
  const f = await lireFacture(env, n);
  return f ? pageFacture(f) : rep({ ok: false, erreur: 'inconnu' }, 404);
}
export async function listeFactures(env) {
  const out = [];
  const l = await env.COFFRE.list({ prefix: 'factures/F' });
  for (const o of l.objects || []) {
    const f = await lireFacture(env, o.key.slice('factures/'.length, -5));
    if (f) out.push({ numero: f.numero, emise_le: f.emise_le, email: f.client.email, total: f.total, designation: f.designation });
  }
  return out.sort((a, b) => b.numero.localeCompare(a.numero));
}
export async function adminVentes(req, env, url) {
  const p = url.pathname;
  if (p === '/compte/admin/api/entonnoir' && req.method === 'GET') return rep({ ok: true, ...(await entonnoir(env)) });
  if (p === '/compte/admin/api/factures' && req.method === 'GET') return rep({ ok: true, vendeur: !!vendeur(env), factures: await listeFactures(env) });
  if (p === '/compte/admin/facture' && req.method === 'GET') {
    const f = await lireFacture(env, url.searchParams.get('n'));
    return f ? pageFacture(f) : rep({ ok: false, erreur: 'inconnu' }, 404);
  }
  if (p === '/compte/admin/api/ouverture' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    const b = await corps(req);
    if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
    const r = await ouverture(env, b, req);
    return rep(r, r.ok ? 200 : 400);
  }
  if (p === '/compte/admin/api/virement' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    const b = await corps(req);
    if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
    const r = await virementRecu(env, b, req);
    if (r.ok && !r.sans_facture) {                                  // 1108 : compteur agrégé (pas les essais sans facture)
      try { const u = await trouverCompte(env, b.compte); await noter(env, 'abo', { src: u && (sourceValide(u.source) || sourceDOrigine(u.origine)), formule: b.formule, mode: 'unique', montant: Number(String(b.montant || '').replace(',', '.')) }); } catch (e) { /* jamais bloquant */ }
    }
    return rep(r, r.ok ? 200 : 400);
  }
  return null;
}

// --------------------------------------------------------------------------------------------- 3. rappels de fin d'accès
function coordonnees(env) {
  try { const v = JSON.parse(env.VIREMENT || 'null'); return v && v.iban ? v : null; } catch (e) { return null; }
}
export function messageRappel(u, env, url) {
  const fin = dateFr(u.acces.jusqu_au), ref = referenceVirement(u), c = coordonnees(env);
  const banque = c ? `Pour le prolonger, fais un virement${u.acces.montant ? ' de ' + eur(u.acces.montant) : ''} à :\nTitulaire : ${c.titulaire || ''}\nIBAN : ${c.iban}${c.bic ? '\nBIC : ' + c.bic : ''}\nLibellé (important) : ${ref}`
    : `Pour le prolonger, réponds à ce message ou écris-nous : ta référence de virement est ${ref}.`;
  // 412 : un fondateur sait jusqu'à quand il garde son tarif
  const ft = finTarifFondateur(u);
  const garde = ft ? `\nPour garder ton tarif fondateur, paie au plus tard le ${dateFr(ft)}.` : '';
  const lignes = banque.split('\n');
  return { sujet: `Ton accès Plus se termine le ${fin}`,
    html: cadreMail({ surtitre: 'Bientôt la fin', titre: `Ton accès Plus se termine le ${fin}`, site: url,
      corps: MAIL_P("Merci d'avoir soutenu Game Set Algo. Le virement ne se renouvelle pas tout seul.")
        + (c ? MAIL_P(ESC(lignes[0])) + MAIL_BOITE(lignes.slice(1).map(ESC)) : MAIL_P(ESC(lignes.join(' '))))
        + (garde ? MAIL_FORT(ESC(garde.trim())) : '') + MAIL_P("L'accès est prolongé dès réception (un virement instantané arrive en quelques secondes)."),
      bouton: { lib: 'Ouvrir mon compte', url: url.replace(/\/$/, '') + '/#plus' } }),
    texte: `Ton accès Plus se termine le ${fin}.\n${banque}${garde}\n\n${url}` };
}
export async function rappels(env, maintenant = Date.now()) {
  let n = 0, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      const a = (u && u.acces) || {};
      if (!a.paye || !a.jusqu_au || u.rappel_fin === a.jusqu_au || !abonne(u, maintenant)) continue;
      // 1107 : un renouvellement automatique en cours a ses propres e-mails (rappel avant échéance, reçu, échec)
      const ab = u.abonnement;
      if (ab && ab.renouvellement && (ab.statut === 'actif' || ab.statut === 'echec')) continue;
      if (Date.parse(a.jusqu_au) - maintenant > RAPPEL_J * 86400e3) continue;
      const m = await envoyerMail(env, u.email, messageRappel(u, env, String(env.SITE_URL || 'https://gamesetalgo.com')));
      if (m.ok) { u.rappel_fin = a.jusqu_au; await ecrire(env, u); n++; }
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  if (n) await alerte(env, `${n} rappel(s) de fin d'accès envoyé(s)`);
  return n;
}
// --------------------------------------------------------------------------------------------- 4. ouverture fondateurs
// 24/11/2026 (paquet 405, Lucas : « fais 1-2-3 ») : depuis /compte/admin, l'e-mail d'ouverture part aux 100 premières
// places de la liste d'attente (comptes confirmés, ordre de réservation), par lots (limites du worker et quota Brevo).
// Chaque e-mail est personnel : n° de place, prix fondateur, référence de virement, coordonnées bancaires (secret
// VIREMENT), lien vers la section Plus pour demander l'accès immédiat, lien vers les conditions de vente. Un compte
// déjà prévenu ne l'est pas deux fois. Refus sans vendeur (FACTURE_VENDEUR) ou sans coordonnées (VIREMENT).
export const PLACES_FONDATEUR = 100, PRIX_FONDATEUR = 9.99, LOT_OUVERTURE = 25, DELAI_FONDATEUR_J = 7;
export async function fondateursOrdonnes(env) {
  const L = [];
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      // 474 (Lucas : « les 100 premiers sont automatiquement fondateurs ») : tous les comptes confirmés, sauf admin,
      // dans l'ordre de création ; plus de réservation à faire
      if (u && u.verifie && !estAdmin(u) && !u.desactive) L.push(u);   // 971 : un compte désactivé n'est pas fondateur
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  const cle = (u) => (u.fondateur_place ? '0' + String(u.fondateur_place).padStart(4, '0') : '1') + String(u.cree || '');
  return L.sort((a, b) => cle(a).localeCompare(cle(b)) || String(a.id).localeCompare(String(b.id)));
}
// 474 : place fondateur attribuée une fois pour toutes (confirmation de l'adresse, ou première visite d'un compte
// confirmé avant) ; une place déjà donnée ne change jamais. Retourne vrai si le compte a changé (à écrire).
export async function attribuerFondateur(env, u) {
  if (!u || !u.verifie || estAdmin(u) || u.fondateur_place || u.fondateur_calcule) return false;
  const L = await fondateursOrdonnes(env);
  const pris = new Set(L.filter((x) => x.fondateur_place).map((x) => x.fondateur_place));
  const sansPlace = L.filter((x) => !x.fondateur_place);
  const i = sansPlace.findIndex((x) => x.id === u.id);
  const maintenant = new Date().toISOString();
  u.fondateur_calcule = maintenant;
  if (i >= 0 && pris.size + i < PLACES_FONDATEUR) {
    let n = 0, k = -1;
    while (k < i) { n++; if (!pris.has(n)) k++; }         // i-ème numéro libre
    u.fondateur_place = n;
    u.fondateur = u.fondateur || { le: maintenant, auto: true };
    u.historique = [...(u.historique || []).slice(-19), { le: maintenant, fondateur: 'place ' + n + ' (automatique)' }];
  }
  return true;
}
// 05/12/2026 (paquet 702, Lucas : « modifie pour intégrer le paiement par carte ») — quand la carte est ouverte (secrets
// Stripe), l'e-mail propose d'abord la CARTE (section Plus → « accès immédiat » → « Payer par carte », au tarif
// fondateur : stripe.js reprend la place), puis le virement en second choix (si les coordonnées existent).
// Même test que stripe.carteActive (recopié ici : stripe.js importe déjà ce module).
const carteOuverte = (env) => !!(env && /^(sk|rk)_(test|live)_/.test(String(env.STRIPE_SECRET_KEY || '')) && String(env.STRIPE_WEBHOOK_SECRET || '').startsWith('whsec_'));
export function mailOuverture(u, place, c, url, carte = false) {
  const fr = u.lang !== 'en', ref = referenceVirement(u), prix = eur(PRIX_FONDATEUR);
  const prixEn = '€' + PRIX_FONDATEUR.toFixed(2);
  const banque = !c ? [] : fr ? [`Titulaire : ${c.titulaire || ''}`, `IBAN : ${c.iban}`, ...(c.bic ? [`BIC : ${c.bic}`] : []), `Montant : ${prix}`, `Libellé (important) : ${ref}`]
    : [`Account holder: ${c.titulaire || ''}`, `IBAN: ${c.iban}`, ...(c.bic ? [`BIC: ${c.bic}`] : []), `Amount: ${prixEn}`, `Reference (important): ${ref}`];
  const T = fr ? {
    sujet: `L'accès Plus est ouvert : ta place fondateur n° ${place}`,
    intro: `L'accès Plus de Game Set Algo est ouvert, et ton compte fait partie des ${PLACES_FONDATEUR} premiers : tu es fondateur (place n° ${place}).`,
    prix: `Ton tarif : ${prix} par mois, à vie, tant que tu renouvelles chaque mois au plus tard ${DELAI_FONDATEUR_J} jours après la fin du précédent. Rien ne se renouvelle tout seul.`,
    e1: "1. Dans la section Plus du site (connecté à ton compte), coche les deux cases « accès immédiat » : ton accès s'ouvrira dès réception du virement.",
    e2: '2. Fais un virement :', e3: "Ton accès s'ouvre dès réception (un virement instantané arrive en quelques secondes) et la facture part par e-mail.",
    bouton: 'Ouvrir la section Plus', cgv: 'Conditions de vente', fin: "Les pronostics restent des probabilités, sans conseil de pari." }
    : {
      sujet: `Plus access is open: your founder spot no. ${place}`,
      intro: `Game Set Algo Plus access is open, and your account is one of the first ${PLACES_FONDATEUR}: you are a founder (spot no. ${place}).`,
      prix: `Your price: ${prixEn} a month, for life, as long as you renew each month no later than ${DELAI_FONDATEUR_J} days after the previous one ends. Nothing renews by itself.`,
      e1: '1. In the Plus section of the site (logged in), tick the two "immediate access" boxes: your access will open as soon as the transfer arrives.',
      e2: '2. Make a bank transfer:', e3: 'Access opens on receipt (an instant transfer arrives within seconds) and the invoice is emailed to you.',
      bouton: 'Open the Plus section', cgv: 'Terms of sale', fin: 'Forecasts remain probabilities, never betting advice.' };
  const lienPlus = url.replace(/\/$/, '') + '/#plus', lienCgv = url.replace(/\/$/, '') + '/#cgv';
  const vedette = MAIL_VEDETTE(fr ? 'Ton tarif fondateur' : 'Your founder price', ESC(fr ? `${prix} / mois` : `${prixEn} / month`), ESC(T.prix));
  if (carte) {                                                     // 702 : carte d'abord, virement ensuite
    const K = fr ? {
      c1: "Par carte (le plus simple) : dans la section Plus du site, connecté à ton compte, coche « accès immédiat » puis touche « Payer par carte ». Le tarif fondateur s'applique tout seul, ton accès s'ouvre dès le paiement et la facture part par e-mail.",
      c2: 'Ou par virement, avec ces coordonnées :', c3: "Coche aussi « accès immédiat » dans la section Plus : ton accès s'ouvre dès réception du virement.",
      bouton: 'Payer par carte' }
      : {
        c1: 'By card (the simplest): in the Plus section of the site, logged in, tick "immediate access" then tap "Pay by card". The founder price applies automatically, your access opens as soon as you pay and the invoice is emailed to you.',
        c2: 'Or by bank transfer, with these details:', c3: 'Also tick "immediate access" in the Plus section: your access opens as soon as the transfer arrives.',
        bouton: 'Pay by card' };
    const vir = banque.length ? MAIL_P(ESC(K.c2)) + MAIL_BOITE(banque.map(ESC)) + MAIL_P(ESC(K.c3)) : '';
    const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? `Fondateur n° ${place}` : `Founder no. ${place}`, titre: T.sujet, site: url,
      corps: MAIL_P(ESC(T.intro)) + vedette + MAIL_P(ESC(K.c1)) + vir, bouton: { lib: K.bouton, url: lienPlus }, pied: [ESC(T.fin)] });
    return { sujet: T.sujet, html, texte: [T.intro, T.prix, K.c1, lienPlus, ...(banque.length ? [K.c2, ...banque, K.c3] : []), `${T.cgv} : ${lienCgv}`].join('\n') };
  }
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? `Fondateur n° ${place}` : `Founder no. ${place}`, titre: T.sujet, site: url,
    corps: MAIL_P(ESC(T.intro)) + vedette
      + MAIL_P(ESC(T.e1)) + MAIL_P(ESC(T.e2)) + MAIL_BOITE(banque.map(ESC)) + MAIL_P(ESC(T.e3)),
    bouton: { lib: T.bouton, url: lienPlus }, pied: [ESC(T.fin)] });
  return { sujet: T.sujet, html, texte: [T.intro, T.prix, T.e1, lienPlus, T.e2, ...banque, T.e3, `${T.cgv} : ${lienCgv}`].join('\n') };
}
export async function ouverture(env, b, req) {
  if (!vendeur(env)) return { ok: false, erreur: 'vendeur_absent' };
  const c = coordonnees(env), carte = carteOuverte(env);               // 702 : la carte suffit, le virement devient facultatif
  if (!c && !carte) return { ok: false, erreur: 'coordonnees_absentes' };
  const L = (await fondateursOrdonnes(env)).slice(0, PLACES_FONDATEUR);
  const url = String(env.SITE_URL || 'https://gamesetalgo.com');      // les liens de l'e-mail vont toujours au site
  if (b.mode === 'apercu') {
    if (!L.length) return { ok: false, erreur: 'aucun_fondateur' };
    const m = mailOuverture(L[0], 1, c, url, carte);
    return { ok: true, sujet: m.sujet, html: m.html, places: L.length, deja: L.filter((u) => u.ouverture_envoyee).length };
  }
  if (b.mode !== 'envoyer') return { ok: false, erreur: 'requete' };
  let envoyes = 0, arret = null;
  for (let i = 0; i < L.length && envoyes < LOT_OUVERTURE; i++) {
    const u = L[i];
    if (u.ouverture_envoyee) continue;
    const m = await envoyerMail(env, u.email, mailOuverture(u, u.fondateur_place || i + 1, c, url, carte));
    if (!m.ok) { arret = m.raison; break; }
    u.fondateur_place = u.fondateur_place || i + 1;      // 474 : une place déjà attribuée ne change jamais
    u.ouverture_envoyee = new Date().toISOString();
    u.historique = [...(u.historique || []).slice(-19), { le: u.ouverture_envoyee, fondateur: 'ouverture ' + (i + 1) }];
    await ecrire(env, u);
    envoyes++;
  }
  const restants = L.filter((u) => !u.ouverture_envoyee).length;
  if (envoyes) await alerte(env, `ouverture fondateurs : ${envoyes} e-mail(s) envoyé(s), ${restants} restant(s)`);
  return { ok: true, envoyes, restants, places: L.length, arret };
}

// --------------------------------------------------------------------------------------------- 5. demande d'abonnement
// 24/11/2026 (paquet 407, Lucas : « si on se connecte sur le site, que quelqu'un puisse faire une demande d'abonnement »).
// Un compte confirmé choisit sa formule dans la section Plus. Le montant est fixé ICI (jamais celui envoyé par le
// navigateur) : TARIFS, ou 9,99 € au mois pour une place fondateur parmi les 100 premières (rang calculé à la demande).
// La demande est gardée sur le compte, l'e-mail part au client (formule, montant, référence, coordonnées si le secret
// VIREMENT existe, sinon « coordonnées envoyées par e-mail »), une alerte Telegram part à Lucas ; l'administration la
// montre et préremplit « Virement reçu ». Le client peut l'annuler ou en changer tant qu'elle n'est pas payée.
export function montantDemande(formule, place, promoUtilisee = false, t = Date.now()) {   // promoUtilisee : gardé, sans effet depuis 1043
  if (!(formule in TARIFS)) return null;
  const fond = !!place && place <= PLACES_FONDATEUR;
  if (fond && formule === 'mois') return PRIX_FONDATEUR;
  if (fond && formule in PROMO_FONDATEUR) return PROMO_FONDATEUR[formule];                  // 1043 : à chaque achat
  if (formule in LANCEMENT && lancementActif(t)) return LANCEMENT[formule];                 // 1043 : offre de lancement
  return TARIFS[formule];
}
export const estPrixFondateur = (formule, montant) =>                                         // 608
  (formule === 'mois' && montant === PRIX_FONDATEUR) || (formule in PROMO_FONDATEUR && montant === PROMO_FONDATEUR[formule]);
export function mailDemande(u, d, c, url) {
  const fr = u.lang !== 'en', ref = referenceVirement(u);
  const lib = fr ? { semaine: '1 semaine', mois: '1 mois', trimestre: '3 mois', annee: '1 an' } : { semaine: '1 week', mois: '1 month', trimestre: '3 months', annee: '1 year' };
  const m = fr ? eur(d.montant) : '€' + d.montant.toFixed(2);
  const banque = c ? (fr ? [`Titulaire : ${c.titulaire || ''}`, `IBAN : ${c.iban}`, ...(c.bic ? [`BIC : ${c.bic}`] : []), `Montant : ${m}`, `Libellé (important) : ${ref}`]
    : [`Account holder: ${c.titulaire || ''}`, `IBAN: ${c.iban}`, ...(c.bic ? [`BIC: ${c.bic}`] : []), `Amount: ${m}`, `Reference (important): ${ref}`]) : null;
  const T = fr ? { sujet: `Ta demande d'abonnement : ${lib[d.formule]}, ${m}`,
    intro: `Merci ! Ta demande d'accès Plus est bien enregistrée : ${lib[d.formule]}, ${m}${d.fondateur ? ' (tarif fondateur)' : ''}.`,
    pay: banque ? 'Pour la finaliser, fais un virement :' : `Les coordonnées du virement t'arrivent par e-mail très vite. Ta référence : ${ref}.`,
    ri: "Pour que l'accès s'ouvre dès réception du virement, coche les deux cases « accès immédiat » dans la section Plus.",
    fin: "Rien ne se renouvelle tout seul. Tu peux annuler ta demande dans la section Plus tant qu'elle n'est pas payée.", cgv: 'Conditions de vente',
    aide: "Un problème ? Réponds simplement à cet e-mail (support@gamesetalgo.com), ou touche « Un problème ? Écris-nous » dans « Mon compte »." }
    : { sujet: `Your subscription request: ${lib[d.formule]}, ${m}`,
      intro: `Thank you! Your Plus access request is saved: ${lib[d.formule]}, ${m}${d.fondateur ? ' (founder price)' : ''}.`,
      pay: banque ? 'To complete it, make a bank transfer:' : `Transfer details will reach you by email very soon. Your reference: ${ref}.`,
      ri: 'For access to open as soon as the transfer arrives, tick the two "immediate access" boxes in the Plus section.',
      fin: 'Nothing renews by itself. You can cancel your request in the Plus section until it is paid.', cgv: 'Terms of sale',
      aide: 'A problem? Just reply to this email (support@gamesetalgo.com), or tap "A problem? Write to us" in "My account".' };
  const lienCgv = url.replace(/\/$/, '') + '/#cgv';
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? "Demande d'abonnement" : 'Subscription request', titre: T.sujet, site: url,
    corps: MAIL_P(ESC(T.intro)) + MAIL_P(ESC(T.pay)) + (banque ? MAIL_BOITE(banque.map(ESC)) : '') + (d.acces_immediat ? '' : MAIL_FORT(ESC(T.ri))),
    bouton: { lib: fr ? 'Ouvrir la section Plus' : 'Open the Plus section', url: url.replace(/\/$/, '') + '/#plus' }, pied: [ESC(T.fin), ESC(T.aide)] });
  void lienCgv;
  return { sujet: T.sujet, html, texte: [T.intro, T.pay, ...(banque || []), d.acces_immediat ? '' : T.ri, T.fin, T.aide, `${T.cgv} : ${lienCgv}`].filter(Boolean).join('\n') };
}
// 24/11/2026 (paquet 412, Lucas) — conditions de vente, art. 3 : le tarif fondateur est garanti tant que chaque nouveau
// mois est payé au plus tard DELAI_FONDATEUR_J jours après la fin du précédent. Un accès payé au tarif fondateur, fini
// depuis plus longtemps, le fait perdre pour de bon (u.fondateur_perdu, gardé sur le compte). Le premier paiement d'une
// place fondateur n'a pas de délai (aucun accès payé avant).
// 26/11/2026 (paquet 484, Lucas : « les futurs abonnés reçoivent les informations par mail ») — le site n'affiche plus
// jamais le RIB : « Renvoyer l'e-mail » renvoie l'e-mail de la demande en cours (montant, coordonnées, référence).
// Une fois toutes les 10 minutes au plus par compte.
export const RIB_DELAI_MIN = 10;
export async function renvoyerRib(req, env) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie || !u.demande) return rep({ ok: false, erreur: 'requete' }, 400);
  if (u.rib_envoye && Date.now() - Date.parse(u.rib_envoye) < RIB_DELAI_MIN * 60e3) return rep({ ok: false, erreur: 'attente' }, 429);
  u.rib_envoye = new Date().toISOString();
  await ecrire(env, u);
  const url = String(env.SITE_URL || 'https://gamesetalgo.com');
  let mail = { ok: false };
  try { mail = await envoyerMail(env, u.email, mailDemande(u, { ...u.demande, acces_immediat: !!u.acces_immediat }, coordonnees(env), url)); } catch (e) { /* signalé */ }
  return rep({ ok: !!mail.ok, erreur: mail.ok ? undefined : 'defaut' });
}

export function fondateurPerdu(u, maintenant = Date.now()) {
  if (!u) return false;
  if (u.fondateur_perdu) return true;
  const a = u.acces || {};
  if (!a.paye || !a.fondateur_tarif || !a.jusqu_au) return false;
  return Date.parse(a.jusqu_au) + DELAI_FONDATEUR_J * 86400e3 < maintenant;
}
export const finTarifFondateur = (u) => {
  const a = (u && u.acces) || {};
  return a.paye && a.fondateur_tarif && a.jusqu_au ? new Date(Date.parse(a.jusqu_au) + DELAI_FONDATEUR_J * 86400e3).toISOString() : null;
};
async function rangFondateur(env, u) {
  if (u.fondateur_place) return u.fondateur_place;
  await attribuerFondateur(env, u);          // 474 : automatique ; le compte est écrit par l'appelant
  return u.fondateur_place || null;
}
// 554 : le cœur de la demande, partagé avec le paiement par carte (stripe.js) — montant fixé ICI (tarifs, place
// fondateur, tarif perdu) ; la demande est notée sur le compte (l'appelant l'écrit). deja : même demande déjà en cours.
export async function fixerDemande(env, u, formule, maintenant = new Date().toISOString()) {
  const perdu = fondateurPerdu(u);
  if (perdu && !u.fondateur_perdu) {
    u.fondateur_perdu = maintenant;
    u.historique = [...(u.historique || []).slice(-19), { le: maintenant, fondateur: 'tarif perdu (renouvellement en retard)' }];
  }
  const place = perdu ? null : await rangFondateur(env, u);
  const montant = montantDemande(formule, place, !!u.promo_longue, Date.parse(maintenant) || Date.now());
  const fondateur = !!place && place <= PLACES_FONDATEUR && estPrixFondateur(formule, montant);   // 1043 : l'offre de lancement n'est pas un tarif fondateur
  if (u.demande && u.demande.formule === formule && u.demande.montant === montant) return { montant, fondateur, place, deja: true };
  if (fondateur && !u.fondateur_place) u.fondateur_place = place;
  u.demande = { le: maintenant, formule, montant, fondateur };
  u.historique = [...(u.historique || []).slice(-19), { le: maintenant, demande: `${formule} ${montant}` }];
  try { await noterARelancer(env, u); } catch (e) { /* la relance retrouvera la demande au prochain rebalayage */ }
  return { montant, fondateur, place, deja: false };
}

// --------------------------------------------------------------------------------------------- 6. relance à 48 h
// 30/11/2026 (paquet 579, Lucas : « je n'ai toujours pas reçu le virement de l'abonné qui souhaitait prendre une
// semaine ; il faut lui envoyer un mail automatiquement si l'accès Plus n'est pas activé sous 48 h ») — chaque heure,
// une demande d'abonnement de plus de RELANCE_H heures, toujours là (ni payée, ni annulée), sur un compte confirmé
// sans accès Plus en cours, reçoit UN e-mail de relance (un seul par demande : u.relance_demande = date de la demande),
// avec les coordonnées du virement, la référence, « déjà payé ? réponds à ce message » et « tu peux annuler ».
// Lucas est prévenu (alerte du site). Index des demandes à surveiller : comptes/relances_demandes.json (identifiant →
// date de la demande) ; s'il n'existe pas encore, il est construit une fois en parcourant les comptes.
export const RELANCE_H = 48;
const CLE_RELANCES = 'comptes/relances_demandes.json';
async function noterARelancer(env, u) {
  if (!env.COFFRE || !u || !u.id || !u.demande) return;
  const idx = (await lireJson_(env, CLE_RELANCES)) || null;
  if (!idx) return;                                              // pas encore construit : le premier passage verra la demande
  idx[u.id] = u.demande.le;
  await env.COFFRE.put(CLE_RELANCES, JSON.stringify(idx));
}
export function mailRelanceDemande(u, c, url) {
  const fr = u.lang !== 'en', d = u.demande, ref = referenceVirement(u);
  const lib = fr ? { semaine: '1 semaine', mois: '1 mois', trimestre: '3 mois', annee: '1 an' } : { semaine: '1 week', mois: '1 month', trimestre: '3 months', annee: '1 year' };
  const m = fr ? eur(d.montant) : '€' + Number(d.montant).toFixed(2);
  const quand = fr ? dateFr(d.le) : String(d.le || '').slice(0, 10);
  const banque = c ? (fr ? [`Titulaire : ${c.titulaire || ''}`, `IBAN : ${c.iban}`, ...(c.bic ? [`BIC : ${c.bic}`] : []), `Montant : ${m}`, `Libellé (important) : ${ref}`]
    : [`Account holder: ${c.titulaire || ''}`, `IBAN: ${c.iban}`, ...(c.bic ? [`BIC: ${c.bic}`] : []), `Amount: ${m}`, `Reference (important): ${ref}`]) : null;
  const T = fr ? {
    sujet: 'Ton accès Plus attend ton virement',
    intro: `Ta demande d'accès Plus du ${quand} (${lib[d.formule]}, ${m}) est bien enregistrée, mais nous n'avons pas encore reçu ton virement : l'accès n'est donc pas ouvert.`,
    pay: banque ? 'Pour l\'ouvrir, fais un virement :' : `Pour l'ouvrir, fais un virement avec la référence ${ref} dans le libellé.`,
    deja: `Tu as déjà fait le virement ? Réponds simplement à ce message en indiquant sa date et le libellé utilisé : nous vérifions tout de suite. Sans la référence ${ref} dans le libellé, nous ne pouvons pas le relier à ton compte.`,
    annuler: "Tu ne veux plus de l'accès Plus ? Annule la demande dans la section Plus : rien n'est dû.",
    aide: 'Un problème ? Réponds à cet e-mail (support@gamesetalgo.com).' }
    : {
    sujet: 'Your Plus access is waiting for your transfer',
    intro: `Your Plus access request of ${quand} (${lib[d.formule]}, ${m}) is saved, but we have not received your bank transfer yet, so access is not open.`,
    pay: banque ? 'To open it, make a bank transfer:' : `To open it, make a bank transfer with the reference ${ref}.`,
    deja: `Already paid? Just reply to this email with the date and the reference you used: we will check right away. Without the reference ${ref}, we cannot link the transfer to your account.`,
    annuler: "Changed your mind? Cancel the request in the Plus section: nothing is owed.",
    aide: 'A problem? Reply to this email (support@gamesetalgo.com).' };
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Demande en attente' : 'Pending request', titre: T.sujet, site: url,
    corps: MAIL_P(ESC(T.intro)) + MAIL_P(ESC(T.pay)) + (banque ? MAIL_BOITE(banque.map(ESC)) : '') + MAIL_FORT(ESC(T.deja)),
    bouton: { lib: fr ? 'Ouvrir la section Plus' : 'Open the Plus section', url: url.replace(/\/$/, '') + '/#plus' }, pied: [ESC(T.annuler), ESC(T.aide)] });
  return { sujet: T.sujet, html, texte: [T.intro, T.pay, ...(banque || []), T.deja, T.annuler, T.aide, url].join('\n') };
}
export async function relancesDemandes(env, maintenant = Date.now()) {
  if (!env.COFFRE) return 0;
  let idx = await lireJson_(env, CLE_RELANCES), change = false, n = 0;
  if (!idx) {                                                     // une fois : les demandes déjà en cours
    idx = {}; change = true;
    let curseur;
    do {
      const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
      for (const o of l.objects || []) {
        const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
        if (u && u.id && u.demande && u.demande.le && u.relance_demande !== u.demande.le) idx[u.id] = u.demande.le;
      }
      curseur = l.truncated ? l.cursor : undefined;
    } while (curseur);
  }
  const url = String(env.SITE_URL || 'https://gamesetalgo.com');
  for (const [id, le] of Object.entries(idx)) {
    if (!(maintenant - Date.parse(le) >= RELANCE_H * 3600e3)) continue;
    const u = await lire(env, id);
    delete idx[id]; change = true;
    if (!u || !u.verifie || !u.demande || u.demande.le !== le || u.relance_demande === le || abonne(u, maintenant)) continue;
    let m = { ok: false };
    try { m = await envoyerMail(env, u.email, mailRelanceDemande(u, coordonnees(env), url)); } catch (e) { /* réessayé l'heure suivante */ }
    if (!m.ok) { idx[id] = le; continue; }
    u.relance_demande = le;
    u.relance_le = new Date(maintenant).toISOString();                // 602 : point de départ de l'annulation automatique
    u.historique = [...(u.historique || []).slice(-19), { le: u.relance_le, demande: `relance ${RELANCE_H} h envoyée` }];
    await ecrire(env, u);
    try { await noterAAnnuler(env, u); } catch (e) { /* l'annulation retrouvera la demande au prochain rebalayage */ }
    n++;
    await alerteAdmin(env, `relance envoyée (demande du ${dateFr(le)} sans virement après ${RELANCE_H} h) : ${PAYANTES[u.demande.formule] || u.demande.formule}, ${eur(u.demande.montant)} · réf. ${referenceVirement(u)} · ${masquer(u.email)}`, u.email);
  }
  if (change) await env.COFFRE.put(CLE_RELANCES, JSON.stringify(idx));
  return n;
}
// --------------------------------------------------------------------------------------------- 7. annulation à J+4
// 01/12/2026 (paquet 602, Lucas : « si la demande de souscription n'est pas validée 4 jours après la relance, la demande
// est annulée automatiquement ») — chaque heure, une demande relancée depuis ANNULE_J jours, toujours la même (ni payée,
// ni annulée, ni remplacée), sur un compte sans accès Plus en cours, est annulée : le client reçoit un e-mail (rien n'est
// dû ; déjà payé ? il répond et Lucas ouvre l'accès à la main ; il peut refaire une demande), Lucas est prévenu.
// Index : comptes/annulations_demandes.json (identifiant → { le: date de la demande, relance }) ; construit une fois.
const CLE_ANNULATIONS = 'comptes/annulations_demandes.json';
async function noterAAnnuler(env, u) {
  if (!env.COFFRE || !u || !u.id || !u.demande) return;
  const idx = await lireJson_(env, CLE_ANNULATIONS);
  if (!idx) return;                                              // pas encore construit : le premier passage verra la demande
  idx[u.id] = { le: u.demande.le, relance: relanceDe(u) };
  await env.COFFRE.put(CLE_ANNULATIONS, JSON.stringify(idx));
}
export function mailAnnulationDemande(u, url) {
  const fr = u.lang !== 'en', d = u.demande, ref = referenceVirement(u);
  const lib = fr ? { semaine: '1 semaine', mois: '1 mois', trimestre: '3 mois', annee: '1 an' } : { semaine: '1 week', mois: '1 month', trimestre: '3 months', annee: '1 year' };
  const m = fr ? eur(d.montant) : '€' + Number(d.montant).toFixed(2);
  const quand = fr ? dateFr(d.le) : String(d.le || '').slice(0, 10);
  const T = fr ? {
    sujet: 'Ta demande d\'accès Plus a été annulée',
    intro: `Sans virement reçu ${ANNULE_J} jours après notre rappel, ta demande d'accès Plus du ${quand} (${lib[d.formule]}, ${m}) a été annulée automatiquement. Rien n'est dû.`,
    deja: `Tu as fait le virement entre-temps ? Réponds simplement à ce message avec sa date et le libellé (${ref}) : nous ouvrons ton accès dès que nous le retrouvons.`,
    refaire: 'Tu peux refaire une demande à tout moment depuis la section Plus.',
    aide: 'Un problème ? Réponds à cet e-mail (support@gamesetalgo.com).' }
    : {
    sujet: 'Your Plus access request was cancelled',
    intro: `We had not received your transfer ${ANNULE_J} days after our reminder, so your Plus access request of ${quand} (${lib[d.formule]}, ${m}) was cancelled automatically. Nothing is owed.`,
    deja: `Paid in the meantime? Just reply with the date and the reference (${ref}): we will open your access as soon as we find it.`,
    refaire: 'You can make a new request at any time from the Plus section.',
    aide: 'A problem? Reply to this email (support@gamesetalgo.com).' };
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Demande annulée' : 'Request cancelled', titre: T.sujet, site: url,
    corps: MAIL_P(ESC(T.intro)) + MAIL_FORT(ESC(T.deja)) + MAIL_P(ESC(T.refaire)),
    bouton: { lib: fr ? 'Ouvrir la section Plus' : 'Open the Plus section', url: url.replace(/\/$/, '') + '/#plus' }, pied: [ESC(T.aide)] });
  return { sujet: T.sujet, html, texte: [T.intro, T.deja, T.refaire, T.aide, url].join('\n') };
}
export async function annulationsDemandes(env, maintenant = Date.now()) {
  if (!env.COFFRE) return 0;
  let idx = await lireJson_(env, CLE_ANNULATIONS), change = false, n = 0;
  if (!idx) {                                                     // une fois : les demandes déjà relancées
    idx = {}; change = true;
    let curseur;
    do {
      const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
      for (const o of l.objects || []) {
        const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
        const r = relanceDe(u);
        if (u && u.id && r) idx[u.id] = { le: u.demande.le, relance: r };
      }
      curseur = l.truncated ? l.cursor : undefined;
    } while (curseur);
  }
  const url = String(env.SITE_URL || 'https://gamesetalgo.com');
  for (const [id, x] of Object.entries(idx)) {
    if (!x || !(maintenant - Date.parse(x.relance) >= ANNULE_J * 86400e3)) continue;
    const u = await lire(env, id);
    delete idx[id]; change = true;
    if (!u || !u.demande || u.demande.le !== x.le || abonne(u, maintenant)) continue;   // payée, annulée ou remplacée
    const d = u.demande, iso = new Date(maintenant).toISOString();
    try { await envoyerMail(env, u.email, mailAnnulationDemande(u, url)); } catch (e) { /* l'annulation tient quand même */ }
    u.demande = null;
    u.annulation_auto = iso;
    u.historique = [...(u.historique || []).slice(-19), { le: iso, demande: `annulee automatiquement (${ANNULE_J} j après la relance)` }];
    await ecrire(env, u);
    n++;
    await alerteAdmin(env, `demande annulée automatiquement (${ANNULE_J} j après la relance, pas de virement) : ${PAYANTES[d.formule] || d.formule}, ${eur(d.montant)} · réf. ${referenceVirement(u)} · ${masquer(u.email)}`, u.email);
  }
  if (change) await env.COFFRE.put(CLE_ANNULATIONS, JSON.stringify(idx));
  return n;
}
export async function demandeAbonnement(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const maintenant = new Date().toISOString();
  if (b.annuler === true) {
    if (u.demande) {
      u.historique = [...(u.historique || []).slice(-19), { le: maintenant, demande: 'annulee' }];
      u.demande = null;
      await ecrire(env, u);
      await alerteAdmin(env, `demande d'abonnement annulée : ${masquer(u.email)}`, u.email);
    }
    return rep({ ok: true });
  }
  if (!(b.formule in TARIFS)) return rep({ ok: false, erreur: 'formule' }, 400);
  const { montant, fondateur, place, deja } = await fixerDemande(env, u, b.formule, maintenant);
  if (deja) return rep({ ok: true, deja: true });
  await ecrire(env, u);
  const url = String(env.SITE_URL || 'https://gamesetalgo.com');
  let mail = { ok: false };
  try { mail = await envoyerMail(env, u.email, mailDemande(u, { ...u.demande, acces_immediat: !!u.acces_immediat }, coordonnees(env), url)); } catch (e) { /* la demande reste notée */ }
  await alerteAdmin(env, `demande d'abonnement : ${PAYANTES[b.formule]}, ${eur(montant)}${fondateur ? ' (fondateur n° ' + place + ')' : ''} · réf. ${referenceVirement(u)} · ${masquer(u.email)}${u.acces_immediat ? '' : ' · accès immédiat pas encore coché'}`, u.email);
  return rep({ ok: true, mail: !!mail.ok });
}

// 26/11/2026 (paquet 478, Lucas : « recevoir sur Telegram le nombre de visites ») — POULS : chaque heure, seulement s'il
// y a de nouveaux visiteurs (uniques, sans cookie, robots exclus) depuis le dernier message ; BILAN : chaque matin, la
// veille (visiteurs, pages vues, comptes créés et confirmés, fondateurs, Plus payés). Dans le canal du site s'il existe.
const lireJson_ = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
export async function poulsVisites(env, maintenant = Date.now()) {
  if (!env.COFFRE) return null;
  // 536 : le pouls ne compte plus que les visiteurs HUMAINS (signe humain sur la page) ; les robots sont rappelés à part
  const jour = jourUtc(maintenant), x = (await lireJson_(env, `stats/visites/${jour}.json`)) || { vues: 0, u: [] };
  const uniques = x.uniques ?? (x.u || []).length;
  const ev = (await lireJson_(env, `stats/evenements/${jour}.json`)) || {}, fiches = (ev.e || {}).fiche || 0;
  const humains = ev.actifs ?? (ev.u || []).length;
  const avant = (await lireJson_(env, 'stats/pouls.json')) || {};
  const base = avant.jour === jour ? (avant.humains ?? 0) : 0;
  const nouveaux = humains - base;
  if (nouveaux <= 0) return { envoye: false, humains };
  const h = new Date(maintenant).toLocaleTimeString('fr-FR', { timeZone: 'Europe/Paris', hour: '2-digit', minute: '2-digit' });
  const moy = humains ? Math.round((ev.minutes || 0) / humains) : null;
  const ok = await telegramSite(env, `👀 Game Set Algo · +${nouveaux} visiteur${nouveaux > 1 ? 's' : ''} humain${nouveaux > 1 ? 's' : ''} (à ${h}) · aujourd'hui : ${humains} humain${humains > 1 ? 's' : ''}`
    + (fiches ? `, ${fiches} fiche${fiches > 1 ? 's' : ''} de match` : '') + (moy != null ? ` · temps moyen ${moy} min` : '')
    + (uniques > humains ? ` · ${uniques} en comptant les robots` : ''));
  if (ok) await env.COFFRE.put('stats/pouls.json', JSON.stringify({ jour, humains, le: new Date(maintenant).toISOString() }));
  return { envoye: ok, nouveaux, humains };
}
// 479 : ce que les visiteurs ont fait la veille (totaux anonymes)
const LIB_EV = { simulation: 'simulations lancées', direct_3d: 'directs en 3D', demande_algo: '« Demande à l’algo »', demande_algo_direct: 'dont en direct', qa_accueil: 'bouton « Demande à l’algo » de l’accueil', trouve_ouvert: '« Trouve-moi des matchs » ouvert', trouve: 'critères choisis', trouve_plus: 'accès Plus depuis la recherche', nav_matchs: 'barre du bas : Matchs', nav_qa: 'barre du bas : Demande', nav_plus: 'barre du bas : Plus', nav_bilan: 'barre du bas : Bilan', nav_arena: 'barre du bas : Arena', hier: '« Hier, l’algo… » → bilan',
  favori: 'favoris', notifs_activees: 'notifications activées (essais)', inscription_ouverte: 'formulaires d’inscription ouverts', cta_preuve: 'bouton du haut (3 jours offerts) touché', arena_defi: 'défis envoyés (Arena)', arena_defi_ouvert: 'liens de défi ouverts', arena_journee: 'journées Arena partagées', verrou_inscription: 'matchs verrouillés → inscription ouverte', arena_ligue_creee: 'ligues privées créées', arena_ligue_rejointe: 'ligues privées rejointes', arena_ligue_quittee: 'ligues privées quittées', arena_ligue_partage: 'invitations de ligue envoyées', arena_ligue_ouverte: 'liens de ligue ouverts', google: '« Continuer avec Google » touché', section_plus_vue: 'section Plus vue', fiche_verrouillee: 'fiches Plus verrouillées vues',
  page_match: 'pages match', page_joueur: 'pages joueur', page_tournoi: 'pages tournoi', page_bilan: 'pages bilan',
  page_match_tt: 'pages match (tennis de table)', page_joueur_tt: 'pages joueur (tennis de table)',
  page_match_bad: 'pages match (badminton)', page_joueur_bad: 'pages joueur (badminton)',
  page_tournoi_tt: 'pages compétition (tennis de table)', page_tournoi_bad: 'pages tournoi (badminton)',   // 547
  page_actu: 'actus (pages)', accueil: 'accueil tennis', accueil_tt: 'accueil tennis de table', accueil_bad: 'accueil badminton', partage: 'partages', 'page_grand-chelem': 'pages Grand Chelem', page_tableau: 'pages des tableaux simulés', offert2: 'second match offert ouvert',
  suivre: '« Suivre ce joueur » touché sans compte', suivre_ok: 'joueurs suivis depuis leur page', recherche: 'fiches ouvertes depuis la recherche', 'page_face-a-face': 'pages face-à-face', arena: 'Arena ouverte', arena_choix: 'choix dans l’Arena',
  acc_plus: 'accueil : bouton du bloc Plus touché', oj_tennis: 'accueil : match offert tennis touché', oj_foot: 'accueil : match offert foot touché', oj_basket: 'accueil : match offert basket touché', oj_tout: 'accueil : « tout le sport » touché',
  tuile_matchs: 'tuile Tous les matchs', tuile_surs: 'tuile Les plus sûrs', tuile_plus: 'tuile Plus', tuile_bilan: 'tuile Le bilan',   // 1020
  agenda_lien: 'lien d’agenda « mes matchs » obtenu', onb_ouvert: '« Qui veux-tu suivre ? » ouvert', onb_toast: 'petite notification « Choisis tes favoris » touchée', onb_fini: 'favoris choisis (écran d’accueil du compte)', onb_alertes: 'alertes demandées depuis cet écran', matin_on: 'e-mail du matin demandé', matin_off: 'e-mail du matin arrêté', pdx_vu: 'carte « Son passé à ce prix » vue (Plus)', pdx_cta: 'appel Plus de la carte touché (sans Plus)', pdx_joueur: 'courbe du prix vue sur une page joueur (Plus)',
  nav_accueil: 'barre du bas : Accueil', nav_foot: 'barre du bas : Foot', nav_basket: 'barre du bas : Basket', tuile_arena: 'tuile Arena', oj_onglet: 'accueil : onglet de sport touché',
  nv_ouvert: '« Nouveau ici ? » ouvert', nv_suivant: '« Nouveau ici ? » : écran suivant (ou fin)', nv_passer: '« Nouveau ici ? » passé ou fermé', nv_plus: '« Nouveau ici ? » → Plus' };   // 1053 (16/12/2026, Lucas : « parcours "Nouveau ici ?" »)   // 1025   // 1023
const titreUid = (u) => String(u).replace(/^\d{4}-\d{2}-\d{2}_/, '').split('_').map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
const top = (o, n) => Object.entries(o || {}).sort((a, b) => b[1] - a[1]).slice(0, n);
export function lignesEvenements(ev) {
  if (!ev) return [];
  const E = ev.e || {}, actifs = ev.actifs ?? (ev.u || []).length, L = [];
  L.push(`Temps : ${ev.minutes || 0} min en tout` + (actifs ? ` · ${Math.round((ev.minutes || 0) / actifs)} min en moyenne (${actifs} visiteurs humains)` : ''));
  if (E.fiche) L.push(`Fiches de match ouvertes : ${E.fiche}` + (top(ev.f, 3).length ? ` · les plus vues : ${top(ev.f, 3).map(([u, n]) => `${titreUid(u)} (${n})`).join(', ')}` : ''));
  const act = Object.entries(LIB_EV).filter(([k]) => E[k]).map(([k, lib]) => `${lib} ${E[k]}`);
  if (act.length) L.push(`Actions : ${act.join(' · ')}`);
  const pc = (o, n = 4) => { const t = Object.values(o || {}).reduce((a, b) => a + b, 0); return t ? top(o, n).map(([k, v]) => `${k} ${Math.round(100 * v / t)} %`).join(', ') : ''; };
  // 684 : provenances marquées dans le lien, en clair
  const SRC = { '#appli': 'appli installée', '#partage': 'liens partagés', '#x': 'X (liens des posts)', '#ligue': 'invitations de ligue (Arena)' };
  const srcs = Object.fromEntries(Object.entries(ev.sources || {}).map(([k, v]) => [SRC[k] || (k.startsWith('#') ? `lien « ${k.slice(1)} »` : k), v]));
  if (pc(srcs)) L.push(`Provenance : ${pc(srcs, 6)}`);
  if (pc(ev.appareils)) L.push(`Appareils : ${pc(ev.appareils)}`);
  if (pc(ev.pays)) L.push(`Pays : ${pc(ev.pays)}`);
  const B = ev.bruts || {}, br = Object.entries(LIB_EV).filter(([k]) => B[k]).map(([k, lib]) => `${lib} ${B[k]}`);   // 536
  if (br.length || ev.ecartes) L.push(`Sans signe humain (robots compris, non comptés plus haut) : ${br.length ? 'ouvertures — ' + br.join(' · ') : ''}`
    + (ev.ecartes ? `${br.length ? ' · ' : ''}envois écartés ${ev.ecartes}` : ''));
  return L;
}
export async function bilanVeille(env, maintenant = Date.now()) {
  const hier = jourUtc(maintenant - 86400e3), v = (await lireJson_(env, `stats/visites/${hier}.json`)) || {};
  const uniques = v.uniques ?? (v.u || []).length ?? 0, vues = v.vues || 0;
  let sept = 0;
  for (let i = 1; i <= 7; i++) { const y = await lireJson_(env, `stats/visites/${jourUtc(maintenant - i * 86400e3)}.json`); if (y) sept += y.uniques ?? (y.u || []).length ?? 0; }
  const C = await listeComptes(env), de = (d) => !!d && String(d).slice(0, 10) === hier;
  const fond = C.filter((c) => c.fondateur).length;
  // 536 : les humains d'abord (signe humain sur la page), puis le total robots compris
  const evH = (await lireJson_(env, `stats/evenements/${hier}.json`)) || null, hum = evH ? (evH.actifs ?? (evH.u || []).length) : 0;
  let septH = 0;
  for (let i = 1; i <= 7; i++) { const y = await lireJson_(env, `stats/evenements/${jourUtc(maintenant - i * 86400e3)}.json`); if (y) septH += y.actifs ?? (y.u || []).length ?? 0; }
  const txt = [`📊 Game Set Algo · bilan d'hier (${hier.split('-').reverse().slice(0, 2).join('/')})`,
    `Visiteurs humains : ${hum} · 7 jours : ${septH}`,
    `Robots compris : ${uniques} visiteurs (${vues} ouvertures de page) · 7 jours : ${sept}`,
    `Comptes : +${C.filter((c) => de(c.cree)).length} créés, +${C.filter((c) => de(c.cree) && c.verifie).length} confirmés · total ${C.length} (${C.filter((c) => c.verifie).length} confirmés)`,
    `Fondateurs : ${fond} / ${PLACES_FONDATEUR} · Plus payés : ${C.filter((c) => c.abonne && c.paye_reel).length} · demandes en attente : ${C.filter((c) => c.demande).length}`,
    ...lignesEvenements(evH)].join('\n');
  return telegramSite(env, txt);
}
export async function quotidien(env) {
  if (!env.COFFRE) return;
  try { await bilanVeille(env); } catch (e) { /* le lendemain */ }      // 478 : avant le compactage (les totaux restent)
  try { await compacterVisites(env); } catch (e) { /* le lendemain */ }
  try { await rappels(env); } catch (e) { /* le lendemain */ }
  try { await sauvegarderComptes(env); } catch (e) { /* le lendemain */ }
}

// 25/11/2026 (paquet 435, avant l'ouverture du site) — SAUVEGARDE QUOTIDIENNE des comptes, des codes et des factures :
// chaque jour (7 h 17 UTC), copie de comptes/u/, comptes/codes/ et factures/ sous sauvegardes/comptes/<jour>/ ; les
// 14 derniers jours sont gardés. Protège d'un effacement ou d'une écriture ratée (bug, fausse manœuvre) ; le même
// coffre R2, donc pas d'une suppression du coffre entier. Restaurer : recopier les fichiers d'un jour à leur place.
export const PREFIXES_SAUVES = ['comptes/u/', 'comptes/codes/', 'factures/'];
export const JOURS_SAUVES = 14;
async function lister(env, prefix) {
  const cles = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix, cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor);
  return cles;
}
export async function sauvegarderComptes(env, jour = jourUtc()) {
  let n = 0;
  for (const p of PREFIXES_SAUVES) {
    for (const k of await lister(env, p)) {
      const o = await env.COFFRE.get(k);
      if (!o) continue;
      await env.COFFRE.put(`sauvegardes/comptes/${jour}/${k}`, await o.text());
      n++;
    }
  }
  const jours = [...new Set((await lister(env, 'sauvegardes/comptes/')).map(k => k.split('/')[2]))].sort();
  const vieux = new Set(jours.slice(0, Math.max(0, jours.length - JOURS_SAUVES)));
  if (vieux.size) for (const k of await lister(env, 'sauvegardes/comptes/')) if (vieux.has(k.split('/')[2])) await env.COFFRE.delete(k);
  return n;
}
