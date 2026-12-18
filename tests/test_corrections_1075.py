"""1075 (18/12/2026, Lucas) — trois corrections :
  1. basket, affichage : a) le nom COURT d'une équipe (tableau des quarts-temps…) n'est plus « le premier mot de plus de
     3 lettres » (« New York Knicks » → « York ») : surnom NBA, nom usuel ou nom court du club en Europe, sinon le nom
     complet tronqué proprement — vérifié sur les 30 franchises NBA et TOUTES les équipes EuroLeague/EuroCup des données
     du dépôt ; b) les raisons d'absence NBA traduites en français à la génération (basket/raisons_absence.py) ;
  2. la purge automatique du cache commun des réponses (scripts/cache_oddspapi.py, coffre R2 privé) ;
  3. scripts/rattrapage_derives.py branché sur ce cache comme fetch_book_curves.
Sans réseau ; tmp_path ; rien n'est écrit dans le dépôt (les données du dépôt sont seulement LUES). Ni yaml, ni PIL,
ni sklearn, ni scipy."""
import datetime as dt
import glob
import gzip
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import raisons_absence as RA  # noqa: E402
import feuille_match as FM  # noqa: E402
import pages_nba as PN  # noqa: E402
import cache_oddspapi as CO  # noqa: E402
import r2_io  # noqa: E402
import oddspapi_v5 as ov  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')
UTC = dt.timezone.utc
NODE = shutil.which('node')


def _bloc(debut, fin):
    a = B.index(debut)
    return B[a:B.index(fin, a)]


