// Paquet 1142 (Lucas : suivi bankroll, photo lue sur le téléphone, validation automatique, concours fictif à gagner en
// battant la bankroll de Game Set Algo). Horloge FIXÉE.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { PUBLICS, LECTEUR } from './worker.js';
import { cookieSession } from './comptes.js';
import * as B from './bankroll.js';

const CLE = 'k'.repeat(32), T0 = Date.parse('2026-12-28T10:00:00Z');
const ID = 'a'.repeat(64), ADMIN = 'b'.repeat(64);
const QN = { points: { loi: 'empirique', table: [[5, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1], [25, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.62, 0.55, 0.5, 0.45, 0.4, 0.35]] } };
const NBA_AV = { id: 'N2026_9', comp: 'N', debut: '2026-12-29T03:00Z', dom: 'GSW', ext: 'MIN', statut: 'a_venir', p_dom: 55,
  paliers: { total: { seuils: [{ s: 220, p: 55 }, { s: 225, p: 45 }, { s: 230, p: 35 }] }, ecart: { seuils: [{ s: 1, p: 55 }, { s: 6, p: 38 }, { s: 11, p: 22 }] } },
  joueurs: { dom: [{ id: 'N:23', nom: 'Draymond Green', s: { minutes: [30, 24, 36], points: [9, 4, 15] } }, { id: 'N:30', nom: 'Stephen Curry', s: { minutes: [33, 28, 38], points: [26, 18, 34] } }], ext: [{ id: 'N:5', nom: 'Anthony Edwards', s: { minutes: [36, 30, 40], points: [27, 18, 36] } }] } };
const F = {
  'site/algo/site.json': { matchs: [{ uid: 't1', debut_utc: '2026-12-28T15:00:00+00:00', home: 'Alex de Minaur', away: 'Tomas Machac', circuit: 'ATP', tournoi: 'Brisbane', p_home: 0.6 }] },
  'site/algo/foot.json': { matchs: [
    { id: 'f1', debut: '2026-12-28T20:00Z', dom: 'Lens', ext: 'Marseille', comp: 'Ligue 1', p: { '1n2': { 1: 0.4, N: 0.28, 2: 0.32 }, 'plus2.5': 0.5, btts: 0.52 } },
    { id: 'f0', debut: '2026-12-27T20:00Z', dom: 'Lyon', ext: 'Brest', comp: 'Ligue 1', fini: true, score: [2, 1] }] },
  'site/algo/nba_plus.json': { equipes: { 'N:GSW': { nom: 'Golden State Warriors' }, 'N:MIN': { nom: 'Minnesota Timberwolves' } }, questions_comp: { N: QN }, matchs: [NBA_AV] },
  [`comptes/u/${ID}.json`]: { id: ID, email: 'j@exemple.fr', v: 0, verifie: true, acces: {} },
  [`comptes/u/${ADMIN}.json`]: { id: ADMIN, email: 'l@exemple.fr', v: 0, verifie: true, acces: { formule: 'admin' } },
  [`arena/u/${ID}.json`]: { pseudo: 'Jérôme C' },
};
function env(extra = {}) {
  B.viderBankroll();
  const m = new Map(Object.entries({ ...F, ...extra }).map(([k, v]) => [k, { t: JSON.stringify(v), e: 1 }]));
  return { m, CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => { const o = m.get(k); return o ? { etag: String(o.e), size: o.t.length, body: o.t, text: async () => o.t, json: async () => JSON.parse(o.t) } : null; },
    put: async (k, v, o) => { const a = m.get(k), c = (o || {}).onlyIf || {}; if (c.etagMatches && (!a || String(a.e) !== c.etagMatches)) return null; if (c.etagDoesNotMatch && a) return null; m.set(k, { t: v, e: a ? a.e + 1 : 1 }); return {}; } } };
}
const lireDoc = (e, id = ID) => JSON.parse(e.m.get(`bankroll/u/${id}.json`).t);
async function appel(e, route, corps, id = ID, t = T0, termines = []) {
  const ck = id ? (await cookieSession(e, { id, v: 0 })).split(';')[0] : '';
  const u = new URL('https://gamesetalgo.com/bankroll/api/' + route);
  const req = new Request(u, corps ? { method: 'POST', headers: { 'Content-Type': 'application/json', Cookie: ck, Origin: 'https://gamesetalgo.com' }, body: JSON.stringify(corps) } : { headers: { Cookie: ck } });
  const r = await B.apiBankroll(req, e, u, async () => termines, t);
  return { s: r.status, d: await r.json() };
}
const vraiNow = Date.now;
test.before(() => { Date.now = () => T0; });
test.after(() => { Date.now = vraiNow; });

