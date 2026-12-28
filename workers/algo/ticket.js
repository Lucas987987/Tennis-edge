// 27/12/2026 (paquet 1129, Lucas : « Passe ton ticket à l'algo », maquette validée le 26/12) — LE TICKET, À LA MAIN.
// On choisit des matchs et un résultat par match ; l'algo donne la chance que TOUT arrive (le produit des % de matchs
// différents). Aucune cote, aucun montant, aucun conseil.
//   GET  /ticket/matchs.json  à tous : les matchs à venir (7 jours) et les choix possibles, JAMAIS un %
//   POST /ticket/calcul {choix:[{s,id,c}]}  2 à 10 matchs, un seul choix par match (deux résultats d'un même match ne sont
//        pas indépendants : le produit serait faux)
//        visiteur          1 ticket par jour : le total et le plus fragile, sans le % de chaque match
//        compte confirmé   1 ticket par jour : le total et le % de chaque match (retirer un match se calcule dans la page)
//        accès Plus        100 par jour (contre l'aspiration des %)
// Le calcul se fait ICI, sur les fichiers complets du coffre : la page ne reçoit que la réponse. Un match commencé est
// refusé. L'ITF n'a jamais de pronostic. Compteur du jour au coffre (stats/ticket/<jour>.json) : une empreinte qui change
// chaque jour, la même que celle des visites ; le lendemain il ne reste que les totaux.
import { utilisateur, abonne, memeOrigine, corps } from './comptes.js';
import { empreinteJour } from './ventes.js';

export const TICKET_MATCHS = '/ticket/matchs.json', TICKET_CALCUL = '/ticket/calcul';
export const TICKETS_JOUR = Object.freeze({ visiteur: 1, compte: 1, plus: 100 });
export const CHOIX_MIN = 2, CHOIX_MAX = 10, JOURS_MAX = 7;
const CACHE_MS = 60e3;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const ENTETES = { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', Vary: 'Cookie' };
const rep = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: ENTETES });
const prob = (v) => typeof v === 'number' && v > 0 && v < 1;

async function lire(env, nom) {
  try { const o = await env.COFFRE.get('site/algo/' + nom); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; }
}
// heure d'un match : toujours en UTC dans les fichiers ; une heure sans fuseau est lue en UTC
const instant = (d) => { const s = String(d || ''); return Date.parse(/(Z|[+-]\d\d:?\d\d)$/.test(s) ? s : s + 'Z'); };

export function choixFoot(p) {
  const c = {}, r = p && p['1n2'];
  if (r && prob(r['1']) && prob(r.N) && prob(r['2'])) { c['1'] = r['1']; c.N = r.N; c['2'] = r['2']; }
  for (const k of ['1N', 'N2', '12']) if (prob(p && p[k])) c[k] = p[k];
  for (const s of ['1.5', '2.5', '3.5']) if (prob(p && p['plus' + s])) { c['+' + s] = p['plus' + s]; c['-' + s] = 1 - p['plus' + s]; }
  if (prob(p && p.btts)) { c.btts = p.btts; c['btts-non'] = 1 - p.btts; }
  return c;
}
export function catalogueDe({ tennis, foot, europe, nba }) {
  const L = [];
  for (const m of (tennis && tennis.matchs) || []) {
    if (!m || !prob(m.p_home) || /itf/i.test(`${m.circuit || ''} ${m.tournoi || ''}`)) continue;
    L.push({ s: 'tennis', id: String(m.uid), t: instant(m.debut_utc || m.debut), a: m.home, b: m.away, comp: m.tournoi || m.circuit || '', p: { 1: m.p_home, 2: 1 - m.p_home } });
  }
  for (const m of (foot && foot.matchs) || []) {
    const p = choixFoot(m && m.p);
    if (m && Object.keys(p).length) L.push({ s: 'foot', id: String(m.id), t: instant(m.debut), a: m.dom, b: m.ext, comp: m.comp || '', p });
  }
  for (const d of [nba, europe]) for (const m of (d && d.matchs) || []) {
    const p = m && typeof m.p_dom === 'number' ? m.p_dom / 100 : null;
    if (!prob(p) || m.statut !== 'a_venir') continue;
    // 1149 : la NBA publie {code, nom} ; l'Europe, un code (nom dans equipes)
    const nom = (c) => (c && typeof c === 'object' ? (c.nom || c.code) : ((((d.equipes || {})[`${m.comp}:${c}`]) || {}).nom || c));
    L.push({ s: 'basket', id: String(m.id), t: instant(m.debut), a: nom(m.dom), b: nom(m.ext), comp: { N: 'NBA', E: 'EuroLeague', U: 'EuroCup' }[m.comp] || 'Basket', p: { 1: p, 2: 1 - p } });
  }
  return L.filter((m) => Number.isFinite(m.t) && m.a && m.b).sort((x, y) => x.t - y.t || (x.id < y.id ? -1 : 1));
}
let MEM = { t: 0, l: null };
export const viderTicket = () => { MEM = { t: 0, l: null }; };
async function catalogue(env, maintenant) {
  if (!MEM.l || maintenant - MEM.t > CACHE_MS) {
    const [tennis, foot, bp, np] = await Promise.all(['site.json', 'foot.json', 'basket_plus.json', 'nba_plus.json'].map((n) => lire(env, n)));
    MEM = { t: maintenant, l: catalogueDe({ tennis, foot, europe: bp || await lire(env, 'basket.json'), nba: np || await lire(env, 'nba.json') }) };
  }
  return MEM.l.filter((m) => m.t > maintenant && m.t < maintenant + JOURS_MAX * 86400e3);
}

