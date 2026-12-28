# -*- coding: utf-8 -*-
"""27/11/2026 (paquet 510) — favoris du tennis de table (page) et leurs notifications (worker, Plus seulement)."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def lire(*p):
    with open(os.path.join(R, *p), encoding='utf-8') as f:
        return f.read()


def test_page_favoris():
    h = lire('algo', 'tennis-de-table.html')
    assert "fetch('/compte/api/favoris'" in h and "const kj=n=>'tt:'+n,km=id=>'tt:'+id;" in h
    assert 'id="b-fav"' in h and 'data-fav="joueur"' in h and 'data-fav="match"' in h
    assert 'href="/?compte=inscription"' in h


def test_worker_notifications_tt():
    n = lire('workers', 'algo', 'notifs.js')
    assert 'export const notifsTT = ' in n and "ETAT_TT_R2 = 'notifs/etat_tt.json'" in n   # 521 : notifsPage(…, tt)
    assert "TT_R2 = 'site/algo/tt.json'" in n
    w = lire('workers', 'algo', 'worker.js')
    assert 'notifsTT(env)' in w and "import { notifsDirect, notifsMatin, notifsTT, notifsBad, notifsOfferts } from './notifs.js'" in w
    assert 'workers/algo/test_notifs_tt.mjs' in lire('.github', 'workflows', 'deploy_algo.yml')


def test_post_du_jour_513():
    y = lire('.github', 'workflows', 'pronostics_tennis_de_table.yml')
    assert '${{ secrets.TELEGRAM_TOKEN }}' in y and '${{ secrets.TELEGRAM_CHAT_ID }}' in y.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', '')
    h = lire('algo', 'tennis-de-table.html')
    assert 'function rendPost(){' in h and 'MOI.admin||(MOI.compte&&MOI.compte.admin)' in h
