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
import { utilisateur, lire, rep, memeOrigine, corps, alerteAdmin, abonne } from './comptes.js';

export const SEUIL = 30, CACHE_MIN = 10, GARDE_J = 120, PSEUDO = /^[\p{L}\p{N} _.\-]{3,20}$/u;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const moisParis = (t) => jourParis(t).slice(0, 7);
const tUtc = (m) => { const d = String((m && (m.debut_utc || m.debut)) || ''); const x = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d : d + 'Z'); return Number.isFinite(x) ? x : NaN; };
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const cleJoueur = (id) => `arena/u/${id}.json`;
export const pseudoParDefaut = (id) => 'Joueur ' + String(id || '').slice(-4).toUpperCase();

export async function lireDefi(env) {
  const s = await lireJson(env, 'site/algo/site.json');
  const d = (s && s.defi) || {};
  const pct = {};                                                    // le % de l'algo des matchs déjà commencés
  for (const m of (s && s.matchs) || []) if (typeof m.p_home === 'number') pct[m.uid] = m.p_home;
  return { jour: d.jour || null, matchs: Array.isArray(d.matchs) ? d.matchs : [], passes: d.passes || {}, pct };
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
    if (s.n) L.push({ id: j.id, pseudo: j.pseudo || pseudoParDefaut(j.id), plus: !!j.plus, ...s, pct: s.bons / s.n, bat: s.bons > s.algo });
  }
  const classes = L.filter((x) => x.n >= SEUIL).sort((a, b) => b.pct - a.pct || b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  classes.forEach((x, i) => { x.rang = i + 1; });
  let n = 0, bons = 0;
  for (const x of Object.values(passes)) if (x && !x.annule && x.gagnant && String(x.jour).slice(0, 7) === mois) { n++; bons += Number(x.algo === x.gagnant); }
  const gagnant = classes.find((x) => x.bat) || null;
  return { mois, seuil: SEUIL, algo: { n, bons, pct: n ? bons / n : null }, joueurs: classes, en_course: L.length,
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
export async function classement(env, maintenant = Date.now(), forcer = false, mois = moisParis(maintenant)) {
  const c = await lireJson(env, 'arena/classement.json');
  if (!forcer && c && c.mois === mois && maintenant - Date.parse(c.le) < CACHE_MIN * 60e3) return c;
  const { passes } = await lireDefi(env);
  const J = await tousLesJoueurs(env);
  const r = { le: new Date(maintenant).toISOString(), ...classer(J, passes, mois) };
  if (mois === moisParis(maintenant)) await ecrireJson(env, 'arena/classement.json', r);
  return r;
}
const vuePublique = (c) => ({ mois: c.mois, seuil: c.seuil, algo: c.algo, en_course: c.en_course, battent: c.battent,
  joueurs: c.joueurs.slice(0, 50).map(({ rang, pseudo, n, bons, algo, pct, bat, plus }) => ({ rang, pseudo, n, bons, algo, pct, bat, plus })) });

// --------------------------------------------------------------------------------------------- API
export async function apiArena(req, env, url) {
  if (!env.COFFRE) return rep({ ok: false, erreur: 'ferme' }, 503);
  const p = url.pathname.slice('/arena/api/'.length), maintenant = Date.now();
  if (p === 'etat' && req.method === 'GET') {
    const [u, d] = await Promise.all([utilisateur(req, env), lireDefi(env)]);
    const j = u ? (await lireJson(env, cleJoueur(u.id))) || {} : null;
    const mois = moisParis(maintenant);
    const matchs = d.matchs.map((m) => {
      const t = tUtc(m), commence = !(t > maintenant), x = d.passes[m.uid] || {};
      return { uid: m.uid, home: m.home, away: m.away, tournoi: m.tournoi, circuit: m.circuit, debut: m.debut, commence,
        ...(commence && typeof (x.p_home ?? d.pct[m.uid]) === 'number' ? { p_home: x.p_home ?? d.pct[m.uid] } : {}),
        ...(x.gagnant ? { gagnant: x.gagnant, algo: x.algo, score: x.score || null } : {}), ...(x.annule ? { annule: true } : {}),
        ...(j && j.choix && j.choix[m.uid] ? { choix: j.choix[m.uid].c } : {}) };
    });
    const recents = Object.entries(d.passes).filter(([u_]) => !d.matchs.some((m) => m.uid === u_))
      .filter(([, x]) => x.gagnant || x.annule).sort((a, b) => String(b[1].debut).localeCompare(String(a[1].debut))).slice(0, 15)
      .map(([u_, x]) => ({ uid: u_, home: x.home, away: x.away, tournoi: x.tournoi, jour: x.jour, gagnant: x.gagnant || null, algo: x.algo || null,
        p_home: x.p_home ?? null, annule: !!x.annule, ...(j && j.choix && j.choix[u_] ? { choix: j.choix[u_].c } : {}) }));
    const c = await classement(env, maintenant);
    return rep({ ok: true, jour: d.jour, matchs, recents, classement: vuePublique(c),
      moi: u ? { verifie: !!u.verifie, pseudo: (j && j.pseudo) || pseudoParDefaut(u.id), mois: noter((j && j.choix) || {}, d.passes, mois),
        rang: (c.joueurs.find((x) => x.id === u.id) || {}).rang || null } : null });
  }
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const j = (await lireJson(env, cleJoueur(u.id))) || { cree: new Date(maintenant).toISOString(), choix: {} };
  if (p === 'pseudo') {
    const ps = String(b.pseudo || '').trim().replace(/\s+/g, ' ');
    if (!PSEUDO.test(ps) || /gamesetalgo|game set algo|admin|algo$/i.test(ps)) return rep({ ok: false, erreur: 'pseudo' }, 400);
    j.pseudo = ps;
    await ecrireJson(env, cleJoueur(u.id), j);
    return rep({ ok: true, pseudo: ps });
  }
  if (p === 'choix') {
    const d = await lireDefi(env);
    const m = d.matchs.find((x) => x.uid === b.uid);
    if (!m) return rep({ ok: false, erreur: 'match' }, 400);
    if (!['home', 'away', null].includes(b.c ?? null)) return rep({ ok: false, erreur: 'choix' }, 400);
    if (!(tUtc(m) > maintenant)) return rep({ ok: false, erreur: 'commence' }, 409);       // verrouillé au début du match
    j.choix = j.choix || {};
    if (b.c) j.choix[m.uid] = { c: b.c, le: new Date(maintenant).toISOString(), jour: d.jour };
    else delete j.choix[m.uid];
    const limite = jourParis(maintenant - GARDE_J * 86400e3);
    for (const [k, x] of Object.entries(j.choix)) if (String(x.jour || '') < limite) delete j.choix[k];
    j.plus = abonne(u);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    await ecrireJson(env, cleJoueur(u.id), j);
    return rep({ ok: true, uid: m.uid, c: b.c || null });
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
