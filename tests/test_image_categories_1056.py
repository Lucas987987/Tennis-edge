"""1056 (17/12/2026, Lucas : « je voudrais la possibilité de faire une image de chaque catégorie également ») — section
privée « Confiance du jour » : un bouton « 📤 Image » dans l'en-tête de chaque catégorie (Victoire, Nombre de jeux, Aces,
Combiné) en plus de « 📤 Image à partager » (toute la sélection). L'image d'une catégorie ne contient qu'elle, même
charte (« La sélection de l'algo », « Victoire · Jeudi 17 décembre », cotes quand connues, gamesetalgo.com, mention 18+ et
09 74 75 13 13), jamais de %, de « réussite », de nom de book ni de « cote juste » ; largeur 1080, hauteur adaptée
(1080 à 1350). Pas de réseau ; rendu dans les bouchons node des tests 1055."""
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / 'simulateur'))
sys.path.insert(0, str(ICI))
import selection_du_jour as SD  # noqa: E402
import test_image_selection_1055 as T55  # noqa: E402  (mêmes bouchons node)

I = (ICI.parent / 'algo' / 'index.html').read_text(encoding='utf-8')
DEBUT, FIN = '// 17/12/2026 (1055, Lucas', '// 23/11/2026 (paquet 380)'
T = dt.datetime(2026, 12, 17, 9, 0, tzinfo=dt.timezone.utc)


def _x(rub, uid, h, a, pari, **kw):
    return dict({'rubrique': rub, 'uid': uid, 'debut': '2026-12-17T14:00:00+00:00', 'circuit': 'ATP', 'tournoi': 'T',
                 'home': h, 'away': a, 'pari': pari, 'p_algo': 0.6, 'reussite': 0.64, 'n_reussite': 412,
                 'cote_juste': 1.56}, **kw)


V = [_x('victoire', 'v1', 'Valerio Aboian', 'Bob Brun', 'Valerio Aboian gagne', cote_pinnacle=1.72, p_pinnacle=0.57),
     _x('victoire', 'v2', 'Cid Coste', 'Dan Durand', 'Dan Durand gagne', cote_pinnacle=1.9, p_pinnacle=0.51, circuit='CH')]
J = [_x('jeux', 'j1', 'Eva Ernst', 'Fay Fox', 'plus de 18,5 jeux', circuit='WTA')]
A = [_x('aces', 'a1', 'Gus Grand', 'Hal Hart', 'moins de 4,5 aces dans le match')]


def _S(aces=True):
    return {'jour': '2026-12-17', 'victoire': V, 'jeux': J, 'aces': A if aces else [],
            'combine': {'jambes': [dict(V[0], score=0.74), dict(J[0], score=0.75)], 'reussite': 0.55, 'cote_juste': 1.8}}


def _vue(aces=True):
    rel = {'matchs': {'j1': {'releve_le': '2026-12-17T07:06:00Z', 'cotes': {'pinnacle': {
        'total_jeux 18.5': {'Over': {'prix': 1.66}}}}}}}
    S = _S(aces)
    return SD.vue_site(S, {}, True, [S], {}, {}, T, releves={'2026-12-17': rel})


def test_textes_par_categorie():
    I_ = _vue()['image']
    C = I_['categories']
    assert set(C) == {'victoire', 'jeux', 'aces', 'combine'}
    assert C['victoire'] == {'titre': "La sélection de l'algo · Victoire · jeudi 17 décembre",
                             'fichier': 'selection-2026-12-17-victoire'}
    assert C['jeux']['titre'].endswith('Nombre de jeux · jeudi 17 décembre') and C['aces']['fichier'].endswith('-aces')
    assert C['combine'] == {'titre': "La sélection de l'algo · Combiné · jeudi 17 décembre",
                            'fichier': 'selection-2026-12-17-combine'}
    assert [r['cle'] for r in I_['rubriques']] == ['victoire', 'jeux', 'aces'] and I_['combine']['cle'] == 'combine'
    assert I_['bouton_categorie'] == '📤 Image' and I_['bouton'] == '📤 Image à partager'
    assert I_['combine']['prix'] == 'cote 2,86'                                    # 1,72 × 1,66 (jeux relevés le jour même)
    assert 'aces' not in _vue(aces=False)['image']['categories']                   # catégorie vide : pas d'image
    V_ = _vue()
    assert [b.get('cle') for b in V_['blocs']] == ['victoire', 'jeux', 'aces', 'combine']
    tout = json.dumps(I_, ensure_ascii=False).lower()
    for mot in ('%', 'réussite', 'cote juste', 'pinnacle', 'sur 412 cas', '1,56'):
        assert mot not in tout, mot


BOUCHONS = T55.BOUCHONS.replace(
    "return { width: 0, height: 0, getContext(){ return g; }, toBlob(cb){ cb({ taille: 1 }); } }; }",
    "const c = { width: 0, height: 0, getContext(){ return g; }, toBlob(cb){ TAILLES.push([c.width, c.height]); cb({ taille: 1 }); } }; return c; }"
).replace('const TEXTES = [], PARTAGES = [], TELECH = [];', 'const TEXTES = [], PARTAGES = [], TELECH = [], TAILLES = [];')


