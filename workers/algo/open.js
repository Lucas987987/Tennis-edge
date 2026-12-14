// L'OPEN D'AUSTRALIE DANS LE WORKER — 14/12/2026, paquet 1001, Lucas : « Exception pour l'Open. Je veux tout pour l'Open. »
//
// 1. MON TABLEAU (à remplir et à partager) — prolonge le choix des champions de l'Arena. RÈGLES (écrites avant) :
//    · Un compte gratuit confirmé remplit, pour chaque tableau (messieurs, dames) : les 8 quart-de-finalistes (un par
//      section de 16 du tirage officiel), puis les 4 demi-finalistes, les 2 finalistes et le vainqueur, chacun choisi
//      parmi ses propres choix du tour d'avant. Modifiable jusqu'au premier match du tableau final (limite_champion du
//      concours, heure du serveur), verrouillé ensuite.
//    · L'algo remplit le sien avec la même règle, à partir du tableau simulé : dans chaque section le joueur qui a le
//      plus de chances d'aller en quart, puis parmi ses choix celui qui a le plus de chances d'atteindre le tour suivant.
//      Son tableau est figé au même moment et N'EST MONTRÉ QU'APRÈS (il trahirait les chances tour par tour, réservées).
//    · Points : 1 par quart-de-finaliste trouvé, 2 par demi-finaliste, 4 par finaliste, 8 par vainqueur (32 par
//      tableau, 64 en tout). Classement : points, puis vainqueurs trouvés, puis date du dernier enregistrement.
//    · Pas de lot propre : les lots du concours ne changent pas. Gratuit, sans mise : ce n'est pas un pari.
//    Stockage : arena/u/<compte>.json → concours.<clé>.tableau.<circuit> = { qf, df, f, t, le } ; le tableau de l'algo
//    dans arena/concours/<clé>.json (tableau_algo) ; le classement en cache dans arena/concours/<clé>_tableaux.json.
// 2. LE RÉVEIL DE L'OPEN — chaque matin du tableau final, de 7 h à 10 h (Paris), une fois : une notification à tous les
//    comptes qui ont un appareil (gratuits confirmés compris ; sauf refus : reveil_non) et un e-mail aux comptes qui
//    l'ont demandé (reveil_mail), jamais à un compte désinscrit des annonces (sans_annonces), avec le lien de
//    désinscription habituel. Le contenu vient du résumé public écrit par scripts/open_pages.py
//    (site/algo/grand-chelem/<slug>/reveil.json) : résultats de la nuit, vainqueurs trouvés, plus grosse surprise, chances
//    de titre (top 3 public). Rien de réservé, aucune cote.
// 3. PRÉFÉRENCES : e-mail du réveil, notification du réveil, alertes des favoris aussi la nuit (notifs.js : silence).
import { lire, ecrire, utilisateur, rep, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, ESC } from './comptes.js';
import { CONCOURS, championOuvert } from './concours.js';
import { lienStop } from './annonces.js';
import { suivreCompte, pousserComptes, INDEX_R2 } from './notifs.js';

export const OPEN = Object.freeze({ concours: 'ao-2027', slug: 'open-australie-2027', du: '2027-01-17', au: '2027-02-01',
  nom: { fr: "Open d'Australie 2027", en: 'Australian Open 2027' } });
export const POINTS = Object.freeze({ qf: 1, df: 2, f: 4, t: 8 });
export const CACHE_TABLEAUX_MIN = 10, REVEIL_H = [7, 10], MAILS_PAR_PASSAGE = 150;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const heureParis = (t) => Number(new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: 'Europe/Paris' }).format(new Date(t)));
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const cleJoueur = (id) => `arena/u/${id}.json`;
export const concoursOpen = () => CONCOURS.find((C) => C.cle === OPEN.concours) || null;
const cleEtat = (C) => `arena/concours/${C.cle}.json`, cleClassement = (C) => `arena/concours/${C.cle}_tableaux.json`;

// --------------------------------------------------------------------------------------------- le tirage (public)
// places : [[nom, tête, pays] | null] × 128, dans l'ordre du tableau officiel → 8 sections de 16
export function sections(bloc) {
  const P = bloc && Array.isArray(bloc.places) ? bloc.places : null;
  if (!P || P.length !== 128) return null;
  return Array.from({ length: 8 }, (_, k) => P.slice(16 * k, 16 * k + 16).map((x) => (Array.isArray(x) && x[0] ? [String(x[0]), x[1] == null ? null : String(x[1]), x[2] || null] : null)));
}
const nomsDe = (S, k) => S[k].filter(Boolean).map((x) => x[0]);