test('1142 : sélections vérifiées, libellés', () => {
  assert.equal(B.verifierSelection({ s: 'foot', id: 'f1', m: 'res', k: '1' }), null);
  assert.equal(B.verifierSelection({ s: 'foot', id: 'f1', m: 'buts', sens: 1, ligne: 2 }), 'ligne', 'toujours en ,5');
  assert.equal(B.verifierSelection({ s: 'basket', id: 'n', m: 'joueur', j: 'N:23', stat: 'pra', sens: -1, ligne: 15.5, camp: 0 }), null);
  assert.equal(B.verifierSelection({ s: 'basket', id: 'n', m: 'joueur', j: 'N:23', stat: 'contres', sens: -1, ligne: 1.5, camp: 0 }), 'joueur');
  assert.equal(B.verifierSelection({ s: 'tennis', id: 't1', m: 'total', sens: 1, ligne: 22.5 }), 'marche');
  assert.equal(B.verifierSelection({ m: 'autre', texte: 'ok' }), 'texte');
  assert.equal(B.libelle({ s: 'basket', m: 'joueur', a: 'Golden State', b: 'Minnesota', nom: 'Draymond Green', stat: 'pra', sens: -1, ligne: 15.5 }),
    'Draymond Green (Golden State – Minnesota) : moins de 15,5 points + rebonds + passes');
});

test('1142 : jugement des sélections et des tickets', () => {
  const R = { foot: { f0: [2, 1] }, basket: { n: { pd: 110, pe: 104, joueurs: { dom: [{ id: 'N:23', r: [31, 8, 0, 0, 1, 2, 0, 0, 1, 5, 6, 7, 0, 0, 0, 0, 0, 0] }, { id: 'N:0', r: [0] }] } } },
    tennis: [{ home: 'de Minaur A.', away: 'Machac T.', gagnant: 'away', debut: T0 / 1000 + 5 * 3600 }] };
  const f = (o) => B.jugerSelection(o, R);
  assert.equal(f({ s: 'foot', id: 'f0', m: 'res', k: '1' }), true);
  assert.equal(f({ s: 'foot', id: 'f0', m: 'buts', sens: 1, ligne: 2.5 }), true);
  assert.equal(f({ s: 'foot', id: 'f0', m: 'btts', k: 'non' }), false);
  assert.equal(f({ s: 'foot', id: 'f9', m: 'res', k: '1' }), undefined);
  assert.equal(f({ s: 'basket', id: 'n', m: 'handicap', k: '1', ligne: -5.5 }), true);
  assert.equal(f({ s: 'basket', id: 'n', m: 'handicap', k: '2', ligne: 5.5 }), false);
  assert.equal(f({ s: 'basket', id: 'n', m: 'total', sens: -1, ligne: 220.5 }), true);
  assert.equal(f({ s: 'basket', id: 'n', m: 'joueur', j: 'N:23', camp: 0, stat: 'pra', sens: -1, ligne: 15.5 }), false, '8 + 6 + 7 = 21');
  assert.equal(f({ s: 'basket', id: 'n', m: 'joueur', j: 'N:0', camp: 0, stat: 'points', sens: 1, ligne: 0.5 }), 'annule', '0 minute');
  assert.equal(f({ s: 'basket', id: 'n', m: 'joueur', j: 'N:7', camp: 0, stat: 'points', sens: 1, ligne: 0.5 }), 'annule', 'absent');
  assert.equal(f({ s: 'tennis', id: 't1', m: 'vainqueur', k: '2', a: 'Alex de Minaur', b: 'Tomas Machac', debut: '2026-12-28T15:00:00Z' }), true);
  const t = (sel, cote = 3) => B.jugerTicket({ sel, cote }, R);
  assert.deepEqual(t([{ s: 'foot', id: 'f0', m: 'res', k: '1' }, { s: 'foot', id: 'f9', m: 'res', k: '1' }]), { issue: 'attente', cote: 3 });
  assert.deepEqual(t([{ s: 'foot', id: 'f0', m: 'res', k: '2' }, { s: 'foot', id: 'f9', m: 'res', k: '1' }]), { issue: 'perdu', cote: 3 }, 'une perdue suffit');
  assert.deepEqual(t([{ s: 'foot', id: 'f0', m: 'res', k: '1' }, { s: 'basket', id: 'n', m: 'joueur', j: 'N:7', camp: 0, stat: 'points', sens: 1, ligne: 0.5, cote: 1.5 }]), { issue: 'gagne', cote: 2 }, 'cote de l’annulée retirée');
  assert.deepEqual(t([{ s: 'foot', id: 'f0', m: 'res', k: '1' }, { s: 'basket', id: 'n', m: 'joueur', j: 'N:7', camp: 0, stat: 'points', sens: 1, ligne: 0.5 }]), { issue: 'annule', cote: 1 }, 'cote inconnue : remboursé');
  assert.deepEqual(t([{ m: 'autre', texte: 'xxx', resultat: 'gagne' }]), { issue: 'gagne', cote: 3 });
});