def _bloc():
    return I[I.index(DEBUT):I.index(FIN)]


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_image_d_une_categorie(tmp_path):
    assert 'TAILLES.push' in BOUCHONS
    Vu = _vue()
    js = BOUCHONS + _bloc() + f"""
const V = {json.dumps(Vu, ensure_ascii=False)};
SELECTION = V; PEUT = false;
const modes = ['victoire', 'jeux', 'aces', 'combine', 'tout', 'inconnue'], etapes = [];
const suite = i => {{ if (i >= modes.length) return console.log(JSON.stringify({{ etapes, TELECH, TAILLES }}));
  imageSelection(V.image, modes[i], () => {{ etapes.push({{ mode: modes[i], textes: TEXTES.splice(0) }}); suite(i + 1); }}); }};
suite(0);
"""
    f = tmp_path / 'cat.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True, timeout=60).stdout)
    E = {e['mode']: ' | '.join(e['textes']) for e in o['etapes']}
    commun = ("La sélection de l'algo", 'gamesetalgo.com', '18+ · Jouer comporte des risques', '09 74 75 13 13')
    for mode, sous_titre, dedans, dehors in (
            ('victoire', 'Victoire · jeudi 17 décembre', ('VICTOIRE', 'Valerio Aboian gagne', 'Dan Durand gagne', 'cote 1,72',
                                                         'cote 1,90', 'Challenger'), ('NOMBRE DE JEUX', 'ACES', 'COMBINÉ', 'plus de 18,5 jeux')),
            ('jeux', 'Nombre de jeux · jeudi 17 décembre', ('NOMBRE DE JEUX', 'plus de 18,5 jeux', 'cote 1,66', 'WTA'),
             ('VICTOIRE', 'Valerio Aboian gagne', 'aces dans le match', 'COMBINÉ')),
            ('aces', 'Aces · jeudi 17 décembre', ('ACES', 'moins de 4,5 aces dans le match'),
             ('VICTOIRE', 'plus de 18,5 jeux', 'cote ', 'COMBINÉ')),
            ('combine', 'Combiné · jeudi 17 décembre', ('COMBINÉ', 'Valerio Aboian gagne', 'plus de 18,5 jeux', 'cote 2,86'),
             ('VICTOIRE', 'NOMBRE DE JEUX', 'Dan Durand gagne', 'aces dans le match'))):
        t = E[mode]
        for s in commun + (sous_titre,) + dedans:
            assert s in t, (mode, s)
        for s in dehors:
            assert s not in t, (mode, s)
        for s in t.split(' | '):
            b = s.lower()
            assert '%' not in b and 'réussite' not in b and 'cote juste' not in b and 'pinnacle' not in b, s
            assert 'sur 412 cas' not in b and '1,56' not in b, s
    assert E['inconnue'] == ''                                                     # mode inconnu : rien de dessiné
    assert o['TELECH'] == ['selection-2026-12-17-victoire.png', 'selection-2026-12-17-jeux.png',
                           'selection-2026-12-17-aces.png', 'selection-2026-12-17-combine.png', 'selection-2026-12-17.png']
    tailles = o['TAILLES']
    assert tailles[-1] == [1080, 1350]                                             # toute la sélection : inchangée
    for w, h in tailles[:4]:
        assert w == 1080 and 1080 <= h <= 1350


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_boutons_dans_les_en_tetes(tmp_path):
    rs = I[I.index('function rendSelection(){'):I.index(DEBUT)]
    js = """const el = { innerHTML: '' }; const document = { getElementById: () => el };
const esc = s => String(s); const t = k => k === 'cf_etat' ? {} : k; const loc = () => 'fr-FR'; const CF_ICONE = {};
let SELECTION = """ + json.dumps(_vue(aces=False), ensure_ascii=False) + ";\n" + rs + """
rendSelection(); console.log(JSON.stringify(el.innerHTML));"""
    f = tmp_path / 'rend.js'
    f.write_text(js, encoding='utf-8')
    h = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True, timeout=60).stdout)
    assert h.count('data-cfimg="tout"') == 1
    for cle in ('victoire', 'jeux', 'combine'):
        assert h.count(f'data-cfimg="{cle}">📤 Image</button>') == 1, cle
    assert 'data-cfimg="aces"' not in h                                           # catégorie vide : pas de bouton
    assert h.index('data-cfimg="victoire"') < h.index('🎾 Nombre de jeux') < h.index('data-cfimg="jeux"')


def test_page_reste_propre():
    assert I.count('href="methode.html"') == 2 and 'capture' not in I
    b = _bloc()
    assert 'HMIN: 1080' in b and 'function cfImgHauteur(g, I, mode)' in b and 'cfImgBlocs(I, mode); if (!X.blocs.length) return fin();' in b
    for interdit in ('fetch(', 'http', 'XMLHttpRequest', 'import(', '<script', 'src='):
        assert interdit not in b, interdit
    i = I.index('// 01/12/2026 (paquet 599, Lucas)')
    bout = I[i:I.index(FIN, i)].lower().replace('paquet', '')
    for mot in ('pinnacle', 'cote', 'marché', 'pari', 'odds', 'mise', 'value'):
        assert mot not in bout, mot
