"""849 : le nom usuel des équipes (comme Sofascore) partout sur le site basket et dans les pages Google.

Règle : un club connu s'affiche sous son nom usuel (« Fenerbahçe », « ASVEL », « Crvena Zvezda »), sans le sponsor ; le nom officiel
complet reste en petit sur la page du club ; l'adresse de la page du club ne change pas (elle vient du nom officiel). La table de
algo/basket.html et celle de basket/pages_basket.py donnent le même nom (vérifié avec node)."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import pages_basket as P  # noqa: E402

HTML = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()
OFFICIELS = ['LDLC ASVEL VILLEURBANNE', 'FC BARCELONA', 'KOSNER BASKONIA VITORIA-GASTEIZ', 'BESIKTAS FUZUL ISTANBUL', 'DUBAI BASKETBALL',
             'HAPOEL IBI TEL AVIV', 'ANADOLU EFES ISTANBUL', 'REAL MADRID', 'ARMANI OLIMPIA MILAN', 'FC BAYERN MUNICH', 'OLYMPIACOS PIRAEUS',
             'VALENCIA BASKET', 'PANATHINAIKOS AKTOR ATHENS', 'PARTIZAN MOZZART BET BELGRADE', 'PARIS BASKETBALL',
             'CRVENA ZVEZDA MERIDIANBET BELGRADE', 'MACCABI RAPYD TEL AVIV', 'FENERBAHCE TARFIN ISTANBUL', 'VIRTUS BOLOGNA', 'ZALGIRIS KAUNAS',
             'ARIS THESSALONIKI', 'BAHCESEHIR COLLEGE ISTANBUL', 'RECOLETAS SALUD SAN PABLO BURGOS', 'BOSNA BH TELECOM SARAJEVO',
             'COSEA JL BOURG-EN-BRESSE', 'BUDUCNOST VOLI PODGORICA', 'TOFAS BURSA', 'U-BT CLUJ-NAPOCA', 'SKYLINERS FRANKFURT',
             'HAPOEL MIDTOWN JERUSALEM', 'NEPTUNAS KLAIPEDA', 'LE MANS SARTHE BASKET', 'CEDEVITA OLIMPIJA LJUBLJANA', 'LIETKABELIS PANEVEZYS',
             'LONDON LIONS', 'KIDS&US MANRESA', 'NAPOLI BASKETBALL', 'NINERS CHEMNITZ', 'PAOK THESSALONIKI', 'RIGA ZELLI', 'ROSTOCK SEAWOLVES',
             'SIAULIAI BASKETBALL', 'LA LAGUNA TENERIFE', 'DOLOMITI ENERGIA TRENTO', 'BAGLIETTO DERTHONA TORTONA', 'TURK TELEKOM ANKARA',
             'RATIOPHARM ULM', 'UMANA REYER VENICE', 'SLASK WROCLAW', 'BALKAN BOTEVGRAD', 'UN CLUB INCONNU BC', 'LA Clippers',
             'Philadelphia 76ers']
SPONSORS = ('Tarfin', 'Kosner', 'LDLC', 'Meridianbet', 'Mozzart', 'Ibi', 'Armani', 'Rapyd', 'Aktor', 'Fuzul', 'Cosea', 'Umana', 'Midtown')


def test_noms_usuels_python():
    assert P.nom_usuel('FENERBAHCE TARFIN ISTANBUL') == 'Fenerbahçe'
    assert P.nom_usuel('LDLC ASVEL VILLEURBANNE') == 'ASVEL'
    assert P.nom_usuel('FC BAYERN MUNICH') == 'Bayern Munich'
    assert P.nom_usuel('CRVENA ZVEZDA MERIDIANBET BELGRADE') == 'Crvena Zvezda'
    assert P.nom_usuel('PARTIZAN MOZZART BET BELGRADE') == 'Partizan Belgrade'
    assert P.nom_usuel('UN CLUB INCONNU BC') == 'Un Club Inconnu BC'       # pas dans la table : le nom officiel bien écrit
    for o in OFFICIELS:
        n = P.nom_usuel(o)
        assert not any(re.search(rf'\b{s}\b', n) for s in SPONSORS), (o, n)
        assert len(n) <= 22, (o, n)


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_meme_nom_sur_le_site_et_sur_google():
    i = HTML.index('const titre = s =>')
    j = HTML.index('const nqOff')
    code = HTML[i:HTML.index('\n', j)] + f'\nconsole.log(JSON.stringify({json.dumps(OFFICIELS)}.map(nq)));'
    js = subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout
    assert json.loads(js) == [o if o in ('LA Clippers', 'Philadelphia 76ers') else P.nom_usuel(o) for o in OFFICIELS]   # NBA : le nom ESPN tel quel


def test_le_site_utilise_le_nom_usuel_partout():
    assert not re.search(r'titre\([^)]*(\.nom\b|equipe_nom)', HTML)      # aucun nom d'équipe en « Fc Bayern Munich »
    assert 'PX_NOMS' not in HTML and 'const pxNom = e => nq(' in HTML    # les posts : la même table
    assert 'nom-off' in HTML and "Nom officiel" in HTML                  # le nom officiel en petit sur la page du club


def test_adresse_du_club_inchangee_et_nom_officiel():
    m = {'id': 'e2026-1', 'comp': 'E', 'saison': 2026, 'num': 1, 'date': None, 'dom': 'ULK', 'ext': 'IST',
         'nom_dom': 'Fenerbahçe', 'off_dom': P.nom_equipe('FENERBAHCE TARFIN ISTANBUL'),
         'nom_ext': 'Anadolu Efes', 'off_ext': P.nom_equipe('ANADOLU EFES ISTANBUL'), 'pd': 80, 'pe': 70,
         'tour': 'RS', 'groupe': '', 'heure': '', 'quarts': None, 'joueurs': {}}
    E = P.equipes_de([m], [])
    x = E[('E', 'ULK')]
    assert x['nom'] == 'Fenerbahçe' and x['officiel'] == 'Fenerbahce Tarfin Istanbul'
    assert x['slug'] == 'euroleague-fenerbahce-tarfin-istanbul'          # l'adresse déjà connue de Google ne change pas
