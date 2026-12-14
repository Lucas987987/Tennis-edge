// CONCOURS DES GRANDS TOURNOIS DANS L'ARENA — 02/12/2026, paquet 630, Lucas : « concours Open d'Australie : défi 100 %
// AO + champion ; 1 mois de Plus au 1er ».
//
// RÈGLES (écrites avant tout calcul) :
//  1. Pendant le tableau final (du 17 au 31 janvier, heure de Paris), les matchs du défi du jour sont pris d'abord à
//     l'Open d'Australie (même règle neutre que d'habitude : la somme des Elo, simulateur/vitrine.choisir_defi), puis
//     complétés par d'autres matchs s'il en manque (fin de tournoi). Le classement du concours ne compte QUE les matchs
//     de l'Open d'Australie ; le classement du mois continue comme avant, avec tous les matchs.
//  2. Classement du concours : mêmes règles que celui du mois — au moins SEUIL choix jugés (« rien n'est conclu avant
//     30 »), « bat l'algo » = plus de bons choix que l'algo sur les mêmes matchs ; abandons et forfaits ne comptent pas.
//     Ordre : % de bons choix, puis nombre de bons choix, puis CHAMPIONS TROUVÉS (départage), puis nombre de choix.
//  3. Lot : un mois d'accès Plus (un abonné reçoit un mois en plus) au premier du classement qui bat l'algo. Personne ne
//     bat l'algo : pas de lot. Lucas le donne à la main ; une alerte lui donne le gagnant après la finale.
//  4. Bonus « champions » : désigner le vainqueur du tableau messieurs et du tableau dames, dès que le tableau est connu
//     (liste des 128 du tableau simulé) et jusqu'au premier match du tableau final ; modifiable jusque-là, verrouillé
//     ensuite (heure du serveur). L'algo désigne le joueur à qui il donne le plus de chances de titre, figé au même
//     moment (le top 3 est déjà public). Chaque champion trouvé compte au départage et s'affiche au palmarès.
//  5. (06/12/2026, paquet 734, Lucas) Le choix des champions ouvre DÈS LE TIRAGE : tant que le tableau n'est pas complet
//     (qualifiés en attente), la liste est celle des joueurs déjà placés (« inscrits » du tableau simulé, ordre
//     alphabétique, sans %), complétée à chaque passage. L'algo désigne son favori dès que les 128 sont connus et le
//     calcul fait ; son choix est figé au premier match, comme avant. Un choix reste valable s'il quitte la liste.
//  Gratuit, sans mise, sans obligation d'achat : ce n'est pas un pari.
// Stockage R2 : le champion de chaque joueur dans arena/u/<compte>.json (concours.<clé>), le choix de l'algo figé et le
// résultat dans arena/concours/<clé>.json.
import { SEUIL, pseudoParDefaut, serie, badges } from './arena.js';

