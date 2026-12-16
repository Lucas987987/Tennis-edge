// entrees.js — paquet 1043 (16/12/2026, Lucas : « Pourquoi on n'a pas tous les matchs sur le site ? », « Oui fais ta
// proposition »). Admin seulement (/compte/admin, adresse privée, clé exigée par worker.js) :
//   GET  /compte/admin/api/entrees → les matchs à venir absents du site avec leur raison, les tournois au sol inconnu,
//        les matchs du site sans courbe de prix (prive/site/admin/entrees.json, écrit par scripts/entrees_admin.py)
//        et les sols déjà donnés à la main (prive/site/admin/surfaces.json) ;
//   POST {cle, sol} → donne (ou retire, sol vide) le sol d'un tournoi ; scripts/entrees_admin.py tirer le copie avant
//        chaque passage des pronostics, et les matchs du tournoi reviennent au passage suivant.

export const CLE_ENTREES = 'prive/site/admin/entrees.json';
export const CLE_SURFACES = 'prive/site/admin/surfaces.json';
export const SOLS = ['Hard', 'Clay', 'Grass'];
const CLE_OK = /^[a-z0-9_]{2,120}$/;

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store' } });
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };

export async function adminEntrees(req, env, url) {
  if (url.pathname !== '/compte/admin/api/entrees') return null;
  if (!env.COFFRE) return json({ ok: false, erreur: 'coffre absent' });
  const surfaces = (await lireJson(env, CLE_SURFACES)) || {};
  if (req.method === 'GET') {
    const e = await lireJson(env, CLE_ENTREES);
    return json({ ok: true, entrees: e, surfaces });
  }
  if (req.method !== 'POST') return json({ ok: false, erreur: 'méthode' }, 405);
  const o = req.headers.get('Origin');
  if (o && o !== url.origin) return json({ ok: false, erreur: 'origine' }, 403);
  let b = null; try { b = await req.json(); } catch (x) { b = null; }
  const cle = String((b && b.cle) || ''), sol = String((b && b.sol) || '');
  if (!CLE_OK.test(cle)) return json({ ok: false, erreur: 'tournoi' }, 400);
  if (sol && !SOLS.includes(sol)) return json({ ok: false, erreur: 'sol' }, 400);
  const S = { ...surfaces };
  if (sol) S[cle] = sol; else delete S[cle];
  await env.COFFRE.put(CLE_SURFACES, JSON.stringify(S), { httpMetadata: { contentType: 'application/json' } });
  return json({ ok: true, surfaces: S });
}

// 1045 (Lucas : « Ok pour décalage du jour en admin ») — les décalages du jour, retirés du site le 14/12 (paquet 982 :
// rejeu 2015-2026 sans écart qui tienne), calculés et figés toujours en privé (scripts/decalages.py) : la liste du
// jour et le suivi réel (bilan des décalages jugés), à l'admin seulement. Lecture seule.
export const CLE_DECALAGES = 'prive/site/decalages/jour.json';
export async function adminDecalages(req, env, url) {
  if (url.pathname !== '/compte/admin/api/decalages') return null;
  if (!env.COFFRE) return json({ ok: false, erreur: 'coffre absent' });
  if (req.method !== 'GET') return json({ ok: false, erreur: 'méthode' }, 405);
  return json({ ok: true, jour: await lireJson(env, CLE_DECALAGES) });
}