test('1142 : bilan, concours, classement', () => {
  const T = [{ issue: 'gagne', mise: 10, cote: 2, t: '1' }, { issue: 'perdu', mise: 10, cote: 3, t: '2' }, { issue: 'attente', mise: 5, cote: 2, t: '3' }];
  const b = B.bilan(T, 100);
  assert.equal(b.solde, 100); assert.equal(b.roi, 0); assert.equal(b.reussite, 50); assert.equal(b.en_jeu, 5); assert.deepEqual(b.courbe, [100, 110, 100]);
  const C = [{ concours: true, mois: '2026-12', issue: 'gagne', mise: 100, cote: 2.5 }, { concours: true, mois: '2026-12', issue: 'attente', mise: 50, cote: 2 }, { concours: true, mois: '2026-11', issue: 'perdu', mise: 100, cote: 2 }];
  const e = B.etatConcours(C, '2026-12');
  assert.deepEqual([e.jetons, e.disponibles, e.mise_max, e.juges], [1150, 1100, 110, 1]);
  const mk = (id, jetons, juges) => ({ id, pseudo: id, etat: { jetons, juges } });
  const c = B.classerConcours([mk('a', 1300, 12), mk('off', 1200, 20), mk('b', 1500, 4), mk('c', 1100, 30)], 'off');
  assert.deepEqual(c.lignes.map((l) => [l.id, l.eligible]), [['b', false], ['a', true], ['off', false], ['c', false]]);
  assert.equal(c.gagnant.id, 'a'); assert.equal(c.seuil, 1200);
  assert.equal(B.classerConcours([mk('a', 900, 12)], null).gagnant, null, 'sans bankroll officielle, il faut dépasser le départ');
});

test('1142 : plafond de cote du concours (% de l’algo)', () => {
  const D = { foot: F['site/algo/foot.json'], nba: F['site/algo/nba_plus.json'], tennis: F['site/algo/site.json'] };
  const M = B.indexMatchs(D), Q = QN;
  assert.ok(Math.abs(B.pAlgo({ s: 'foot', id: 'f1', m: 'res', k: '1' }, M, Q) - 0.4) < 1e-12);
  assert.ok(Math.abs(B.pAlgo({ s: 'basket', id: 'N2026_9', m: 'total', sens: 1, ligne: 222.5 }, M, Q) - 0.49) < 1e-9, 'au moins 223 : interpolé entre les paliers');
  assert.ok(Math.abs(B.pAlgo({ s: 'basket', id: 'N2026_9', m: 'handicap', k: '1', ligne: -5.5 }, M, Q) - 0.38) < 1e-9);
  assert.ok(Math.abs(B.pAlgo({ s: 'basket', id: 'N2026_9', m: 'handicap', k: '2', ligne: 5.5 }, M, Q) - 0.62) < 1e-9);
  assert.equal(B.pAlgo({ s: 'basket', id: 'N2026_9', m: 'joueur', j: 'N:23', camp: 0, stat: 'pra', sens: -1, ligne: 15.5 }, M, Q), null, 'pas de table pour P+R+P');
  assert.ok(B.pAlgo({ s: 'basket', id: 'N2026_9', m: 'joueur', j: 'N:23', camp: 0, stat: 'points', sens: 1, ligne: 8.5 }, M, Q) > 0);
  assert.equal(B.plafondCote([{ s: 'foot', id: 'f1', m: 'res', k: '1' }], M, Q), 3.75);
  assert.equal(B.plafondCote([{ s: 'basket', id: 'N2026_9', m: 'joueur', j: 'N:23', camp: 0, stat: 'pra', sens: -1, ligne: 15.5 }], M, Q), 3.75, 'inconnu : 2,5 × 1,5');
});

