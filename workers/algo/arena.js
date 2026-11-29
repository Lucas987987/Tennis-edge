// ARENA · « DÉFIE L'ALGO » — 29/11/2026, paquet 556, Lucas : « on doit travailler sur l'Arena pour que les personnes
// créent des comptes gratuits pour les transformer par la suite. L'Arena deviendrait un « Défie l'algo ». »
// Décisions de Lucas : abonnés Plus dans le même classement (leur lot : +1 semaine) ; les 5 matchs par la somme des Elo
// (règle neutre, simulateur/vitrine.choisir_defi) ; l'option « 3 sets » plus tard.
//
// Chaque jour, un compte CONFIRMÉ choisit le vainqueur des 5 matchs du défi (site.json → defi.matchs : l'affiche
// seulement). Le choix se change jusqu'au début du match puis il est VERROUILLÉ : l'heure est vérifiée ici, jamais celle
// du navigateur. Le % de l'algo n'est montré qu'une fois le match commencé (comme pour tout visiteur sans Plus) ; le
// choix de l'algo comparé est son pronostic JUGÉ (figé au début du match, celui du bilan public), donné par
// defi.passes une fois le match fini. Abandons et forfaits ne comptent pour personne.
// Classement du mois (heure de Paris) : seulement les joueurs d'au moins SEUIL choix jugés (« on ne conclut rien sur
// moins de 30 ») ; la ligne de l'algo est toujours là. « Bat l'algo » : plus de bons choix que l'algo SUR LES MÊMES
// matchs. Lot : une semaine d'accès Plus (abonné : +1 semaine) au meilleur joueur qui bat l'algo — Lucas le donne à la
// main ; le 1er du mois, une alerte lui donne le gagnant. Gratuit, sans obligation d'achat, sans mise : ce n'est pas un
// pari. Stockage R2 : arena/u/<compte>.json (pseudo, choix), arena/classement.json (cache), arena/gagnants/<mois>.json.
// 29/11/2026 (paquet 557, Lucas : « recevoir un message Telegram quand un joueur s'inscrit à l'Arena », « qu'il reçoive un
// mail qui confirme son inscription », « un classement en direct », « une petite flamme à côté du pseudo quand il
// enchaîne les bons résultats ») :
//   INSCRIPTION = le premier choix (ou le premier pseudo) d'un compte : e-mail de bienvenue + message dans le canal
//   Telegram du site, une seule fois ;
//   EN DIRECT : un match du défi fini est noté dès que le direct le voit terminé (/live/termines, aucune requête
//   TennisApi en plus), avec le choix de l'algo tiré de son % au début du match ; la notation officielle (vitrine, le
//   pronostic jugé du bilan) la remplace ensuite. Abandons et forfaits : attendus de la notation officielle. Classement
//   recalculé chaque minute au plus, la page se rafraîchit seule ;
//   FLAMME 🔥 : SERIE_MIN bons choix de suite ou plus (les plus récents, tous mois confondus), à côté du pseudo.
import { utilisateur, lire, rep, memeOrigine, corps, alerteAdmin, abonne, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, telegramSite, masquer } from './comptes.js';

export const SEUIL = 30, CACHE_MIN = 1, SERIE_MIN = 3, GARDE_J = 120, PSEUDO = /^[\p{L}\p{N} _.\-]{3,20}$/u;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const moisParis = (t) => jourParis(t).slice(0, 7);
const tUtc = (m) => { const d = String((m && (m.debut_utc || m.debut)) || ''); const x = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d : d + 'Z'); return Number.isFinite(x) ? x : NaN; };
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const cleJoueur = (id) => `arena/u/${id}.json`;

