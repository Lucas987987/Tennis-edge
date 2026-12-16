// L'E-MAIL DU MATIN — 16/12/2026, paquet 1036 (Lucas : « lance les 4 » — 1 : « donner une raison de revenir »).
//
// Constat (admin, 7 jours) : les comptes gratuits viennent une fois et ne reviennent pas (aucun favori, 1 jour de visite).
// RÈGLES :
//  1. SUR DEMANDE SEULEMENT : le compte coche « L'e-mail du matin » (fenêtre « Qui veux-tu suivre ? » ou rubrique Compte).
//     Rien n'est coché d'office. Lien « ne plus recevoir » en un clic dans chaque e-mail (et en-tête List-Unsubscribe).
//  2. Rien ne part tant que l'envoi n'est pas activé depuis /compte/admin : « Envoyer le test » (français et anglais à
//     ADMIN_EMAIL), puis « Activer ». « Désactiver » l'arrête.
//  3. Quand : chaque jour à partir de 8 h (Paris), une fois par jour et par compte, au plus PAR_PASSAGE par heure et
//     PAR_JOUR par jour (quota Brevo du site partagé). Si le match du jour n'est pas encore choisi, l'heure suivante ;
//     à partir de 11 h, avec ce qu'il y a. Jamais après 13 h. Rien ne part un jour sans aucun match offert à venir.
//  4. Contenu : les matchs offerts du jour (tennis, foot, NBA, EuroLeague · EuroCup) avec le % de l'algo (ouvert à tous),
//     les matchs du jour des joueurs de tennis suivis, et ce que l'algo a fait hier (défaites comprises). Aucune cote,
//     aucun conseil de pari.
import { lire, ecrire, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, ESC, alerte, bilanEssai, favorisDe, signer } from './comptes.js';

export const PAR_PASSAGE = 30, PAR_JOUR = 120, HEURE = 8, HEURE_SANS_ATTENDRE = 11, HEURE_MAX = 13, FENETRE_H = 20;
const CLE = 'matin/etat.json';
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const site = (env) => String(env.SITE_URL || 'https://gamesetalgo.com').replace(/\/+$/, '');
const heureDeParis = (t) => Number(new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: 'Europe/Paris' }).format(new Date(t)));
export const jourDeParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const t0 = (d) => Date.parse(d && !/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d + 'Z' : d);
const heure = (t, fr) => new Intl.DateTimeFormat(fr ? 'fr-FR' : 'en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' }).format(new Date(t));
const pc = (x, fr) => `${Math.round(x)}${fr ? ' %' : '%'}`;

export const eligible = (u, jour) => !!(u && u.verifie && u.email && u.mail_matin && !u.desactive && u.matin !== jour);

export async function lienStopMatin(env, u) {
  return `${site(env)}/compte/stop-matin?i=${encodeURIComponent(u.id)}&s=${await signer(env, 'stop-matin:' + u.id)}`;
}