test('1142 : lecture du texte d’une photo de ticket', () => {
  const matchs = [{ s: 'basket', id: 'N2026_9', a: 'Golden State Warriors', b: 'Minnesota Timberwolves', debut: '2026-12-29T03:00Z',
    joueurs: [{ id: 'N:23', nom: 'Draymond Green', camp: 0 }, { id: 'N:30', nom: 'Stephen Curry', camp: 0 }] },
  { s: 'foot', id: 'f1', a: 'Lens', b: 'Marseille', debut: '2026-12-28T20:00Z' }];
  const r = B.lireTicketTexte('Golden State Warriors - Minnesota Timberwolves\nDraymond Green - de 15,5\nPerformance (points + rebonds + passes)\ndu joueur (+/-) 1,84\nMise 10,00 €', matchs);
  assert.equal(r.cote, 1.84); assert.equal(r.mise, 10);
  assert.deepEqual(r.selections.map((x) => [x.m, x.j, x.stat, x.sens, x.ligne]), [['joueur', 'N:23', 'pra', -1, 15.5]]);
  const r2 = B.lireTicketTexte('Ligue 1\nLens - Marseille\nNombre total de buts\n+ de 2,5 1,90\nCote totale 1,90', matchs);
  assert.deepEqual(r2.selections.map((x) => [x.id, x.m, x.sens, x.ligne]), [['f1', 'buts', 1, 2.5]]); assert.equal(r2.cote, 1.9);
  const r3 = B.lireTicketTexte('Lens - Marseille\nRésultat\nMarseille 3,10', matchs);
  assert.deepEqual(r3.selections.map((x) => [x.m, x.k]), [['res', '2']]);
  assert.deepEqual(B.lireTicketTexte('rien à voir 2,00', matchs).selections, []);
  // 1144 : les tickets de Lucas (Winamax « MyCombi », Betclic « MyMatch ») : deux sélections du même match
  const M2 = [{ s: 'basket', id: 'N8', a: 'Houston Rockets', b: 'Oklahoma City Thunder', joueurs: [{ id: 'N:35', nom: 'Kevin Durant', camp: 0 }] }, ...matchs];
  const w = B.lireTicketTexte('Houston Rockets - Oklahoma City Thunder\nMYCOMBI 2,02\nKevin Durant + de 19,5\nNombre de points du joueur (paliers)\n+ de 209,5\nNombre total de points\nMise €\n2,02', M2);
  assert.equal(w.cote, 2.02);
  assert.deepEqual(w.selections.map((x) => [x.id, x.m, x.j, x.stat, x.sens, x.ligne]), [['N8', 'joueur', 'N:35', 'points', 1, 19.5], ['N8', 'total', undefined, undefined, 1, 209.5]]);
  const bc = B.lireTicketTexte('MYMATCH 1,76\nHouston Rockets - Oklahoma City Thunder\nNombre de points du joueur (paliers) -\nKevin Durant Plus de 19,5\nNombre de points Plus de 205,5', M2);
  assert.equal(bc.cote, 1.76);
  assert.deepEqual(bc.selections.map((x) => [x.m, x.sens, x.ligne]), [['joueur', 1, 19.5], ['total', 1, 205.5]]);
  // le script envoyé à la page tourne seul et donne la même lecture
  const f = new Function(B.scriptLecture() + ';return lireTicketTexte;')();
  assert.ok(B.scriptLecture().includes('var __name=function(f){return f;}'), '1148 : sans cela, « __name is not defined » sur le site');
  assert.deepEqual(f('Lens - Marseille\nRésultat\nMarseille 3,10', matchs), r3);
});

