// 1245 (31/12/2026, Lucas : « fais tout… il faut que ça décolle ») — L'AGENDA « MES JOUEURS, MES ÉQUIPES ».
// Un lien d'abonnement personnel (calendrier .ics), à ajouter une fois dans Google Agenda, le calendrier de l'iPhone ou
// Outlook : chaque match à venir des favoris du compte (joueurs de tennis, équipes de basket « bk:eq: », équipes de foot
// « ft:eq: », matchs suivis) y apparaît tout seul, avec un lien vers la page du match. Gratuit (les favoris le sont).
// Le lien porte un jeton aléatoire (agenda/<jeton>.json → id du compte) : les applis d'agenda le lisent sans connexion ;
// un nouveau lien annule l'ancien. RIEN de réservé : ni %, ni cote, ni conseil — l'heure, les deux noms, la compétition.
import { lireJson, liensCoupes, clesEquipe, nomBk, BASKET_R2, FOOT_R2 } from './notifs.js';

export const AGENDA_R2 = (j) => `agenda/${j}.json`;
export const AGENDA_JOURS = 10, AGENDA_MAX = 150;
export const DUREES_MIN = { tennis: 120, basket: 135, foot: 115 };
const SITE = 'https://gamesetalgo.com';
export const COMPET_FT = { F1: 'Ligue 1', F2: 'Ligue 2', E0: 'Premier League', E1: 'Championship', D1: 'Bundesliga', I1: 'Serie A', SP1: 'Liga',
  CL: 'Ligue des champions', EL: 'Ligue Europa', ECL: 'Conference League' };

