// ANNONCES PAR E-MAIL AUX COMPTES — 02/12/2026, paquet 640 (Lucas : « prochaine étape » → annoncer le concours de
// l'Open d'Australie aux comptes existants).
//
// RÈGLES :
//  1. Rien ne part tout seul : depuis /compte/admin, « Envoyer le test » (version française et anglaise à ADMIN_EMAIL),
//     puis « Envoyer à tous », seulement après un test. « Pause » arrête l'envoi.
//  2. Destinataires : les comptes confirmés qui ne se sont pas désinscrits des annonces. Chacun la reçoit une fois
//     (marqueur annonces.<clé> sur le compte), dans sa langue.
//  3. Rythme : au plus PAR_PASSAGE par heure et PAR_JOUR par jour (le quota Brevo du site est de 250 par jour : il reste
//     toujours de la place pour les confirmations, mots de passe, factures).
//  4. Désinscription en un clic (lien signé en pied de l'e-mail et en-tête List-Unsubscribe). Elle ne touche que les
//     annonces : les e-mails du compte (confirmation, accès, factures) continuent.
//  5. Fenêtre : l'annonce ne part plus après sa date limite (le concours a commencé).
import { lire, ecrire, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, ESC, alerte, signer } from './comptes.js';

export const PAR_PASSAGE = 25, PAR_JOUR = 150;
export const ANNONCES = Object.freeze([{ cle: 'concours-ao-2027', jusqu_au: '2027-01-16' }]);
export const annonceActive = (maintenant = Date.now()) => ANNONCES.find((a) => new Date(maintenant).toISOString().slice(0, 10) <= a.jusqu_au) || null;
const cleEtat = (A) => `annonces/${A.cle}.json`;
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const site = (env) => String(env.SITE_URL || 'https://gamesetalgo.com').replace(/\/+$/, '');

export async function lienStop(env, u) {
  return `${site(env)}/compte/stop-annonces?i=${encodeURIComponent(u.id)}&s=${await signer(env, 'stop-annonces:' + u.id)}`;
}