test('1142 : saisie, règles du concours, jugement automatique, bankroll publique', async () => {
  const e = env();
  assert.equal((await appel(e, 'moi', null, null)).s, 401, 'sans compte');
  let r = await appel(e, 'matchs');
  assert.ok(r.d.matchs.length >= 3 && !/"p":|p_dom|0\.4/.test(JSON.stringify(r.d.matchs.map(({ debut, ...m }) => m))), 'jamais un %');
  assert.deepEqual(r.d.matchs.find((m) => m.id === 'N2026_9').joueurs.map((j) => j.id), ['N:23', 'N:30', 'N:5']);
  // 1149 : la NBA publie ses équipes en {code, nom} : le nom complet doit arriver dans la liste (et la photo le reconnaître)
  const e3 = env({ 'site/algo/nba_plus.json': { ...F['site/algo/nba_plus.json'], matchs: [{ ...NBA_AV, id: 'N2026_7', dom: { code: 'DEN', nom: 'Denver Nuggets' }, ext: { code: 'MIN', nom: 'Minnesota Timberwolves' },
    joueurs: { dom: [{ id: 'N:15', nom: 'Nikola Jokić', s: { minutes: [35, 30, 40], points: [28, 20, 36] } }], ext: [] } }] } });
  const L3 = (await appel(e3, 'matchs')).d.matchs, m3 = L3.find((m) => m.id === 'N2026_7');
  assert.deepEqual([m3.a, m3.b], ['Denver Nuggets', 'Minnesota Timberwolves']);
  const lu3 = B.lireTicketTexte('Denver Nuggets - Minnesota Timberwolves\nNikola Jokic - de 46,5\nPerformance (points + rebonds +\npasses) du joueur (+/-) 1,68', L3);
  assert.deepEqual(lu3.selections.map((x) => [x.id, x.m, x.j, x.stat, x.sens, x.ligne]), [['N2026_7', 'joueur', 'N:15', 'pra', -1, 46.5]]); assert.equal(lu3.cote, 1.68);
  // 1144 : un match de basket commencé (moins de 48 h) est dans la liste, marqué ; un ticket dessus est « tardif »
  const e2 = env({ 'site/algo/nba_plus.json': { ...F['site/algo/nba_plus.json'], matchs: [NBA_AV, { ...NBA_AV, id: 'N2026_8', debut: '2026-12-28T02:00Z', statut: 'termine', pd: 120, pe: 100 }] } });
  const r2 = await appel(e2, 'matchs');
  assert.equal(r2.d.matchs.find((m) => m.id === 'N2026_8').commence, true);
  const t2 = await appel(e2, 'ticket', { sel: [{ s: 'basket', id: 'N2026_8', m: 'total', sens: 1, ligne: 209.5 }], cote: 1.9, mise: 5 });
  assert.equal(t2.d.ticket.tardif, true);
  assert.equal((await appel(e2, 'ticket', { sel: [{ s: 'basket', id: 'N2026_8', m: 'total', sens: 1, ligne: 209.5 }], cote: 1.9, mise: 5, concours: true })).d.erreur, 'concours_tardif');
  const pra = { s: 'basket', id: 'N2026_9', m: 'joueur', j: 'N:23', nom: 'Draymond Green', camp: 0, stat: 'pra', sens: -1, ligne: 15.5 };
  r = await appel(e, 'ticket', { sel: [pra], cote: 1.84, mise: 10 });
  assert.equal(r.s, 200); assert.equal(r.d.ticket.issue, 'attente'); assert.equal(r.d.ticket.verifie, true);
  assert.deepEqual(JSON.parse(e.m.get('bankroll/attente.json').t), { [ID]: 1 });
  // concours : cote trop haute, mise trop haute, sélection non vérifiable, ticket tardif
  assert.equal((await appel(e, 'ticket', { sel: [pra], cote: 4, mise: 10, concours: true })).d.erreur, 'concours_cote');
  assert.equal((await appel(e, 'ticket', { sel: [pra], cote: 1.84, mise: 101, concours: true })).d.erreur, 'concours_mise');
  assert.equal((await appel(e, 'ticket', { sel: [pra, { m: 'autre', texte: 'Curry 5 tirs à 3' }], cote: 2, mise: 10, concours: true })).d.erreur, 'concours_non_verifiable');
  assert.equal((await appel(e, 'ticket', { sel: [pra], cote: 1.84, mise: 10, concours: true }, ID, Date.parse('2026-12-29T04:00Z'))).d.erreur, 'concours_tardif');
  r = await appel(e, 'ticket', { sel: [{ s: 'foot', id: 'f1', m: 'res', k: '1' }], cote: 2.3, mise: 100, concours: true });
  assert.equal(r.s, 200); assert.equal(r.d.ticket.concours, true);
  assert.deepEqual(JSON.parse(e.m.get('bankroll/concours/2026-12.json').t).ids, [ID]);
  assert.equal((await appel(e, 'ticket', { sel: [{ s: 'foot', id: 'f1', m: 'res', k: '1' }, { s: 'foot', id: 'f1', m: 'res', k: '1' }], cote: 2, mise: 1 })).d.erreur, 'doublon');
  // tardif hors concours : gardé, signalé
  r = await appel(e, 'ticket', { sel: [{ s: 'foot', id: 'f1', m: 'res', k: 'N' }], cote: 3.4, mise: 5 }, ID, Date.parse('2026-12-28T20:30Z'));
  assert.equal(r.d.ticket.tardif, true);
  // les matchs se jouent : Lens 2-0, Green fait 6 + 5 + 3
  const fini = JSON.parse(JSON.stringify(F['site/algo/foot.json'])); Object.assign(fini.matchs[0], { fini: true, score: [2, 0] });
  const nba = JSON.parse(JSON.stringify(F['site/algo/nba_plus.json'])); Object.assign(nba.matchs[0], { statut: 'termine', pd: 112, pe: 108 });
  nba.matchs[0].joueurs.dom[0].r = [29, 6, 0, 0, 0, 1, 0, 0, 1, 4, 5, 3, 0, 0, 0, 0, 0, 0];
  e.m.set('site/algo/foot.json', { t: JSON.stringify(fini), e: 9 }); e.m.set('site/algo/nba_plus.json', { t: JSON.stringify(nba), e: 9 }); B.viderBankroll();
  assert.equal(await B.cronBankroll(e, Date.parse('2026-12-29T08:04:00Z')), 'juge');
  const d = lireDoc(e);
  assert.deepEqual(d.tickets.map((t) => t.issue), ['gagne', 'gagne', 'perdu']);
  assert.equal(e.m.has('bankroll/attente.json') && Object.keys(JSON.parse(e.m.get('bankroll/attente.json').t)).length, 0);
  r = await appel(e, 'moi', null, ID, Date.parse('2026-12-29T09:00Z'));
  assert.equal(r.d.bilan.solde, 100 + 8.4 + 130 - 5); assert.equal(r.d.concours.jetons, 1130); assert.equal(r.d.pseudo, 'Jérôme C');
  // publique
  assert.equal((await appel(e, 'profil?p=jerome-c', null, null)).s, 404, 'privée par défaut');
  await appel(e, 'reglages', { public: true, depart: 200 });
  r = await appel(e, 'profil?p=Jérôme C', null, null);
  assert.equal(r.s, 200); assert.equal(r.d.bilan.depart, 200); assert.ok(!JSON.stringify(r.d).includes('exemple.fr'));
  // le concours : la bankroll de Game Set Algo (compte administrateur)
  r = await appel(e, 'moi', null, ADMIN, Date.parse('2026-12-29T09:00Z'));
  assert.equal(r.d.officiel, true); assert.equal(lireDoc(e, ADMIN).officiel, true);
  r = await appel(e, 'concours', null, null, Date.parse('2026-12-29T09:00Z'));
  assert.deepEqual(r.d.classement.map((l) => [l.pseudo, l.jetons, l.eligible]), [['Jérôme C', 1130, false]], 'moins de 10 tickets jugés');
});