// 29/11/2026 (paquet 558, Lucas : « une fois le vote enregistré, voir le choix global des joueurs contre l'algo ;
// enregistrer ces données pour analyser plus tard si le choix des joueurs peut améliorer l'algo ; communiquer quand
// l'algo et les joueurs avaient raison ») — LA FOULE : par match, le nombre de choix pour chaque joueur (et la part des
// abonnés Plus), tenu à jour à chaque vote (arena/foule/<match>.json, écriture conditionnelle : deux votes en même
// temps ne s'écrasent pas). Montrée à un joueur une fois SON choix enregistré, et à tous une fois le match commencé ;
// le choix de l'algo, lui, n'apparaît toujours qu'au début du match. Une fois le match jugé officiellement, le fichier
// reçoit le vainqueur, le % et le choix de l'algo : c'est la base de l'étude future (règle du projet : apprendre sur
// une période, juger sur la suivante, rien avant 1 000 matchs, même sens sur les deux périodes) — RIEN n'entre dans
// l'algo d'ici là. Chaque matin, le bilan de la veille part dans le canal Telegram du site (pour les posts).
export const cleFoule = (uid) => `arena/foule/${String(uid).replace(/[^A-Za-z0-9_.-]/g, '_').slice(0, 120)}.json`;
export async function majFoule(env, m, jour, avant, apres, plus, maintenant = Date.now()) {
  const k = cleFoule(m.uid);
  for (let essai = 0; essai < 6; essai++) {
    const o = await env.COFFRE.get(k);
    let f = null;
    try { f = o ? JSON.parse(await o.text()) : null; } catch (e) { f = null; }
    f = f || { uid: m.uid, jour, home: m.home, away: m.away, tournoi: m.tournoi || null, circuit: m.circuit || null, debut: m.debut,
      h: 0, a: 0, h_plus: 0, a_plus: 0, premier: new Date(maintenant).toISOString() };
    const bouge = (c, pl, dlt) => {
      if (c === 'home') { f.h = Math.max(0, f.h + dlt); if (pl) f.h_plus = Math.max(0, f.h_plus + dlt); }
      if (c === 'away') { f.a = Math.max(0, f.a + dlt); if (pl) f.a_plus = Math.max(0, f.a_plus + dlt); }
    };
    if (avant) bouge(avant.c, !!avant.p, -1);
    if (apres) bouge(apres, !!plus, 1);
    f.maj = new Date(maintenant).toISOString();
    const r = await env.COFFRE.put(k, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' }, ...(o ? { onlyIf: { etagMatches: o.etag } } : {}) });
    if (r) return f;
  }
  return null;
}
export const vueFoule = (f) => (f && (f.h + f.a) > 0 ? { n: f.h + f.a, home: f.h, away: f.a } : null);
export const pseudoParDefaut = (id) => 'Joueur ' + String(id || '').slice(-4).toUpperCase();

const mots = (n) => new Set(String(n || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z\s-]/g, ' ').split(/[\s-]+/).filter((w) => w.length >= 2));
export const memeJoueur = (a, b) => { const A = mots(a); for (const w of mots(b)) if (A.has(w)) return true; return false; };
const ABANDON = /retir|walk ?over|w\/o|default|abandon|forfait/i;
// 557 : un match du défi pas encore noté, vu terminé dans le direct → noté tout de suite (provisoire)
export function noterEnDirect(passes, termines, pct) {
  for (const [u, x] of Object.entries(passes)) {
    if (x.gagnant || x.annule || typeof pct[u] !== 'number') continue;
    const t0 = tUtc(x);
    for (const f of termines || []) {
      if (!f || !f.gagnant || ABANDON.test(String((f.statut && f.statut.texte) || ''))) continue;
      if (f.debut && Number.isFinite(t0) && Math.abs(f.debut * 1000 - t0) > 40 * 3600e3) continue;
      const droit = memeJoueur(x.home, f.home) && memeJoueur(x.away, f.away), inverse = memeJoueur(x.home, f.away) && memeJoueur(x.away, f.home);
      if (!droit && !inverse) continue;
      const g = droit ? f.gagnant : (f.gagnant === 'home' ? 'away' : 'home');
      Object.assign(x, { gagnant: g, algo: pct[u] > 0.5 ? 'home' : 'away', p_home: pct[u], provisoire: true });
      break;
    }
  }
  return passes;
}
export async function lireDefi(env, lireTermines = null) {
  const s = await lireJson(env, 'site/algo/site.json');
  const d = (s && s.defi) || {};
  const pct = {};                                                    // le % de l'algo des matchs déjà commencés
  for (const m of (s && s.matchs) || []) if (typeof m.p_home === 'number') pct[m.uid] = m.p_home;
  const passes = JSON.parse(JSON.stringify(d.passes || {}));
  if (lireTermines) { try { noterEnDirect(passes, await lireTermines(), pct); } catch (e) { /* la notation officielle suivra */ } }
  return { jour: d.jour || null, matchs: Array.isArray(d.matchs) ? d.matchs : [], passes, pct };
}
// 557 : bons choix de suite, en partant du plus récent match noté (tous mois confondus)
export function serie(choix, passes) {
  const L = Object.entries(choix || {}).map(([u, c]) => [passes[u], c]).filter(([x]) => x && x.gagnant && !x.annule)
    .sort((a, b) => tUtc(b[0]) - tUtc(a[0]));
  let n = 0;
  for (const [x, c] of L) { if (c.c !== x.gagnant) break; n++; }
  return n;
}

