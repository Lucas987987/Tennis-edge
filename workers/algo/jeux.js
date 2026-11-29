// 29/11/2026 (paquet 568, Lucas : « un jeu avec notre mascotte pour la rendre utile et faire venir les gens sur le
// site » ; « je veux les 2 ») — LE CLASSEMENT DU JOUR DES JEUX D'ALGO : « Plus ou moins ? » (pom) et « Algo Smash »
// (smash). Tout le monde peut jouer ; le classement du jour (heure de Paris) garde le meilleur score de chaque compte
// confirmé, sous le pseudo de l'Arena. Gratuit, sans mise, sans lot. Les jeux se jouent dans la page : un score
// invraisemblable (au-delà du plafond du jeu) est refusé, et un compte n'envoie pas plus d'un score toutes les 3 s.
import { utilisateur, rep, memeOrigine, corps } from './comptes.js';

export const JEUX = Object.freeze({ pom: { max: 500 }, smash: { max: 5000 } });
export const TOP = 20, ECART_MS = 3000;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
export const cleJour = (jeu, jour) => `jeux/${jeu}/${jour}.json`;
const pseudoDe = async (env, id) => ((await lireJson(env, `arena/u/${id}.json`)) || {}).pseudo || 'Joueur ' + String(id || '').slice(-4).toUpperCase();

// Le classement : meilleur score d'abord, à égalité le premier arrivé ; « mieux que » : la part des autres comptes du
// jour qui ont fait moins.
export function vue(d, id) {
  const L = Object.entries((d && d.scores) || {}).map(([k, x]) => ({ id: k, pseudo: x.p, score: x.s, le: x.le || '' }))
    .sort((a, b) => b.score - a.score || String(a.le).localeCompare(String(b.le)));
  L.forEach((x, i) => { x.rang = i > 0 && L[i - 1].score === x.score ? L[i - 1].rang : i + 1; });
  const top = L.slice(0, TOP).map((x) => ({ rang: x.rang, pseudo: x.pseudo, score: x.score, ...(x.id === id ? { moi: true } : {}) }));
  const m = id ? L.find((x) => x.id === id) : null;
  const autres = L.length - 1;
  return { joueurs: L.length, top,
    moi: m ? { rang: m.rang, score: m.score, pseudo: m.pseudo, mieux_que: autres > 0 ? Math.round(100 * L.filter((x) => x.score < m.score).length / autres) : null } : null };
}

export async function apiJeux(req, env, url, maintenant = Date.now()) {
  if (!env.COFFRE) return rep({ ok: false, erreur: 'ferme' }, 503);
  const p = url.pathname.slice('/jeux/api/'.length), jour = jourParis(maintenant);
  if (p === 'classement' && req.method === 'GET') {
    const jeu = url.searchParams.get('jeu') || '';
    if (!JEUX[jeu]) return rep({ ok: false, erreur: 'jeu' }, 400);
    const u = await utilisateur(req, env);
    const d = await lireJson(env, cleJour(jeu, jour));
    return rep({ ok: true, jeu, jour, connecte: !!u, verifie: !!(u && u.verifie), ...vue(d, u && u.id) });
  }
  if (p !== 'score') return rep({ ok: false, erreur: 'inconnu' }, 404);
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
  const jeu = String(b.jeu || ''), score = Number(b.score);
  if (!JEUX[jeu]) return rep({ ok: false, erreur: 'jeu' }, 400);
  if (typeof b.score !== 'number' || !Number.isInteger(score) || score < 0 || score > JEUX[jeu].max) return rep({ ok: false, erreur: 'score' }, 400);
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const k = cleJour(jeu, jour);
  const d = (await lireJson(env, k)) || { jeu, jour, scores: {} };
  d.scores = d.scores || {};
  const x = d.scores[u.id];
  if (x && x.t && maintenant - x.t < ECART_MS) return rep({ ok: false, erreur: 'trop_vite' }, 429);
  const record = !x || score > x.s;
  const pseudo = await pseudoDe(env, u.id);
  d.scores[u.id] = { p: pseudo, s: record ? score : x.s, le: record ? new Date(maintenant).toISOString() : x.le, t: maintenant, n: ((x && x.n) || 0) + 1 };
  await ecrireJson(env, k, d);
  return rep({ ok: true, jeu, jour, record, connecte: true, verifie: true, ...vue(d, u.id) });
}