// ------------------------------------------------------------------ le contenu du jour (commun à tous les comptes)
// S : site.json complet (tennis), F : foot_libre.json, N : nba_libre.json, E : basket_libre.json, P : site_plus.json
export function offertsDuJour({ S, F, N, E }, maintenant = Date.now()) {
  const out = [];
  // les 20 prochaines heures : la journée en Europe et la nuit qui suit (NBA, Open d'Australie)
  const garde = (t) => Number.isFinite(t) && t > maintenant && t <= maintenant + FENETRE_H * 3600e3;
  const vus = new Set();
  for (const o of [S && S.match_du_jour, S && S.match_offert]) {
    const m = o && o.uid && ((S && S.matchs) || []).find((x) => x.uid === o.uid);
    const t = m && Date.parse(m.debut_utc || '') || (m && t0(m.debut));
    if (!m || vus.has(m.uid) || typeof m.p_home !== 'number' || m.verrou || !garde(t)) continue;
    vus.add(m.uid);
    const p = Math.round(m.p_home * 100);
    out.push({ sport: 'tennis', t, quoi: m.tournoi || m.circuit || '', a: m.home, b: m.away, pa: p, pb: 100 - p, url: '/' });
  }
  if (F && Array.isArray(F.matchs)) {
    const ids = new Set(F.offerts || []);
    F.matchs.filter((m) => (m.offert || ids.has(m.id)) && m.p && m.p['1n2']).map((m) => ({ m, t: t0(m.debut) })).filter((x) => garde(x.t))
      .sort((x, y) => x.t - y.t).slice(0, 2).forEach(({ m, t }) => {
        const q = m.p['1n2'];
        out.push({ sport: 'foot', t, quoi: m.comp || '', a: m.dom, b: m.ext, pa: q['1'] * 100, pn: q.N * 100, pb: q['2'] * 100, url: '/foot' });
      });
  }
  for (const [d, comp] of [[N, 'NBA'], [E, null]]) {
    if (!d || !Array.isArray(d.matchs)) continue;
    const nom = (c, x) => { const n = x && typeof x === 'object' ? (x.nom || x.code) : (((d.equipes || {})[c + ':' + x] || {}).nom || x); return String(n || ''); };
    d.matchs.filter((m) => m.offert && typeof m.p_dom === 'number').map((m) => ({ m, t: t0(m.debut) })).filter((x) => garde(x.t))
      .sort((x, y) => x.t - y.t).slice(0, 2).forEach(({ m, t }) => {
        const p = Math.round(m.p_dom);
        out.push({ sport: 'basket', t, quoi: comp || ({ E: 'EuroLeague', U: 'EuroCup' }[m.comp] || m.comp || ''), a: nom(m.comp, m.dom), b: nom(m.comp, m.ext),
          pa: p, pb: 100 - p, url: comp === 'NBA' ? '/basket?comp=N' : '/basket' });
      });
  }
  return out;
}

// les matchs à venir (20 prochaines heures) des joueurs de tennis suivis — % si le match est ouvert (pas de verrou)
export function favorisDuJour(u, S, maintenant = Date.now()) {
  const F = new Set(favorisDe(u).joueurs.filter((k) => !/^(ft|bk):/.test(k)));
  if (!F.size || !S || !Array.isArray(S.matchs)) return [];
  return S.matchs.map((m) => ({ m, t: Date.parse(m.debut_utc || '') || t0(m.debut) }))
    .filter(({ m, t }) => (F.has(m.home) || F.has(m.away)) && Number.isFinite(t) && t > maintenant && t <= maintenant + FENETRE_H * 3600e3)
    .sort((x, y) => x.t - y.t).slice(0, 6)
    .map(({ m, t }) => ({ t, quoi: m.tournoi || m.circuit || '', a: m.home, b: m.away, pa: !m.verrou && typeof m.p_home === 'number' ? Math.round(m.p_home * 100) : null }));
}

// hier (jour de Paris), défaites comprises — null s'il y a trop peu de matchs (bilanEssai)
export function hier(P, maintenant = Date.now()) {
  const auj = jourDeParis(maintenant);
  const fin = Date.parse(auj + 'T00:00:00+01:00'), debut = fin - 86400e3;
  try { return bilanEssai(P, debut, fin); } catch (e) { return null; }
}

