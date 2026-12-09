# -*- coding: utf-8 -*-
"""Paquet 826 — contrôle quotidien du site (scripts/sante_site.py), sans réseau."""
import datetime as dt
import json
import os
import re
import sys
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import sante_site as S  # noqa: E402

M = dt.datetime(2026, 12, 9, 8, 0, tzinfo=dt.timezone.utc)


def faux_site(age_tennis=1, age_basket=2, age_nba=2, pages_ko=(), plan='2026-12-09', accueil=200):
    def iso(h):
        return (M - dt.timedelta(hours=h)).isoformat()
    matchs = [{'uid': f'atp-joueur-a-joueur-b-{i}', 'circuit': 'ATP',
               'debut_utc': (M + dt.timedelta(hours=3 + i)).isoformat()} for i in range(10)]
    matchs.append({'uid': 'itf-x-y-1', 'circuit': 'ITF', 'debut_utc': (M + dt.timedelta(hours=4)).isoformat()})
    matchs.append({'uid': 'atp-trop-proche-1', 'circuit': 'ATP', 'debut_utc': (M + dt.timedelta(minutes=30)).isoformat()})

    def get(url):
        chemin = url.split('gamesetalgo.com', 1)[1]
        if chemin == '/':
            return accueil, '<html></html>'
        if chemin == '/site.json':
            return 200, json.dumps({'genere_le': iso(age_tennis), 'matchs': matchs})
        if chemin.startswith('/match/'):
            return (404, '') if chemin[7:] in pages_ko else (200, '<h1>A – B</h1>')
        if chemin == '/sitemap.xml':
            return 200, f'<urlset><url><lastmod>2026-11-30</lastmod></url><url><lastmod>{plan}</lastmod></url></urlset>'
        if chemin == '/basket.json':
            return 200, json.dumps({'genere_le': iso(age_basket)})
        if chemin == '/nba.json':
            return 200, json.dumps({'genere_le': iso(age_nba)})
        if chemin in ('/sitemap-basket.xml', '/sitemap-nba.xml'):
            return 200, '<urlset></urlset>'
        return 404, ''
    return get


def ko(**k):
    return [nom for ok, nom, _ in S.verifier('https://gamesetalgo.com', get=faux_site(**k), maintenant=M) if not ok]


class TestSanteSite826(unittest.TestCase):
    def test_tout_va_bien(self):
        self.assertEqual(ko(), [])

    def test_pronostics_en_retard(self):
        self.assertEqual(ko(age_tennis=9), ['Pronostics tennis'])

    def test_une_page_neuve_peut_manquer_pas_deux(self):
        self.assertEqual(ko(pages_ko=('atp-joueur-a-joueur-b-0',)), [])
        self.assertEqual(ko(pages_ko=('atp-joueur-a-joueur-b-0', 'atp-joueur-a-joueur-b-1')), ['Pages des prochains matchs'])

    def test_itf_et_matchs_trop_proches_ignores(self):
        doc = json.loads(faux_site()('https://gamesetalgo.com/site.json')[1])
        u = S.prochains_matchs(doc, M)
        self.assertEqual(len(u), S.PAGES_MAX)
        self.assertFalse(any(x.startswith('itf') or 'trop-proche' in x for x in u))

    def test_plan_du_site_vieux(self):
        self.assertEqual(ko(plan='2026-12-06'), ['Plan du site (sitemap.xml)'])
        self.assertEqual(ko(plan='2026-12-08'), [])

    def test_basket_nba_accueil(self):
        self.assertEqual(ko(age_basket=11, age_nba=9, accueil=502), ['Accueil', 'Basket Europe', 'NBA'])

    def test_message_sans_mot_interdit(self):
        R = S.verifier('https://gamesetalgo.com', get=faux_site(age_tennis=9, plan='2026-12-01'), maintenant=M)
        txt = S.message(R, M).lower()
        self.assertIn('2 problèmes', txt)
        for mot in ('cote', 'pari', 'marché', 'pinnacle', 'value'):
            self.assertNotIn(mot, txt)

    def test_aucun_secret_ni_import_lourd(self):
        src = open(os.path.join(RACINE, 'scripts', 'sante_site.py'), encoding='utf-8').read()
        self.assertNotRegex(src, r'RAPIDAPI_KEY|CLE_PRIVEE|TELEGRAM_TOKEN|import (yaml|requests)')

    def test_workflow(self):
        w = open(os.path.join(RACINE, '.github', 'workflows', 'sante_site.yml'), encoding='utf-8').read()
        nom = re.search(r'^name:\s*(.+)$', w, re.M).group(1)
        self.assertNotIn(': ', nom)
        self.assertIn('/scripts/sante_site.py', w)
        self.assertIn('/simulateur/telegram_envoi.py', w)
        self.assertIn('contents: read', w)
        self.assertIn('--telegram', w)


if __name__ == '__main__':
    unittest.main()