// --------------------------------------------------------------------------------------------- classement
export function noter(choix, passes, mois) {
  let n = 0, bons = 0, algo = 0;
  for (const [u, c] of Object.entries(choix || {})) {
    const x = passes[u];
    if (!x || x.annule || !x.gagnant || String(x.jour).slice(0, 7) !== mois) continue;
    n++; bons += Number(c.c === x.gagnant); algo += Number(x.algo === x.gagnant);
  }
  return { n, bons, algo };
}
export function classer(joueurs, passes, mois) {
  const L = [];
  for (const j of joueurs) {
    const s = noter(j.choix, passes, mois);
    if (s.n) L.push({ id: j.id, pseudo: j.pseudo || pseudoParDefaut(j.id), plus: !!j.plus, ...s, pct: s.bons / s.n, bat: s.bons > s.algo, serie: serie(j.choix, passes) });
  }
  const classes = L.filter((x) => x.n >= SEUIL).sort((a, b) => b.pct - a.pct || b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  classes.forEach((x, i) => { x.rang = i + 1; });
  let n = 0, bons = 0;
  for (const x of Object.values(passes)) if (x && !x.annule && x.gagnant && String(x.jour).slice(0, 7) === mois) { n++; bons += Number(x.algo === x.gagnant); }
  const gagnant = classes.find((x) => x.bat) || null;
  const course = L.filter((x) => x.n < SEUIL).sort((a, b) => b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  return { mois, seuil: SEUIL, algo: { n, bons, pct: n ? bons / n : null }, joueurs: classes, course, en_course: L.length,
    battent: classes.filter((x) => x.bat).length, gagnant: gagnant ? { id: gagnant.id, pseudo: gagnant.pseudo, plus: gagnant.plus } : null };
}
async function tousLesJoueurs(env) {
  const cles = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'arena/u/', cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && cles.length < 20000);
  const out = [];
  for (const k of cles) { const j = await lireJson(env, k); if (j) out.push({ ...j, id: k.slice('arena/u/'.length, -5) }); }
  return out;
}
export async function classement(env, maintenant = Date.now(), forcer = false, mois = moisParis(maintenant), lireTermines = null) {
  const c = await lireJson(env, 'arena/classement.json');
  if (!forcer && c && c.mois === mois && maintenant - Date.parse(c.le) < CACHE_MIN * 60e3) return c;
  const { passes } = await lireDefi(env, lireTermines);
  const J = await tousLesJoueurs(env);
  const r = { le: new Date(maintenant).toISOString(), ...classer(J, passes, mois) };
  if (mois === moisParis(maintenant)) await ecrireJson(env, 'arena/classement.json', r);
  return r;
}
const vuePublique = (c) => ({ mois: c.mois, seuil: c.seuil, algo: c.algo, en_course: c.en_course, battent: c.battent, le: c.le, serie_min: SERIE_MIN,
  joueurs: c.joueurs.slice(0, 50).map(({ rang, pseudo, n, bons, algo, pct, bat, plus, serie: sr }) => ({ rang, pseudo, n, bons, algo, pct, bat, plus, serie: sr || 0 })),
  course: (c.course || []).slice(0, 30).map(({ pseudo, n, bons, plus, serie: sr }) => ({ pseudo, n, bons, plus, serie: sr || 0 })) });

// 557 : inscription à l'Arena — e-mail de bienvenue et message dans le canal du site, une seule fois par compte
export function mailArena(u, pseudo, site) {
  const fr = u.lang !== 'en', url = String(site || 'https://gamesetalgo.com').replace(/\/$/, '') + '/arena';
  const T = fr ? { sujet: "Bienvenue dans l'Arena 🏟️ · Game Set Algo", titre: "Ton inscription à l'Arena est confirmée",
    intro: `Te voilà dans « Défie l'algo » ! Ton pseudo : ${pseudo} (tu peux le changer sur la page de l'Arena).`,
    regles: ['Chaque jour, 5 matchs : choisis le vainqueur avant le début', "L'algo joue les mêmes matchs", 'Classement du mois dès 30 choix jugés',
      "Bats l'algo sur le mois : une semaine d'accès Plus à gagner", '🔥 Enchaîne les bons choix : la flamme s’allume à côté de ton pseudo'],
    bouton: 'Jouer les matchs du jour', pied: ["Gratuit, sans mise : ce n'est pas un pari. Le règlement est sur la page de l'Arena.", 'Une question ? Réponds simplement à cet e-mail.'] }
    : { sujet: 'Welcome to the Arena 🏟️ · Game Set Algo', titre: 'Your Arena entry is confirmed',
      intro: `You're in "Beat the algo"! Your nickname: ${pseudo} (you can change it on the Arena page).`,
      regles: ["Every day, 5 matches: pick the winner before the start", 'The algo plays the same matches', 'Monthly ranking from 30 judged picks',
        'Beat the algo over the month: a week of Plus access to win', '🔥 String right picks together: the flame lights up next to your nickname'],
      bouton: "Play today's matches", pied: ['Free, no stake: this is not a bet. The rules are on the Arena page.', 'A question? Just reply to this email.'] };
  const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: 'Arena', titre: T.titre, site, corps: MAIL_P(esc(T.intro)) + MAIL_LISTE(T.regles.map(esc)),
    bouton: { lib: T.bouton, url }, pied: T.pied.map(esc) });
  return { sujet: T.sujet, html, texte: [T.intro, ...T.regles.map((x) => '- ' + x), `${T.bouton} : ${url}`, ...T.pied].join('\n') };
}
async function inscrit(env, u, pseudo) {
  let n = 0;
  try { n = ((await env.COFFRE.list({ prefix: 'arena/u/' })).objects || []).length; } catch (e) { n = 0; }
  try { await envoyerMail(env, u.email, mailArena(u, pseudo, String(env.SITE_URL || 'https://gamesetalgo.com'))); } catch (e) { /* le jeu continue */ }
  try { await telegramSite(env, `🏟️ Game Set Algo · nouveau joueur dans l'Arena : ${pseudo} (${masquer(u.email)})${abonne(u) ? ' · abonné Plus' : ''} · ${n} joueur${n > 1 ? 's' : ''} en tout`); } catch (e) { /* idem */ }
}