// un tableau rempli : { qf: [8], df: [4], f: [2], t } — renvoie null s'il est valable, sinon le code de l'erreur
export function validerTableau(S, t) {
  if (!S) return 'tableau';
  if (!t || !Array.isArray(t.qf) || !Array.isArray(t.df) || !Array.isArray(t.f) || t.qf.length !== 8 || t.df.length !== 4 || t.f.length !== 2) return 'forme';
  for (let k = 0; k < 8; k++) if (typeof t.qf[k] !== 'string' || !nomsDe(S, k).includes(t.qf[k])) return 'quart';
  for (let k = 0; k < 4; k++) if (t.df[k] !== t.qf[2 * k] && t.df[k] !== t.qf[2 * k + 1]) return 'demie';
  for (let k = 0; k < 2; k++) if (t.f[k] !== t.df[2 * k] && t.f[k] !== t.df[2 * k + 1]) return 'finale';
  if (t.t !== t.f[0] && t.t !== t.f[1]) return 'titre';
  return null;
}
const propre = (t) => ({ qf: t.qf.map(String), df: t.df.map(String), f: t.f.map(String), t: String(t.t) });

// le tableau de l'algo : même règle, depuis le tableau simulé complet (joueurs : { n, i, p: [t2, t3, h8, qf, df, f, titre] })
export function tableauAlgo(bloc) {
  const J = ((bloc && bloc.joueurs) || []).filter((x) => x && Number.isInteger(x.i) && Array.isArray(x.p) && x.p.length === 7);
  if (J.length < 64) return null;
  const mieux = (L, k) => [...L].sort((a, b) => b.p[k] - a.p[k] || b.p[6] - a.p[6] || String(a.n).localeCompare(String(b.n)))[0] || null;
  const qf = Array.from({ length: 8 }, (_, k) => mieux(J.filter((x) => x.i >> 4 === k), 3));
  if (qf.some((x) => !x)) return null;
  const df = [0, 1, 2, 3].map((k) => mieux([qf[2 * k], qf[2 * k + 1]], 4));
  const f = [0, 1].map((k) => mieux([df[2 * k], df[2 * k + 1]], 5));
  const t = mieux(f, 6);
  return { qf: qf.map((x) => x.n), df: df.map((x) => x.n), f: f.map((x) => x.n), t: t.n };
}

// ce qui est arrivé : qui a atteint les quarts, les demies, la finale, le titre (avance = tours gagnés par place)
export function resultats(bloc) {
  const P = bloc && Array.isArray(bloc.places) ? bloc.places : [], A = (bloc && bloc.avance) || [];
  const qui = (taille, tours) => Array.from({ length: 128 / taille }, (_, k) => {
    for (let i = taille * k; i < taille * (k + 1); i++) if (P[i] && (A[i] || 0) >= tours) return String(P[i][0]);
    return null;
  });
  return { qf: qui(16, 4), df: qui(32, 5), f: qui(64, 6), t: qui(128, 7)[0] };
}
export function points(t, R) {
  if (!t || !R) return { pts: 0, bons: { qf: 0, df: 0, f: 0, t: 0 } };
  const dans = (L, n) => (L || []).filter(Boolean).includes(n);
  const bons = { qf: (t.qf || []).filter((n) => dans(R.qf, n)).length, df: (t.df || []).filter((n) => dans(R.df, n)).length,
    f: (t.f || []).filter((n) => dans(R.f, n)).length, t: Number(!!R.t && t.t === R.t) };
  return { pts: bons.qf * POINTS.qf + bons.df * POINTS.df + bons.f * POINTS.f + bons.t * POINTS.t, bons };
}
export function classerTableaux(joueurs, C, R, algo = null) {
  const L = [];
  for (const j of joueurs) {
    const T = (((j && j.concours) || {})[C.cle] || {}).tableau;
    if (!T) continue;
    let pts = 0, titres = 0, le = '';
    for (const c of Object.keys(C.circuits)) if (T[c]) { const s = points(T[c], R[c]); pts += s.pts; titres += s.bons.t; if (String(T[c].le || '') > le) le = String(T[c].le || ''); }
    L.push({ id: j.id, pseudo: j.pseudo || 'Joueur', plus: !!j.plus, pts, titres, le, n: Object.keys(C.circuits).filter((c) => T[c]).length });
  }
  L.sort((a, b) => b.pts - a.pts || b.titres - a.titres || String(a.le).localeCompare(String(b.le)) || String(a.id).localeCompare(String(b.id)));
  L.forEach((x, i) => { x.rang = i + 1; });
  let ptsAlgo = null;
  if (algo) { ptsAlgo = 0; for (const c of Object.keys(C.circuits)) if (algo[c]) ptsAlgo += points(algo[c], R[c]).pts; }
  return { joueurs: L, algo: ptsAlgo, n: L.length };
}

