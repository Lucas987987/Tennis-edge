# -*- coding: utf-8 -*-
"""Paquet 1125 (26/12/2026, Lucas : « travaille sur le référencement ») — le grand tri (scripts/seo_qualite.py, R8) : la liste
des adresses retirées pour Google, et ce qui était dans le plan avant."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
for d in ('scripts', 'tests'):
    sys.path.insert(0, str(R / d))
import pages_seo as PS  # noqa: E402
import seo_qualite as SQ  # noqa: E402
import test_seo_qualite_1065 as T1  # noqa: E402


def test_liste_des_retraits(tmp_path):
    s = tmp_path / 'site'
    T1._construire(s)
    P = T1._pages(s)
    plan = set(SQ.adresses_du_plan((s / 'sitemap.xml').read_text(encoding='utf-8')))
    ret = SQ.adresses_du_plan((s / 'sitemap-retraits.xml').read_text(encoding='utf-8'))
    assert ret and not set(ret) & plan and len(ret) == len(set(ret))
    assert all(SQ.est_noindex(P[c]) for c in ret)                                   # chaque adresse porte bien « noindex »
    assert '/match/2026-10-21_vieux_avec' in ret and '/face-a-face/aaa-bbb-vs-ggg-hhh' in ret and '/face-a-face/aaa-bbb-vs-ccc-ddd' not in ret
    assert not any('/itf' in c for c in ret)


def test_liste_vide_apres_la_date(tmp_path):
    PS.construire(T1._doc(), str(tmp_path / 's'), maintenant=SQ.FIN_RETRAITS + 'T12:00')
    assert not SQ.adresses_du_plan((tmp_path / 's' / 'sitemap-retraits.xml').read_text(encoding='utf-8'))


def test_total_plafonne():
    # deux langues, tous sports : jamais plus de 7 000 adresses fabriquées en masse, quelle que soit la saison
    assert 2 * sum(SQ.PLAFONDS.values()) <= 7000
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'sitemap-retraits.xml'" not in w[w.index('export const SITEMAPS'):w.index('export function robotsTxt')]