// --------------------------------------------------------------------------------------------- API
export async function apiArena(req, env, url, lireTermines = null) {
  if (!env.COFFRE) return rep({ ok: false, erreur: 'ferme' }, 503);
  const p = url.pathname.slice('/arena/api/'.length), maintenant = Date.now();
  if (p === 'etat' && req.method === 'GET') {
    const [u, d] = await Promise.all([utilisateur(req, env), lireDefi(env, lireTermines)]);
    const j = u ? (await lireJson(env, cleJoueur(u.id))) || {} : null;
    const mois = moisParis(maintenant);
    const voit = (uid, commence) => commence || !!(j && j.choix && j.choix[uid]);   // 558 : après SON vote, ou match commencé
    const F = {};
    await Promise.all([...d.matchs.map((m) => m.uid), ...Object.keys(d.passes)].filter((v, i, a) => a.indexOf(v) === i)
      .map(async (uid) => { F[uid] = vueFoule(await lireJson(env, cleFoule(uid))); }));
    const matchs = d.matchs.map((m) => {
      const t = tUtc(m), commence = !(t > maintenant), x = d.passes[m.uid] || {};
      return { uid: m.uid, home: m.home, away: m.away, tournoi: m.tournoi, circuit: m.circuit, debut: m.debut, commence,
        ...(commence && typeof (x.p_home ?? d.pct[m.uid]) === 'number' ? { p_home: x.p_home ?? d.pct[m.uid] } : {}),
        ...(x.gagnant ? { gagnant: x.gagnant, algo: x.algo, score: x.score || null, provisoire: !!x.provisoire } : {}), ...(x.annule ? { annule: true } : {}),
        ...(j && j.choix && j.choix[m.uid] ? { choix: j.choix[m.uid].c } : {}), ...(voit(m.uid, commence) && F[m.uid] ? { foule: F[m.uid] } : {}) };
    });
    const recents = Object.entries(d.passes).filter(([u_]) => !d.matchs.some((m) => m.uid === u_))
      .filter(([, x]) => x.gagnant || x.annule).sort((a, b) => String(b[1].debut).localeCompare(String(a[1].debut))).slice(0, 15)
      .map(([u_, x]) => ({ uid: u_, home: x.home, away: x.away, tournoi: x.tournoi, jour: x.jour, gagnant: x.gagnant || null, algo: x.algo || null,
        p_home: x.p_home ?? null, annule: !!x.annule, ...(j && j.choix && j.choix[u_] ? { choix: j.choix[u_].c } : {}), ...(F[u_] ? { foule: F[u_] } : {}) }));
    const c = await classement(env, maintenant, false, moisParis(maintenant), lireTermines);
    return rep({ ok: true, jour: d.jour, matchs, recents, classement: vuePublique(c),
      moi: u ? { verifie: !!u.verifie, pseudo: (j && j.pseudo) || pseudoParDefaut(u.id), mois: noter((j && j.choix) || {}, d.passes, mois),
        serie: serie((j && j.choix) || {}, d.passes), inscrit: !!(j && j.cree),
        rang: (c.joueurs.find((x) => x.id === u.id) || {}).rang || null } : null });
  }
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const avant = await lireJson(env, cleJoueur(u.id)), nouveau = !avant;
  const j = avant || { cree: new Date(maintenant).toISOString(), choix: {} };
  if (p === 'pseudo') {
    const ps = String(b.pseudo || '').trim().replace(/\s+/g, ' ');
    if (!PSEUDO.test(ps) || /gamesetalgo|game set algo|admin|algo$/i.test(ps)) return rep({ ok: false, erreur: 'pseudo' }, 400);
    j.pseudo = ps;
    await ecrireJson(env, cleJoueur(u.id), j);
    if (nouveau) await inscrit(env, u, ps);
    return rep({ ok: true, pseudo: ps, nouveau });
  }
  if (p === 'choix') {
    const d = await lireDefi(env);
    const m = d.matchs.find((x) => x.uid === b.uid);
    if (!m) return rep({ ok: false, erreur: 'match' }, 400);
    if (!['home', 'away', null].includes(b.c ?? null)) return rep({ ok: false, erreur: 'choix' }, 400);
    if (!(tUtc(m) > maintenant)) return rep({ ok: false, erreur: 'commence' }, 409);       // verrouillé au début du match
    j.choix = j.choix || {};
    const ancien = j.choix[m.uid] || null, plus = abonne(u);
    if (b.c) j.choix[m.uid] = { c: b.c, le: new Date(maintenant).toISOString(), jour: d.jour, p: plus };
    else delete j.choix[m.uid];
    const limite = jourParis(maintenant - GARDE_J * 86400e3);
    for (const [k, x] of Object.entries(j.choix)) if (String(x.jour || '') < limite) delete j.choix[k];
    j.plus = abonne(u);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    await ecrireJson(env, cleJoueur(u.id), j);
    let f = null;
    if (!ancien || ancien.c !== (b.c || null)) { try { f = await majFoule(env, m, d.jour, ancien, b.c || null, plus, maintenant); } catch (e) { f = null; } }
    else f = await lireJson(env, cleFoule(m.uid));
    if (nouveau) await inscrit(env, u, j.pseudo);
    return rep({ ok: true, uid: m.uid, c: b.c || null, nouveau, ...(b.c && vueFoule(f) ? { foule: vueFoule(f) } : {}) });
  }
  return rep({ ok: false, erreur: 'inconnu' }, 404);
}