// un ticket de plus aujourd'hui ? {ok, reste} ; en cas de doute (coffre indisponible, écritures simultanées) : refusé
export async function prendreTicket(env, qui, genre, maintenant) {
  const jour = jourParis(maintenant), cle = `stats/ticket/${jour}.json`, max = TICKETS_JOUR[genre];
  for (let essai = 0; essai < 4; essai++) {
    const o = await env.COFFRE.get(cle);
    let x = { jour, u: {}, n: {} };
    if (o) { try { x = JSON.parse(await o.text()); } catch (e) { return { ok: false, panne: true }; } }
    const deja = Number((x.u || {})[qui]) || 0;
    if (deja >= max) return { ok: false, reste: 0 };
    x.u = { ...(x.u || {}), [qui]: deja + 1 };
    x.n = { ...(x.n || {}), [genre]: (Number((x.n || {})[genre]) || 0) + 1 };
    const r = await env.COFFRE.put(cle, JSON.stringify(x), { onlyIf: o ? { etagMatches: o.etag } : { etagDoesNotMatch: '*' } });
    if (r) { if (!o) await oublierVeille(env, maintenant); return { ok: true, reste: max - deja - 1 }; }
  }
  return { ok: false, panne: true };
}
// le premier ticket du jour efface les empreintes des jours d'avant : il ne reste que les totaux
async function oublierVeille(env, maintenant) {
  for (let j = 1; j <= 3; j++) try {
    const cle = `stats/ticket/${jourParis(maintenant - j * 86400e3)}.json`, o = await env.COFFRE.get(cle);
    if (!o) continue;
    const x = JSON.parse(await o.text());
    if (x.u) await env.COFFRE.put(cle, JSON.stringify({ jour: x.jour, n: x.n || {}, personnes: Object.keys(x.u).length }));
  } catch (e) { /* au prochain jour */ }
}

export async function ticket(req, env, url, clePrivee = false, maintenant = Date.now()) {
  if (!env.COFFRE || !env.CLE_PRIVEE) return rep({ erreur: 'indisponible' }, 503);
  if (url.pathname === TICKET_MATCHS) {
    if (req.method !== 'GET') return rep({ erreur: 'methode' }, 405);
    const L = await catalogue(env, maintenant);
    return rep({ matchs: L.map(({ p, t, ...m }) => ({ ...m, debut: new Date(t).toISOString(), choix: Object.keys(p) })) });
  }
  if (req.method !== 'POST') return rep({ erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ erreur: 'origine' }, 403);
  const b = await corps(req), C = b && Array.isArray(b.choix) ? b.choix : null;
  if (!C || C.length < CHOIX_MIN || C.length > CHOIX_MAX || C.some((x) => !x || typeof x !== 'object')) return rep({ erreur: 'choix' }, 400);
  if (new Set(C.map((x) => `${x.s}|${x.id}`)).size !== C.length) return rep({ erreur: 'meme_match' }, 400);
  const par = new Map((await catalogue(env, maintenant)).map((m) => [`${m.s}|${m.id}`, m]));
  const P = [];
  for (const [i, x] of C.entries()) {
    const m = par.get(`${x.s}|${x.id}`), p = m && Object.prototype.hasOwnProperty.call(m.p, String(x.c)) ? m.p[String(x.c)] : null;
    if (!prob(p)) return rep({ erreur: 'indisponible_match', i }, 409);          // commencé, retiré ou choix inconnu
    P.push(p);
  }
  const u = clePrivee ? null : await utilisateur(req, env);
  const genre = clePrivee || (u && abonne(u)) ? 'plus' : u && u.verifie ? 'compte' : 'visiteur';
  const qui = clePrivee ? 'cle' : genre === 'visiteur' ? 'v' + await empreinteJour(env, req, jourParis(maintenant)) : 'c' + String(u.id).slice(0, 12);
  let q;
  try { q = await prendreTicket(env, qui, genre, maintenant); } catch (e) { q = { ok: false, panne: true }; }
  if (!q.ok) return q.panne ? rep({ erreur: 'indisponible' }, 503) : rep({ erreur: 'limite', acces: genre }, 429);
  const total = P.reduce((a, p) => a * p, 1);
  return rep({ total: Number(total.toFixed(5)), fragile: P.indexOf(Math.min(...P)), acces: genre, reste: q.reste,
    ...(genre === 'visiteur' ? {} : { p: P.map((v) => Number(v.toFixed(4))) }) });
}
