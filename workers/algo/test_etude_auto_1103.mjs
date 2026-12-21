// 1103 (21/12/2026, Lucas : « Il faut que ça se fasse automatiquement mais ça peut s'arrêter du jour au lendemain » ;
// les déclenchements passent par le worker) — l'étude payante relancée CHAQUE LUNDI par le cron de la minute du worker
// (4 h 41 → 6 h 41, Paris, minutes en :x1), une seule fois par semaine (marqueur au coffre, écrit seulement si GitHub
// accepte), source les_deux et auto true ; et la page : promesses honnêtes, « Données arrêtées au … » pour une section
// dont la collecte s'est arrêtée. Horloge FIXÉE ; coffre et GitHub bouchonnés ; ne lit aucun fichier hors du worker.
import test from 'node:test';
import assert from 'node:assert/strict';

const _Date = Date, FIXE = _Date.parse('2026-12-21T03:41:00Z');       // lundi 21/12/2026, 4 h 41 à Paris (heure d'hiver)
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };

const { etudeAutoHebdo, creneauEtudeAuto, ETUDE_AUTO, ETUDE_AUTO_CRENEAU } = await import('./worker.js');
const { pageRapport, pageVente, dateArret, chiffresPublics } = await import('./etudes.js');

function coffre(init = {}) {
  const m = new Map(Object.entries(init));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}
const T = (iso) => _Date.parse(iso);

test('1103 : le créneau du lundi (Paris), minutes en :x1, de 4 h 41 à 6 h 41', () => {
  assert.deepEqual(ETUDE_AUTO_CRENEAU, [281, 401]);
  assert.deepEqual(creneauEtudeAuto(T('2026-12-21T03:41:00Z')), { semaine: '2026-12-21' });   // 4 h 41
  assert.deepEqual(creneauEtudeAuto(T('2026-12-21T05:41:00Z')), { semaine: '2026-12-21' });   // 6 h 41 : le dernier
  assert.equal(creneauEtudeAuto(T('2026-12-21T03:31:00Z')), null);                            // 4 h 31 : trop tôt
  assert.equal(creneauEtudeAuto(T('2026-12-21T05:51:00Z')), null);                            // 6 h 51 : trop tard
  assert.equal(creneauEtudeAuto(T('2026-12-21T03:42:00Z')), null);                            // pas une minute en :x1
  assert.equal(creneauEtudeAuto(T('2026-12-22T03:41:00Z')), null);                            // mardi
  assert.equal(creneauEtudeAuto(T('2026-12-20T03:41:00Z')), null);                            // dimanche
  assert.deepEqual(creneauEtudeAuto(T('2026-06-15T02:41:00Z')), { semaine: '2026-06-15' });   // été : 4 h 41 = 2 h 41 UTC
  assert.equal(creneauEtudeAuto(T('2026-06-15T03:41:00Z')).semaine, '2026-06-15');
  assert.equal(creneauEtudeAuto(T('2026-06-14T22:41:00Z')), null);                            // dimanche soir UTC = lundi 0 h 41 Paris : hors créneau
});

test('1103 : lancé une seule fois par semaine (marqueur au coffre), source les_deux, auto true', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body), h: o.headers }); return new Response(null, { status: 204 }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal(await etudeAutoHebdo(env), 'lancee');                                          // horloge fixée : lundi 4 h 41
  assert.match(appels[0].u, /\/repos\/Lucas987987\/Tennis-edge\/actions\/workflows\/etude_kalshi_complete\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { source: 'les_deux', auto: 'true' } });
  assert.equal(appels[0].h.Authorization, 'Bearer g');
  const e = JSON.parse(env.COFFRE.m.get(ETUDE_AUTO));
  assert.equal(e.semaine, '2026-12-21'); assert.equal(e.t, FIXE); assert.equal(e.precedente, null);
  for (const h of ['2026-12-21T03:51:00Z', '2026-12-21T04:41:00Z', '2026-12-21T05:41:00Z'])
    assert.equal(await etudeAutoHebdo(env, T(h)), 'deja');                                     // jamais deux fois
  assert.equal(await etudeAutoHebdo(env, T('2026-12-22T03:41:00Z')), 'hors_creneau');
  assert.equal(appels.length, 1);
  // la semaine suivante : un nouveau lancement, le marqueur garde la semaine précédente
  assert.equal(await etudeAutoHebdo(env, T('2026-12-28T03:41:00Z')), 'lancee');
  assert.equal(appels.length, 2);
  assert.deepEqual(JSON.parse(env.COFFRE.m.get(ETUDE_AUTO)).precedente, '2026-12-21');
});