// --------------------------------------------------------------------------------------------- le 1er du mois
// Le gagnant du mois écoulé (meilleur joueur qui a battu l'algo, au moins SEUIL choix jugés) part en alerte à Lucas,
// une seule fois ; il donne le lot à la main (« Donner un accès » : 1 semaine, ou +1 semaine pour un abonné).
export async function gagnantDuMois(env, maintenant = Date.now()) {
  if (!env.COFFRE || Number(jourParis(maintenant).slice(8, 10)) > 3) return null;   // du 1er au 3 du mois seulement
  const mois = moisParis(new Date(new Date(maintenant).toISOString().slice(0, 8) + '01T12:00:00Z').getTime() - 86400e3);
  const k = `arena/gagnants/${mois}.json`;
  if (await lireJson(env, k)) return null;
  const c = await classement(env, maintenant, true, mois);
  const g = c.gagnant, u = g ? await lire(env, g.id) : null;
  await ecrireJson(env, k, { mois, le: new Date(maintenant).toISOString(), gagnant: g, algo: c.algo, joueurs: c.joueurs.length, battent: c.battent });
  await alerteAdmin(env, g
    ? `🏟️ Arena · ${mois} : ${g.pseudo} a battu l'algo (${c.joueurs.find((x) => x.id === g.id).bons}/${c.joueurs.find((x) => x.id === g.id).n} contre ${c.joueurs.find((x) => x.id === g.id).algo} pour l'algo). Lot à donner : ${g.plus ? '+1 semaine sur son accès Plus' : '1 semaine d’accès Plus'} (Donner un accès)`
    : `🏟️ Arena · ${mois} : personne n'a battu l'algo (${c.joueurs.length} joueur(s) classé(s), algo ${c.algo.bons}/${c.algo.n}).`, u ? u.email : undefined);
  return c;
}