export function jetonValide(j) { return typeof j === 'string' && /^[A-Za-z0-9_-]{32,64}$/.test(j); }
export function nouveauJeton() {
  const b = crypto.getRandomValues(new Uint8Array(24));
  return btoa(String.fromCharCode(...b)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
const tDe = (s) => Date.parse(s && !/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s + 'Z' : s);

// Les événements des favoris, à partir des trois documents du site (lus par l'appelant) ; triés, bornés.
export function evenementsAgenda({ tennis = [], basket = [], foot = [], liens = null }, fav, maintenant, lang = 'fr') {
  const J = new Set((fav && fav.joueurs) || []), MU = new Set((fav && fav.matchs) || []), out = [], vus = new Set();
  const fin = maintenant + AGENDA_JOURS * 86400e3, fr = lang !== 'en';
  const garde = (t) => Number.isFinite(t) && t > maintenant - 3 * 3600e3 && t < fin;
  for (const m of tennis) {
    if (!m || !m.uid || vus.has('t' + m.uid)) continue;
    const t = tDe(m.debut_utc || m.debut);
    if (!garde(t) || !(J.has(m.home) || J.has(m.away) || MU.has(m.uid))) continue;
    vus.add('t' + m.uid);
    out.push({ uid: `t-${m.uid}`, t, sport: 'tennis', titre: `🎾 ${m.home} – ${m.away}`, lieu: m.tournoi || '',
      url: `${SITE}/?match=${encodeURIComponent(m.uid)}${fr ? '' : '&lang=en'}` });
  }
  for (const m of basket) {
    if (!m || !m.id || !m.dom || !m.ext || vus.has('b' + m.id) || m.statut === 'termine') continue;
    const t = tDe(m.debut);
    if (!garde(t) || !['dom', 'ext'].some((c) => J.has(`bk:eq:${m.comp}:${m[c].code}`))) continue;
    vus.add('b' + m.id);
    out.push({ uid: `b-${m.id}`, t, sport: 'basket', titre: `🏀 ${nomBk(m.dom)} – ${nomBk(m.ext)}`,
      lieu: { E: 'EuroLeague', U: 'EuroCup', N: 'NBA' }[m.comp] || '', url: `${SITE}/basket?m=${encodeURIComponent(m.id)}${fr ? '' : '&lang=en'}` });
  }
  for (const m of foot) {
    if (!m || !m.id || !m.dom || !m.ext || vus.has('f' + m.id) || m.fini) continue;
    const t = tDe(m.debut);
    if (!garde(t) || !['dom', 'ext'].some((c) => clesEquipe(m, c, liens).some((k) => J.has(k)))) continue;
    vus.add('f' + m.id);
    out.push({ uid: `f-${m.id}`, t, sport: 'foot', titre: `⚽ ${m.dom} – ${m.ext}`, lieu: COMPET_FT[m.div] || m.div || '',
      url: `${SITE}/foot?m=${encodeURIComponent(m.id)}${fr ? '' : '&lang=en'}` });
  }
  return out.sort((a, b) => a.t - b.t || a.uid.localeCompare(b.uid)).slice(0, AGENDA_MAX);
}

// RFC 5545 : CRLF, lignes pliées à 75 octets, texte échappé, heures en UTC.
const echap = (s) => String(s || '').replace(/[\\;,]/g, (c) => '\\' + c).replace(/\r?\n/g, '\\n').replace(/[\u0000-\u001f]/g, ' ');
const utc = (t) => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');
function plier(l) {
  const e = new TextEncoder(), out = [];
  let cur = '';
  for (const ch of l) {
    if (e.encode(cur + ch).length > (out.length ? 74 : 75)) { out.push(cur); cur = ch; } else cur += ch;
  }
  out.push(cur);
  return out.join('\r\n ');
}
export function ics(evs, lang = 'fr', maintenant = Date.now()) {
  const fr = lang !== 'en', L = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Game Set Algo//Agenda//FR', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
    `X-WR-CALNAME:${fr ? 'Game Set Algo · mes matchs' : 'Game Set Algo · my matches'}`, 'X-WR-TIMEZONE:Europe/Paris',
    'REFRESH-INTERVAL;VALUE=DURATION:PT3H', 'X-PUBLISHED-TTL:PT3H'];
  for (const e of evs) {
    L.push('BEGIN:VEVENT', `UID:${e.uid}@gamesetalgo.com`, `DTSTAMP:${utc(maintenant)}`, `DTSTART:${utc(e.t)}`,
      `DTEND:${utc(e.t + (DUREES_MIN[e.sport] || 120) * 60e3)}`, `SUMMARY:${echap(e.titre)}`,
      ...(e.lieu ? [`LOCATION:${echap(e.lieu)}`] : []), `URL:${e.url}`,
      `DESCRIPTION:${echap((fr ? 'Le match sur Game Set Algo : ' : 'The match on Game Set Algo: ') + e.url)}`, 'TRANSP:TRANSPARENT', 'END:VEVENT');
  }
  L.push('END:VCALENDAR');
  return L.map(plier).join('\r\n') + '\r\n';
}

// GET /agenda/<jeton>.ics — lireCompte(env, id) est donné par l'appelant (comptes.js).
export async function servirAgenda(env, jeton, lireCompte, maintenant = Date.now()) {
  const H = { 'Content-Type': 'text/calendar; charset=utf-8', 'Cache-Control': 'private, max-age=900', 'X-Robots-Tag': 'noindex', 'X-Content-Type-Options': 'nosniff' };
  if (!env.COFFRE || !jetonValide(jeton)) return new Response('introuvable', { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  const { doc: ref } = await lireJson(env, AGENDA_R2(jeton));
  const u = ref && ref.id ? await lireCompte(env, ref.id) : null;
  if (!u || u.agenda !== jeton) return new Response('introuvable', { status: 404, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  const [s, b1, b2, f] = await Promise.all([lireJson(env, 'site/algo/site.json'), lireJson(env, BASKET_R2[0]), lireJson(env, BASKET_R2[1]), lireJson(env, FOOT_R2)]);
  const lang = u.lang === 'en' ? 'en' : 'fr';
  const evs = evenementsAgenda({ tennis: (s.doc && s.doc.matchs) || [], basket: [...((b1.doc && b1.doc.matchs) || []), ...((b2.doc && b2.doc.matchs) || [])],
    foot: (f.doc && f.doc.matchs) || [], liens: f.doc ? liensCoupes(f.doc) : null }, u.favoris || {}, maintenant, lang);
  return new Response(ics(evs, lang, maintenant), { headers: H });
}

// Le lien du compte (créé au premier appel ; « nouveau » : l'ancien est annulé). Renvoie l'adresse.
export async function lienAgenda(env, u, ecrireCompte, nouveau = false) {
  if (!u.agenda || nouveau) {
    if (u.agenda) { try { await env.COFFRE.delete(AGENDA_R2(u.agenda)); } catch (e) { /* rien */ } }
    u.agenda = nouveauJeton();
    await env.COFFRE.put(AGENDA_R2(u.agenda), JSON.stringify({ id: u.id, le: new Date().toISOString() }));
    await ecrireCompte(env, u);
  }
  return `${SITE}/agenda/${u.agenda}.ics`;
}
