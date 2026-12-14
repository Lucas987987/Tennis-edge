// LA LETTRE DU LUNDI — 11/12/2026, paquet 888 (Lucas : « ok pour le mail du lundi »).
//
// RÈGLES :
//  1. Rien ne part tant qu'elle n'est pas activée depuis /compte/admin : « Envoyer le test » (français et anglais à
//     ADMIN_EMAIL), puis « Activer » (seulement après un test). « Désactiver » l'arrête.
//  2. Destinataires : les comptes GRATUITS confirmés (sans accès Plus en cours), qui ne se sont pas désinscrits des
//     annonces (même lien, même marqueur sans_annonces). Une fois par semaine (marqueur hebdo = « AAAA-Wss »), dans sa langue.
//  3. Quand : le lundi à partir de 8 h (heure de Paris), au plus PAR_PASSAGE par heure et PAR_JOUR par jour (quota Brevo
//     du site : 250 par jour, partagé) ; ce qui n'est pas parti le lundi part le mardi ou le mercredi, jamais après.
//  4. Contenu : le bilan de l'algo la semaine passée (site_plus.json, comme l'e-mail de fin d'essai, défaites comprises),
//     la curiosité de la semaine et trois matchs à suivre (prive/site/hebdo.json, écrit par scripts/pages_seo.py), ce que
//     Plus ajoute. Aucune cote, aucun conseil de pari. Rien ne part une semaine sans bilan ni curiosité.
import { lire, ecrire, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, ESC, alerte, abonne, bilanEssai, PLUS_BASKET, PLUS_FOOT } from './comptes.js';
import { lienStop } from './annonces.js';

export const PAR_PASSAGE = 25, PAR_JOUR = 120, HEURE = 8;
const CLE = 'hebdo/etat.json';
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const site = (env) => String(env.SITE_URL || 'https://gamesetalgo.com').replace(/\/+$/, '');

// heure de Paris : jour de la semaine (1 = lundi … 7 = dimanche), heure, date du lundi de la semaine, semaine ISO
export function paris(maintenant = Date.now()) {
  const P = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Paris', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', hourCycle: 'h23', weekday: 'short' }).formatToParts(new Date(maintenant)).map((p) => [p.type, p.value]));
  const j = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6, Sun: 7 }[P.weekday];
  const d = new Date(Date.UTC(+P.year, +P.month - 1, +P.day));
  const lundi = new Date(d.getTime() - (j - 1) * 86400e3);
  const jeudi = new Date(lundi.getTime() + 3 * 86400e3), an = jeudi.getUTCFullYear();
  const sem = 1 + Math.floor((jeudi - Date.UTC(an, 0, 1)) / (7 * 86400e3));
  return { j, h: +P.hour, lundi: lundi.toISOString().slice(0, 10), semaine: `${an}-W${String(sem).padStart(2, '0')}` };
}

export const eligible = (u, semaine, maintenant = Date.now()) => !!(u && u.verifie && u.email && !u.sans_annonces && !abonne(u, maintenant) && u.hebdo !== semaine);