// --------------------------------------------------------------------------------------------- 558 : chaque matin
// 1. ARCHIVE : chaque match jugé officiellement reçoit, dans son fichier de foule, le vainqueur et le choix de l'algo.
// 2. BILAN de la veille dans le canal Telegram du site : la majorité des joueurs et l'algo, match par match, avec les
//    matchs où l'algo ET les joueurs avaient raison (de quoi publier). Rien si personne n'a joué.
// 3. Le gagnant du mois (du 1er au 3).
export function majorite(f) {
  if (!f || f.h === f.a) return null;
  return f.h > f.a ? 'home' : 'away';
}
export async function archiverFoule(env, passes) {
  let n = 0;
  for (const [uid, x] of Object.entries(passes || {})) {
    if (!(x.gagnant || x.annule) || x.provisoire) continue;
    const k = cleFoule(uid), f = await lireJson(env, k);
    if (!f || f.juge_le) continue;
    Object.assign(f, x.annule ? { annule: true } : { gagnant: x.gagnant, algo: x.algo, p_home: x.p_home ?? null, score: x.score || null }, { juge_le: new Date().toISOString() });
    await ecrireJson(env, k, f);
    n++;
  }
  return n;
}
export function texteBilanArena(jour, lignes) {
  const L = lignes.filter((x) => x.f && (x.f.h + x.f.a) > 0 && x.gagnant);
  if (!L.length) return null;
  const nom = (x, c) => (c === 'home' ? x.home : x.away);
  let fj = 0, al = 0;
  const det = L.map((x) => {
    const maj = majorite(x.f), n = x.f.h + x.f.a, part = maj ? Math.round(100 * (maj === 'home' ? x.f.h : x.f.a) / n) : 50;
    const okF = maj === x.gagnant, okA = x.algo === x.gagnant;
    fj += Number(okF); al += Number(okA);
    return `${okF ? '✅' : '❌'}${okA ? '✅' : '❌'} ${x.home} – ${x.away} : joueurs ${maj ? part + ' % ' + nom(x, maj) : '50/50'} (${n} vote${n > 1 ? 's' : ''}), algo ${nom(x, x.algo)}${typeof x.p_home === 'number' ? ' (' + Math.round(100 * (x.algo === 'home' ? x.p_home : 1 - x.p_home)) + ' %)' : ''} → ${nom(x, x.gagnant)} gagne`;
  });
  const deux = L.filter((x) => majorite(x.f) === x.gagnant && x.algo === x.gagnant).map((x) => `${x.home} – ${x.away}`);
  return [`🏟️ Arena · ${jour.split('-').reverse().slice(0, 2).join('/')} : ${L.length} match${L.length > 1 ? 's' : ''} jugé${L.length > 1 ? 's' : ''}`,
    `Majorité des joueurs : ${fj}/${L.length} · algo : ${al}/${L.length}`, '(1er signe : les joueurs, 2e : l’algo)', ...det,
    ...(deux.length ? [`🎯 L'algo et les joueurs avaient raison : ${deux.join(' · ')}`] : [])].join('\n');
}
export async function quotidienArena(env, maintenant = Date.now(), lireTermines = null) {
  if (!env.COFFRE) return null;
  const d = await lireDefi(env);
  try { await archiverFoule(env, d.passes); } catch (e) { /* demain */ }
  try {
    const hier = jourParis(maintenant - 86400e3), cle = `arena/bilans/${hier}.json`;
    if (!(await lireJson(env, cle))) {
      const lignes = [];
      for (const [uid, x] of Object.entries(d.passes)) if (x.jour === hier && x.gagnant) lignes.push({ ...x, uid, f: await lireJson(env, cleFoule(uid)) });
      lignes.sort((a, b) => String(a.debut).localeCompare(String(b.debut)));
      const t = texteBilanArena(hier, lignes);
      if (t && await telegramSite(env, t)) await ecrireJson(env, cle, { jour: hier, le: new Date(maintenant).toISOString() });
    }
  } catch (e) { /* demain */ }
  void lireTermines;
  return gagnantDuMois(env, maintenant);
}
export async function exportFoule(env) {
  const out = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'arena/foule/', cursor });
    for (const o of l.objects || []) { const f = await lireJson(env, o.key); if (f) out.push(f); }
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && out.length < 20000);
  return out.sort((a, b) => String(a.debut).localeCompare(String(b.debut)));
}
