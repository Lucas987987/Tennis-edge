// 863 (11/12/2026, Lucas : « Fais 1-2-3-4 ») — la case « Que te manque-t-il de TennisExplorer ? » de la page
// /alternative-tennisexplorer. POST /retour {t: texte (3 à 600 caractères), l: 'fr' | 'en', site: '' (piège à robots)}
// → rangé dans le coffre privé (prive/retours/AAAA-MM-JJ.json : une liste par jour) et envoyé sur Telegram (canal du
// site). Aucune adresse IP n'est gardée : seulement une empreinte valable un jour, pour limiter à RETOUR_PAR_VISITEUR
// messages par visiteur et par jour (RETOUR_PAR_JOUR en tout). Seulement depuis gamesetalgo.com.
import { telegramSite } from './comptes.js';

export const RETOURS_R2 = (j) => `prive/retours/${j}.json`;
export const RETOUR_MAX = 600, RETOUR_PAR_JOUR = 200, RETOUR_PAR_VISITEUR = 5;

export function nettoyer(t) {
  return String(t || '').replace(/[\u0000-\u0008\u000B-\u001F\u007F]/g, '').replace(/[ \t]+\n/g, '\n').trim().slice(0, RETOUR_MAX);
}

async function empreinte(ip, jour) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${ip}|${jour}|retour`));
  return [...new Uint8Array(h)].slice(0, 6).map((b) => b.toString(16).padStart(2, '0')).join('');
}

export async function retour(req, env, marque) {
  const H = { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
  const rep = (o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: H });
  if (req.method !== 'POST') return rep({ ok: false }, 405);
  if (!marque) return rep({ ok: false }, 403);
  let b = null;
  try { b = JSON.parse((await req.text()).slice(0, 4000)); } catch (e) { b = null; }
  if (!b || typeof b !== 'object') return rep({ ok: false, erreur: 'format' }, 400);
  if (b.site) return rep({ ok: true });                       // piège à robots : rien n'est gardé
  const t = nettoyer(b.t);
  if (t.length < 3) return rep({ ok: false, erreur: 'court' }, 400);
  if (!env.COFFRE) return rep({ ok: false }, 503);
  const l = b.l === 'en' ? 'en' : 'fr';
  const jour = new Date().toISOString().slice(0, 10);
  const v = await empreinte(req.headers.get('CF-Connecting-IP') || '', jour);
  for (let essai = 0; essai < 3; essai++) {
    const o = await env.COFFRE.get(RETOURS_R2(jour));
    let L = [];
    if (o) { try { L = await o.json(); } catch (e) { L = []; } }
    if (!Array.isArray(L)) L = [];
    if (L.length >= RETOUR_PAR_JOUR) return rep({ ok: false, erreur: 'plein' }, 429);
    if (L.filter((x) => x.v === v).length >= RETOUR_PAR_VISITEUR) return rep({ ok: false, erreur: 'trop' }, 429);
    L.push({ le: new Date().toISOString(), l, t, v });
    const w = await env.COFFRE.put(RETOURS_R2(jour), JSON.stringify(L),
      { httpMetadata: { contentType: 'application/json' }, ...(o ? { onlyIf: { etagMatches: o.etag } } : {}) });
    if (w) {
      await telegramSite(env, `💬 Retour « Que te manque-t-il de TennisExplorer ? » (${l})\n\n${t}`);
      return rep({ ok: true });
    }
  }
  return rep({ ok: false, erreur: 'occupe' }, 503);
}
