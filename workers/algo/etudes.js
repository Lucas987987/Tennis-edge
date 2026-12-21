// Études payantes à l'unité — 1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis en
// PAIEMENT UNIQUE à 19,99 €. Abonnés Plus : offerte SEULEMENT s'ils ont un abonnement de 3 mois ou plus en cours. »)
//
// 1. PAGE /etudes/kalshi (servie par le worker, jamais en cache, rendue côté serveur) :
//    • sans accès : page de VENTE (français ou anglais avec ?lang=en). Elle ne montre que les trois chiffres déjà
//      publiés sur X (matchs comparés, écart moyen côté favori, part du temps à moins de 1 point), LUS dans le rapport
//      privé (jamais codés en dur), le sommaire, le prix (celui du serveur : ventes.PRODUITS) et l'achat. Règles du
//      site public : jamais le mot « marché », ni le nom du book ni de cote (« une grande plateforme de référence »).
//    • avec accès : le RAPPORT COMPLET rendu en HTML depuis le JSON privé du coffre (prive/etudes/…, écrit par
//      scripts/etude_kalshi_pinnacle_complete.py, paquet 1099), relu à chaque ouverture (mise à jour automatique, date de
//      l'étude affichée), les images servies par une route protégée, « Télécharger en PDF » = impression du navigateur.
//      Lucas accepte que le rapport, derrière le paiement SEULEMENT, cite Pinnacle et ses prix. Jamais d'export CSV.
// 2. ACCÈS (accesEtude) : administrateur ou accès illimité ; achat du produit (u.achats.etude_kalshi) ; abonnement Plus
//    EN COURS de formule « trimestre » ou « annee ». Semaine, mois, offert, essai, parrainage seul : la page de vente.
//    Sur l'adresse technique, la clé privée du Lab (cookie ou X-Cle) ouvre aussi le rapport (Lucas, pour le relire).
// 3. IMAGES /etudes/kalshi/img/<nom>.png : 403 sans accès, 404 pour un autre nom ou une image absente du coffre. Aucune
//    route ne sert le JSON : il ne sort du coffre que mis en page, et seulement pour un compte qui a l'accès.
// 4. ACHAT : stripe.creerAchat (POST /compte/api/achat) et le webhook Stripe (metadata.produit) ; facture et compte :
//    ventes.achatRecu. Un achat n'ouvre ni ne prolonge JAMAIS l'accès Plus.
import { utilisateur, abonne, estAdmin, ESC, rep, lire, masquer, cadreMail, MAIL_P, MAIL_LISTE } from './comptes.js';
import { PRODUITS } from './ventes.js';

export const PRODUIT_KALSHI = 'etude_kalshi';
export const PAGE_KALSHI = '/etudes/kalshi';
export const IMG_KALSHI = '/etudes/kalshi/img/';
// Rapports au coffre (même schéma que kalshi_pinnacle_complete.json) ; les deux derniers sont « bientôt » s'ils manquent
export const RAPPORTS_KALSHI = Object.freeze([
  Object.freeze({ id: 'kalshi_pinnacle', cle: 'prive/etudes/kalshi_pinnacle_complete.json', a: 'Kalshi', b: 'Pinnacle', principal: true }),
  Object.freeze({ id: 'polymarket_pinnacle', cle: 'prive/etudes/polymarket_pinnacle_complete.json', a: 'Polymarket', b: 'Pinnacle' }),
  Object.freeze({ id: 'polymarket_kalshi', cle: 'prive/etudes/polymarket_kalshi_complete.json', a: 'Polymarket', b: 'Kalshi' })]);
// Images de l'étude 1099 (vers_coffre : prive/etudes/<nom>) ; liste fermée
export const IMAGES_KALSHI = Object.freeze({ 'kalshi_pinnacle_tennis.png': 'prive/etudes/kalshi_pinnacle_tennis.png',
  'kalshi_pinnacle_circuits.png': 'prive/etudes/kalshi_pinnacle_circuits.png' });
export const FORMULES_LONGUES = Object.freeze(['trimestre', 'annee']);

// --------------------------------------------------------------------------------------------- accès
export function accesEtude(u, maintenant = Date.now(), produit = PRODUIT_KALSHI) {
  if (!u) return { ok: false, raison: null };
  const a = u.acces || {};
  if (estAdmin(u)) return { ok: true, raison: 'admin' };
  if (a.formule === 'illimite') return { ok: true, raison: 'illimite' };
  if ((u.achats || {})[produit]) return { ok: true, raison: 'achat' };
  if (FORMULES_LONGUES.includes(a.formule) && abonne(u, maintenant)) return { ok: true, raison: 'abonnement' };
  return { ok: false, raison: null };
}

// --------------------------------------------------------------------------------------------- renonciation (403)
// Les deux cases obligatoires avant le paiement, comme pour l'abonnement (comptes.TEXTES_RENONCIATION, paquet 403) :
// accès immédiat demandé + renonciation au droit de rétractation (Code de la consommation, art. L221-28 13° : contenu
// numérique fourni sans support matériel). Textes exacts, version, date et langue gardés sur le compte (preuve).
export const ACHAT_VERSION = '2026-12-21';   // 1103 (21/12/2026) : version des conditions (article 13 complété : mises à jour sans garantie de durée)
export const TEXTES_ACHAT = Object.freeze({
  fr: Object.freeze(["Je demande l'accès immédiat au rapport dès réception de mon paiement, avant la fin du délai de rétractation de 14 jours.",
    "Je reconnais qu'une fois le rapport ouvert, je perds mon droit de rétractation (Code de la consommation, art. L221-28 13°)."]),
  en: Object.freeze(['I ask for immediate access to the report as soon as my payment is received, before the 14-day withdrawal period ends.',
    'I acknowledge that once the report is open, I lose my right of withdrawal (French Consumer Code, art. L221-28 13°).']) });
export function mailRenonciationAchat(r, produit, url) {
  const fr = r.lang !== 'en', d = String(r.le).slice(0, 10).split('-').reverse().join('/');
  const nom = produit.nom_public[fr ? 'fr' : 'en'];
  const t = fr ? ['Ta demande d’accès immédiat', `Le ${d}, avant de payer « ${nom} », tu as coché les deux cases suivantes sur Game Set Algo :`,
    'Garde cet e-mail : il confirme ta demande. La facture le mentionne aussi.']
    : ['Your immediate access request', `On ${d}, before paying for “${nom}”, you ticked the following two boxes on Game Set Algo:`,
      'Keep this email: it confirms your request. The invoice mentions it too.'];
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Accès immédiat' : 'Immediate access', titre: t[0],
    corps: MAIL_P(ESC(t[1])) + MAIL_LISTE(r.textes.map(ESC)) + MAIL_P(ESC(t[2])), pied: [`${fr ? 'Version des conditions' : 'Terms version'} ${ESC(r.version)}`], site: url });
  return { sujet: t[0], html, texte: `${t[1]}\n- ${r.textes.join('\n- ')}\n\n${t[2]}\n${url}` };
}

// --------------------------------------------------------------------------------------------- lecture du coffre
async function lireJson(env, cle) {
  try { const o = await env.COFFRE.get(cle); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; }
}
async function existe(env, cle) {
  try {
    if (typeof env.COFFRE.head === 'function') return !!(await env.COFFRE.head(cle));
    const o = await env.COFFRE.get(cle);
    if (o && o.body && o.body.cancel) { try { await o.body.cancel(); } catch (e) { /* rien */ } }
    return !!o;
  } catch (e) { return false; }
}
// Les trois chiffres publics (déjà postés sur X), lus dans le rapport — rien d'autre ne sort sans accès
export function chiffresPublics(rap) {
  const g = rap && rap.global;
  if (!g || !(g.n_matchs > 0) || !g.fav || typeof g.fav.moyen !== 'number') return null;
  return { n_matchs: g.n_matchs, ecart: g.fav.moyen, part_moins_1pt: typeof g.part_instants_moins_1pt === 'number' ? g.part_instants_moins_1pt : null,
    date_etude: typeof rap.date_etude === 'string' ? rap.date_etude.slice(0, 10) : null, arret: dateArret(rap) };
}
// 1103 (21/12/2026, Lucas : « ça peut s'arrêter du jour au lendemain ») : « JJ/MM/AAAA » du dernier jour de données d'un
// rapport marqué par le garde-fou de l'étude (champ arret_collecte.dernier_jour, AAAA-MM-JJ), sinon null
export function dateArret(rap) {
  const a = rap && rap.arret_collecte, m = a && /^(\d{4})-(\d{2})-(\d{2})/.exec(String(a.dernier_jour || ''));
  return m ? `${m[3]}/${m[2]}/${m[1]}` : null;
}
// La ligne de date d'une section : « Étude du … » d'ordinaire ; « Données arrêtées au … » si la collecte s'est arrêtée
function ligneDate(rap, lang) {
  const t = T[lang], d = dateArret(rap);
  if (d) return `⏸ ${t.arret(d)}${rap.date_etude ? ` (${t.arret_ed(String(rap.date_etude))})` : ''}`;
  return rap.date_etude ? `${t.date} ${String(rap.date_etude)}` : '';
}

