# -*- coding: utf-8 -*-
"""1129 (Lucas : « Passe ton ticket à l'algo ») : la page, son lien sur l'accueil, sa publication."""
import os
import re

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def test_page_sans_prix_ni_promesse():
    h = lire('algo', 'ticket.html')
    for mot in ('marché', 'bookmaker,', 'pinnacle', 'value bet', 'pari sûr', 'gagne de l'):
        assert mot not in h.lower(), mot
    assert 'Une information, pas un conseil de pari.' in h and 'Information, not betting advice.' in h
    assert 'illimit' not in h.lower() and 'unlimited' not in h.lower()          # Plus est plafonné à 100 par jour
    assert "fetch('/ticket/calcul'" in h and '/ticket/matchs.json' in h


def test_publiee_et_annoncee():
    assert 'cp algo/ticket.html algo/partage-ticket.png _site/algo/' in lire('.github', 'workflows', 'pages.yml')
    assert 'workers/algo/test_ticket_1129.mjs' in lire('.github', 'workflows', 'deploy_algo.yml')
    a = lire('algo', 'index.html')
    assert a.count('class="tk-acc" href="/ticket"') == 1 and a.count('data-t="mn_ticket"') == 1
    assert len(re.findall(r'\btk_titre:', a)) == 2 and '"tk_titre":"Run your ticket past the algo"' in a


def test_plafonds_du_serveur():
    w = lire('workers', 'algo', 'ticket.js')
    assert 'visiteur: 1, compte: 1, plus: 100' in w and 'CHOIX_MIN = 2, CHOIX_MAX = 10' in w