# ================================================================================================ 1 a) noms courts
def _noms_europe():
    """Tous les noms officiels d'équipes EuroLeague (E) et EuroCup (U) des données du dépôt (basket/brut), lus seulement."""
    noms = set()
    for f in sorted(glob.glob(str(R / 'basket/brut/[EU]20*.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for r in d.get('resultats') or []:
            for k in ('hometeam', 'awayteam'):
                if r.get(k):
                    noms.add(r[k])
    return sorted(noms)


def _court_js(noms, tmp_path):
    js = (B[B.index('const titre = s =>'):B.index('\n', B.index('const titre = s =>'))] + '\n'
          + _bloc('const NOMS_USUELS = [', 'const dec = (x, n = 1)') + '\n'
          + _bloc('const COURTS_NBA = {', '// 798 (Lucas') + '\n'
          + f'const N = {json.dumps(noms, ensure_ascii=False)};\n'
          + 'console.log(JSON.stringify({courts: N.map(n => [n, nq(n), court(n)]), table: COURTS_NBA}));\n')
    f = tmp_path / 'court.js'
    f.write_text(js, encoding='utf-8')
    r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


# morceaux de nom qui ne veulent rien dire seuls (l'ancienne règle donnait York, Angeles, Antonio, Orleans, Golden…)
ABSURDES = {'york', 'angeles', 'antonio', 'orleans', 'city', 'club', 'state', 'golden', 'basket', 'basketball', 'baskets',
            'gran', 'union', 'power', 'caja', 'elan', 'enel', 'regal', 'new', 'los', 'san', 'oklahoma', 'portland',
            'telenet', 'proximus', 'galil', 'tau', 'ewe', 'csu', 'mhp', 'pge', 'cez', 'dkv', 'bc', 'kk', 'fc', 'the',
            'trail', 'aviv', 'tel', 'madrid', 'telekom', 'veolia', 'herbalife', 'dreamland', 'segafredo', 'retabet'}


@pytest.mark.skipif(not NODE, reason='node absent')
def test_noms_courts_toutes_les_equipes(tmp_path):
    nba = sorted(set(PN.FRANCHISES[c][0] for c in PN.FRANCHISES) | {'Los Angeles Clippers'})
    europe = _noms_europe()
    assert len(nba) == 31 and len(europe) > 300                     # 30 franchises (+ l'autre nom des Clippers)
    o = _court_js(nba + europe, tmp_path)
    C = {n: (u, c) for n, u, c in o['courts']}
    # NBA : le surnom de pages_nba.FRANCHISES, pour les 30 franchises
    for code, (nom, surnom, _conf) in PN.FRANCHISES.items():
        assert C[nom][1] == surnom, (nom, C[nom])
        assert o['table'][nom] == surnom
    assert C['New York Knicks'][1] == 'Knicks' and C['Los Angeles Lakers'][1] == 'Lakers'
    assert C['Portland Trail Blazers'][1] == 'Trail Blazers' and C['Philadelphia 76ers'][1] == '76ers'
    assert C['San Antonio Spurs'][1] == 'Spurs' and C['Oklahoma City Thunder'][1] == 'Thunder'
    assert C['Los Angeles Clippers'][1] == 'Clippers' == C['LA Clippers'][1]
    # Europe : jamais un morceau absurde, jamais trop long, toujours tiré du nom (ou de la table des noms courts)
    for n, (u, c) in C.items():
        assert c and c.strip() == c, n
        assert len(c) <= 17, (n, c)
        assert c.lower().rstrip('…') not in ABSURDES, (n, c)
        assert not re.search(r'(?i)^(bc|kk|fc|cb|bk|sc)\b', c), (n, c)
    # exemples : sponsor retiré, nom usuel gardé
    attendus = {'POWER ELECTRONICS VALENCIA': 'Valence', 'TELENET GIANTS ANTWERP': 'Anvers', 'FENERBAHCE BEKO ISTANBUL': 'Fenerbahçe',
                'GALATASARAY DOGA SIGORTA ISTANBUL': 'Galatasaray', 'HAPOEL IBI TEL AVIV': 'Hapoel Tel Aviv',
                'CEZ BASKETBALL NYMBURK': 'Nymburk', 'PARIS BASKETBALL': 'Paris Basketball', 'REAL MADRID': 'Real Madrid',
                'AX ARMANI EXCHANGE MILAN': 'Olimpia Milan', 'PARTIZAN MOZZART BET BELGRADE': 'Partizan Belgrade'}
    for n, c in attendus.items():
        if n in C:
            assert C[n][1] == c, (n, C[n])


@pytest.mark.skipif(not NODE, reason='node absent')
def test_nom_court_repli_tronque_proprement(tmp_path):
    o = _court_js(['XYLOPHONE SUPERSPONSOR KRAKOWIAK MEGACITY', 'ABCDEFGHIJKLMNOPQRSTUVWX CLUB', 'LE MANS SARTHE BASKET'], tmp_path)
    c = {n: k for n, _u, k in o['courts']}
    assert c['XYLOPHONE SUPERSPONSOR KRAKOWIAK MEGACITY'] == 'Xylophone…'                      # mots entiers, puis « … »
    assert c['ABCDEFGHIJKLMNOPQRSTUVWX CLUB'] == 'Abcdefghijklmno…' and len(c['ABCDEFGHIJKLMNOPQRSTUVWX CLUB']) == 16
    assert c['LE MANS SARTHE BASKET'] == 'Le Mans'                                              # nom usuel (849)


def test_nom_court_partout_dans_la_page():
    assert "const court = n => { const u = nq(n); if (u.length <= 14) return u;" not in B           # l'ancienne règle
    assert "filter(x => x.length > 3)" not in B
    assert "String(nq(m[c].nom)).split(' ').pop()" not in B                                         # badges : le dernier mot
    assert "const court1053 = c => esc(typeof court === 'function' ? court(m[c].nom) : nq(m[c].nom));" in B
    q = _bloc('function tableQuarts(m, d)', '\nfunction blocNBA(')
    assert 'esc(court(m[c].nom))' in q                                                              # le tableau des quarts
    assert '1075 (18/12/2026' in B


# ================================================================================================ 1 b) raisons
# raisons réelles des données (feuilles ESPN et rapport officiel) → français attendu
EXEMPLES = {
    'LEFT HAMSTRING STRAIN': "élongation à l'ischio-jambier gauche",
    'Injury/Illness - Left Hamstring; Strain': "élongation à l'ischio-jambier gauche",
    'SPRAINED RIGHT ANKLE': 'entorse de la cheville droite',
    'Injury/Illness - Right Ankle Sprain': 'entorse de la cheville droite',
    'RIGHT KNEE SORENESS': 'douleur au genou droit',
    'SORE LOWER BACK': 'douleur au bas du dos',
    'LEFT CALF STRAIN': 'élongation au mollet gauche',
    'LEFT ADDUCTOR STRAIN': "élongation à l'adducteur gauche",
    'RIGHT GROIN STRAIN': "élongation à l'aine droite",
    'LEFT HIP INJURY': 'blessure à la hanche gauche',
    'LEFT SHOULDER SURGERY': "opération de l'épaule gauche",
    'FRACTURED LEFT WRIST': 'fracture du poignet gauche',
    'LEFT ACHILLES TENDINITIS': "tendinite du tendon d'Achille gauche",
    'LEFT KNEE CONTUSION': 'contusion au genou gauche',
    'SPRAINED LEFT BIG TOE': 'entorse du gros orteil gauche',
    'RIGHT HEEL BRUISE': 'contusion au talon droit',
    'LEFT KNEE INJURY MANAGEMENT': "gestion d'une blessure au genou gauche",
    'Injury/Illness - Right Achilles Tendon Rupture / Tear': "rupture du tendon d'Achille droit",
    'Injury/Illness - Left Foot; Fracture': 'fracture du pied gauche',
    'BACK SPASMS': 'contractures au dos',
    'CONCUSSION': 'commotion cérébrale',
    'ILLNESS': 'maladie',
    'REST': 'repos',
    'PERSONAL': 'raisons personnelles',
    'Personal Reasons': 'raisons personnelles',
    'SUSPENDED BY LEAGUE': 'suspension',
    'G League - Two-Way': 'G League (contrat two-way)',
    "COACH'S DECISION": "choix de l'entraîneur",
    'Not With Team': "absent de l'équipe",
    'Injury/Illness - Right Hamstring Strain; Left Ankle Sprain':
        "élongation à l'ischio-jambier droit et entorse de la cheville gauche",
    'INJURY/ILLNESS': 'blessure ou maladie',
}
ANGLAIS = re.compile(r"(?i)\b(left|right|strain(ed)?|sprain(ed)?|sore(ness)?|knee|ankle|hamstring|calf|groin|hip|back|"
                     r"shoulder|wrist|hand|finger|foot|toe|achilles|concussion protocol|illness|rest|personal|reasons?|"
                     r"injury|injured|surgery|contusion s|bruise|tear|torn|fracture[sd]|tendinitis|coach|decision|"
                     r"not with team|management|recovery|soreness|spasms|tightness|lower|upper|thumb|elbow|leg)\b")


def test_raisons_exemples():
    for brut, fr in EXEMPLES.items():
        assert RA.traduire(brut)[0] == fr, (brut, RA.traduire(brut))
    assert RA.traduire('LEFT HAMSTRING STRAIN')[1] == 'left hamstring strain'
    assert RA.traduire('SPRAINED RIGHT ANKLE')[1] == 'right ankle sprain'
    # non reconnu : jamais le texte d'origine
    assert RA.traduire('Injury/Illness - Left Facet; Syndrome') == ('blessure', 'injury')
    assert RA.traduire('Quelque chose de neuf') == ('absent', 'out')
    assert RA.traduire('') == ('absent', 'out') and RA.traduire(None) == ('absent', 'out')


def _raisons_du_depot():
    C = set()
    for f in sorted(glob.glob(str(R / 'basket/nba/brut/NBA20*.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            d = json.load(h)
        for m in (d.get('matchs') or {}).values():
            for L in (m.get('absents') or {}).values():
                C.update(a[2] for a in L if len(a) > 2 and a[2])

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            if len(o) >= 7 and all(isinstance(x, str) for x in o[:7]) and o[5] in ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available'):
                C.add(o[6])
            else:
                for v in o:
                    walk(v)
    for f in sorted(glob.glob(str(R / 'basket/nba/blessures/*.json.gz'))):
        with gzip.open(f, 'rt', encoding='utf-8') as h:
            walk(json.load(h))
    return C


def test_aucune_raison_du_depot_ne_reste_en_anglais():
    C = _raisons_du_depot()
    assert len(C) > 500
    reconnues = 0
    for brut in C:
        fr, en = RA.traduire(brut)
        assert fr and not ANGLAIS.search(fr.replace('G League (contrat two-way)', '').replace('envoyé en G League', '')), (brut, fr)
        assert fr != brut and en
        reconnues += fr not in ('blessure', 'absent')
    assert reconnues / len(C) > 0.97                                       # presque tout est traduit précisément


def test_feuille_nba_raison_traduite(tmp_path):
    d = tmp_path / 'nba'
    d.mkdir()
    brut = {'matchs': {'401': {'dom': 'NY', 'ext': 'BOS',
                               'joueurs': {'NY': [['11', 'Jalen Brunson', 1, 38, 31, 11, 22, 3, 7, 6, 6, 0, 3, 3, 8, 1, 0, 3, 2, -6]],
                                           'BOS': [['1', 'Jayson Tatum', 1, 37, 34, 14, 24, 4, 10, 6, 7, 1, 8, 9, 6, 1, 1, 3, 2, 12]]},
                               'absents': {'NY': [['3934719', 'OG Anunoby', 'LEFT HAMSTRING STRAIN'], ['5', 'Joueur Cinq', 'WEIRD STUFF']],
                                           'BOS': [['7', 'Xavier Tillman', 'SPRAINED RIGHT ANKLE']]}}}}
    with gzip.open(d / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump(brut, f)
    b = {'id': 'N2026_401', 'comp': 'N', 'statut': 'termine', 'dom': {'code': 'NY'}, 'ext': {'code': 'BOS'},
         'joueurs': {'dom': [{'id': 'N:11', 'nom': 'Jalen Brunson', 's': {}}], 'ext': [{'id': 'N:1', 'nom': 'Jayson Tatum', 's': {}}]}}
    assert FM.completer_nba_doc([b], str(d)) == 1
    assert b['dnp']['dom'] == [{'nom': 'OG Anunoby', 'raison': "élongation à l'ischio-jambier gauche", 'raison_en': 'left hamstring strain'},
                               {'nom': 'Joueur Cinq', 'raison': 'absent', 'raison_en': 'out'}]
    assert b['dnp']['ext'] == [{'nom': 'Xavier Tillman', 'raison': 'entorse de la cheville droite', 'raison_en': 'right ankle sprain'}]
    assert 'HAMSTRING' not in json.dumps(b) and 'WEIRD' not in json.dumps(b)          # le texte d'origine ne part pas


def test_absents_du_rapport_officiel_traduits():
    L = {'dom': [['N:1', 'A B', 'Out', 'Injury/Illness - Left Ankle; Sprain']], 'ext': [[None, 'C D', 'Questionable', 'Rest'], ['N:2', 'E F', 'Out', '']]}
    assert RA.listes_publiques(L) == {'dom': [['N:1', 'A B', 'Out', 'entorse de la cheville gauche', 'left ankle sprain']],
                                      'ext': [[None, 'C D', 'Questionable', 'repos', 'rest'], ['N:2', 'E F', 'Out', '', '']]}
    src = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert "'absents': RA.listes_publiques(info['absents']), 'incertains': RA.listes_publiques(info['incertains'])" in src
    assert 'tx(x[3], x[4] || x[3])' in B                                       # l'appli : français, ou anglais reconstruit


@pytest.mark.skipif(not NODE, reason='node absent')
def test_page_raison_fr_et_en(tmp_path):
    js = ("let EN = false; const tx = (a, b) => EN ? b : a;\n" + _bloc('function fmRaison1073(x) {', 'function carteFeuille1073(m) {')
          + "\nconst o = {}; const x = {raison: \"élongation à l'ischio-jambier gauche\", raison_en: 'left hamstring strain'};"
          + "o.fr = fmRaison1073(x); o.g = fmRaison1073({raison: 'G League (contrat two-way)', raison_en: 'G League (two-way contract)'});"
          + "o.vide = fmRaison1073({}); EN = true; o.en = fmRaison1073(x); o.coach = fmRaison1073({raison: \"COACH'S DECISION\"});"
          + "console.log(JSON.stringify(o));")
    f = tmp_path / 'r.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run([NODE, str(f)], capture_output=True, text=True, check=True, timeout=30).stdout)
    assert o == {'fr': "élongation à l'ischio-jambier gauche", 'g': 'G League (contrat two-way)', 'vide': '',
                 'en': 'left hamstring strain', 'coach': "coach's decision"}


# ================================================================================================ 2 purge
class _Err(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.response = {'Error': {'Code': code}}


class FauxS3:
    """Faux client S3 en mémoire (même appel que boto3 : Bucket=, Key=), liste paginée par 3."""

    def __init__(self):
        self.o = {}                 # clé → [octets, date d'écriture, etag]
        self.horloge = dt.datetime(2026, 12, 18, 23, 50, tzinfo=UTC)
        self.supprimees = []
        self.n = 0

    def _etag(self):
        self.n += 1
        return f'e{self.n}'

    def get_object(self, Bucket, Key):
        if Key not in self.o:
            raise _Err('NoSuchKey')
        return {'Body': io.BytesIO(self.o[Key][0]), 'ETag': '"' + self.o[Key][2] + '"'}

    def head_object(self, Bucket, Key):
        if Key not in self.o:
            raise _Err('NoSuchKey')
        return {}

    def put_object(self, Bucket, Key, Body, IfMatch=None, IfNoneMatch=None, Metadata=None, ContentType=None):
        if IfNoneMatch == '*' and Key in self.o:
            raise _Err('PreconditionFailed')
        if IfMatch and (Key not in self.o or self.o[Key][2] != IfMatch):
            raise _Err('PreconditionFailed')
        self.o[Key] = [bytes(Body), self.horloge, self._etag()]
        return {}

    def delete_object(self, Bucket, Key):
        self.supprimees.append(Key)
        self.o.pop(Key, None)
        return {}

    def get_paginator(self, op):
        assert op == 'list_objects_v2'
        s3 = self

        class P:
            def paginate(self, Bucket, Prefix=''):
                cles = sorted(k for k in s3.o if k.startswith(Prefix))
                for i in range(0, max(1, len(cles)), 3):
                    yield {'Contents': [{'Key': k, 'Size': len(s3.o[k][0]), 'LastModified': s3.o[k][1], 'ETag': '"' + s3.o[k][2] + '"'}
                                        for k in cles[i:i + 3]]}
        return P()


def _doc(debut=None, obtenu=None):
    d = {'module': 1074, 'nature': 'historique', 'chemin': CO.CHEMINS['historique'], 'params': {'fixtureId': 'x', 'bookmaker': 'pinnacle'},
         'debut': debut, 'obtenu_le': obtenu, 'finale': True, 'vide': False, 'reponse': {'odds': {}}}
    return CO._encode(d)


def _coffre():
    s3 = FauxS3()
    cf = r2_io.R2(s3, bucket='essai')
    maintenant = s3.horloge
    vieux, recent = maintenant - dt.timedelta(days=120), maintenant - dt.timedelta(days=10)
    s3.horloge = vieux
    cf.put(CO.PREFIXE + 'historique/pinnacle/vieux.json.gz', _doc(CO._iso(vieux), CO._iso(vieux + dt.timedelta(hours=3))))
    cf.put(CO.PREFIXE + 'reglement/sans_debut_vieux.json.gz', _doc(None, CO._iso(vieux)))
    cf.put(CO.PREFIXE + 'reglement/illisible.json.gz', b'pas du json')
    cf.put('prive/oddspapi/autre_chose.json.gz', _doc(CO._iso(vieux), CO._iso(vieux)))       # hors du préfixe du cache
    cf.put('prive/oddspapi/cachette.json.gz', _doc(CO._iso(vieux), CO._iso(vieux)))          # préfixe voisin
    s3.horloge = recent
    cf.put(CO.PREFIXE + 'historique/pinnacle/recent.json.gz', _doc(CO._iso(recent), CO._iso(recent)))
    # match ancien redemandé récemment : la date du MATCH décide
    cf.put(CO.PREFIXE + 'historique/pinnacle/vieux_match_ecrit_recemment.json.gz', _doc(CO._iso(vieux), CO._iso(recent)))
    cf.put(CO.PREFIXE + 'reglement/r1.json.gz', _doc(CO._iso(maintenant - dt.timedelta(days=89)), CO._iso(recent)))
    s3.horloge = maintenant
    return s3, cf, maintenant


def test_purge_regles(monkeypatch):
    monkeypatch.delenv('ODDSPAPI_CACHE_JOURS', raising=False)
    s3, cf, maintenant = _coffre()
    st = CO.purger(cf, maintenant=maintenant)
    assert st['saute'] is None and st['examinees'] == 6 and st['supprimees'] == 4 and st['restantes'] == 2 and st['echecs'] == 0
    assert sorted(k.rsplit('/', 1)[1] for k in s3.supprimees) == ['illisible.json.gz', 'sans_debut_vieux.json.gz',
                                                                    'vieux.json.gz', 'vieux_match_ecrit_recemment.json.gz']
    assert all(k.startswith(CO.PREFIXE) for k in s3.supprimees)                        # jamais rien hors du préfixe
    assert 'prive/oddspapi/autre_chose.json.gz' in s3.o and 'prive/oddspapi/cachette.json.gz' in s3.o
    assert CO.CLE_PURGE in s3.o and not CO.CLE_PURGE.startswith(CO.PREFIXE)
    # une fois par jour au plus
    st2 = CO.purger(cf, maintenant=maintenant + dt.timedelta(minutes=5))
    assert st2['saute'] and st2['supprimees'] == 0 and st2['examinees'] == 0
    # le lendemain : rien relu (dates gardées dans l'état), r1 passe la limite (90 jours) et part
    st3 = CO.purger(cf, maintenant=maintenant + dt.timedelta(days=2))
    assert st3['lues'] == 0 and st3['supprimees'] == 1 and st3['restantes'] == 1
    # réglable : 7 jours au moins
    st4 = CO.purger(cf, maintenant=maintenant + dt.timedelta(days=2), forcer=True, jours=1)
    assert st4['supprimees'] == 1 and st4['restantes'] == 0                            # 1 → 7 jours : « recent » (12 j) part


def test_purge_jours_et_repli(monkeypatch):
    assert CO.jours_purge({}) == 90 and CO.jours_purge({'ODDSPAPI_CACHE_JOURS': '30'}) == 30
    assert CO.jours_purge({'ODDSPAPI_CACHE_JOURS': 'abc'}) == 90 and CO.jours_purge({'ODDSPAPI_CACHE_JOURS': '2'}) == 7
    assert CO.purger(None)['saute'] == 'sans coffre'
    s3, cf, maintenant = _coffre()
    monkeypatch.setenv('ODDSPAPI_CACHE_JOURS', '365')                       # réglable par la variable de dépôt
    st = CO.purger(cf, maintenant=maintenant)
    assert st['supprimees'] == 0 and st['restantes'] == 6 and not s3.supprimees


def test_purge_liste_impossible_et_suppression_qui_echoue():
    s3, cf, maintenant = _coffre()

    class Casse(r2_io.R2):
        def list_details(self, prefix):
            raise RuntimeError('coffre injoignable')
    st = CO.purger(Casse(s3, bucket='essai'), maintenant=maintenant)
    assert st['saute'] == 'liste du coffre impossible' and not s3.supprimees and CO.CLE_PURGE not in s3.o

    class Refus(r2_io.R2):
        def delete(self, key):
            raise RuntimeError('refus')
    st = CO.purger(Refus(s3, bucket='essai'), maintenant=maintenant)
    assert st['echecs'] == 4 and st['supprimees'] == 0 and st['restantes'] == 6


def test_purge_journal_des_nombres_seulement(capsys, monkeypatch):
    s3, cf, maintenant = _coffre()
    ligne = CO.ligne_purge(CO.purger(cf, maintenant=maintenant))
    assert re.fullmatch(r"purge du cache commun : \d+ entrée\(s\) examinée\(s\), \d+ supprimée\(s\), \d+ restante\(s\), \d+ relue\(s\)", ligne)
    assert 'pinnacle' not in ligne and 'vieux' not in ligne
    monkeypatch.setattr(CO, '_client', lambda: None)
    assert CO.main(['purger']) == 0
    assert capsys.readouterr().out.strip() == 'purge du cache commun : rien à ce passage (sans coffre)'


def test_r2_liste_detaillee_et_suppression_sans_reseau(monkeypatch):
    m = r2_io.MiniS3('https://exemple.invalid', 'a', 'b')
    appels = []
    xml = (b'<?xml version="1.0"?><ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated>'
           b'<Contents><Key>prive/oddspapi/cache/x.json.gz</Key><Size>12</Size><LastModified>2026-09-01T10:00:00.000Z</LastModified>'
           b'<ETag>"abc"</ETag></Contents></ListBucketResult>')

    def req(method, url, body=b'', headers=None):
        appels.append((method, url))
        return 200, {}, (xml if method == 'GET' else b'')
    monkeypatch.setattr(m, '_request', req)
    cf = r2_io.R2(m, bucket='coffre')
    L = cf.list_details('prive/oddspapi/cache/')
    assert L == [('prive/oddspapi/cache/x.json.gz', 12, dt.datetime(2026, 9, 1, 10, 0, tzinfo=UTC), 'abc')]
    assert cf.delete('prive/oddspapi/cache/x.json.gz') is True
    assert appels[-1] == ('DELETE', 'https://exemple.invalid/coffre/prive/oddspapi/cache/x.json.gz')
    with pytest.raises(ValueError):
        cf.delete('prive/oddspapi/cache/')
    assert cf.list('prive/oddspapi/cache/') == [('prive/oddspapi/cache/x.json.gz', 12)]          # list() inchangée


def test_purge_branchee_dans_le_workflow():
    Y = (R / '.github/workflows/fetch_book_curves.yml').read_text(encoding='utf-8')
    i = Y.index('python3 scripts/cache_oddspapi.py purger || true')
    assert Y.index('- name: Cache commun — purge des entrées anciennes (paquet 1075)') < i < Y.index('- name: Commit')
    pas = Y[Y.rindex('- name:', 0, i):i + 60]
    assert 'if: always()' in pas and 'continue-on-error: true' in pas and "ODDSPAPI_CACHE_JOURS: ${{ vars.ODDSPAPI_CACHE_JOURS || '90' }}" in pas
    assert 'rapidapi' not in pas.lower()
    for w in glob.glob(str(R / '.github/workflows/*.yml')):
        t = pathlib.Path(w).read_text(encoding='utf-8')
        if t.startswith('name: '):
            assert ': ' not in t.split('\n')[0][6:], w
    for w in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        p = R / '.github/workflows' / w
        if p.exists():
            assert 'rapidapi' not in p.read_text(encoding='utf-8').lower()


# ================================================================================================ 3 rattrapage
@pytest.fixture
def monde_rattrapage(tmp_path, monkeypatch):
    import test_marches_derives as TD
    import rattrapage_derives as RD
    for n in ('R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT', 'ODDSPAPI_CACHE'):
        monkeypatch.delenv(n, raising=False)
    monkeypatch.chdir(tmp_path)
    now = dt.datetime.utcnow().replace(microsecond=0)
    closing, book = {}, []
    for i in range(120):
        d = now - dt.timedelta(hours=6 + 10 * i)
        closing[f'm{i}'] = {'fixture_id': f'f{i}', 'commence_time': d.isoformat() + 'Z', 'home': f'Alpha {i}', 'away': f'Beta {i}',
                            'tournament': 'ATP Test'}
        book.append(json.dumps({'uid': f'{d.date()}_alpha_{i}_beta_{i}', 'book': 'pinnacle'}))
    (tmp_path / 'closing_lines.json').write_text(json.dumps(closing))
    (tmp_path / 'marches_oddspapi.json').write_text(json.dumps({k: {'marketName': v['marketName'], 'handicap': v['handicap'],
                                                                    'outcomes': v['outcomes']} for k, v in TD.TABLE.items()}))
    appels = {'historical': [], 'api_get': []}

    def reponse(fid):
        ov.QUOTA.update({'remaining': 45000, 'limit': 50000, 'reset_s': 25 * 86400})
        return TD.DATA if int(fid[1:]) % 10 else {'odds': {'pinnacle': {}}}

    def hist(fid, book='pinnacle'):
        appels['historical'].append(fid)
        return reponse(fid)

    def api_get(chemin, params):
        if chemin == '/markets':
            raise AssertionError('table déjà là')
        assert chemin == '/fixtures/odds/historical' and params == {'fixtureId': params['fixtureId'], 'bookmaker': 'pinnacle'}
        appels['api_get'].append(params['fixtureId'])
        return reponse(params['fixtureId']), 200
    monkeypatch.setattr(ov, 'KEY', 'x')
    monkeypatch.setattr(ov, 'historical', hist)
    monkeypatch.setattr(ov, 'api_get', api_get)
    monkeypatch.setattr(ov, 'QUOTA', {})
    monkeypatch.setattr(ov, 'QUOTA_HIT', False)
    monkeypatch.setattr(ov, '_CONSIGNATION_ARMEE', True)
    monkeypatch.setattr(ov, 'ECONOMIES_PAR_POSTE', {})
    monkeypatch.setattr(ov, 'CONSOMMATEUR', 'sondes')
    monkeypatch.setattr(RD.F, 'COOLDOWN', 0)
    monkeypatch.setattr(RD, 'MAX', 30)
    derives = []

    def iter_lines(m='book'):
        if m == 'book':
            return iter(book)
        return iter([l for f in sorted(glob.glob(str(tmp_path / 'parts/hist_derives_*'))) for l in open(f, encoding='utf-8').read().splitlines()])
    monkeypatch.setattr(ov, 'iter_hist_lines', iter_lines)
    return {'RD': RD, 'TD': TD, 'now': now, 'closing': closing, 'appels': appels, 'tmp': tmp_path}


def _sortie(tmp):
    L = sorted(l for f in glob.glob(str(tmp / 'parts/hist_derives_*')) for l in open(f, encoding='utf-8').read().splitlines())
    return L, json.loads((tmp / 'derives_absences.json').read_text()), json.loads((tmp / 'derives_rattrapage.json').read_text())


def test_rattrapage_sans_cache_comme_avant(monde_rattrapage):
    M = monde_rattrapage
    M['RD'].main()
    assert len(M['appels']['historical']) == 30 and M['appels']['api_get'] == []          # ov.historical, comme avant
    L, A, rap = _sortie(M['tmp'])
    assert rap['demandes'] == 30 and rap['depuis_cache'] == 0 and len(L) + len(A) == 30
    assert ov.ECONOMIES_PAR_POSTE == {}


def test_rattrapage_relit_les_finales_du_cache(monde_rattrapage, monkeypatch):
    M = monde_rattrapage
    RD = M['RD']
    # 1) la sortie de référence, sans cache, sur les 33 mêmes matchs (30 demandés + 3 relus ensuite)
    monkeypatch.setattr(RD, 'MAX', 33)
    RD.main()
    ref_L, ref_A, ref_rap = _sortie(M['tmp'])
    for f in glob.glob(str(M['tmp'] / 'parts/hist_derives_*')):
        pathlib.Path(f).unlink()
    (M['tmp'] / 'derives_absences.json').unlink()
    M['appels']['historical'].clear()
    # 2) un coffre où fetch_clv a déjà rangé f2, f3, f4 (finales : demandées 25 h après le début) et f5 (incomplète)
    s3 = FauxS3()
    cf = r2_io.R2(s3, bucket='essai')
    cache = CO.Cache(cf=cf)
    for i in (2, 3, 4, 5):
        debut = M['now'] - dt.timedelta(hours=6 + 10 * i)
        obtenu = debut + (dt.timedelta(hours=25) if i < 5 else dt.timedelta(minutes=30))
        assert cache.ranger('historique', f'f{i}', 'pinnacle', M['TD'].DATA, 200, debut, 'tennis_clv', obtenu=obtenu)
    monkeypatch.setattr(CO, '_client', lambda: cf)
    monkeypatch.setenv('ODDSPAPI_CACHE', 'on')
    monkeypatch.setattr(RD, 'MAX', 30)
    RD.main()
    L, A, rap = _sortie(M['tmp'])
    assert L == ref_L and sorted(A) == sorted(ref_A)                                    # même sortie (absences : mêmes matchs)
    assert M['appels']['historical'] == []                                              # tout passe par le cache commun
    assert sorted(M['appels']['api_get'], key=lambda x: int(x[1:])) == [f'f{i}' for i in range(33) if i not in (2, 3, 4)]
    assert rap['demandes'] == 30 and rap['depuis_cache'] == 3                           # le plafond compte les vraies requêtes
    assert rap['restants'] == ref_rap['restants'] and ref_rap['demandes'] == 33
    assert ov.ECONOMIES_PAR_POSTE == {'tennis_courbes': 3}                              # relectures → « economies »
    assert ov.CONSOMMATEUR == 'tennis_courbes'
    # les réponses demandées sont rangées pour les autres scripts
    assert CO.cle('historique', 'f0', 'pinnacle') in s3.o


def test_rattrapage_interrupteur_off(monde_rattrapage, monkeypatch):
    M = monde_rattrapage
    s3 = FauxS3()
    cf = r2_io.R2(s3, bucket='essai')
    monkeypatch.setattr(CO, '_client', lambda: None if __import__('os').environ.get('ODDSPAPI_CACHE') == 'off' else cf)
    monkeypatch.setenv('ODDSPAPI_CACHE', 'off')
    M['RD'].main()
    assert len(M['appels']['historical']) == 30 and M['appels']['api_get'] == [] and not s3.o


def test_rattrapage_source():
    src = (R / 'scripts/rattrapage_derives.py').read_text(encoding='utf-8')
    assert "cache.servir('historique', fid, book=BOOK, debut=start, partielle=False, ov=ov)" in src
    assert "Q.garde('tennis_courbes', ov=ov)" in src and 'if md.a_derives(res):' in src
    Y = (R / '.github/workflows/rattrapage_derives.yml').read_text(encoding='utf-8')
    assert "ODDSPAPI_CACHE: ${{ vars.ODDSPAPI_CACHE || 'on' }}" in Y