export const CONCOURS = Object.freeze([{
  cle: 'ao-2027', nom: { fr: "Open d'Australie 2027", en: 'Australian Open 2027' }, motif: /australian open|open d.australie/i,
  du: '2027-01-17', au: '2027-01-31', limite_champion: '2027-01-17T00:00:00Z', annonce: '2026-12-02', garde_j: 21,
  ouvre_veille_h: 12,   // 996 : la journée du défi ouvre la veille à midi, heure de Paris (voir jourDefi)
  tableau: 'site/algo/tableau_ao.json', lot: { fr: "1 mois d'accès Plus", en: '1 month of Plus access' },
  circuits: { ATP: { fr: 'Messieurs', en: 'Men' }, WTA: { fr: 'Dames', en: 'Women' } },
}]);
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const plusJours = (jour, n) => { const d = new Date(jour + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
export const cleConcours = (C) => `arena/concours/${C.cle}.json`;

// le concours à montrer : annoncé, en cours, ou terminé depuis moins de garde_j jours
export function concoursVisible(maintenant = Date.now(), liste = CONCOURS) {
  const j = jourParis(maintenant);
  return liste.find((C) => j >= C.annonce && j <= plusJours(C.au, C.garde_j)) || null;
}
// 996 (14/12/2026, préparer l'Open d'Australie) — LA JOURNÉE DU DÉFI SUIT LE TOURNOI. Melbourne a 10 heures d'avance
// sur Paris : les matchs d'un jour J se jouent de 1 h à midi environ, heure de Paris ; choisis vers minuit, ils
// commençaient pendant la nuit et les 30 choix jugés du concours étaient hors d'atteinte. Règle (même texte que
// simulateur/vitrine.jour_defi) : pendant un concours qui a « ouvre_veille_h », la journée J du défi ouvre la veille à
// (24 − ouvre_veille_h) heures, heure de Paris, et dure jusqu'au lendemain à la même heure ; le jour noté reste celui
// des matchs. Le premier jour ouvre le 16 à midi ; le dernier va jusqu'à minuit, puis la journée redevient celle de Paris.
// DÉCISION DE LUCAS du 14/12/2026 (« Exception pour l'Open. Je veux tout pour l'Open. ») : cette journée ouverte la veille
// et les matchs du tournoi avant le foot et le basket (arena.js), du 16 au 31 janvier, sont validés comme exception.
export function jourDefi(maintenant = Date.now(), liste = CONCOURS) {
  const j = jourParis(maintenant);
  for (const C of liste) {
    if (!C.ouvre_veille_h) continue;
    const j2 = jourParis(maintenant + C.ouvre_veille_h * 3600e3);
    if (j2 !== j && j2 >= C.du && j2 <= C.au) return j2;
  }
  return j;
}
// 996 : le concours dont les matchs passent d'abord ce jour-là (jour du défi), ou null
export const concoursDuJour = (jour, liste = CONCOURS) => liste.find((C) => jour >= C.du && jour <= C.au) || null;
export function phase(C, maintenant = Date.now()) {
  const j = jourParis(maintenant);
  return j < C.du ? 'avant' : j <= C.au ? 'en_cours' : 'fini';
}
export const dansConcours = (C, x) => !!(x && (x.sport || 'tennis') === 'tennis' && C.motif.test(String(x.tournoi || ''))
  && String(x.jour || '') >= C.du && String(x.jour || '') <= C.au);
export const championOuvert = (C, maintenant = Date.now()) => maintenant < Date.parse(C.limite_champion);

// --------------------------------------------------------------------------------------------- le tableau
// noms des 128 de chaque tableau (ordre alphabétique : l'ordre du fichier complet trahirait les % de l'algo), le favori
// de l'algo (le plus de chances de titre) et le vainqueur une fois la finale jouée (titre à 100 %).
export function lireTableau(doc) {
  const out = {};
  for (const [c, b] of Object.entries((doc && doc.circuits) || {})) {
    const J = (b && b.joueurs) || [];
    if (J.length < 2) {                                                  // 734 : tableau tiré, qualifiés en attente
      const I = Array.isArray(b && b.inscrits) ? b.inscrits.filter((n) => typeof n === 'string' && n) : [];
      if (I.length >= 2) out[c] = { noms: [...new Set(I)].sort((a, b_) => a.localeCompare(b_, 'fr')), favori: null, champion: null, provisoire: true };
      continue;
    }
    const titre = (x) => Number(Array.isArray(x.p) ? x.p[x.p.length - 1] : x.titre);   // 631 : dernier tour (titre), quelle que soit la taille
    const fav = [...J].sort((a, b_) => titre(b_) - titre(a) || String(a.n).localeCompare(String(b_.n)))[0];
    const champion = J.find((x) => titre(x) >= 100) || null;
    out[c] = { noms: J.map((x) => x.n).filter(Boolean).sort((a, b_) => a.localeCompare(b_, 'fr')), favori: fav ? fav.n : null,
      champion: champion ? champion.n : null };
  }
  return out;
}
// le choix de l'algo : celui du tableau tant que les champions sont ouverts, figé ensuite (arena/concours/<clé>.json)
export async function etatConcours(env, C, maintenant = Date.now()) {
  const etat = (await lireJson(env, cleConcours(C))) || { cle: C.cle };
  const T = lireTableau(await lireJson(env, C.tableau));
  let change = false;
  if (championOuvert(C, maintenant)) {
    const algo = Object.fromEntries(Object.entries(T).map(([c, x]) => [c, x.favori]).filter(([, n]) => n));
    if (Object.keys(algo).length && JSON.stringify(algo) !== JSON.stringify(etat.algo || {})) { etat.algo = algo; etat.algo_le = new Date(maintenant).toISOString(); change = true; }
  }
  for (const [c, x] of Object.entries(T)) if (x.champion && (etat.champions || {})[c] !== x.champion) { etat.champions = { ...(etat.champions || {}), [c]: x.champion }; change = true; }
  if (change) await ecrireJson(env, cleConcours(C), etat);
  return { etat, tableau: T };
}

// --------------------------------------------------------------------------------------------- classement
export function noterConcours(choix, passes, C) {
  let n = 0, bons = 0, algo = 0;
  for (const [u, c] of Object.entries(choix || {})) {
    const x = passes[u];
    if (!x || x.annule || !x.gagnant || !dansConcours(C, x)) continue;
    n++; bons += Number(c.c === x.gagnant); algo += Number(x.algo === x.gagnant);
  }
  return { n, bons, algo };
}
export function championsTrouves(j, C, champions) {
  const mes = ((j && j.concours) || {})[C.cle] || {};
  return Object.entries(champions || {}).filter(([c, n]) => n && mes[c] && mes[c].n === n).map(([c]) => c);
}
export function classerConcours(joueurs, passes, C, champions = {}) {
  const L = [];
  for (const j of joueurs) {
    const s = noterConcours(j.choix, passes, C);
    if (!s.n) continue;
    const ch = championsTrouves(j, C, champions);
    L.push({ id: j.id, pseudo: j.pseudo || pseudoParDefaut(j.id), plus: !!j.plus, ...s, pct: s.bons / s.n, bat: s.bons > s.algo,
      champions: ch.length, serie: serie(j.choix, passes), badges: badges(j, passes) });
  }
  const classes = L.filter((x) => x.n >= SEUIL).sort((a, b) => b.pct - a.pct || b.bons - a.bons || b.champions - a.champions || b.n - a.n
    || String(a.id).localeCompare(String(b.id)));
  classes.forEach((x, i) => { x.rang = i + 1; });
  let n = 0, bons = 0;
  for (const x of Object.values(passes)) if (x && !x.annule && x.gagnant && dansConcours(C, x)) { n++; bons += Number(x.algo === x.gagnant); }
  const gagnant = classes.find((x) => x.bat) || null;
  const course = L.filter((x) => x.n < SEUIL).sort((a, b) => b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  return { cle: C.cle, seuil: SEUIL, algo: { n, bons, pct: n ? bons / n : null }, joueurs: classes, course, en_course: L.length,
    battent: classes.filter((x) => x.bat).length, gagnant: gagnant ? { id: gagnant.id, pseudo: gagnant.pseudo, plus: gagnant.plus } : null };
}
export const vueClassementConcours = (c) => c && ({ cle: c.cle, seuil: c.seuil, algo: c.algo, en_course: c.en_course, battent: c.battent,
  joueurs: c.joueurs.slice(0, 50).map(({ rang, pseudo, n, bons, algo, pct, bat, plus, champions, serie: sr }) => ({ rang, pseudo, n, bons, algo, pct, bat, plus, champions, serie: sr || 0 })),
  course: (c.course || []).slice(0, 30).map(({ pseudo, n, bons, plus }) => ({ pseudo, n, bons, plus })) });

// ce que reçoit la page de l'Arena (sans la liste des noms, demandée à part : /arena/api/concours_noms)
export function vueConcours(C, etat, tableau, classementC, j, id, passes = {}, maintenant = Date.now()) {
  const mes = ((j && j.concours) || {})[C.cle] || {};
  const ligne = classementC && (classementC.joueurs.find((x) => x.id === id) || null);
  return { cle: C.cle, nom: C.nom, du: C.du, au: C.au, lot: C.lot, circuits: C.circuits, phase: phase(C, maintenant),
    champion: { ouvert: championOuvert(C, maintenant) && Object.keys(tableau || {}).length > 0, tableau_connu: Object.keys(tableau || {}).length > 0,
      limite: C.limite_champion, algo: (etat && etat.algo) || {}, vainqueurs: (etat && etat.champions) || {},
      provisoire: Object.keys(tableau || {}).filter((c) => tableau[c].provisoire),   // 734 : qualifiés encore en attente
      moi: Object.fromEntries(Object.entries(mes).map(([c, x]) => [c, x.n])) },
    classement: vueClassementConcours(classementC),
    moi: id ? { ...noterConcours((j && j.choix) || {}, passes, C), rang: (ligne && ligne.rang) || null } : null };
}

// POST /arena/api/champion {circuit, nom} — avant le premier match du tableau final, un nom du tableau
export function choisirChampion(j, C, tableau, circuit, nom, maintenant = Date.now()) {
  if (!championOuvert(C, maintenant)) return 'ferme';
  if (!C.circuits[circuit] || !tableau[circuit]) return 'circuit';
  j.concours = j.concours || {};
  const mes = j.concours[C.cle] = j.concours[C.cle] || {};
  if (nom === null || nom === '') { delete mes[circuit]; return null; }
  if (!tableau[circuit].noms.includes(nom)) return 'nom';
  mes[circuit] = { n: nom, le: new Date(maintenant).toISOString() };
  return null;
}

// après la finale (jusqu'à 3 jours) : archive du classement et alerte à Lucas, une seule fois
export function texteFinConcours(C, c, etat) {
  const champ = Object.entries((etat && etat.champions) || {}).map(([k, n]) => `${C.circuits[k] ? C.circuits[k].fr : k} : ${n}`).join(' · ');
  const g = c.gagnant && c.joueurs.find((x) => x.id === c.gagnant.id);
  return g
    ? `🏆 Concours ${C.nom.fr} : ${g.pseudo} a battu l'algo (${g.bons}/${g.n} contre ${g.algo} pour l'algo). Lot à donner : ${g.plus ? "+1 mois sur son accès Plus" : "1 mois d'accès Plus"} (Donner un accès).${champ ? ' Champions : ' + champ + '.' : ''}`
    : `🏆 Concours ${C.nom.fr} : personne n'a battu l'algo (${c.joueurs.length} joueur(s) classé(s), algo ${c.algo.bons}/${c.algo.n}).${champ ? ' Champions : ' + champ + '.' : ''}`;
}