export function mailConcoursAO(lang, s_, stop) {
  const fr = lang !== 'en';
  const titre = fr ? "Bats l'algo pendant l'Open d'Australie" : 'Beat the algo during the Australian Open';
  const sujet = fr ? "Concours Open d'Australie : bats l'algo, gagne un mois de Plus" : 'Australian Open contest: beat the algo, win a month of Plus';
  const intro = fr
    ? "Du 17 au 31 janvier, le défi du jour de l'Arena se joue sur l'Open d'Australie. Tu choisis les vainqueurs, l'algo aussi, sur les mêmes matchs : le classement du concours ne compte que les matchs de l'Open d'Australie."
    : "From 17 to 31 January, the Arena's daily challenge is played on the Australian Open. You pick the winners, so does the algo, on the same matches: the contest ranking only counts Australian Open matches.";
  const regles = fr
    ? ['Désigne ton champion messieurs et ta championne dames dès la sortie du tableau, avant le 17 janvier',
      'Les matchs se jouent la nuit en France : chaque journée ouvre la veille à midi, tu choisis l’après-midi ou le soir',   // 996
      'Au moins 30 choix jugés pour être classé',
      "Le premier du classement qui bat l'algo gagne 1 mois d'accès Plus"]
    : ["Name your men's and women's champions as soon as the draw is out, before 17 January",
      "Each day's matches open at noon (Paris time) the day before: pick in the afternoon or the evening",   // 996
      'At least 30 judged picks to be ranked',
      'The top-ranked player who beats the algo wins 1 month of Plus access'];
  const gratuit = fr ? "Gratuit et sans mise : ce n'est pas un pari." : "Free, no stake: it's not a bet.";
  const pourquoi = fr ? 'Tu reçois cet e-mail parce que tu as un compte Game Set Algo.' : 'You are receiving this e-mail because you have a Game Set Algo account.';
  const lib = fr ? 'Ne plus recevoir les annonces' : 'Stop receiving announcements';
  const arena = `${s_}${fr ? '' : '/en'}/arena`;
  return {
    sujet,
    html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Concours' : 'Contest', titre,
      corps: MAIL_P(ESC(intro)) + MAIL_LISTE(regles.map(ESC)) + MAIL_P(ESC(gratuit)),
      bouton: { lib: fr ? "Ouvrir l'Arena" : 'Open the Arena', url: arena },
      pied: [`${ESC(pourquoi)} <a href="${ESC(stop)}" style="color:#ABA3D6">${ESC(lib)}</a>`], site: s_ }),
    texte: [intro, ...regles.map((x) => '- ' + x), gratuit, arena, '', `${pourquoi} ${lib} : ${stop}`].join('\n'),
    entetes: { 'List-Unsubscribe': `<${stop}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
}
const MAILS = { 'concours-ao-2027': mailConcoursAO };

const eligible = (u, A) => !!(u && u.verifie && u.email && !u.sans_annonces && !(u.annonces || {})[A.cle]);

// cron horaire : un passage d'envoi si l'annonce est lancée
export async function envoiAnnonces(env, maintenant = Date.now()) {
  const A = annonceActive(maintenant);
  if (!A) return null;
  const etat = (await lireJson(env, cleEtat(A))) || {};
  if (!etat.lance_le || etat.fini_le) return null;
  const jour = new Date(maintenant).toISOString().slice(0, 10);
  const jourN = etat.jour === jour ? Number(etat.jour_n) || 0 : 0;
  const max = Math.min(PAR_PASSAGE, PAR_JOUR - jourN);
  if (max <= 0) return { envoyes: 0, reste: true };
  let n = 0, reste = false, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!eligible(u, A)) continue;
      if (n >= max) { reste = true; break; }
      let ok = false;
      try { ok = !!(await envoyerMail(env, u.email, MAILS[A.cle](u.lang, site(env), await lienStop(env, u)))).ok; } catch (e) { ok = false; }
      if (!ok) { reste = true; break; }                          // quota ou Brevo : repris à l'heure suivante
      u.annonces = { ...(u.annonces || {}), [A.cle]: new Date(maintenant).toISOString() };
      await ecrire(env, u);
      n++;
    }
    curseur = !reste && l.truncated ? l.cursor : undefined;
  } while (curseur);
  etat.envoyes = (Number(etat.envoyes) || 0) + n;
  etat.jour = jour;
  etat.jour_n = jourN + n;
  if (!reste) {
    etat.fini_le = new Date(maintenant).toISOString();
    await alerte(env, `annonce « ${A.cle} » envoyée à tous : ${etat.envoyes} e-mail${etat.envoyes > 1 ? 's' : ''}`);
  }
  await ecrireJson(env, cleEtat(A), etat);
  return { envoyes: n, reste };
}

// lien de désinscription (GET, ou POST « un clic » des messageries)
export async function stopAnnonces(req, env, url) {
  const id = String(url.searchParams.get('i') || ''), s = String(url.searchParams.get('s') || '');
  let ok = false;
  if (/^[A-Za-z0-9_-]{4,80}$/.test(id) && s && s === (await signer(env, 'stop-annonces:' + id))) {
    const u = await lire(env, id);
    if (u) {
      if (!u.sans_annonces) { u.sans_annonces = new Date().toISOString(); await ecrire(env, u); }
      ok = true;
    }
  }
  const html = `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Game Set Algo</title><style>body{font:16px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;margin:0;padding:24px;line-height:1.5}a{color:#2ee6ff}</style></head><body>
${ok ? `<p><b>C'est noté : tu ne recevras plus les annonces.</b><br>Les e-mails liés à ton compte (confirmation, accès, factures) continuent.</p>
<p><b>Done: you will no longer receive announcements.</b><br>E-mails about your account (confirmation, access, invoices) continue.</p>`
    : `<p>Lien invalide. / Invalid link.</p>`}<p><a href="/">gamesetalgo.com</a></p></body></html>`;
  return new Response(req.method === 'POST' ? null : html, { status: ok ? 200 : 400,
    headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex', 'Referrer-Policy': 'no-referrer' } });
}

// administration : état, test, lancer, pause
async function compter(env, A) {
  let comptes = 0, recus = 0, desinscrits = 0, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!u || !u.verifie || !u.email) continue;
      comptes++;
      if ((u.annonces || {})[A.cle]) recus++;
      else if (u.sans_annonces) desinscrits++;
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  return { comptes, recus, desinscrits, a_envoyer: comptes - recus - desinscrits };
}
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store' } });

export async function adminAnnonces(req, env, url) {
  if (url.pathname !== '/compte/admin/api/annonce') return null;
  const A = annonceActive();
  if (!A) return json({ ok: false, erreur: 'aucune annonce en cours' });
  const etat = (await lireJson(env, cleEtat(A))) || {};
  if (req.method === 'GET') return json({ ok: true, cle: A.cle, jusqu_au: A.jusqu_au, etat, ...(await compter(env, A)), par_jour: PAR_JOUR });
  if (req.method !== 'POST') return json({ ok: false, erreur: 'méthode' }, 405);
  const o = req.headers.get('Origin');
  if (o && o !== url.origin) return json({ ok: false, erreur: 'origine' }, 403);
  let b = null; try { b = await req.json(); } catch (e) { b = null; }
  const action = String((b && b.action) || '');
  if (action === 'test') {
    const a = String(env.ADMIN_EMAIL || '').trim();
    if (!a.includes('@')) return json({ ok: false, erreur: 'secret ADMIN_EMAIL absent' });
    const faux = { id: 'test', email: a };
    let ok = true;
    for (const L of ['fr', 'en']) {
      const m = MAILS[A.cle](L, site(env), await lienStop(env, faux));
      try { ok = !!(await envoyerMail(env, a, { ...m, sujet: '[TEST] ' + m.sujet })).ok && ok; } catch (e) { ok = false; }
    }
    if (ok) { etat.test_le = new Date().toISOString(); await ecrireJson(env, cleEtat(A), etat); }
    return json({ ok, erreur: ok ? null : 'envoi impossible (Brevo ou quota)' });
  }
  if (action === 'lancer') {
    if (!etat.test_le) return json({ ok: false, erreur: "envoie d'abord le test" });
    etat.lance_le = etat.lance_le || new Date().toISOString();
    delete etat.pause_le;
    await ecrireJson(env, cleEtat(A), etat);
    await alerte(env, `annonce « ${A.cle} » lancée (au plus ${PAR_JOUR} e-mails par jour)`);
    return json({ ok: true });
  }
  if (action === 'pause') {
    if (etat.lance_le && !etat.fini_le) { etat.pause_le = new Date().toISOString(); delete etat.lance_le; await ecrireJson(env, cleEtat(A), etat); }
    return json({ ok: true });
  }
  return json({ ok: false, erreur: 'action inconnue' }, 400);
}
