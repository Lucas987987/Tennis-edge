# -*- coding: utf-8 -*-
"""1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis en paiement unique à 19,99 € ») —
liens depuis l'espace Plus et « Mon compte », retour après connexion, article des conditions de vente (achats à l'unité,
sans rétractation), test du worker dans le déploiement, aucune donnée du rapport dans le dépôt public. Lecture seule."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lire(p):
    with open(os.path.join(R, p), encoding='utf-8') as f:
        return f.read()


PAGE = lire('algo/index.html')


def _seg(debut, fin):
    i = PAGE.index(debut)
    return PAGE[i:PAGE.index(fin, i)]


def test_liens_plus_et_compte():
    assert '<a class="lien-etude" href="/etudes/kalshi" data-t="etude_plus">' in PAGE
    for cle in ('etude_plus', 'etude_compte'):
        assert PAGE.count(cle + ':') == 2, cle                       # français et anglais
    assert "href=\"/etudes/kalshi${L === 'en' ? '?lang=en' : ''}\">${esc(t('etude_compte'))}</a>" in PAGE
    assert "document.querySelectorAll('.lien-etude').forEach(a => { a.href = '/etudes/kalshi?lang=en'; });" in PAGE
    # règles du site public sur les deux textes
    for lig in re.findall(r"etude_(?:plus|compte):'[^']*'", PAGE):
        for mot in ('marché', 'Pinnacle', 'cote', 'value', 'market', 'odds'):
            assert mot.lower() not in lig.lower(), (mot, lig)


def test_retour_apres_connexion_vers_une_page_etude_seulement():
    seg = _seg('function retenirSuite', 'function allerSuite')
    assert 'SUITE_OK.test(s)' in seg and 'localStorage' in seg
    assert r"const SUITE_OK = /^\/etudes\/[a-z0-9-]+(\?lang=(fr|en))?$/;" in PAGE
    seg2 = _seg('function allerSuite', '// 23/11/2026 (paquet 382)')
    assert '864e5' in seg2 and 'location.replace(x.p)' in seg2 and 'removeItem' in seg2
    assert ("if (COMPTE && COMPTE.verifie && !Q.get('verifier') && !Q.get('reinit') && !Q.get('paiement') && allerSuite()) return;"
            in PAGE)
    assert PAGE.count('href="methode.html"') == 2 and 'capture' not in PAGE


def test_conditions_de_vente_achats_a_l_unite():
    seg = _seg('function texteCgv', 'function ouvrirLegal')
    assert "const CGV_VERSION = '21/12/2026 (2)'" in PAGE             # 1107 : + article 5 bis (avant : 21/12/2026, 1103 : article 13 complété ; 20/12/2026)
    assert "<h3>13. Achats à l'unité (études)</h3>" in seg and '<h3>13. One-off purchases (studies)</h3>' in seg
    assert '<h3>14. Droit applicable</h3>' in seg and '<h3>14. Governing law</h3>' in seg
    assert seg.count('L221-28 13°') == 2
    assert 'ne donnent donc pas droit à rétractation' in seg and 'carry no right of withdrawal' in seg
    assert "Il n'ouvre ni ne prolonge l'accès Plus" in seg
    assert 'neither opens nor extends Plus access' in seg
    for mot in ('marché', 'cote', 'Pinnacle', 'market', 'odds', 'value'):
        assert mot not in seg, mot


def test_worker_routes_et_deploiement():
    w = lire('workers/algo/worker.js')
    assert "import { routeEtude, PAGE_KALSHI } from './etudes.js';" in w
    assert 'return routeEtude(req, env, url, !officiel && await autorise(req, env));' in w
    c = lire('workers/algo/comptes.js')
    assert "if (p === 'achat') return creerAchat(req, env, b);" in c
    assert "if (p === '/compte/admin/api/etudes' && req.method === 'GET') return repVentesEtude(env);" in c
    v = lire('workers/algo/ventes.js')
    assert "etude_kalshi: Object.freeze({ prix: 19.99, designation: 'Étude Kalshi vs Pinnacle — rapport complet'" in v
    assert "mention_tva: String(v.mention_tva || 'TVA non applicable, art. 293 B du CGI')" in v
    s = lire('workers/algo/stripe.js')
    assert "if (m.produit) return webhookAchat(env, req, s, m, u, marque, ok);" in s
    d = lire('.github/workflows/deploy_algo.yml')
    assert 'workers/algo/test_etude_payante_1100.mjs' in re.search(r'node --test ([^#\n]+)', d).group(1)


def test_aucune_donnee_du_rapport_dans_le_depot():
    interdits = {'kalshi_pinnacle_complete.json', 'polymarket_pinnacle_complete.json', 'polymarket_kalshi_complete.json',
                 'kalshi_pinnacle_tennis.png', 'kalshi_pinnacle_circuits.png'}
    for racine, dossiers, fichiers in os.walk(R):
        dossiers[:] = [d for d in dossiers if d not in ('.git', 'node_modules', '__pycache__')]
        assert not (interdits & set(fichiers)), (racine, interdits & set(fichiers))
    e = lire('workers/algo/etudes.js')
    assert 'text/csv' not in e and '.csv' not in e.lower() and 'Content-Disposition' not in e   # jamais d'export (règle de Lucas)
    assert "prive/etudes/kalshi_pinnacle_complete.json" in e