// l'état partagé : le tirage, et le tableau de l'algo (mis à jour tant que c'est ouvert, figé ensuite)
export async function etatOpen(env, C, maintenant = Date.now()) {
  const doc = await lireJson(env, C.tableau);
  const blocs = (doc && doc.circuits) || {};
  const etat = (await lireJson(env, cleEtat(C))) || { cle: C.cle };
  if (championOuvert(C, maintenant)) {
    const algo = {};
    for (const c of Object.keys(C.circuits)) { const a = tableauAlgo(blocs[c]); if (a) algo[c] = a; }
    if (Object.keys(algo).length && JSON.stringify(algo) !== JSON.stringify(etat.tableau_algo || {})) {
      etat.tableau_algo = algo; etat.tableau_algo_le = new Date(maintenant).toISOString();
      await ecrireJson(env, cleEtat(C), etat);
    }
  }
  return { blocs, etat };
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
export async function classementTableaux(env, C, R, algo, maintenant = Date.now(), forcer = false) {
  const c = await lireJson(env, cleClassement(C));
  if (!forcer && c && maintenant - Date.parse(c.le) < CACHE_TABLEAUX_MIN * 60e3) return c;
  const r = { le: new Date(maintenant).toISOString(), ...classerTableaux(await tousLesJoueurs(env), C, R, algo) };
  await ecrireJson(env, cleClassement(C), r);
  return r;
}

// GET /arena/api/open — le tirage, mon tableau, et après le verrou : le tableau de l'algo, les résultats, les points
export async function apiOpenEtat(req, env, maintenant = Date.now()) {
  const C = concoursOpen();
  if (!C) return rep({ ok: false, erreur: 'concours' }, 404);
  const u = await utilisateur(req, env);
  const j = u ? (await lireJson(env, cleJoueur(u.id))) || {} : null;
  const { blocs, etat } = await etatOpen(env, C, maintenant);
  const ouvert = championOuvert(C, maintenant);
  const circuits = {}, R = {};
  for (const c of Object.keys(C.circuits)) {
    const S = sections(blocs[c]);
    R[c] = resultats(blocs[c]);
    circuits[c] = { nom: C.circuits[c], sections: S, attente: !!S && S.some((s) => s.some((x) => !x)) };
  }
  const connu = Object.values(circuits).some((x) => x.sections);
  const moi = j ? ((j.concours || {})[C.cle] || {}).tableau || {} : {};
  const out = { ok: true, cle: C.cle, nom: C.nom, limite: C.limite_champion, ouvert: ouvert && connu, connu, circuits, points: POINTS,
    connecte: !!u, verifie: !!(u && u.verifie), pseudo: (j && j.pseudo) || null,
    moi: Object.fromEntries(Object.entries(moi).map(([c, t]) => [c, { qf: t.qf, df: t.df, f: t.f, t: t.t }])),
    prefs: u ? { reveil_mail: !!u.reveil_mail, reveil_notif: !u.reveil_non, nuit: !!u.notifs_nuit, appareil: Array.isArray(u.push) && u.push.length > 0,
      annonces: !u.sans_annonces } : null };
  if (!ouvert) {                                                         // après le premier match seulement
    const algo = etat.tableau_algo || null;
    out.algo = algo; out.resultats = R;
    out.mes_points = Object.fromEntries(Object.keys(C.circuits).filter((c) => moi[c]).map((c) => [c, points(moi[c], R[c])]));
    out.algo_points = algo ? Object.fromEntries(Object.keys(C.circuits).filter((c) => algo[c]).map((c) => [c, points(algo[c], R[c])])) : null;
    const K = await classementTableaux(env, C, R, algo, maintenant);
    const ligne = u ? K.joueurs.find((x) => x.id === u.id) : null;
    out.classement = { n: K.n, algo: K.algo, le: K.le, moi: ligne ? { rang: ligne.rang, pts: ligne.pts } : null,
      joueurs: K.joueurs.slice(0, 50).map(({ rang, pseudo, pts, titres, plus }) => ({ rang, pseudo, pts, titres, plus })) };
  }
  return rep(out);
}
// POST /arena/api/open_tableau { circuit, qf, df, f, t } — j : le joueur de l'Arena (déjà lu), écrit par l'appelant
export async function enregistrerTableau(env, j, b, maintenant = Date.now()) {
  const C = concoursOpen();
  if (!C) return 'concours';
  if (!championOuvert(C, maintenant)) return 'ferme';
  const c = String((b && b.circuit) || '');
  if (!C.circuits[c]) return 'circuit';
  const doc = await lireJson(env, C.tableau);
  const S = sections(((doc && doc.circuits) || {})[c]);
  const err = validerTableau(S, b);
  if (err) return err;
  j.concours = j.concours || {};
  const mes = j.concours[C.cle] = j.concours[C.cle] || {};
  mes.tableau = mes.tableau || {};
  mes.tableau[c] = { ...propre(b), le: new Date(maintenant).toISOString() };
  return null;
}
// POST /arena/api/open_prefs { reveil_mail?, reveil_notif?, nuit? } — sur le compte (u), pas sur le joueur de l'Arena
export async function enregistrerPrefs(env, u, b) {
  if (b.reveil_mail === true && u.sans_annonces) return 'annonces';      // désinscrit des annonces : on ne passe pas outre
  let change = false;
  const pose = (cle, v) => { if (typeof v !== 'boolean') return; if (v) { if (!u[cle]) { u[cle] = new Date().toISOString(); change = true; } } else if (u[cle]) { delete u[cle]; change = true; } };
  pose('reveil_mail', b.reveil_mail);
  pose('notifs_nuit', b.nuit);
  if (typeof b.reveil_notif === 'boolean') pose('reveil_non', !b.reveil_notif);
  if (change) { await ecrire(env, u); await suivreCompte(env, u.id, u); }
  return null;
}

// --------------------------------------------------------------------------------------------- le réveil de l'Open
export const cleReveil = () => `site/algo/grand-chelem/${OPEN.slug}/reveil.json`;
export const ETAT_REVEIL = 'notifs/etat_open.json';
const pc = (p, fr) => `${Math.round(100 * p)}${fr ? ' %' : '%'}`;
export function texteReveil(R, lang, favoris = []) {
  const fr = lang !== 'en', L = [];
  if (R.n) L.push(fr ? `L'algo a trouvé ${R.k} vainqueur${R.k > 1 ? 's' : ''} sur ${R.n}.` : `The algo picked ${R.k} of ${R.n} winners.`);
  if (R.surprise) L.push(fr ? `Surprise : ${R.surprise.gagnant} bat ${R.surprise.perdant} (donné à ${pc(R.surprise.p, true)}).`
    : `Upset: ${R.surprise.gagnant} beat ${R.surprise.perdant} (given ${pc(R.surprise.p, false)}).`);
  for (const x of (R.matchs || []).filter((m) => favoris.includes(m.g) || favoris.includes(m.p)).slice(0, 3))
    L.push(fr ? `⭐ ${x.g} bat ${x.p}${x.s ? ' ' + x.s : ''}.` : `⭐ ${x.g} beat ${x.p}${x.s ? ' ' + x.s : ''}.`);
  for (const c of ['ATP', 'WTA']) { const t = ((R.titre || {})[c] || [])[0]; if (t) L.push(fr ? `${c === 'ATP' ? 'Messieurs' : 'Dames'} : ${t[0]} en tête des chances de titre.` : `${c === 'ATP' ? 'Men' : 'Women'}: ${t[0]} leads the title chances.`); }
  if (!L.length) L.push(fr ? `${(R.matchs || []).length} résultats de la nuit.` : `${(R.matchs || []).length} results overnight.`);
  return { titre: fr ? `☀️ Le réveil de l'Open · ${R.jour_txt ? R.jour_txt.fr : R.jour}` : `☀️ Open wake-up · ${R.jour_txt ? R.jour_txt.en : R.jour}`, texte: L.join(' ') };
}
export function mailReveil(R, lang, s_, stop) {
  const fr = lang !== 'en', t = texteReveil(R, lang), url = `${s_}${fr ? '' : '/en'}/grand-chelem/${OPEN.slug}/reveil`;
  const lignes = (R.matchs || []).slice(0, 12).map((m) => `${m.ok === true ? '✓' : m.ok === false ? '✗' : '·'} ${m.g} ${fr ? 'bat' : 'beat'} ${m.p}${m.s ? ' · ' + m.s : ''}`);
  const pourquoi = fr ? "Tu reçois cet e-mail parce que tu as demandé le réveil de l'Open." : 'You are receiving this e-mail because you asked for the Open wake-up.';
  const lib = fr ? 'Ne plus recevoir ces e-mails' : 'Stop receiving these e-mails';
  return {
    sujet: t.titre.replace('☀️ ', ''),
    html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: OPEN.nom[fr ? 'fr' : 'en'], titre: fr ? 'Les résultats de la nuit' : "Last night's results",
      corps: MAIL_P(ESC(t.texte)) + (lignes.length ? MAIL_LISTE(lignes.map(ESC)) : ''),
      bouton: { lib: fr ? 'Lire le réveil complet' : 'Read the full wake-up', url },
      pied: [`${ESC(pourquoi)} <a href="${ESC(stop)}" style="color:#ABA3D6">${ESC(lib)}</a>`], site: s_ }),
    texte: [t.texte, ...lignes, url, '', `${pourquoi} ${lib} : ${stop}`].join('\n'),
    entetes: { 'List-Unsubscribe': `<${stop}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' },
  };
}
// cron horaire : une fois par matin du tableau final, de 7 h à 10 h (Paris), dès que le résumé du jour est publié
// (reveil.json : « jour » = le matin concerné ; il couvre les matchs commencés depuis la veille 7 h, heure de Paris)
export async function reveilOpen(env, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const jour = jourParis(maintenant), h = heureParis(maintenant);
  if (jour < OPEN.du || jour > OPEN.au) return { envoyes: 0, hors: true };
  if (h < REVEIL_H[0] || h > REVEIL_H[1]) return { envoyes: 0, heure: true };
  const etat = (await lireJson(env, ETAT_REVEIL)) || {};
  if (etat.reveil === jour) return { envoyes: 0, deja: true };
  const R = await lireJson(env, cleReveil());
  if (!R || R.jour !== jour || !((R.matchs || []).length > 0)) return { envoyes: 0, attente: true };   // pas encore publié : l'heure suivante
  etat.reveil = jour;
  await ecrireJson(env, ETAT_REVEIL, etat);
  const I = await lireJson(env, INDEX_R2);
  const envois = [];
  for (const [id, e] of Object.entries((I && I.u) || {})) {
    if (e.reveil_non) continue;
    const t = texteReveil(R, e.lang, e.j || []);
    envois.push({ id, msg: { titre: t.titre, texte: t.texte, url: `${e.lang === 'en' ? '/en' : ''}/grand-chelem/${OPEN.slug}/reveil`, tag: 'gsa-reveil' } });
  }
  const pousses = envois.length ? await pousserComptes(env, envois, 'notifs/etat_open_push.json', 6 * 3600) : 0;
  let mails = 0, curseur;
  const s_ = env.SITE_URL || 'https://gamesetalgo.com';
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      if (mails >= MAILS_PAR_PASSAGE) break;
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!u || !u.verifie || !u.email || !u.reveil_mail || u.sans_annonces || u.reveil_le === jour) continue;
      let ok = false;
      try { ok = !!(await envoyerMail(env, u.email, mailReveil(R, u.lang, s_, await lienStop(env, u)))).ok; } catch (e) { ok = false; }
      if (!ok) break;
      u.reveil_le = jour;
      await ecrire(env, u);
      mails++;
    }
    curseur = l.truncated && mails < MAILS_PAR_PASSAGE ? l.cursor : undefined;
  } while (curseur);
  return { envoyes: pousses, prevus: envois.length, mails };
}
