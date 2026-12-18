// 12/12/2026 (paquet 903, Lucas : « 4 » — le widget à intégrer). Un petit cadre « Le match du jour de l'algo » que les
// blogs, forums et créateurs tennis collent chez eux (iframe) : les matchs OFFERTS du jour (déjà publics : match du jour
// et match offert), leurs deux % et un lien vers le site (?source=widget). Rien d'autre : jamais un match réservé, jamais
// de cote. Page rendue côté serveur, sans script, autorisée en cadre partout (frame-ancestors *). Données : la version
// libre du site (site/algo/site_libre.json au coffre), relue au plus toutes les 5 minutes.
//   /widget, /en/widget          → le cadre (?theme=clair pour un fond blanc)
//   /integrer, /en/integrer      → la page qui explique comment l'intégrer (aperçu + code à copier)
export const WIDGET = ['/widget', '/en/widget'], INTEGRER = ['/integrer', '/en/integrer'];
const SITE = 'https://gamesetalgo.com';
const SURF = { fr: { Hard: 'dur', Clay: 'terre battue', Grass: 'gazon', Carpet: 'moquette' }, en: { Hard: 'hard', Clay: 'clay', Grass: 'grass', Carpet: 'carpet' } };
const THEMES = {
  sombre: { bg: '#0E0A24', panel: '#1B1342', ink: '#F4F1FF', dim: '#ABA3D6', line: 'rgba(255,255,255,.12)', p1: '#2EE6FF', p2: '#FF4FAE', piste: 'rgba(255,255,255,.08)' },
  clair: { bg: '#FFFFFF', panel: '#F4F2FB', ink: '#1A1440', dim: '#5D5788', line: 'rgba(0,0,0,.1)', p1: '#0A7FA3', p2: '#C2185B', piste: 'rgba(0,0,0,.07)' },
};
let MEMO = null;
export function viderWidget() { MEMO = null; }

const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// Les matchs offerts du jour (complets dans la version libre), dans l'ordre : match du jour, match offert. Au plus 2.
export function matchsWidget(site) {
  const L = (site && Array.isArray(site.matchs)) ? site.matchs : [];
  const out = [];
  for (const x of [site && site.match_du_jour, site && site.match_offert]) {
    const uid = x && x.uid;
    const m = uid && L.find((y) => y && y.uid === uid);
    if (m && !m.verrou && typeof m.p_home === 'number' && m.home && m.away && !out.some((o) => o.uid === uid)) out.push(m);
  }
  return out.slice(0, 2);
}

async function lireSite(env, maintenant) {
  if (MEMO && maintenant - MEMO.t < 5 * 60e3) return MEMO.site;
  let site = null;
  try { const o = env && env.COFFRE ? await env.COFFRE.get('site/algo/site_libre.json') : null; site = o ? JSON.parse(await o.text()) : null; } catch (e) { site = null; }
  MEMO = { t: maintenant, site };
  return site;
}

