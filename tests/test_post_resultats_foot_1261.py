# -*- coding: utf-8 -*-
"""Paquet 1261 (01/01/2027, Lucas : « un bouton pour le foot pour les résultats du jour ») — ADMIN, /foot : « 🏁 Post X ·
résultats du jour », exécuté par node sur des matchs synthétiques. Aucun réseau, rien d'écrit dans le dépôt."""
import json
import os
import shutil
import subprocess

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = open(os.path.join(R, 'algo', 'foot.html'), encoding='utf-8').read()
JS = r"""const fs=require('fs'),vm=require('vm');const H=fs.readFileSync(process.argv[1],'utf8'),M=JSON.parse(fs.readFileSync(0,'utf8'));
const bloc=H.slice(H.indexOf('const PXJ = {'),H.indexOf('/* 1122-fin */')),res=H.slice(H.indexOf('const PXR = {'),H.indexOf('/* 1261-fin */')),vu=H.slice(H.indexOf('function vuJuste(m) {'),H.indexOf('function carte(m) {'));
const T='2027-01-01T19:49:00Z';class F extends Date{constructor(...a){super(...(a.length?a:[T]));}static now(){return Date.parse(T);}}
const c=vm.createContext({Date:F,D:{matchs:M},E:{comp:''},ADMIN_V:true,document:{addEventListener(){}},$:()=>null,rend(){},debut:m=>new F(m.debut),esc:String,tx:f=>f,
principal:m=>m.p?(m.p['1n2']?'1n2':Object.keys(m.p)[0]):null,encodeURIComponent});
vm.runInContext(vu+bloc+res+';globalThis.O={a:pxrTexte(false),b:pxrTexte(true),bt:pxrBouton()};',c);process.stdout.write(JSON.stringify(c.O));"""


def q(a, n, b):
    return {'1n2': {'1': a, 'N': n, '2': b}}


def m(div, comp, debut, dom, ext, p, **k):
    return {'div': div, 'comp': comp, 'debut': debut, 'dom': dom, 'ext': ext, 'p': p, **k}


def lancer(M):
    out = subprocess.run(['node', '-e', JS, os.path.join(R, 'algo', 'foot.html')], input=json.dumps(M), capture_output=True, text=True, check=True).stdout
    return json.loads(out)


MATCHS = [m('E1', 'Championship', '2027-01-01T15:00:00Z', 'Millwall', 'Wolves', q(.38, .27, .35), fini=True, score=[2, 0]),
          m('E1', 'Championship', '2027-01-01T15:00:00Z', 'Birmingham', 'Portsmouth', q(.3, .28, .42), fini=True, score=[2, 1]),
          m('E0', 'Premier League', '2027-01-01T17:30:00Z', 'Arsenal', 'Fulham', q(.66, .2, .14), fini=True, score=[3, 1]),
          m('E1', 'Championship', '2027-01-01T15:00:00Z', 'Hull', 'Leeds', {'plus2.5': .58}, fini=True, score=[1, 1]),
          m('E0', 'Premier League', '2027-01-01T20:00:00Z', 'Pas', 'Fini', q(.5, .3, .2)),
          m('E0', 'Premier League', '2026-12-31T20:00:00Z', 'Hier', 'Avant', q(.5, .3, .2), fini=True, score=[0, 1])]


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_post_resultats_du_jour():
    O = lancer(MATCHS)
    a = O['a']
    assert a.startswith('🏁 PREMIER LEAGUE & CHAMPIONSHIP : LES RÉSULTATS DU JOUR, 4 MATCHS\n\n📋 2 pronostics justes sur 4\n')
    assert "💪 Vu juste : Arsenal 3-1 Fulham (l'algo : Arsenal 66 %)" in a
    assert "💥 La surprise : Birmingham 2-1 Portsmouth (Birmingham à 30 % pour l'algo)" in a
    assert "❌ Hull 1-1 Leeds · l'algo : plus de 2,5 buts 58 %" in a and 'erreurs comprises' in a and 'foot-res-0101' in a
    assert 'Pas' not in a and 'Hier' not in a
    assert len(O['b']) < 300 and '📋 2 pronostics justes sur 4' in O['b']
    assert 'data-pxr="ouvrir"' in O['bt'] and 'résultats du jour (4)' in O['bt']


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_sans_resultat_aujourd_hui_ceux_d_hier():
    O = lancer([x for x in MATCHS if x['dom'] in ('Hier', 'Pas')])
    assert "LES RÉSULTATS D'HIER, 1 MATCH" in O['a'] and "résultats d'hier (1)" in O['bt']
    assert lancer([MATCHS[4]])['a'] is None


def test_place_et_regles():
    assert '${pxBoutonFoot()}${pxrBouton()}' in H and "if (!ADMIN_V) return '';" in H[H.index('function pxrBouton() {'):]
    assert 'onclick="' not in H