export function mailMatin(lang, s_, stop, O, Fv, B, maintenant = Date.now()) {
  const fr = lang !== 'en', P = [];
  const quand = new Date(maintenant).toLocaleDateString(fr ? 'fr-FR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'Europe/Paris' });
  const H2 = (t) => `<p style="margin:18px 0 8px;color:#D4FF3A;font-size:13px;font-weight:bold;letter-spacing:1px;text-transform:uppercase">${ESC(t)}</p>`;
  const ico = { tennis: '🎾', foot: '⚽', basket: '🏀' };
  const ligne = (x) => {
    const pcs = x.pn != null
      ? `${x.a} ${pc(x.pa, fr)} · ${fr ? 'nul' : 'draw'} ${pc(x.pn, fr)} · ${x.b} ${pc(x.pb, fr)}`
      : `${x.a} ${pc(x.pa, fr)} – ${x.b} ${pc(x.pb, fr)}`;
    return { html: `${ico[x.sport] || ''} <b>${ESC(x.a)} – ${ESC(x.b)}</b> · ${ESC(heure(x.t, fr))}${x.quoi ? ' · ' + ESC(x.quoi) : ''}<br><span style="color:#ABA3D6">${fr ? "L'algo" : 'The algo'} : ${ESC(pcs)}</span>`,
      txt: `${x.a} – ${x.b} · ${heure(x.t, fr)}${x.quoi ? ' · ' + x.quoi : ''} — ${fr ? "l'algo" : 'the algo'} : ${pcs}` };
  };
  let corps = MAIL_P(ESC(fr ? `Bonjour ! Voici ta journée vue par l'algo, ${quand}.` : `Good morning! Here is your day seen by the algo, ${quand}.`));
  const L = O.map(ligne);
  corps += H2(fr ? 'Offerts aujourd’hui' : 'Free today') + MAIL_LISTE(L.map((x) => x.html));
  P.push(fr ? 'Offerts aujourd’hui :' : 'Free today:', ...L.map((x) => '- ' + x.txt));
  if (Fv.length) {
    const LF = Fv.map((x) => {
      const pcs = x.pa == null ? (fr ? 'le % sur le site' : 'the % on the site') : `${x.a} ${pc(x.pa, fr)} – ${x.b} ${pc(100 - x.pa, fr)}`;
      return { html: `<b>${ESC(x.a)} – ${ESC(x.b)}</b> · ${ESC(heure(x.t, fr))}${x.quoi ? ' · ' + ESC(x.quoi) : ''}<br><span style="color:#ABA3D6">${ESC(pcs)}</span>`,
        txt: `${x.a} – ${x.b} · ${heure(x.t, fr)} — ${pcs}` };
    });
    corps += H2(fr ? 'Tes joueurs jouent aujourd’hui' : 'Your players play today') + MAIL_LISTE(LF.map((x) => x.html));
    P.push('', fr ? 'Tes joueurs :' : 'Your players:', ...LF.map((x) => '- ' + x.txt));
  } else {
    const t = fr ? 'Suis tes joueurs et tes équipes : leurs matchs du jour arriveront ici.' : 'Follow your players and teams: their matches of the day will show up here.';
    corps += MAIL_P(`<span style="color:#ABA3D6">${ESC(t)}</span> <a href="${ESC(s_ + (fr ? '' : '/?lang=en') + (fr ? '/?favoris=1' : '&favoris=1'))}" style="color:#2EE6FF">${fr ? 'Choisir' : 'Pick'} →</a>`);
    P.push('', t);
  }
  if (B) {
    const pct = Math.round(100 * B.ok / B.n);
    const t = fr ? `Hier, l'algo a trouvé ${B.ok} vainqueurs sur ${B.n} matchs (${pct} %), défaites comprises.` : `Yesterday, the algo found ${B.ok} winners out of ${B.n} matches (${pct}%), misses included.`;
    corps += H2(fr ? 'Hier' : 'Yesterday') + MAIL_P(ESC(t) + ` <a href="${ESC(s_ + (fr ? '/bilans' : '/en/bilans'))}" style="color:#2EE6FF">${fr ? 'Le bilan' : 'The record'} →</a>`);
    P.push('', t);
  }
  const pourquoi = fr ? 'Tu reçois cet e-mail parce que tu l’as demandé sur ton compte Game Set Algo.' : 'You are receiving this e-mail because you asked for it on your Game Set Algo account.';
  const lib = fr ? 'Ne plus recevoir l’e-mail du matin' : 'Stop the morning e-mail';
  const premier = O[0];
  const sujet = fr ? `Ce matin : ${premier.a} – ${premier.b}${O.length > 1 ? ` et ${O.length - 1} autre${O.length > 2 ? 's' : ''} match${O.length > 2 ? 's' : ''}` : ''} · le % de l'algo`
    : `This morning: ${premier.a} – ${premier.b}${O.length > 1 ? ` and ${O.length - 1} more` : ''} · the algo's %`;
  return {
    sujet,
    html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? "L'e-mail du matin" : 'The morning e-mail', titre: fr ? 'Ta journée vue par l’algo' : 'Your day seen by the algo', corps,
      bouton: { lib: fr ? 'Tous les matchs du jour' : "All of today's matches", url: `${s_}/${fr ? '' : '?lang=en'}` },
      pied: [ESC(fr ? 'Ce site ne donne aucun conseil de pari.' : 'This site gives no betting advice.'), `${ESC(pourquoi)} <a href="${ESC(stop)}" style="color:#ABA3D6">${ESC(lib)}</a>`], site: s_ }),
    texte: [...P, '', `${s_}/`, '', `${pourquoi} ${lib} : ${stop}`].join('\n'),
    entetes: { 'List-Unsubscribe': `<${stop}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
}

export async function donnees(env) {
  const [S, F, N, E, P] = await Promise.all(['site.json', 'foot_libre.json', 'nba_libre.json', 'basket_libre.json', 'site_plus.json']
    .map((f) => lireJson(env, 'site/algo/' + f)));
  return { S, F, N, E, P };
}

// cron horaire
export async function envoiMatin(env, maintenant = Date.now()) {
  if (!env.COFFRE) return null;
  const etat = (await lireJson(env, CLE)) || {};
  if (!etat.actif) return null;
  const h = heureDeParis(maintenant), jour = jourDeParis(maintenant);
  if (h < HEURE || h > HEURE_MAX) return null;
  const J = (etat.jours || {})[jour] || {};
  if (J.fini_le || J.rien) return null;
  const D = await donnees(env);
  const mdj = D.S && D.S.match_du_jour;
  if ((!mdj || mdj.jour !== jour) && h < HEURE_SANS_ATTENDRE) return { envoyes: 0, attente: true };
  const sauver = async (x) => { etat.jours = Object.fromEntries(Object.entries({ ...(etat.jours || {}), [jour]: x }).sort().slice(-10)); await ecrireJson(env, CLE, etat); };
  const O = offertsDuJour(D, maintenant);
  if (!O.length) { await sauver({ ...J, rien: new Date(maintenant).toISOString() }); return { envoyes: 0, rien: true }; }
  const B = hier(D.P, maintenant);
  const max = Math.min(PAR_PASSAGE, PAR_JOUR - (Number(J.envoyes) || 0));
  let n = 0, reste = false, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!eligible(u, jour)) continue;
      if (n >= max) { reste = true; break; }
      let ok = false;
      try { ok = !!(await envoyerMail(env, u.email, mailMatin(u.lang, site(env), await lienStopMatin(env, u), O, favorisDuJour(u, D.S, maintenant), B, maintenant))).ok; } catch (e) { ok = false; }
      if (!ok) { reste = true; break; }                          // quota ou Brevo : repris à l'heure suivante
      u.matin = jour;
      await ecrire(env, u);
      n++;
    }
    curseur = !reste && l.truncated ? l.cursor : undefined;
  } while (curseur);
  const x = { ...J, envoyes: (Number(J.envoyes) || 0) + n };
  if (!reste) x.fini_le = new Date(maintenant).toISOString();
  await sauver(x);
  return { envoyes: n, reste };
}

// le compte coche / décoche (API /compte/api/mail_matin, connecté)
export async function choixMatin(u, actif, env) {
  if (actif) u.mail_matin = u.mail_matin || new Date().toISOString();
  else delete u.mail_matin;
  await ecrire(env, u);
  return !!u.mail_matin;
}

// lien « ne plus recevoir » (GET, ou POST « un clic » des messageries)
export async function stopMatin(req, env, url) {
  const id = String(url.searchParams.get('i') || ''), s = String(url.searchParams.get('s') || '');
  let ok = false;
  if (/^[A-Za-z0-9_-]{4,80}$/.test(id) && s && s === (await signer(env, 'stop-matin:' + id))) {
    const u = await lire(env, id);
    if (u) { if (u.mail_matin) { delete u.mail_matin; await ecrire(env, u); } ok = true; }
  }
  const html = `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Game Set Algo</title><style>body{font:16px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;margin:0;padding:24px;line-height:1.5}a{color:#2ee6ff}</style></head><body>
${ok ? `<p><b>C'est noté : tu ne recevras plus l'e-mail du matin.</b><br>Tu peux le réactiver depuis ton compte.</p>
<p><b>Done: you will no longer receive the morning e-mail.</b><br>You can turn it back on from your account.</p>`
    : '<p>Lien invalide. / Invalid link.</p>'}<p><a href="/">gamesetalgo.com</a></p></body></html>`;
  return new Response(req.method === 'POST' ? null : html, { status: ok ? 200 : 400,
    headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex', 'Referrer-Policy': 'no-referrer' } });
}

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store' } });

// administration : état, test, activer, désactiver (route déjà réservée à l'admin par le worker)
export async function adminMatin(req, env, url) {
  if (url.pathname !== '/compte/admin/api/matin') return null;
  const etat = (await lireJson(env, CLE)) || {};
  const jour = jourDeParis(Date.now());
  if (req.method === 'GET') {
    let inscrits = 0, curseur;
    do {
      const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
      for (const o of l.objects || []) { const u = await lire(env, o.key.slice('comptes/u/'.length, -5)); if (eligible(u, '')) inscrits++; }
      curseur = l.truncated ? l.cursor : undefined;
    } while (curseur);
    return json({ ok: true, actif: !!etat.actif, test_le: etat.test_le || null, jour, aujourdhui: (etat.jours || {})[jour] || null, inscrits, par_jour: PAR_JOUR });
  }
  if (req.method !== 'POST') return json({ ok: false, erreur: 'méthode' }, 405);
  const o = req.headers.get('Origin');
  if (o && o !== url.origin) return json({ ok: false, erreur: 'origine' }, 403);
  let b = null; try { b = await req.json(); } catch (e) { b = null; }
  const action = String((b && b.action) || '');
  if (action === 'test') {
    const a = String(env.ADMIN_EMAIL || '').trim();
    if (!a.includes('@')) return json({ ok: false, erreur: 'secret ADMIN_EMAIL absent' });
    const D = await donnees(env), O = offertsDuJour(D);
    if (!O.length) return json({ ok: false, erreur: "aucun match offert à venir aujourd'hui : réessaie un matin" });
    let ok = true;
    for (const L of ['fr', 'en']) {
      const m = mailMatin(L, site(env), await lienStopMatin(env, { id: 'test' }), O, [], hier(D.P));
      try { ok = !!(await envoyerMail(env, a, { ...m, sujet: '[TEST] ' + m.sujet })).ok && ok; } catch (e) { ok = false; }
    }
    if (ok) { etat.test_le = new Date().toISOString(); await ecrireJson(env, CLE, etat); }
    return json({ ok, erreur: ok ? null : 'envoi impossible (Brevo ou quota)' });
  }
  if (action === 'activer') {
    if (!etat.test_le) return json({ ok: false, erreur: "envoie d'abord le test" });
    etat.actif = new Date().toISOString();
    await ecrireJson(env, CLE, etat);
    await alerte(env, `e-mail du matin activé (comptes inscrits, au plus ${PAR_JOUR} e-mails par jour)`);
    return json({ ok: true });
  }
  if (action === 'desactiver') {
    delete etat.actif;
    await ecrireJson(env, CLE, etat);
    return json({ ok: true });
  }
  return json({ ok: false, erreur: 'action inconnue' }, 400);
}