export function mailHebdo(lang, s_, stop, B, H) {
  const fr = lang !== 'en', P = [];
  const titre = fr ? "La semaine de l'algo" : "The algo's week";
  const sujet = B ? (fr ? `La semaine de l'algo : ${B.ok} vainqueurs trouvés sur ${B.n}` : `The algo's week: ${B.ok} winners found out of ${B.n}`) : titre;
  const H2 = (t) => `<p style="margin:18px 0 8px;color:#D4FF3A;font-size:13px;font-weight:bold;letter-spacing:1px;text-transform:uppercase">${ESC(t)}</p>`;
  let corps = '';
  if (B) {
    const pct = Math.round(100 * B.ok / B.n);
    const L = [fr ? `La semaine passée, l'algo a jugé ${B.n} matchs terminés et trouvé ${B.ok} vainqueurs (${pct} %).` : `Last week, the algo called ${B.n} finished matches and found ${B.ok} winners (${pct}%).`];
    if (B.sur_n >= 5) L.push(fr ? `Quand il était sûr à 70 % ou plus : ${B.sur_ok} sur ${B.sur_n}.` : `When it was 70% sure or more: ${B.sur_ok} out of ${B.sur_n}.`);
    if (B.exemple) L.push(fr ? `Par exemple : ${B.exemple.gagnant} donné gagnant à ${B.exemple.pct} % contre ${B.exemple.perdant}${B.exemple.score ? `, victoire ${B.exemple.score}` : ''}.`
      : `For example: ${B.exemple.gagnant} given a ${B.exemple.pct}% chance against ${B.exemple.perdant}${B.exemple.score ? `, won ${B.exemple.score}` : ''}.`);
    L.push(fr ? 'Défaites comprises : tout est publié avant le match, dans le bilan du site.' : 'Misses included: everything is published before the match, in the site’s record.');
    corps += H2(fr ? 'Le bilan de la semaine' : "The week's record") + MAIL_P(`<b>${ESC(L[0])}</b>`) + L.slice(1).map((x) => MAIL_P(ESC(x))).join('');
    P.push(...L);
  }
  const C = H && H.curiosite && H.curiosite[fr ? 'fr' : 'en'];
  if (C) {
    const u = s_ + (fr ? '' : '/en') + String(H.curiosite.url || '/records');
    corps += H2(fr ? 'La curiosité de la semaine' : 'Curiosity of the week') + MAIL_P(ESC(C) + ` <a href="${ESC(u)}" style="color:#2EE6FF">${fr ? 'Tous les records' : 'All the records'} →</a>`);
    P.push(C, u);
  }
  const A = (H && H.a_suivre) || [];
  if (A.length) {
    const quand = (d) => { const t = new Date(String(d).slice(0, 16) + 'Z'); return Number.isFinite(t.getTime())
      ? t.toLocaleDateString(fr ? 'fr-FR' : 'en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' }) : ''; };
    const L = A.map((m) => `${m.home} – ${m.away} · ${m.tournoi}${quand(m.debut) ? ' · ' + quand(m.debut) : ''} — ${fr ? "l'algo" : 'the algo'} : ${m.fav} ${m.pct}${fr ? ' %' : '%'}`);
    corps += H2(fr ? 'À suivre cette semaine' : 'To watch this week') + MAIL_LISTE(L.map(ESC));
    P.push(...L);
  }
  const plus = fr ? ['le détail de tous les matchs : score exact, sets, jeux, tie-breaks', 'le vrai bilan de chaque joueur en favori et en outsider, tranche par tranche', PLUS_BASKET.fr, PLUS_FOOT.fr, 'les notifications sur tes joueurs et le direct']
    : ['the details of every match: exact score, sets, games, tie-breaks', "each player's real record as favourite and as underdog, range by range", PLUS_BASKET.en, PLUS_FOOT.en, 'notifications for your players and live'];
  corps += H2(fr ? 'Avec Plus' : 'With Plus') + MAIL_LISTE(plus.map(ESC));
  const pourquoi = fr ? 'Tu reçois cette lettre parce que tu as un compte Game Set Algo.' : 'You are receiving this letter because you have a Game Set Algo account.';
  const lib = fr ? 'Ne plus recevoir la lettre ni les annonces' : 'Stop the letter and announcements';
  return {
    sujet,
    html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Lettre du lundi' : 'Monday letter', titre, corps,
      bouton: { lib: fr ? 'Passer à Plus' : 'Go Plus', url: `${s_}/${fr ? '' : '?lang=en'}#plus` },
      pied: [ESC(fr ? 'Ce site ne donne aucun conseil de pari.' : 'This site gives no betting advice.'), `${ESC(pourquoi)} <a href="${ESC(stop)}" style="color:#ABA3D6">${ESC(lib)}</a>`], site: s_ }),
    texte: [...P, '', ...plus.map((x) => '- ' + x), `${s_}/#plus`, '', `${pourquoi} ${lib} : ${stop}`].join('\n'),
    entetes: { 'List-Unsubscribe': `<${stop}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
}

// le contenu de la semaine : le bilan des 7 jours avant le lundi 0 h (Paris) et le fichier écrit par le site
export async function contenu(env, maintenant = Date.now()) {
  const p = paris(maintenant);
  const fin = Date.parse(p.lundi + 'T00:00:00+01:00'), debut = fin - 7 * 86400e3;
  const siteP = await lireJson(env, 'site/algo/site_plus.json');
  let B = null;
  try { B = bilanEssai(siteP, debut, fin); } catch (e) { B = null; }
  const H = await lireJson(env, 'prive/site/hebdo.json');
  return { B, H, semaine: p.semaine };
}

// cron horaire
export async function envoiHebdo(env, maintenant = Date.now()) {
  const etat = (await lireJson(env, CLE)) || {};
  if (!etat.actif) return null;
  const p = paris(maintenant);
  if (p.j > 3 || (p.j === 1 && p.h < HEURE)) return null;
  const S = (etat.semaines || {})[p.semaine] || {};
  if (S.fini_le || S.rien) return null;
  const jour = new Date(maintenant).toISOString().slice(0, 10);
  const jourN = S.jour === jour ? Number(S.jour_n) || 0 : 0;
  const max = Math.min(PAR_PASSAGE, PAR_JOUR - jourN);
  if (max <= 0) return { envoyes: 0, reste: true };
  const { B, H } = await contenu(env, maintenant);
  const sauver = async (x) => { etat.semaines = Object.fromEntries(Object.entries({ ...(etat.semaines || {}), [p.semaine]: x }).sort().slice(-8)); await ecrireJson(env, CLE, etat); };
  if (!B && !(H && H.curiosite)) { await sauver({ ...S, rien: new Date(maintenant).toISOString() }); return { envoyes: 0, reste: false }; }
  let n = 0, reste = false, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!eligible(u, p.semaine, maintenant)) continue;
      if (n >= max) { reste = true; break; }
      let ok = false;
      try { ok = !!(await envoyerMail(env, u.email, mailHebdo(u.lang, site(env), await lienStop(env, u), B, H))).ok; } catch (e) { ok = false; }
      if (!ok) { reste = true; break; }                          // quota ou Brevo : repris à l'heure suivante
      u.hebdo = p.semaine;
      await ecrire(env, u);
      n++;
    }
    curseur = !reste && l.truncated ? l.cursor : undefined;
  } while (curseur);
  const x = { ...S, envoyes: (Number(S.envoyes) || 0) + n, jour, jour_n: jourN + n };
  if (!reste) {
    x.fini_le = new Date(maintenant).toISOString();
    await alerte(env, `lettre du lundi ${p.semaine} envoyée : ${x.envoyes} e-mail${x.envoyes > 1 ? 's' : ''}`);
  }
  await sauver(x);
  return { envoyes: n, reste };
}

const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store' } });

// administration : état, test, activer, désactiver (la route est déjà réservée à l'admin par le worker)
export async function adminHebdo(req, env, url) {
  if (url.pathname !== '/compte/admin/api/hebdo') return null;
  const etat = (await lireJson(env, CLE)) || {};
  const p = paris();
  if (req.method === 'GET') {
    let gratuits = 0, curseur;
    do {
      const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
      for (const o of l.objects || []) { const u = await lire(env, o.key.slice('comptes/u/'.length, -5)); if (eligible(u, '')) gratuits++; }
      curseur = l.truncated ? l.cursor : undefined;
    } while (curseur);
    return json({ ok: true, actif: !!etat.actif, test_le: etat.test_le || null, semaine: p.semaine, cette_semaine: (etat.semaines || {})[p.semaine] || null, gratuits, par_jour: PAR_JOUR });
  }
  if (req.method !== 'POST') return json({ ok: false, erreur: 'méthode' }, 405);
  const o = req.headers.get('Origin');
  if (o && o !== url.origin) return json({ ok: false, erreur: 'origine' }, 403);
  let b = null; try { b = await req.json(); } catch (e) { b = null; }
  const action = String((b && b.action) || '');
  if (action === 'test') {
    const a = String(env.ADMIN_EMAIL || '').trim();
    if (!a.includes('@')) return json({ ok: false, erreur: 'secret ADMIN_EMAIL absent' });
    const { B, H } = await contenu(env);
    if (!B && !(H && H.curiosite)) return json({ ok: false, erreur: 'rien à envoyer cette semaine (ni bilan ni curiosité)' });
    let ok = true;
    for (const L of ['fr', 'en']) {
      const m = mailHebdo(L, site(env), await lienStop(env, { id: 'test', email: a }), B, H);
      try { ok = !!(await envoyerMail(env, a, { ...m, sujet: '[TEST] ' + m.sujet })).ok && ok; } catch (e) { ok = false; }
    }
    if (ok) { etat.test_le = new Date().toISOString(); await ecrireJson(env, CLE, etat); }
    return json({ ok, erreur: ok ? null : 'envoi impossible (Brevo ou quota)' });
  }
  if (action === 'activer') {
    if (!etat.test_le) return json({ ok: false, erreur: "envoie d'abord le test" });
    etat.actif = new Date().toISOString();
    await ecrireJson(env, CLE, etat);
    await alerte(env, `lettre du lundi activée (comptes gratuits, au plus ${PAR_JOUR} e-mails par jour)`);
    return json({ ok: true });
  }
  if (action === 'desactiver') {
    delete etat.actif;
    await ecrireJson(env, CLE, etat);
    return json({ ok: true });
  }
  return json({ ok: false, erreur: 'action inconnue' }, 400);
}