// --------------------------------------------------------------------------------------------- mise en forme
const signeMoins = (s) => s.replace(/-/g, '−');
export function nb(x, d = 2, signe = false, lang = 'fr') {
  if (typeof x !== 'number' || !Number.isFinite(x)) return '—';
  let s = Math.abs(x).toFixed(d);
  if (lang !== 'en') s = s.replace('.', ',');
  const [e, f] = s.split(/[.,]/), sep = lang === 'en' ? ',' : '\u202f';
  s = e.replace(/\B(?=(\d{3})+(?!\d))/g, sep) + (f !== undefined ? (lang === 'en' ? '.' : ',') + f : '');
  const neg = x < 0 && Number(Math.abs(x).toFixed(d)) !== 0;
  return (neg ? '−' : signe ? (Number(Math.abs(x).toFixed(d)) === 0 ? '±' : '+') : '') + s;
}
const ent = (n, lang) => nb(n, 0, false, lang);
const pc = (x, d, lang) => (typeof x === 'number' ? nb(100 * x, d, false, lang) + (lang === 'en' ? '%' : ' %') : '—');
const ic = (v, lang) => (Array.isArray(v) && v.length === 2 ? `[${nb(v[0], 2, true, lang)} ; ${nb(v[1], 2, true, lang)}]` : '—');
const MOIS = { fr: ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'] };
const libMois = (k, lang) => { const m = /^(\d{4})-(\d{2})$/.exec(k); return m ? `${MOIS[lang][Number(m[2]) - 1]} ${m[1]}` : k; };

const T = {
  fr: {
    titre_vente: 'Kalshi au tennis : aussi juste que la référence ?',
    sous_vente: (n) => `Nous avons comparé, instant par instant, les probabilités de Kalshi à celles d’une grande plateforme de référence, sans sa marge, sur ${n} matchs de tennis. Les trois premiers chiffres sont publics. Le rapport complet dit tout le reste.`,
    sous_vente_vide: 'Nous comparons, instant par instant, les probabilités de Kalshi à celles d’une grande plateforme de référence, sans sa marge. L’étude est en cours : les premiers chiffres arrivent bientôt.',
    k_matchs: 'matchs comparés', k_ecart: 'point d’écart moyen', k_ecart_s: 'côté favori, en points de probabilité',
    k_part: 'du temps, moins de 1 point d’écart', k_date: (d) => `Étude du ${d}`,
    sommaire_t: 'Ce que contient le rapport complet',
    sommaire: ['Le verdict, avec la règle écrite AVANT le calcul (elle ne bouge plus)', 'L’écart par tranche de probabilité du favori : 50–60 %, 60–70 %, 70–80 %, 80–90 %, 90 % et plus',
      'Circuit par circuit : ATP, WTA, Challenger', 'Avant le match et en direct', 'Selon l’horizon : plus de 24 h, 6 à 24 h, 1 à 6 h, moins d’une heure avant le début',
      'Mois par mois', 'Qui bouge en premier ? La mesure de l’avance de l’un sur l’autre, comparée au seuil du bruit', 'L’appariement des matchs et la méthode complète (intervalles par bootstrap, paramètres)',
      'Les limites, sans maquillage', 'Les deux graphiques de l’étude, et le nom de la référence', 'La section Polymarket s’ajoute automatiquement dès que l’étude est disponible'],
    prix_t: 'Le rapport complet', unique: 'paiement unique · rien ne se renouvelle',
    // 1103 (21/12/2026, Lucas : « Il faut que ça se fasse automatiquement mais ça peut s'arrêter du jour au lendemain ») :
    // une promesse honnête, sans engagement de durée (la collecte des données peut s'arrêter à tout moment)
    inclus: ['Accès immédiat, depuis ton compte', 'Mise à jour automatique chaque semaine tant que les données sont collectées (date de la dernière édition affichée)', 'Téléchargeable en PDF', 'Facture envoyée par e-mail'],
    offert: 'Offert avec un abonnement Plus de 3 mois ou 1 an en cours.', voir_plus: 'Voir l’abonnement Plus →',
    cx: 'Se connecter pour acheter', ins: 'Créer un compte', cx_txt: 'Un compte (gratuit) est nécessaire : le rapport reste attaché à ton compte.',
    verif: 'Confirme d’abord ton adresse e-mail (lien reçu à l’inscription), puis reviens ici.',
    ferme: 'Le paiement par carte ouvre très bientôt.', acheter: (p) => `Acheter le rapport · ${p}`,
    cases_t: 'Avant de payer', cases_manque: 'Coche les deux cases pour continuer.', envoi: 'Ouverture du paiement sécurisé…',
    plus_court: (f) => `Ton accès Plus actuel (${f}) ne comprend pas l’étude : elle est offerte avec un abonnement de 3 mois ou 1 an.`,
    paye_ok: 'Paiement reçu : ouverture du rapport en cours… La page se recharge toute seule.', paye_annule: 'Paiement annulé : rien n’a été débité.',
    legal: 'Paiement sécurisé par Stripe : le site ne voit jamais ta carte. En cochant les deux cases, tu demandes l’accès immédiat et tu renonces au droit de rétractation une fois le rapport ouvert (Code de la consommation, art. L221-28 13°).',
    cgv: 'Conditions de vente', pas_conseil: 'Étude descriptive : ce n’est pas un conseil de pari.',
    en_cours: 'Étude en cours', en_cours_txt: 'Le rapport n’est pas encore prêt. Reviens bientôt : il s’affichera ici tout seul.',
    erreurs: { connexion: 'Connecte-toi d’abord.', non_verifie: 'Confirme d’abord ton adresse e-mail.', deja_acces: 'Tu as déjà accès : la page se recharge.',
      deux_cases: 'Coche les deux cases pour continuer.', carte_fermee: 'Le paiement par carte n’est pas encore ouvert.', carte_indisponible: 'Paiement indisponible pour le moment : réessaie dans quelques minutes.' },
    erreur: 'Erreur : réessaie.', retour: '← Retour au site', lang_autre: 'English', lang_href: '?lang=en',
    // rapport
    titre_rapport: 'Kalshi vs Pinnacle au tennis — rapport complet', pdf: 'Télécharger en PDF', date: 'Étude du', genere: 'calculée le',
    source: 'Source', acces_par: { admin: 'Accès administrateur', illimite: 'Accès illimité', achat: 'Acheté', abonnement: 'Offert avec ton abonnement Plus', lab: 'Accès Lab (clé privée)' },
    sommaire_r: 'Sommaire', verdict: 'Le verdict', cles: 'Les chiffres clés', images: 'Les graphiques', tranches: 'Par tranche de probabilité du favori',
    circuits: 'Par circuit', phases: 'Avant le match et en direct', horizons: 'Selon l’horizon avant le début', mois: 'Mois par mois', avance: 'Qui bouge en premier ?',
    appariement: 'Appariement et données', methode: 'Méthode', limites: 'Limites', autres: 'Polymarket', bientot: 'Bientôt',
    bientot_txt: (a, b) => `La comparaison ${a} ↔ ${b} s’ajoute automatiquement ici, dans ce rapport, dès que l’étude est disponible.`,
    // 1103 : une source dont la collecte s'est arrêtée (garde-fou de scripts/etude_kalshi_pinnacle_complete.py)
    arret: (d) => `Données arrêtées au ${d}`, arret_ed: (d) => `dernière édition : ${d}`,
    c_groupe: '', c_matchs: 'Matchs', c_inst: 'Instants', c_fav: 'Écart favori', c_ic: 'IC 95 % (bootstrap par match)', c_home: 'Écart 1er joueur', c_abs: 'Écart absolu', c_moins1: '< 1 pt (instants)',
    phase: { avant: 'Avant le début', direct: 'En direct' },
    verdicts: { meme_prix: 'Même prix', sans_biais: 'Sans écart systématique', ecart: 'Écart notable', incertain: 'Encore incertain', trop_peu: 'Pas assez de matchs' },
    lecture: (a, b) => `Écart = probabilité ${b} sans marge (dévigage de Shin) − probabilité ${a}, en points de pourcentage, moyenne par match puis moyenne des matchs. Positif : ${b} voit le favori plus haut que ${a}.`,
    g_n: 'Matchs comparés (avant le début)', g_inst: 'Instants comparés', g_fav: 'Écart moyen côté favori', g_fav_med: 'Médiane côté favori', g_home: 'Écart moyen côté 1er joueur (convention du 10/12)',
    g_ic_b: 'IC 95 % bootstrap par match', g_ic_n: 'IC 95 % normal par match', g_ic_i: 'IC 95 % naïf par instant (trop étroit, pour comparaison)', g_abs: 'Écart absolu moyen par match', g_abs_med: 'Écart absolu médian',
    g_p1: 'Instants à moins de 1 point', g_p1m: 'Part à moins de 1 point, moyenne par match', pt: 'pt',
    ll_grille: (m) => `Grille de ${m} min`, ll_paires: 'matchs', ll_lag: 'Décalage du maximum', ll_corr: 'Corrélation max.', ll_seuil: 'Seuil du bruit (95e centile)', ll_concl: 'Concluant',
    ll_oui: 'oui', ll_non: 'non', ll_lire: (a, b) => `Corrélation des variations de ${a} et de ${b} selon le décalage (−60 à +60 min). À gauche de 0 : ${a} bouge avant ${b}. La ligne rose : le maximum obtenu en appariant des matchs différents du même jour (le bruit).`,
    ll_absent: 'non calculé', a_mk: 'Matchs relevés sur Kalshi', a_app: 'Appariés à une courbe', a_taux: 'Taux d’appariement', a_modes: 'Dont : uid exact / date décalée / noms inversés',
    a_amb: 'Ambigus (écartés)', a_comp: 'Comparables avant le début', a_dir: 'Comparables en direct', a_sans: 'Appariés sans instant commun avant le début', a_couv: 'Part des courbes de la période couvertes par Kalshi',
    a_part: 'Partitions de relevés', a_ticks: 'Relevés lus / valides', a_per: 'Période', a_res: 'Écart médian entre deux points (courbe / Kalshi, 6 h avant)', a_circ: 'Par circuit (relevés → appariés)',
    m_grille: 'Grille', m_four: 'Fourchette Kalshi max.', m_seuils: 'Seuils du verdict', m_boot: 'Tirages bootstrap', m_dev: 'Dévigage', m_book: 'Référence', m_direct: 'Direct',
    m_regle: 'Règle du verdict (écrite avant le calcul)',
    m_txt: ['Kalshi : milieu de la fourchette, relevés actifs seulement, fourchette au plus égale au maximum ci-dessous ; probabilité du 1er joueur = moyenne de « il gagne » et de 1 − « l’autre gagne ».',
      'Référence : marge retirée par la méthode de Shin, les deux prix pris au même instant (dernière valeur connue de chacun).',
      'Grille régulière calée sur les minutes rondes, valeurs « dernière connue » (aucune anticipation), avant l’heure prévue du début.',
      'Unité = le match : écart moyen par match, puis moyenne des matchs ; intervalle à 95 % par bootstrap PAR MATCH (tirage des matchs avec remise). L’intervalle naïf par instant est donné pour comparaison : il est trop étroit.',
      'Écart signé de deux façons : côté 1er joueur (convention de l’étude du 10/12) et côté FAVORI (favori et tranche fixés par la moyenne des deux sources, pour n’en favoriser aucune).',
      'Avance : corrélation des variations sur la grille, décalages de −60 à +60 min, seuil du bruit = 95e centile du maximum obtenu en appariant chaque série à un autre match du même jour.'],
    l_txt: (res) => [
      `Le direct est bruité : les courbes de la référence n’ont un point que toutes les ~${res} minutes environ ; en direct, seuls les instants où les deux sources ont bougé récemment sont gardés, et ce volet est décrit à part, jamais mêlé au résultat principal (avant le début).`,
      'Le 1er joueur (home) est arbitraire : un biais favori/outsider s’y annule en partie. C’est pourquoi l’écart côté favori est le chiffre principal.',
      'L’appariement de repli (date décalée d’un jour, noms inversés) peut, rarement, rapprocher deux matchs différents ; les cas ambigus sont écartés et le taux d’appariement est donné.',
      'Un écart moyen proche de zéro ne veut pas dire que les deux prix sont égaux à chaque instant : regarde l’écart absolu et la part à moins de 1 point.',
      'Les relevés Kalshi commencent le 20/08/2026 : les mois récents pèsent plus que les premiers.',
      'Ce rapport décrit le passé. Il ne donne aucun conseil de pari, ne désigne aucune occasion et ne promet aucun gain.'],
    retour_site: '← Gamesetalgo.com', lien_vente: 'Partager la page publique',
  },
  en: {
    titre_vente: 'Kalshi on tennis: as sharp as the benchmark?',
    sous_vente: (n) => `We compared Kalshi’s probabilities, moment by moment, with those of a major benchmark platform, margin removed, over ${n} tennis matches. The first three figures are public. The full report tells you everything else.`,
    sous_vente_vide: 'We compare Kalshi’s probabilities, moment by moment, with those of a major benchmark platform, margin removed. The study is in progress: first figures coming soon.',
    k_matchs: 'matches compared', k_ecart: 'point average gap', k_ecart_s: 'favourite side, in probability points',
    k_part: 'of the time, less than 1 point apart', k_date: (d) => `Study of ${d}`,
    sommaire_t: 'What the full report contains',
    sommaire: ['The verdict, with the rule written BEFORE the computation (it never moves)', 'The gap by favourite probability band: 50–60%, 60–70%, 70–80%, 80–90%, 90%+',
      'Tour by tour: ATP, WTA, Challenger', 'Before the match and live', 'By horizon: more than 24 h, 6–24 h, 1–6 h, under an hour before the start',
      'Month by month', 'Who moves first? Measuring one side’s lead over the other, against the noise threshold', 'Match pairing and the full method (bootstrap intervals, parameters)',
      'Limitations, stated plainly', 'The study’s two charts, and the benchmark’s name', 'The Polymarket section is added automatically as soon as the study is available'],
    prix_t: 'The full report', unique: 'one-off payment · nothing renews',
    inclus: ['Immediate access, from your account', 'Updated automatically every week while the data is being collected (date of the latest edition shown)', 'Downloadable as PDF', 'Invoice sent by email'],
    offert: 'Included with an active 3-month or 1-year Plus subscription.', voir_plus: 'See Plus subscription →',
    cx: 'Log in to buy', ins: 'Create an account', cx_txt: 'A (free) account is needed: the report stays attached to your account.',
    verif: 'First confirm your email address (link sent at sign-up), then come back here.',
    ferme: 'Card payment opens very soon.', acheter: (p) => `Buy the report · ${p}`,
    cases_t: 'Before paying', cases_manque: 'Tick both boxes to continue.', envoi: 'Opening secure payment…',
    plus_court: (f) => `Your current Plus access (${f}) does not include the study: it is included with a 3-month or 1-year subscription.`,
    paye_ok: 'Payment received: opening the report… This page reloads by itself.', paye_annule: 'Payment cancelled: nothing was charged.',
    legal: 'Secure payment by Stripe: the site never sees your card. By ticking both boxes, you ask for immediate access and waive your right of withdrawal once the report is open (French Consumer Code, art. L221-28 13°).',
    cgv: 'Terms of sale', pas_conseil: 'Descriptive study: not betting advice.',
    en_cours: 'Study in progress', en_cours_txt: 'The report is not ready yet. Come back soon: it will show up here by itself.',
    erreurs: { connexion: 'Log in first.', non_verifie: 'First confirm your email address.', deja_acces: 'You already have access: reloading.',
      deux_cases: 'Tick both boxes to continue.', carte_fermee: 'Card payment is not open yet.', carte_indisponible: 'Payment unavailable right now: try again in a few minutes.' },
    erreur: 'Error: try again.', retour: '← Back to the site', lang_autre: 'Français', lang_href: '?lang=fr',
    titre_rapport: 'Kalshi vs Pinnacle on tennis — full report', pdf: 'Download as PDF', date: 'Study of', genere: 'computed on',
    source: 'Source', acces_par: { admin: 'Admin access', illimite: 'Unlimited access', achat: 'Purchased', abonnement: 'Included with your Plus subscription', lab: 'Lab access (private key)' },
    sommaire_r: 'Contents', verdict: 'The verdict', cles: 'Key figures', images: 'Charts', tranches: 'By favourite probability band',
    circuits: 'By tour', phases: 'Before the match and live', horizons: 'By horizon before the start', mois: 'Month by month', avance: 'Who moves first?',
    appariement: 'Pairing and data', methode: 'Method', limites: 'Limitations', autres: 'Polymarket', bientot: 'Coming soon',
    bientot_txt: (a, b) => `The ${a} ↔ ${b} comparison is added here automatically, in this report, as soon as the study is available.`,
    arret: (d) => `Data stopped on ${d}`, arret_ed: (d) => `latest edition: ${d}`,
    c_groupe: '', c_matchs: 'Matches', c_inst: 'Moments', c_fav: 'Favourite gap', c_ic: '95% CI (bootstrap by match)', c_home: 'Player 1 gap', c_abs: 'Absolute gap', c_moins1: '< 1 pt (moments)',
    phase: { avant: 'Before the start', direct: 'Live' },
    verdicts: { meme_prix: 'Same price', sans_biais: 'No systematic gap', ecart: 'Notable gap', incertain: 'Still uncertain', trop_peu: 'Not enough matches' },
    lecture: (a, b) => `Gap = ${b} probability without margin (Shin devig) − ${a} probability, in percentage points, averaged per match then across matches. Positive: ${b} rates the favourite higher than ${a}.`,
    g_n: 'Matches compared (before the start)', g_inst: 'Moments compared', g_fav: 'Average gap, favourite side', g_fav_med: 'Median, favourite side', g_home: 'Average gap, player 1 side (10/12 convention)',
    g_ic_b: '95% CI, bootstrap by match', g_ic_n: '95% CI, normal by match', g_ic_i: '95% CI, naive by moment (too narrow, for comparison)', g_abs: 'Average absolute gap per match', g_abs_med: 'Median absolute gap',
    g_p1: 'Moments under 1 point', g_p1m: 'Share under 1 point, average per match', pt: 'pt',
    ll_grille: (m) => `${m}-min grid`, ll_paires: 'matches', ll_lag: 'Lag of the maximum', ll_corr: 'Max. correlation', ll_seuil: 'Noise threshold (95th pct)', ll_concl: 'Conclusive',
    ll_oui: 'yes', ll_non: 'no', ll_lire: (a, b) => `Correlation of ${a} and ${b} moves by lag (−60 to +60 min). Left of 0: ${a} moves before ${b}. Pink line: the maximum obtained by pairing different matches of the same day (the noise).`,
    ll_absent: 'not computed', a_mk: 'Matches recorded on Kalshi', a_app: 'Paired with a curve', a_taux: 'Pairing rate', a_modes: 'Of which: exact uid / shifted date / swapped names',
    a_amb: 'Ambiguous (dropped)', a_comp: 'Comparable before the start', a_dir: 'Comparable live', a_sans: 'Paired without a common moment before the start', a_couv: 'Share of the period’s curves covered by Kalshi',
    a_part: 'Record partitions', a_ticks: 'Records read / valid', a_per: 'Period', a_res: 'Median gap between two points (curve / Kalshi, 6 h before)', a_circ: 'By tour (recorded → paired)',
    m_grille: 'Grid', m_four: 'Max Kalshi spread', m_seuils: 'Verdict thresholds', m_boot: 'Bootstrap draws', m_dev: 'Devig', m_book: 'Benchmark', m_direct: 'Live',
    m_regle: 'Verdict rule (written before the computation, in French)',
    m_txt: ['Kalshi: mid of the spread, active records only, spread at most the maximum below; player 1 probability = average of “wins” and 1 − “the other wins”.',
      'Benchmark: margin removed with Shin’s method, both prices taken at the same moment (last known value of each).',
      'Regular grid on round minutes, “last known” values (no look-ahead), before the scheduled start.',
      'Unit = the match: average gap per match, then average of matches; 95% interval by bootstrap BY MATCH (matches drawn with replacement). The naive per-moment interval is shown for comparison: it is too narrow.',
      'Signed gap two ways: player 1 side (10/12 study convention) and FAVOURITE side (favourite and band set by the average of both sources, favouring neither).',
      'Lead: correlation of moves on the grid, lags from −60 to +60 min, noise threshold = 95th percentile of the maximum obtained by pairing each series with another match of the same day.'],
    l_txt: (res) => [
      `Live data is noisy: the benchmark’s curves only have a point every ~${res} minutes or so; live, only moments when both sources moved recently are kept, and this part is described separately, never mixed with the main result (before the start).`,
      'Player 1 (home) is arbitrary: a favourite/underdog bias partly cancels out there. That is why the favourite-side gap is the headline figure.',
      'Fallback pairing (date shifted by a day, swapped names) may, rarely, match two different matches; ambiguous cases are dropped and the pairing rate is given.',
      'An average gap close to zero does not mean both prices are equal at every moment: look at the absolute gap and the share under 1 point.',
      'Kalshi records start on 20/08/2026: recent months weigh more than the first ones.',
      'This report describes the past. It gives no betting advice, points to no opportunity and promises no winnings.'],
    retour_site: '← Gamesetalgo.com', lien_vente: 'Share the public page',
  } };

// --------------------------------------------------------------------------------------------- styles communs
const STYLE = `@font-face{font-family:"Barlow";font-weight:400;font-display:swap;src:url(/polices/barlow-400.woff2) format("woff2")}
@font-face{font-family:"Barlow";font-weight:600;font-display:swap;src:url(/polices/barlow-600.woff2) format("woff2")}
@font-face{font-family:"Barlow Condensed";font-weight:700;font-display:swap;src:url(/polices/barlow-condensed-700.woff2) format("woff2")}
@font-face{font-family:"Bungee";font-weight:400;font-display:swap;src:url(/polices/bungee-400.woff2) format("woff2")}
:root{--bg:#0E0A24;--bg2:#160F38;--panel:#1B1342;--line:rgba(255,255,255,.12);--ink:#F4F1FF;--dim:#ABA3D6;--p1:#2EE6FF;--p2:#FF4FAE;--ball:#D4FF3A;--ok:#45F0A0;--ko:#FF6B86;color-scheme:dark}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:radial-gradient(900px 520px at 50% -160px,#2A1B6E 0%,transparent 70%),var(--bg);color:var(--ink);font:16px/1.5 "Barlow",system-ui,sans-serif}
main{max-width:760px;margin:0 auto;padding:14px 16px 64px}a{color:var(--p1)}
.haut{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:.9rem;margin-bottom:8px}.haut a{text-decoration:none}
.marque{font-family:"Bungee",system-ui,sans-serif;letter-spacing:1px;color:var(--ink)}.marque b{color:var(--ball);font-weight:400}
h1{font-family:"Barlow Condensed","Arial Narrow",sans-serif;font-weight:700;font-size:clamp(2rem,8vw,3.1rem);line-height:1.02;margin:18px 0 10px}
h1 em{font-style:normal;color:var(--ball)}h2{font-family:"Barlow Condensed","Arial Narrow",sans-serif;font-size:1.55rem;margin:30px 0 10px}
h3{font-size:1.05rem;margin:18px 0 6px}.sous{color:var(--dim);font-size:1.05rem;margin:0 0 18px}
.tuiles{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:18px 0}
.tuile{background:linear-gradient(180deg,var(--panel),var(--bg2));border:1px solid var(--line);border-radius:18px;padding:14px 12px;text-align:center}
.tuile b{display:block;font-family:"Bungee",system-ui,sans-serif;font-weight:400;font-size:clamp(1.25rem,5.6vw,2rem);color:var(--ball);line-height:1.1}
.tuile span{display:block;font-size:.86rem;color:var(--ink);margin-top:6px}.tuile small{display:block;color:var(--dim);font-size:.74rem;margin-top:2px}
@media (max-width:520px){.tuiles{grid-template-columns:1fr}.tuile{display:flex;align-items:baseline;gap:10px;text-align:left}.tuile b{min-width:5.2em}}
.carte{background:linear-gradient(180deg,var(--panel),var(--bg2));border:1px solid var(--line);border-radius:18px;padding:18px;margin:16px 0}
.liste{margin:0;padding:0;list-style:none}.liste li{padding:7px 0 7px 28px;position:relative;border-bottom:1px solid var(--line)}.liste li:last-child{border:0}
.liste li::before{content:"✓";position:absolute;left:4px;color:var(--ball);font-weight:700}
.prix{font-family:"Bungee",system-ui,sans-serif;font-size:2.6rem;color:var(--ink);margin:4px 0 0}.prix small{font-family:"Barlow",sans-serif;font-size:.9rem;color:var(--dim);display:block}
.btn{display:block;width:100%;text-align:center;font:600 1.05rem "Barlow",system-ui,sans-serif;padding:15px 18px;border-radius:999px;border:0;cursor:pointer;text-decoration:none;margin:10px 0 0}
.go{background:var(--p2);color:#fff}.sec{background:transparent;color:var(--ink);border:1px solid rgba(255,255,255,.3)}.btn[disabled]{opacity:.6;cursor:wait}
.case{display:flex;gap:10px;align-items:flex-start;margin:10px 0;font-size:.95rem;cursor:pointer}.case input{width:22px;height:22px;flex:0 0 auto;margin:2px 0 0;accent-color:var(--p2)}
.msg{margin:10px 0 0;padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.06)}.msg.ko{background:rgba(255,107,134,.15);color:#FFC2CE}.msg.ok{background:rgba(69,240,160,.13);color:#B9FFD9}
.petit{color:var(--dim);font-size:.82rem}.offert{border:1px dashed var(--ball);border-radius:14px;padding:12px 14px;margin:14px 0 0}
.tab{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:8px 0}table{border-collapse:collapse;width:100%;min-width:560px;font-size:.88rem}
th,td{padding:8px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}
th{color:var(--dim);font-weight:600;font-size:.78rem}tr.tous td{font-weight:700;color:var(--ball)}
.kv{display:grid;grid-template-columns:1fr auto;gap:2px 14px;margin:6px 0}.kv div{padding:6px 0;border-bottom:1px solid var(--line)}.kv div:nth-child(2n){text-align:right;font-weight:600}
.verdict{font-family:"Barlow Condensed","Arial Narrow",sans-serif;font-size:1.6rem;font-weight:700;color:var(--ball);margin:4px 0}
.badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.75rem;border:1px solid var(--line);color:var(--dim);margin-left:6px}
figure{margin:14px 0}figure img{width:100%;height:auto;border-radius:14px;display:block;background:#1b1b1b}
.som{columns:2;column-gap:20px;padding-left:18px}@media (max-width:520px){.som{columns:1}}
.bientot{opacity:.75;border-style:dashed}svg{width:100%;height:auto;display:block}
.barre{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.barre .btn{width:auto;display:inline-block;padding:10px 16px;margin:0;font-size:.95rem}
@page{margin:12mm}@media print{html,body{background:#fff!important;color:#111;font-size:11pt}:root{color-scheme:light;--ink:#111;--dim:#555;--line:#ccc;--ball:#111;--panel:#fff;--bg2:#fff}
.noprint,.haut,.barre{display:none!important}.carte,.tuile{border:1px solid #bbb;background:#fff;break-inside:avoid}main{max-width:none;padding:0}
a{color:#111;text-decoration:none}table{min-width:0;font-size:9pt}.tab{overflow:visible}tr,figure,.kv div{break-inside:avoid}h2{break-after:avoid}
figure img{background:#fff}svg rect.fond{fill:#fff}svg text{fill:#111}}`;

function entetes(robots) {
  return { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store', Vary: 'Cookie',
    'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'strict-origin-when-cross-origin', 'X-Frame-Options': 'DENY',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()', ...(robots ? { 'X-Robots-Tag': robots } : {}),
    'Content-Security-Policy': "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'" };
}
const enveloppe = (lang, titre, desc, corps, robots) => `<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${ESC(titre)}</title><meta name="description" content="${ESC(desc)}">${robots ? '' : `<link rel="canonical" href="https://gamesetalgo.com${PAGE_KALSHI}${lang === 'en' ? '?lang=en' : ''}">`}
<meta name="theme-color" content="#0E0A24"><link rel="icon" href="/icone-192.png"><style>${STYLE}</style></head><body><main>${corps}</main></body></html>`;

// --------------------------------------------------------------------------------------------- page de vente
const LIB_FORMULE = { fr: { semaine: '1 semaine', mois: '1 mois', offert: 'offert', trimestre: '3 mois', annee: '1 an' },
  en: { semaine: '1 week', mois: '1 month', offert: 'free', trimestre: '3 months', annee: '1 year' } };
export function pageVente({ lang = 'fr', rap = null, u = null, carte = false, paiement = null, maintenant = Date.now() }) {
  const t = T[lang], P = PRODUITS[PRODUIT_KALSHI], prix = lang === 'en' ? `€${P.prix.toFixed(2)}` : `${nb(P.prix, 2)} €`;
  const c = chiffresPublics(rap), q = lang === 'en' ? '?lang=en' : '';
  const suite = encodeURIComponent(PAGE_KALSHI + q);
  const site = lang === 'en' ? '/?lang=en' : '/';
  let achat = '';
  if (!c) achat = `<p class="msg">${ESC(t.en_cours_txt)}</p>`;
  else if (!u) achat = `<p class="petit">${ESC(t.cx_txt)}</p><a class="btn go" href="/?compte=connexion&amp;suite=${suite}${lang === 'en' ? '&amp;lang=en' : ''}">${ESC(t.cx)}</a><a class="btn sec" href="/?compte=inscription&amp;suite=${suite}${lang === 'en' ? '&amp;lang=en' : ''}">${ESC(t.ins)}</a>`;
  else if (!u.verifie) achat = `<p class="msg">${ESC(t.verif)}</p>`;
  else if (!carte) achat = `<p class="msg">${ESC(t.ferme)}</p>`;
  else {
    const f = (u.acces || {}).formule;
    const court = f && !FORMULES_LONGUES.includes(f) && abonne(u, maintenant) ? `<p class="msg">${ESC(t.plus_court(LIB_FORMULE[lang][f] || f))}</p>` : '';
    achat = `${court}<h3>${ESC(t.cases_t)}</h3>
<label class="case"><input type="checkbox" id="c1"><span>${ESC(TEXTES_ACHAT[lang][0])}</span></label>
<label class="case"><input type="checkbox" id="c2"><span>${ESC(TEXTES_ACHAT[lang][1])}</span></label>
<button type="button" class="btn go" id="acheter">${ESC(t.acheter(prix))}</button><p class="msg" id="am" role="status" aria-live="polite" hidden></p>
<p class="petit">${ESC(t.legal)} <a href="${site}#cgv">${ESC(t.cgv)}</a>.</p>
<script>(function(){var b=document.getElementById('acheter'),m=document.getElementById('am'),E=${JSON.stringify(t.erreurs)};
function dire(x,ko){m.hidden=false;m.textContent=x;m.className='msg'+(ko?' ko':'');}
b.addEventListener('click',function(){if(!document.getElementById('c1').checked||!document.getElementById('c2').checked){dire(${JSON.stringify(t.cases_manque)},true);return;}
b.disabled=true;dire(${JSON.stringify(t.envoi)});
fetch('/compte/api/achat',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({produit:${JSON.stringify(PRODUIT_KALSHI)},demande:true,renonce:true,lang:${JSON.stringify(lang)}})})
.then(function(r){return r.json();}).then(function(o){if(o&&o.ok&&o.url){location.href=o.url;return;}b.disabled=false;dire(E[o&&o.erreur]||${JSON.stringify(t.erreur)},true);if(o&&o.erreur==='deja_acces')setTimeout(function(){location.reload();},1500);})
.catch(function(){b.disabled=false;dire(${JSON.stringify(t.erreur)},true);});});})();</script>`;
  }
  const bandeau = paiement === 'ok' ? `<p class="msg ok" role="status">${ESC(t.paye_ok)}</p><script>setTimeout(function(){location.reload();},4000);</script>`
    : paiement === 'annule' ? `<p class="msg" role="status">${ESC(t.paye_annule)}</p>` : '';
  const tuiles = c ? `<div class="tuiles">
<div class="tuile"><b>${ent(c.n_matchs, lang)}</b><span>${ESC(t.k_matchs)}</span></div>
<div class="tuile"><b>${nb(c.ecart, 2, true, lang)}</b><div><span>${ESC(t.k_ecart)}</span><small>${ESC(t.k_ecart_s)}</small></div></div>
${c.part_moins_1pt != null ? `<div class="tuile"><b>${pc(c.part_moins_1pt, 0, lang)}</b><span>${ESC(t.k_part)}</span></div>` : ''}
</div>${c.arret ? `<p class="petit">⏸ ${ESC(t.arret(c.arret))}</p>` : c.date_etude ? `<p class="petit">${ESC(t.k_date(c.date_etude))}</p>` : ''}` : '';
  const corps = `<div class="haut"><a class="marque" href="${site}">GAME SET <b>ALGO</b></a><a href="${PAGE_KALSHI}${t.lang_href}">${ESC(t.lang_autre)}</a></div>
${bandeau}<h1>${ESC(t.titre_vente).replace('Kalshi', '<em>Kalshi</em>')}</h1>
<p class="sous">${ESC(c ? t.sous_vente(ent(c.n_matchs, lang)) : t.sous_vente_vide)}</p>${tuiles}
<div class="carte"><h2 style="margin-top:0">${ESC(t.sommaire_t)}</h2><ul class="liste">${t.sommaire.map((x) => `<li>${ESC(x)}</li>`).join('')}</ul></div>
<div class="carte" id="acheter-carte"><h2 style="margin-top:0">${ESC(t.prix_t)}</h2><p class="prix">${prix}<small>${ESC(t.unique)}</small></p>
<ul class="liste">${t.inclus.map((x) => `<li>${ESC(x)}</li>`).join('')}</ul>
<div class="offert">⭐ ${ESC(t.offert)} <a href="${site}#plus">${ESC(t.voir_plus)}</a></div>${achat}</div>
<p class="petit">${ESC(t.pas_conseil)} <a href="${site}">${ESC(t.retour)}</a></p>`;
  const desc = c ? t.sous_vente(ent(c.n_matchs, lang)) : t.sous_vente_vide;
  return enveloppe(lang, `${t.titre_vente} · Game Set Algo`, desc, corps, null);
}

// --------------------------------------------------------------------------------------------- rapport complet
function tableauGroupes(obj, lang, lib = (k) => k, verdicts = null) {
  const t = T[lang], cles = Object.keys(obj || {}).filter((k) => obj[k] && obj[k].n_matchs);
  if (!cles.length) return `<p class="petit">—</p>`;
  const ligne = (k, s, cls = '') => `<tr${cls ? ` class="${cls}"` : ''}><td>${ESC(lib(k))}${verdicts && verdicts[k] ? `<span class="badge">${ESC(t.verdicts[verdicts[k]] || verdicts[k])}</span>` : ''}</td>
<td>${ent(s.n_matchs, lang)}</td><td>${ent(s.n_instants, lang)}</td><td>${nb((s.fav || {}).moyen, 2, true, lang)}</td><td>${ic((s.fav || {}).ic_bootstrap_match, lang)}</td>
<td>${nb((s.home || {}).moyen, 2, true, lang)}</td><td>${nb((s.absolu || {}).moyen, 2, false, lang)}</td><td>${pc(s.part_instants_moins_1pt, 0, lang)}</td></tr>`;
  return `<div class="tab"><table><thead><tr><th>${ESC(t.c_groupe)}</th><th>${ESC(t.c_matchs)}</th><th>${ESC(t.c_inst)}</th><th>${ESC(t.c_fav)}</th><th>${ESC(t.c_ic)}</th><th>${ESC(t.c_home)}</th><th>${ESC(t.c_abs)}</th><th>${ESC(t.c_moins1)}</th></tr></thead>
<tbody>${cles.map((k) => ligne(k, obj[k])).join('')}</tbody></table></div>`;
}
function chiffresCles(g, lang) {
  const t = T[lang], f = g.fav || {}, h = g.home || {}, a = g.absolu || {};
  const kv = [[t.g_n, ent(g.n_matchs, lang)], [t.g_inst, ent(g.n_instants, lang)],
    [t.g_fav, `${nb(f.moyen, 2, true, lang)} ${t.pt}`], [t.g_ic_b, ic(f.ic_bootstrap_match, lang)], [t.g_ic_n, ic(f.ic_normal_match, lang)], [t.g_ic_i, ic(f.ic_naif_instants, lang)],
    [t.g_fav_med, `${nb(f.median, 2, true, lang)} ${t.pt}`], [t.g_home, `${nb(h.moyen, 2, true, lang)} ${t.pt} ${ic(h.ic_bootstrap_match, lang)}`],
    [t.g_abs, `${nb(a.moyen, 2, false, lang)} ${t.pt} ${ic(a.ic_bootstrap_match, lang)}`], [t.g_abs_med, `${nb(a.median, 2, false, lang)} ${t.pt}`],
    [t.g_p1, pc(g.part_instants_moins_1pt, 1, lang)], [t.g_p1m, pc(g.part_moins_1pt_moyenne_par_match, 1, lang)]];
  return `<div class="kv">${kv.map(([k, v]) => `<div>${ESC(k)}</div><div>${ESC(v)}</div>`).join('')}</div>`;
}
// Profil de corrélation par décalage, en SVG (aucun script) ; ligne du seuil du bruit
function svgProfil(ll, a, b, lang) {
  const pr = Object.entries((ll && ll.profil) || {}).map(([k, v]) => [Number(k), Number(v)]).filter(([k, v]) => Number.isFinite(k) && Number.isFinite(v)).sort((x, y) => x[0] - y[0]);
  if (pr.length < 3) return '';
  const W = 640, H = 220, g = 34, d = 14, m = Number(ll.max_lag_min) || Math.max(...pr.map(([k]) => Math.abs(k))) || 60;
  const vals = pr.map(([, v]) => v).concat(typeof ll.seuil_bruit_95 === 'number' ? [ll.seuil_bruit_95] : []);
  const hi = Math.max(0.05, ...vals), lo = Math.min(0, ...vals), X = (k) => g + ((k + m) / (2 * m)) * (W - g - d), Y = (v) => 16 + (1 - (v - lo) / (hi - lo)) * (H - 50);
  const bw = Math.max(1.5, ((W - g - d) / pr.length) * 0.7);
  const best = ll.lag_optimal_min;
  const barres = pr.map(([k, v]) => `<rect x="${(X(k) - bw / 2).toFixed(1)}" y="${Math.min(Y(v), Y(0)).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.abs(Y(v) - Y(0)).toFixed(1)}" fill="${k === best ? '#D4FF3A' : '#2EE6FF'}"/>`).join('');
  const seuil = typeof ll.seuil_bruit_95 === 'number' ? `<line x1="${g}" x2="${W - d}" y1="${Y(ll.seuil_bruit_95).toFixed(1)}" y2="${Y(ll.seuil_bruit_95).toFixed(1)}" stroke="#FF4FAE" stroke-dasharray="6 4" stroke-width="2"/>` : '';
  const ticks = [-m, -m / 2, 0, m / 2, m].map((k) => `<text x="${X(k).toFixed(1)}" y="${H - 18}" fill="#ABA3D6" font-size="12" text-anchor="middle">${nb(k, 0, true, lang).replace('±', '')}</text>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${ESC(T[lang].ll_lire(a, b))}"><rect class="fond" width="${W}" height="${H}" fill="#140E33" rx="12"/>
<line x1="${g}" x2="${W - d}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="#ABA3D6" stroke-width="1"/><line x1="${X(0).toFixed(1)}" x2="${X(0).toFixed(1)}" y1="12" y2="${H - 32}" stroke="#ABA3D6" stroke-width="1" stroke-dasharray="2 3"/>
${barres}${seuil}${ticks}<text x="${g}" y="${H - 4}" fill="#ABA3D6" font-size="12">← ${ESC(a)}</text><text x="${W - d}" y="${H - 4}" fill="#ABA3D6" font-size="12" text-anchor="end">${ESC(b)} →</text>
<text x="${X(0).toFixed(1)}" y="${H - 4}" fill="#ABA3D6" font-size="12" text-anchor="middle">min</text></svg>`;
}
function blocAvance(rap, a, b, lang) {
  const t = T[lang], L = rap.lead_lag || {};
  const une = (ll) => {
    if (!ll || ll.lag_optimal_min == null) return `<p class="petit">${ESC((ll && ll.raison) || t.ll_absent)}</p>`;
    return `<div class="kv"><div>${ESC(t.ll_paires)}</div><div>${ent(ll.n_paires, lang)}</div><div>${ESC(t.ll_lag)}</div><div>${nb(ll.lag_optimal_min, 0, true, lang)} min</div>
<div>${ESC(t.ll_corr)}</div><div>${nb(ll.correlation_max, 3, true, lang)}</div><div>${ESC(t.ll_seuil)}</div><div>${nb(ll.seuil_bruit_95, 3, true, lang)}</div>
<div>${ESC(t.ll_concl)}</div><div>${ESC(ll.concluant ? t.ll_oui : t.ll_non)}</div></div>${svgProfil(ll, a, b, lang)}`;
  };
  const gp = L.grille_principale, g1 = L.grille_1_min;
  return `${rap.phrase_avance ? `<p lang="fr"><b>${ESC(rap.phrase_avance)}</b></p>` : ''}<p class="petit">${ESC(t.ll_lire(a, b))}</p>
<h3>${ESC(t.ll_grille(gp && gp.grille_min != null ? nb(gp.grille_min, 0, false, lang) : '5'))}</h3>${une(gp)}
<h3>${ESC(t.ll_grille('1'))}</h3>${une(g1)}`;
}
function blocAppariement(rap, lang) {
  const t = T[lang], a = rap.appariement || {}, d = rap.donnees || {}, r = rap.resolution || {}, m = a.modes || {};
  const circ = Object.keys(a.matchs_kalshi_par_circuit || {}).map((c) => `${c} ${ent((a.matchs_kalshi_par_circuit || {})[c], lang)} → ${ent((a.apparies_par_circuit || {})[c] || 0, lang)}`).join(' · ');
  const kv = [[t.a_mk, ent(a.matchs_kalshi, lang)], [t.a_app, ent(a.apparies, lang)], [t.a_taux, pc(a.taux, 1, lang)],
    [t.a_modes, `${ent(m.exact || 0, lang)} / ${ent(m.date || 0, lang)} / ${ent(m.inverse || 0, lang)}`], [t.a_amb, ent(a.ambigus, lang)],
    [t.a_comp, ent(a.comparables_avant, lang)], [t.a_dir, ent(a.comparables_direct, lang)], [t.a_sans, ent(a.apparies_sans_instant_avant, lang)],
    [t.a_couv, pc(a.part_des_courbes_couvertes_par_kalshi, 1, lang)], [t.a_part, ent(d.partitions_kalshi, lang)],
    [t.a_ticks, `${ent(d.ticks_lus, lang)} / ${ent(d.ticks_valides, lang)}`], [t.a_per, `${d.premier_jour_kalshi || '—'} → ${d.dernier_jour_kalshi || '—'}`],
    [t.a_res, `${nb(r.ecart_median_courbe_min, 1, false, lang)} / ${nb(r.ecart_median_kalshi_min, 1, false, lang)} min`]];
  return `<div class="kv">${kv.map(([k, v]) => `<div>${ESC(k)}</div><div>${ESC(v)}</div>`).join('')}</div>${circ ? `<p class="petit">${ESC(t.a_circ)} : ${ESC(circ)}</p>` : ''}`;
}
function blocMethode(rap, lang) {
  const t = T[lang], p = rap.parametres || {};
  const kv = [[t.m_grille, p.grille_min != null ? `${nb(p.grille_min, 0, false, lang)} min` : '—'], [t.m_four, p.fourchette_max_pts != null ? `${nb(p.fourchette_max_pts, 0, false, lang)} ${t.pt}` : '—'],
    [t.m_seuils, `${nb(p.seuil_meme_prix_pts, 1, false, lang)} / ${nb(p.seuil_ecart_absolu_pts, 1, false, lang)} ${t.pt} · n ≥ ${ent(p.n_min_matchs, lang)}`],
    [t.m_boot, ent(p.n_bootstrap, lang)], [t.m_dev, String(p.devigage || 'Shin').replace(/\s*\(.*\)$/, '')], [t.m_book, String(p.book || 'Pinnacle')],
    [t.m_direct, p.fraicheur_direct_min != null ? `≤ ${nb(p.fraicheur_direct_min, 0, false, lang)} min · ≤ ${nb(p.direct_max_h, 0, false, lang)} h` : '—']];
  return `<ul>${t.m_txt.map((x) => `<li>${ESC(x)}</li>`).join('')}</ul><div class="kv">${kv.map(([k, v]) => `<div>${ESC(k)}</div><div>${ESC(v)}</div>`).join('')}</div>
${rap.regle_titre ? `<h3>${ESC(t.m_regle)}</h3><p lang="fr" class="petit">${ESC(rap.regle_titre)}</p>` : ''}`;
}
function texteSource(s) {
  if (typeof s === 'string') return s.slice(0, 300);
  if (s && typeof s === 'object') return Object.entries(s).slice(0, 8).map(([k, v]) => `${k} : ${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' · ').slice(0, 300);
  return '';
}
// Une comparaison complète (même schéma pour les trois rapports) ; préfixe d'ancres pour le sommaire
function corpsRapport(rap, R, lang, images = []) {
  const t = T[lang], a = R.a, b = R.b, id = R.id, g = rap.global || {};
  const v = rap.verdict || {};
  const lib = { tranche: (k) => k, circuit: (k) => k, phase: (k) => t.phase[k] || k, horizon: (k) => k, mois: (k) => libMois(k, lang) };
  const sec = (ancre, titre, html) => `<section id="${id}-${ancre}"><h2>${ESC(titre)}</h2>${html}</section>`;
  const res = (rap.resolution || {}).ecart_median_courbe_min;
  return [
    sec('verdict', t.verdict, `<p class="verdict" lang="fr">${ESC(v.titre || '—')}</p>${v.phrase ? `<p lang="fr">${ESC(v.phrase)}</p>` : ''}<p class="petit">${ESC(t.lecture(a, b))}</p>`),
    g.n_matchs ? sec('cles', t.cles, chiffresCles(g, lang)) : '',
    images.length ? sec('images', t.images, images.map((n) => `<figure><img src="${IMG_KALSHI}${n}" alt="${ESC(`${a} vs ${b} — ${n.replace(/\.png$/, '').replace(/_/g, ' ')}`)}" loading="lazy"></figure>`).join('')) : '',
    sec('tranches', t.tranches, tableauGroupes(rap.par_tranche, lang, lib.tranche)),
    sec('circuits', t.circuits, tableauGroupes(rap.par_circuit, lang, lib.circuit, rap.verdicts_par_circuit)),
    sec('phases', t.phases, tableauGroupes(rap.par_phase, lang, lib.phase)),
    sec('horizons', t.horizons, tableauGroupes(rap.par_horizon, lang, lib.horizon)),
    sec('mois', t.mois, tableauGroupes(rap.par_mois, lang, lib.mois)),
    sec('avance', t.avance, blocAvance(rap, a, b, lang)),
    sec('appariement', t.appariement, blocAppariement(rap, lang)),
    sec('methode', t.methode, blocMethode(rap, lang)),
    sec('limites', t.limites, `<ul>${t.l_txt(typeof res === 'number' && res > 0 ? nb(res, 0, false, lang) : '6').map((x) => `<li>${ESC(x)}</li>`).join('')}</ul>`)].join('\n');
}
export function pageRapport({ lang = 'fr', rapports = {}, images = [], acces = 'achat' }) {
  const t = T[lang], P = RAPPORTS_KALSHI[0], rap = rapports[P.id];
  const haut = `<div class="haut"><a class="marque" href="${lang === 'en' ? '/?lang=en' : '/'}">GAME SET <b>ALGO</b></a><a href="${PAGE_KALSHI}${t.lang_href}">${ESC(t.lang_autre)}</a></div>`;
  if (!rap || !rap.global) {
    return enveloppe(lang, `${t.titre_rapport} · Game Set Algo`, t.en_cours_txt, `${haut}<h1>${ESC(t.titre_rapport)}</h1>
<div class="carte"><h2 style="margin-top:0">${ESC(t.en_cours)}</h2><p>${ESC(t.en_cours_txt)}</p></div><p class="petit">${ESC(t.acces_par[acces] || '')}</p>`, 'noindex, nofollow');
  }
  const ancres = [['verdict', t.verdict], ['cles', t.cles], ['images', t.images], ['tranches', t.tranches], ['circuits', t.circuits], ['phases', t.phases],
    ['horizons', t.horizons], ['mois', t.mois], ['avance', t.avance], ['appariement', t.appariement], ['methode', t.methode], ['limites', t.limites]]
    .filter(([k]) => k !== 'images' || images.length);
  const autres = RAPPORTS_KALSHI.slice(1).map((R) => {
    const r = rapports[R.id];
    if (!r || !r.global || !r.global.n_matchs) return `<section id="${R.id}" class="carte bientot"><h2 style="margin-top:0">${ESC(`${R.a} ↔ ${R.b}`)} <span class="badge">${ESC(t.bientot)}</span></h2><p>${ESC(t.bientot_txt(R.a, R.b))}</p></section>`;
    const ld = ligneDate(r, lang);                       // 1103 : « Données arrêtées au … » si la collecte s'est arrêtée
    return `<section id="${R.id}" class="carte"><h2 style="margin-top:0">${ESC(`${R.a} ↔ ${R.b}`)}</h2>${ld ? `<p class="petit${dateArret(r) ? ' arret' : ''}">${ESC(ld)}</p>` : ''}${corpsRapport(r, R, lang, [])}</section>`;
  }).join('\n');
  const src = texteSource(rap.source);
  const corps = `${haut}<h1>${ESC(t.titre_rapport)}</h1>
<p class="sous">${ESC(ligneDate(rap, lang) || `${t.date} —`)}${rap.genere_le ? ` · ${ESC(t.genere)} ${ESC(String(rap.genere_le).slice(0, 16).replace('T', ' '))} UTC` : ''}<span class="badge">${ESC(t.acces_par[acces] || '')}</span></p>
${src ? `<p class="petit">${ESC(t.source)} : ${ESC(src)}</p>` : ''}
<div class="barre noprint"><button type="button" class="btn go" onclick="window.print()">⬇ ${ESC(t.pdf)}</button><a class="btn sec" href="#sommaire">${ESC(t.sommaire_r)}</a></div>
<nav class="carte noprint" id="sommaire" aria-label="${ESC(t.sommaire_r)}"><b>${ESC(t.sommaire_r)}</b><ol class="som">${ancres.map(([k, l]) => `<li><a href="#${P.id}-${k}">${ESC(l)}</a></li>`).join('')}${RAPPORTS_KALSHI.slice(1).map((R) => `<li><a href="#${R.id}">${ESC(`${R.a} ↔ ${R.b}`)}</a></li>`).join('')}</ol></nav>
${corpsRapport(rap, P, lang, images)}
<h2>${ESC(t.autres)}</h2>${autres}
<p class="petit">${ESC(t.pas_conseil)} <a class="noprint" href="${lang === 'en' ? '/?lang=en' : '/'}">${ESC(t.retour_site)}</a></p>`;
  return enveloppe(lang, `${t.titre_rapport} · Game Set Algo`, t.titre_rapport, corps, 'noindex, nofollow');
}

// --------------------------------------------------------------------------------------------- routes
// GET /etudes/kalshi[?lang=en][&paiement=ok|annule] et GET /etudes/kalshi/img/<nom>.png. cleLab : la clé privée du
// Lab (adresse technique) ouvre aussi le rapport.
export async function routeEtude(req, env, url, cleLab = false) {
  const p = url.pathname;
  if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405, headers: entetes('noindex') });
  const u = env && env.COFFRE && env.CLE_PRIVEE ? await utilisateur(req, env) : null;
  const acc = cleLab ? { ok: true, raison: 'lab' } : accesEtude(u);
  if (p.startsWith(IMG_KALSHI)) {
    const h = { 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', 'X-Robots-Tag': 'noindex', Vary: 'Cookie' };
    const nom = p.slice(IMG_KALSHI.length);
    if (!acc.ok) return new Response('Accès réservé.', { status: 403, headers: { ...h, 'Content-Type': 'text/plain; charset=utf-8' } });
    if (!Object.prototype.hasOwnProperty.call(IMAGES_KALSHI, nom) || !env.COFFRE) return new Response('Introuvable.', { status: 404, headers: { ...h, 'Content-Type': 'text/plain; charset=utf-8' } });
    const o = await env.COFFRE.get(IMAGES_KALSHI[nom]);
    if (!o) return new Response('Introuvable.', { status: 404, headers: { ...h, 'Content-Type': 'text/plain; charset=utf-8' } });
    return new Response(req.method === 'HEAD' ? null : o.body, { headers: { ...h, 'Content-Type': 'image/png' } });
  }
  if (p !== PAGE_KALSHI && p !== PAGE_KALSHI + '/') return new Response('Introuvable.', { status: 404, headers: entetes('noindex') });
  const lang = url.searchParams.get('lang') === 'en' ? 'en' : 'fr';
  const rapports = {};
  if (env && env.COFFRE) {
    const L = acc.ok ? RAPPORTS_KALSHI : RAPPORTS_KALSHI.slice(0, 1);       // sans accès : le principal seul (3 chiffres publics)
    for (const R of L) rapports[R.id] = await lireJson(env, R.cle);
  }
  if (!acc.ok) {
    const carte = !!(env && /^(sk|rk)_(test|live)_/.test(String(env.STRIPE_SECRET_KEY || '')) && String(env.STRIPE_WEBHOOK_SECRET || '').startsWith('whsec_'));
    const pa = url.searchParams.get('paiement');
    return new Response(req.method === 'HEAD' ? null : pageVente({ lang, rap: rapports.kalshi_pinnacle, u, carte, paiement: pa === 'ok' || pa === 'annule' ? pa : null }),
      { headers: entetes(null) });
  }
  const images = [];
  if (env && env.COFFRE) for (const n of Object.keys(IMAGES_KALSHI)) if (await existe(env, IMAGES_KALSHI[n])) images.push(n);
  return new Response(req.method === 'HEAD' ? null : pageRapport({ lang, rapports, images, acces: acc.raison }), { headers: entetes('noindex, nofollow') });
}

// --------------------------------------------------------------------------------------------- administration
// Carte « Étude Kalshi » de /compte/admin : ventes (marqueurs paiements/stripe/ du produit), adresses MASQUÉES, et l'état
// du rapport au coffre (date, nombre de matchs).
export async function ventesEtude(env, produit = PRODUIT_KALSHI) {
  const L = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'paiements/stripe/', cursor });
    for (const o of l.objects || []) { const x = await lireJson(env, o.key); if (x && x.produit === produit) L.push(x); }
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor);
  L.sort((a, b) => String(b.le).localeCompare(String(a.le)));
  const ventes = [];
  for (const x of L.slice(0, 100)) {
    const u = x.compte && /^[0-9a-f]{16,128}$/.test(String(x.compte)) ? await lire(env, x.compte) : null;
    ventes.push({ le: x.le, email: u ? masquer(u.email) : null, montant: x.montant ?? null, numero: x.numero || null, ok: !!x.ok,
      erreur: x.erreur || null, test: !!x.test, deja: !!x.deja });
  }
  const reels = L.filter((x) => x.ok && !x.test && !x.deja), tests = L.filter((x) => x.ok && x.test);
  const rap = await lireJson(env, RAPPORTS_KALSHI[0].cle), c = chiffresPublics(rap);
  return { produit, prix: PRODUITS[produit].prix, n: reels.length, montant: Math.round(reels.reduce((a, x) => a + (Number(x.montant) || 0), 0) * 100) / 100,
    n_test: tests.length, ventes, rapport: c ? { date_etude: c.date_etude, n_matchs: c.n_matchs } : null };
}
export const repVentesEtude = async (env) => rep({ ok: true, ...(await ventesEtude(env)) });