test('1142 : gagnant du mois alerté une fois, quand tout est jugé', async () => {
  const mk = (n, gain) => Array.from({ length: n }, (_, i) => ({ id: 'x' + i, t: '2026-12-10T10:00:00Z', mois: '2026-12', concours: true, issue: gain ? 'gagne' : 'perdu', mise: 50, cote: 2, sel: [] }));
  const e = env({ [`bankroll/u/${ID}.json`]: { tickets: mk(10, true) }, [`bankroll/u/${ADMIN}.json`]: { officiel: true, tickets: mk(10, false) }, 'bankroll/concours/2026-12.json': { ids: [ID, ADMIN] } });
  const g = await B.gagnantConcours(e, Date.parse('2027-01-01T08:00:00Z'));
  assert.equal(g.id, ID); assert.equal(g.jetons, 1500);
  assert.equal(JSON.parse(e.m.get('bankroll/gagnants/2026-12.json').t).gagnant.pseudo, 'Jérôme C');
  assert.equal(await B.gagnantConcours(e, Date.parse('2027-01-01T08:10:00Z')), null, 'une seule fois');
});

test('1142 : la page, ses routes et le lecteur embarqué', async () => {
  assert.equal(PUBLICS['/bankroll'], 'bankroll.html');
  assert.ok(LECTEUR.test('/lecteur/tesseract-core-simd-lstm.wasm.js') && LECTEUR.test('/lecteur/fra.traineddata.gz') && !LECTEUR.test('/lecteur/../x.js') && !LECTEUR.test('/lecteur/x.html'));
  const e = env();
  const r = await worker.fetch(new Request('https://gamesetalgo.com/bankroll/api/lecture.js'), e, { waitUntil() {} });
  assert.equal(r.status, 200); assert.match(r.headers.get('Content-Type'), /javascript/);
  assert.equal((await worker.fetch(new Request('https://gamesetalgo.com/bankroll/api/inconnu'), e, { waitUntil() {} })).status, 401);
  // 1146 : notre lecteur (moteur Tesseract seul), servi ici ; l'image passe par un pointeur (Tesseract ne la copie pas)
  const lw = await worker.fetch(new Request('https://gamesetalgo.com/bankroll/api/lecteur_worker.js'), e, { waitUntil() {} });
  assert.equal(lw.status, 200); assert.match(lw.headers.get('Content-Type'), /javascript/);
  const src = await lw.text();
  assert.ok(src.includes("importScripts('/lecteur/'") && src.includes('M._malloc(') && src.includes('api.SetImage(ptr,') && src.includes('/lecteur/fra.traineddata.gz'));
  new Function(src);
});