function pct(p, en) { return Math.round(p * 100) + (en ? '%' : ' %'); }
function quand(m, en, maintenant) {
  const s = m.debut_utc || (m.debut ? m.debut + 'Z' : '');
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + 'Z');
  if (isNaN(d)) return '';
  if (d.getTime() <= maintenant) return en ? 'Started' : 'Commencé';
  const f = new Intl.DateTimeFormat(en ? 'en-GB' : 'fr-FR', { timeZone: 'Europe/Paris', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  return f.format(d) + (en ? ' (Paris)' : '');
}
function lienMatch(m, en) {
  const ok = ['ATP', 'WTA', 'CH'].includes(m.circuit) && /^[a-z0-9_-]{5,140}$/.test(String(m.uid || ''));
  return ok ? `${SITE}${en ? '/en' : ''}/match/${m.uid}?source=widget` : `${SITE}/?${en ? 'lang=en&' : ''}source=widget`;
}

export function pageWidget(M, en, theme, maintenant = Date.now()) {
  const T = THEMES[theme] || THEMES.sombre, fr = !en;
  const carte = (m) => {
    const p = m.p_home, fav = p >= 0.5;
    const sf = (SURF[en ? 'en' : 'fr'] || {})[m.surface] || '';
    return `<a class="m" href="${esc(lienMatch(m, en))}" target="_blank" rel="noopener">
<span class="l"><span class="n${fav ? ' f' : ''}">${esc(m.home)}</span><b class="${fav ? 'f' : ''}">${pct(p, en)}</b></span>
<span class="t"><i style="width:${(p * 100).toFixed(1)}%"></i></span>
<span class="l"><span class="n${fav ? '' : ' f'}">${esc(m.away)}</span><b class="${fav ? '' : 'f'}">${pct(1 - p, en)}</b></span>
<span class="s">${esc(m.tournoi || '')}${sf ? ' · ' + esc(sf) : ''} · ${esc(quand(m, en, maintenant))}</span></a>`;
  };
  const corps = M.length ? M.map(carte).join('')
    : `<p class="vide">${fr ? 'Pas de match offert pour le moment : l’algo revient dès les prochains matchs.' : 'No free match right now: the algo is back with the next matches.'}</p>`;
  return `<!doctype html><html lang="${en ? 'en' : 'fr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Game Set Algo</title><meta name="robots" content="noindex">
<style>
@font-face{font-family:"Bungee";font-display:swap;src:url(/polices/bungee-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:600;font-display:swap;src:url(/polices/barlow-600.woff2) format("woff2")}
*{box-sizing:border-box}html,body{margin:0;background:${T.bg};color:${T.ink};font:600 15px/1.35 "Barlow",system-ui,sans-serif}
.w{padding:12px 14px 10px;display:flex;flex-direction:column;gap:8px}
.h{display:flex;justify-content:space-between;align-items:center;gap:8px}
.mq{font-family:"Bungee",system-ui,sans-serif;font-size:13px;letter-spacing:.02em;color:${T.ink};text-decoration:none;display:flex;align-items:center;gap:6px}
.mq i{width:12px;height:12px;border-radius:50%;background:#D4FF3A;display:inline-block}.mq em{font-style:normal;color:${T.p1}}
.h small{color:${T.dim};font-size:12px;text-align:right}
.m{display:flex;flex-direction:column;gap:4px;padding:10px 12px;border-radius:14px;background:${T.panel};border:1px solid ${T.line};color:inherit;text-decoration:none}
.l{display:flex;justify-content:space-between;gap:10px}.n{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:${T.dim}}.n.f{color:${T.ink}}
.l b{font-variant-numeric:tabular-nums;color:${T.dim}}.l b.f{color:${T.p1}}
.t{height:6px;border-radius:3px;background:${T.p2};overflow:hidden;opacity:.9}.t i{display:block;height:100%;background:${T.p1}}
.s{font-size:12px;color:${T.dim};font-weight:600}
.vide{margin:4px 0;color:${T.dim};font-size:14px}
.cta{align-self:flex-start;color:${T.p1};font-size:13px;text-decoration:none}
</style></head><body><div class="w">
<div class="h"><a class="mq" href="${SITE}/?${en ? 'lang=en&' : ''}source=widget" target="_blank" rel="noopener"><i></i>GAME SET <em>ALGO</em></a><small>${fr ? 'Le match du jour de l’algo' : 'The algo’s match of the day'}</small></div>
${corps}
<a class="cta" href="${SITE}/?${en ? 'lang=en&' : ''}source=widget" target="_blank" rel="noopener">${fr ? 'Chaque match simulé 20 000 fois · tous les % →' : 'Every match simulated 20,000 times · all the % →'}</a>
</div></body></html>`;
}

export function pageIntegrer(en) {
  const fr = !en, src = `${SITE}${en ? '/en' : ''}/widget`;
  // 18/12/2026 (lien entrant) : un vrai lien texte sous le cadre. Le contenu d'une iframe appartient à notre domaine et ne compte
  // pas comme un lien vers le site ; ce petit lien, lui, compte pour Google, Bing et les assistants IA.
  const lien = fr ? 'Pronostics tennis du jour par Game Set Algo' : "Today's tennis predictions by Game Set Algo";
  const code = (th) => `<iframe src="${src}${th === 'clair' ? '?theme=clair' : ''}" width="360" height="290" style="border:0;border-radius:16px;max-width:100%" loading="lazy" title="Game Set Algo"></iframe>\n<p style="margin:4px 0 0;font:12px sans-serif"><a href="${SITE}${en ? '/en' : ''}/?source=widget">${lien}</a></p>`;
  const bloc = (th, titre) => `<section><h2>${titre}</h2><iframe src="${en ? '/en' : ''}/widget${th === 'clair' ? '?theme=clair' : ''}" width="360" height="290" style="border:0;border-radius:16px;max-width:100%" loading="lazy" title="Game Set Algo"></iframe>
<textarea readonly rows="4" aria-label="${fr ? 'Code à copier' : 'Code to copy'}">${esc(code(th))}</textarea><button type="button" data-c>${fr ? 'Copier le code' : 'Copy the code'}</button></section>`;
  return `<!doctype html><html lang="${en ? 'en' : 'fr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${fr ? 'Intégrer l’algo sur ton site — Game Set Algo' : 'Embed the algo on your site — Game Set Algo'}</title>
<meta name="description" content="${fr ? 'Un petit cadre gratuit avec le match du jour de l’algo et ses %, à coller sur ton site, ton blog ou ton forum.' : 'A free little frame with the algo’s match of the day and its %, to paste on your site, blog or forum.'}">
<link rel="canonical" href="${SITE}${en ? '/en' : ''}/integrer">
<style>
@font-face{font-family:"Bungee";font-display:swap;src:url(/polices/bungee-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:400;font-display:swap;src:url(/polices/barlow-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:600;font-display:swap;src:url(/polices/barlow-600.woff2) format("woff2")}
*{box-sizing:border-box}body{margin:0;background:#0E0A24;color:#F4F1FF;font:400 17px/1.55 "Barlow",system-ui,sans-serif}
.p{max-width:760px;margin:0 auto;padding:22px 18px 60px}a{color:#2EE6FF}
.mq{font-family:"Bungee",system-ui,sans-serif;color:#F4F1FF;text-decoration:none}.mq b{color:#2EE6FF;font-weight:400}
h1{font-family:"Bungee",system-ui,sans-serif;font-weight:400;font-size:clamp(1.5rem,5.5vw,2.2rem);line-height:1.15;margin:22px 0 10px}
h2{font-size:1.15rem;margin:26px 0 10px}.d{color:#ABA3D6}
section{display:flex;flex-direction:column;gap:10px;align-items:flex-start}
textarea{width:100%;background:#1B1342;color:#F4F1FF;border:1px solid rgba(255,255,255,.15);border-radius:12px;padding:10px;font:13px/1.4 ui-monospace,monospace;resize:vertical}
button{font:600 15px "Barlow",system-ui,sans-serif;padding:10px 16px;border-radius:999px;border:0;background:#2EE6FF;color:#0E0A24;cursor:pointer;min-height:44px}
ul{padding-left:20px}
</style></head><body><div class="p">
<a class="mq" href="/${en ? '?lang=en' : ''}">GAME SET <b>ALGO</b></a>
<h1>${fr ? 'Intègre l’algo sur ton site' : 'Embed the algo on your site'}</h1>
<p class="d">${fr ? 'Un petit cadre gratuit, mis à jour tout seul : le match du jour de l’algo, ses deux % et un lien vers sa fiche. À coller sur un site, un blog ou un forum tennis.' : 'A free little frame that updates itself: the algo’s match of the day, its two % and a link to its page. Paste it on a tennis site, blog or forum.'}</p>
<ul class="d"><li>${fr ? 'Copie le code, colle-le dans ta page (bloc HTML) : c’est tout.' : 'Copy the code, paste it in your page (HTML block): that’s it.'}</li><li>${fr ? 'Aucun cookie, aucune publicité, rien à installer.' : 'No cookies, no ads, nothing to install.'}</li><li>${fr ? 'Seulement les matchs offerts du jour, jamais de conseil.' : 'Only the day’s free matches, never any advice.'}</li></ul>
${bloc('sombre', fr ? 'Fond sombre' : 'Dark background')}
${bloc('clair', fr ? 'Fond clair' : 'Light background')}
<p class="d" style="margin-top:26px">${fr ? 'Une question ? ' : 'A question? '}<a href="mailto:support@gamesetalgo.com">support@gamesetalgo.com</a></p>
</div><script>
document.querySelectorAll('[data-c]').forEach(function(b){b.addEventListener('click',function(){var t=b.previousElementSibling;t.select();
var ok=function(){b.textContent=${JSON.stringify(fr ? 'Copié ✓' : 'Copied ✓')};};if(navigator.clipboard){navigator.clipboard.writeText(t.value).then(ok,function(){document.execCommand('copy');ok();});}else{document.execCommand('copy');ok();}});});
</script></body></html>`;
}

export async function widget(req, chemin, env, maintenant = Date.now()) {
  const en = chemin.startsWith('/en/') || new URL(req.url).searchParams.get('lang') === 'en';
  const base = { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'Content-Type': 'text/html; charset=utf-8' };
  if (INTEGRER.includes(chemin)) {
    return new Response(req.method === 'HEAD' ? null : pageIntegrer(en), { headers: { ...base, 'X-Frame-Options': 'DENY', 'Cache-Control': 'public, max-age=3600',
      'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src 'self'; frame-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" } });
  }
  const theme = new URL(req.url).searchParams.get('theme') === 'clair' ? 'clair' : 'sombre';
  const M = matchsWidget(await lireSite(env, maintenant));
  return new Response(req.method === 'HEAD' ? null : pageWidget(M, en, theme, maintenant), { headers: { ...base, 'Cache-Control': 'public, max-age=300', 'X-Robots-Tag': 'noindex',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors *" } });
}