test('1103 : GitHub refuse → rien de noté, nouvel essai 10 minutes plus tard ; sans jeton ni coffre → rien', async () => {
  let statut = 500; const appels = [];
  globalThis.fetch = async (u) => { appels.push(String(u)); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal(await etudeAutoHebdo(env, T('2026-12-21T03:41:00Z')), 'refus_500');
  assert.equal(env.COFFRE.m.has(ETUDE_AUTO), false);
  statut = 204;
  assert.equal(await etudeAutoHebdo(env, T('2026-12-21T03:51:00Z')), 'lancee');
  assert.equal(appels.length, 2);
  assert.equal(await etudeAutoHebdo({ COFFRE: coffre() }), 'sans_jeton');
  assert.equal(await etudeAutoHebdo({ GH_TOKEN: 'g' }), 'sans_jeton');
  assert.equal(appels.length, 2);
  // un marqueur illisible ne bloque pas (et sera réécrit)
  const env2 = { GH_TOKEN: 'g', COFFRE: coffre({ [ETUDE_AUTO]: '{abime' }) };
  assert.equal(await etudeAutoHebdo(env2), 'lancee');
});

// ── la page : rapport au schéma réel (valeurs inventées)
const st = (n, fav) => ({ n_matchs: n, n_instants: n * 50, fav: { moyen: fav, median: fav, ic_bootstrap_match: [fav - 0.1, fav + 0.1], ic_normal_match: [fav - 0.1, fav + 0.1], ic_naif_instants: [fav - 0.01, fav + 0.01] },
  home: { moyen: 0.02, median: 0.01, ic_bootstrap_match: [-0.05, 0.08], ic_normal_match: [-0.05, 0.08] }, absolu: { moyen: 0.6, median: 0.5, ic_bootstrap_match: [0.55, 0.65] },
  part_instants_moins_1pt: 0.8, part_moins_1pt_moyenne_par_match: 0.78 });
const RAP = { etude: 'kalshi_pinnacle_complete', date_etude: '14/12/2026', genere_le: '2026-12-14T04:12:00', parametres: { grille_min: 5 },
  donnees: { dernier_jour_kalshi: '2026-12-13' }, appariement: {}, global: st(4632, -0.01), par_tranche: {}, par_circuit: {}, par_phase: {}, par_horizon: {}, par_mois: {},
  verdict: { code: 'meme_prix', titre: 'Tennis : Kalshi et Pinnacle donnent le même prix', phrase: '' }, lead_lag: {} };

test('1103 : « Données arrêtées au JJ/MM/AAAA » pour une section dont la collecte s’est arrêtée', () => {
  const arrete = { ...RAP, arret_collecte: { dernier_jour: '2026-12-13', constate_le: '2026-12-21' } };
  assert.equal(dateArret(arrete), '13/12/2026'); assert.equal(dateArret(RAP), null); assert.equal(dateArret({ arret_collecte: { dernier_jour: 'x' } }), null);
  const h = pageRapport({ lang: 'fr', rapports: { kalshi_pinnacle: arrete, polymarket_pinnacle: { ...RAP, etude: 'polymarket_pinnacle_complete', date_etude: '21/12/2026' } }, acces: 'achat' });
  assert.match(h, /Données arrêtées au 13\/12\/2026 \(dernière édition : 14\/12\/2026\)/);
  assert.doesNotMatch(h, /Étude du 14\/12\/2026/);                                           // pas de fausse mise à jour
  assert.match(h, /Étude du 21\/12\/2026/);                                                  // la section Polymarket, à jour
  assert.equal((h.match(/Données arrêtées au/g) || []).length, 1);
  // la section Polymarket arrêtée, Kalshi à jour
  const h2 = pageRapport({ lang: 'en', rapports: { kalshi_pinnacle: RAP, polymarket_pinnacle: { ...arrete, etude: 'polymarket_pinnacle_complete' } }, acces: 'achat' });
  assert.match(h2, /Study of 14\/12\/2026/); assert.match(h2, /Data stopped on 13\/12\/2026/);
  // la page de vente le dit aussi (les trois chiffres publics restent ceux du rapport)
  assert.equal(chiffresPublics(arrete).arret, '13/12/2026');
  const v = pageVente({ lang: 'fr', rap: arrete });
  assert.match(v, /Données arrêtées au 13\/12\/2026/); assert.doesNotMatch(v, /Étude du 14\/12\/2026/);
  assert.match(pageVente({ lang: 'fr', rap: RAP }), /Étude du 14\/12\/2026/);
});

test('1103 : promesses honnêtes de la page de vente (FR et EN), sans engagement de durée', () => {
  const fr = pageVente({ lang: 'fr', rap: RAP }), en = pageVente({ lang: 'en', rap: RAP });
  assert.match(fr, /Mise à jour automatique chaque semaine tant que les données sont collectées \(date de la dernière édition affichée\)/);
  assert.match(fr, /La section Polymarket s’ajoute automatiquement dès que l’étude est disponible/);
  assert.match(en, /Updated automatically every week while the data is being collected \(date of the latest edition shown\)/);
  assert.match(en, /The Polymarket section is added automatically as soon as the study is available/);
  for (const h of [fr, en]) {
    assert.doesNotMatch(h, /chaque nouvelle édition|each new edition|Prévu :|Planned:/);
    assert.doesNotMatch(h, /\bvalue\b/i);
  }
  const r = pageRapport({ lang: 'fr', rapports: { kalshi_pinnacle: RAP }, acces: 'achat' });
  assert.match(r, /s’ajoute automatiquement ici, dans ce rapport, dès que l’étude est disponible/);
  assert.match(r, /Bientôt/);
});