test('1152 : la bankroll de Game Set Algo porte son nom, même sans la formule « admin »', async () => {
  const LU = 'c'.repeat(64);
  const base = { [`comptes/u/${LU}.json`]: { id: LU, email: 'Lucas@Exemple.fr', v: 0, verifie: true, acces: { formule: 'illimite' } },
    [`arena/u/${LU}.json`]: { pseudo: 'Lucas' }, [`bankroll/u/${LU}.json`]: { id: LU, public: false, depart: 100, pseudo: 'Lucas', tickets: [] },
    'bankroll/concours/2026-12.json': { ids: [LU] } };
  // ni clé ni adresse : un joueur comme les autres
  let e = env(base);
  let r = await appel(e, 'moi', null, LU);
  assert.equal(r.d.officiel, false);
  assert.equal(r.d.pseudo, 'Lucas');
  // l'adresse ADMIN_EMAIL (casse et espaces ignorés)
  e = env(base); e.ADMIN_EMAIL = ' lucas@exemple.fr ';
  r = await appel(e, 'moi', null, LU);
  assert.equal(r.d.officiel, true);
  assert.equal(r.d.pseudo, 'Game Set Algo');
  assert.equal(lireDoc(e, LU).officiel, true);
  r = await appel(e, 'concours', null, null);
  assert.deepEqual(r.d.classement.map((x) => [x.pseudo, x.officiel]), [['Game Set Algo', true]]);
  assert.ok(!JSON.stringify(r.d).includes('Lucas'));
  // la clé privée, passée par le worker
  e = env(base);
  const ck = (await cookieSession(e, { id: LU, v: 0 })).split(';')[0];
  const u = new URL('https://gamesetalgo.com/bankroll/api/moi');
  const rr = await B.apiBankroll(new Request(u, { headers: { Cookie: ck } }), e, u, async () => [], T0, true);
  assert.equal((await rr.json()).pseudo, 'Game Set Algo');
  assert.equal(B.estOfficiel({ email: 'x@y.fr', acces: {} }, { ADMIN_EMAIL: '' }), false);
  // le worker passe bien la clé privée
  assert.match(await (await import('node:fs/promises')).readFile(new URL('./worker.js', import.meta.url), 'utf8'), /apiBankroll\(req, env, url, async \(\) => .*Date\.now\(\), await autorise\(req, env\)\)\)/);
});
