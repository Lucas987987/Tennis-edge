"""554 : paiement par carte (Stripe Checkout) — aucune clé dans le dépôt, bouton seulement si le serveur l'ouvre,
redirection vers la seule page de paiement de Stripe, CGV et confidentialité à jour, secrets posés par le déploiement."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_aucune_cle_stripe_dans_le_depot():
    for p in ('workers/algo/stripe.js', 'workers/algo/comptes.js', 'workers/algo/worker.js', 'workers/algo/wrangler.toml',
              'algo/index.html', '.github/workflows/deploy_algo.yml'):
        assert not re.search(r'\b(sk|rk)_(live|test)_[A-Za-z0-9]{8,}|whsec_[A-Za-z0-9]{8,}', lire(p)), p


def test_page_et_conditions():
    s = lire('algo/index.html')
    assert "CARTE = o.carte || null;" in s and "if (action === 'carte') return payerCarte(bouton);" in s
    assert "/^https:\\/\\/checkout\\.stripe\\.com\\//.test(String(o.url))" in s
    assert "if (Q.get('paiement')) retourPaiement();" in s
    assert "const CGV_VERSION = '21/12/2026 (2)'" in s               # 1107 : + article 5 bis, renouvellement automatique ; 1103 : mises à jour sans garantie de durée (1100 : 20/12/2026, achats à l'unité ; avant : 01/12/2026 ; 608 : promos fondateurs)
    assert 'page sécurisée de Stripe (Stripe Payments Europe)' in s and "Stripe's secure page (Stripe Payments Europe)" in s
    assert 'le site ne voit ni ne garde aucun numéro de carte' in s


def test_deploiement_et_routes():
    d = lire('.github/workflows/deploy_algo.yml')
    assert 'wrangler@4 secret put STRIPE_SECRET_KEY' in d and 'wrangler@4 secret put STRIPE_WEBHOOK_SECRET' in d
    assert "if (url.pathname === '/stripe/webhook' && req.method === 'POST') return webhookStripe(req, env);" in lire('workers/algo/worker.js')
    assert "if (p === 'carte') return creerPaiement(req, env, b);" in lire('workers/algo/comptes.js')
