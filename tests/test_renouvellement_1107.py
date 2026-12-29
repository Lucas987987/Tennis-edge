# -*- coding: utf-8 -*-
"""1107 (21/12/2026, Lucas : « le renouvellement automatique des abonnements Plus (prélèvement automatique), par Stripe ») —
la page (case décochée par défaut, « Résilier mon abonnement » dans « Mon compte »), les conditions de vente (article 5 bis,
FR et EN, version alignée sur le serveur), les routes du worker, le déploiement, aucune clé dans le dépôt. Lecture seule."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lire(*p):
    with open(os.path.join(R, *p), encoding='utf-8') as f:
        return f.read()


PAGE = lire('algo', 'index.html')
RN = lire('workers', 'algo', 'renouvellement.js')


def _seg(debut, fin):
    i = PAGE.index(debut)
    return PAGE[i:PAGE.index(fin, i)]


def test_version_des_conditions_alignee_sur_le_serveur():
    v = re.search(r"export const CGV_VERSION_SERVEUR = '([^']+)'", RN).group(1)
    assert "const CGV_VERSION = '%s'" % v in PAGE
    assert v == '21/12/2026 (2)'


def test_conditions_article_5_bis_fr_en():
    cgv = _seg('function texteCgv', 'function ouvrirLegal')
    for t in ('5 bis. Renouvellement automatique (option)', '5 bis. Automatic renewal (option)',
              'sans renouvellement automatique',                          # le paiement unique reste la règle (test 405)
              '« Renouveler automatiquement (résiliable à tout moment en 3 clics) », décochée par défaut',
              '45 jours avant', '31 jours avant', 'art. L215-1)', 'art. L215-1-1)', '45 days before', '31 days before',
              'la période en cours n\'est pas remboursée', 'the current period is not refunded',
              'Un e-mail en accuse réception et indique la date de prise d\'effet', 'An email acknowledges receipt',
              '3 jours au plus', '3 days at most', 'vaut pour ce paiement et pour chaque renouvellement',
              'Sauf si le client choisit le renouvellement automatique (article 5 bis)'):
        assert t in cgv, t
    assert cgv.count('L221-28') >= 4                                       # renonciation inchangée (articles 6 et 13)
    for mot in ('marché', 'cote', 'Pinnacle', 'market', 'odds', 'value'):
        assert mot not in cgv, mot


def test_case_decochee_et_parcours_sans_case_inchange():
    seg = _seg('function caseAuto', 'function blocAbonnement')
    assert 'id="ab-auto"' in seg and 'checked' not in seg
    assert "COMPTE.renouvellement.actif" in seg
    pay = _seg('function payerCarte', '// retour de la page de paiement')
    assert "apiCompte('carte', auto ? { formule: f, renouveler: true } : { formule: f })" in pay
    ab = _seg('function blocAbonnement', '// 29/11/2026 (paquet 554')
    assert ab.count('${caseAuto()}') == 2                                 # choix de la durée + demande en cours
    for cle in ('ab_auto', 'ab_auto_det', 'ab_auto_deja', 'cp_renouv', 'cp_renouv_echec', 'cp_renouv_resilie', 'cp_resilier',
                'cp_carte_maj', 'cp_reactiver', 'cp_reactive'):
        assert PAGE.count('  ' + cle + ':') + PAGE.count(' ' + cle + ':') >= 2, cle
    assert PAGE.count("ab_auto:'Renouveler automatiquement (résiliable à tout moment en 3 clics)'") == 1
    assert PAGE.count("ab_auto:'Renew automatically (cancel any time in 3 clicks)'") == 1


def test_mon_compte_bouton_resilier_et_retour_apres_connexion():
    seg = _seg('function blocMonAbonnement', '// 26/11/2026 (paquet 483')
    assert 'href="/compte/resilier${q}"' in seg and "t('cp_resilier')" in seg
    assert 'href="/compte/carte${q}"' in seg and 'data-renouv="reactiver"' in seg
    assert "apiCompte('reactiver', {})" in PAGE
    assert r"const SUITE_RESIL = /^\/compte\/resilier(\?lang=(fr|en))?$/;" in PAGE
    assert 'SUITE_RESIL.test(s)' in PAGE and 'SUITE_RESIL.test(x.p)' in PAGE
    # lien direct en pied de page (toutes les pages du site) : la résiliation reste facile à trouver, même déconnecté
    assert '<a href="/compte/resilier" data-t="lg_resilier" id="lien-resilier">Résilier un abonnement</a>' in PAGE
    assert PAGE.count('lg_resilier:') == 2


def test_confidentialite_carte_gardee_par_stripe():
    assert "Stripe conserve sa carte pour les prélèvements suivants jusqu'à la fin de l'abonnement" in PAGE
    assert 'Stripe keeps the card for the following payments until the subscription ends' in PAGE


def test_worker_routes_cron_et_deploiement():
    w = lire('workers', 'algo', 'worker.js')
    assert "if (url.pathname === '/compte/resilier' || url.pathname === '/compte/carte') return pageRenouvellement(req, env, url);" in w
    assert 'quotidienRenouvellement(env).catch(() => null)' in w
    s = lire('workers', 'algo', 'stripe.js')
    assert 'if (b.renouveler === true && !pass) return creerAbonnementAuto(env, u, formule, d, lang);' in s   # 1157 : jamais pour le pass Open
    assert 'if (estEvenementAbonnement(type, s)) return webhookAbonnement(env, req, evt, ok);' in s
    c = lire('workers', 'algo', 'comptes.js')
    assert "if (p === 'reactiver') return reactiverRenouvellement(req, env);" in c
    assert 'export const GRACE_ECHEC_J = 3;' in c and 'arreterSiSuppression(env, u)' in c
    d = lire('.github', 'workflows', 'deploy_algo.yml')
    assert 'workers/algo/test_renouvellement_1107.mjs' in re.search(r'node --test ([^#\n]+)', d).group(1)


def test_reglages_et_aucun_secret():
    assert "export const RAPPEL_J = Object.freeze({ annee: 45, trimestre: 31, mois: 3 });" in RN
    assert 'export const RAPPEL_MOIS_ACTIF = false;' in RN
    assert "export const MOYENS_RENOUVELLEMENT = Object.freeze({ card: true, sepa_debit: false });" in RN
    assert "export const RENOUVELABLES = Object.freeze(['mois', 'trimestre', 'annee']);" in RN
    for p in (('workers', 'algo', 'renouvellement.js'), ('workers', 'algo', 'test_renouvellement_1107.mjs')):
        t = lire(*p)
        assert not re.search(r'\b(sk|rk)_(live|test)_[A-Za-z0-9]{8,}|whsec_[A-Za-z0-9]{8,}', t), p
        assert 'console.log' not in t, p                                   # jamais d'adresse dans un journal
