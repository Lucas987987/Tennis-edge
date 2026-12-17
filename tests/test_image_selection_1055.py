"""1055 (17/12/2026, Lucas : « que je puisse avoir une image si je veux partager la proposition de paris mais sans le %
de réussite ») — bouton « 📤 Image à partager » de la section privée « Confiance du jour » : image PNG 1080×1350 dessinée
dans le navigateur (toile, sans bibliothèque ni requête), textes venus de S.image ; jamais de %, de réussite, de cote
juste ni de nom de book ; partage du fichier (Android) sinon téléchargement."""
import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ICI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / 'simulateur'))
import selection_du_jour as SD  # noqa: E402

I = (ICI.parent / 'algo' / 'index.html').read_text(encoding='utf-8')
DEBUT, FIN = '// 17/12/2026 (1055, Lucas', '// 23/11/2026 (paquet 380)'


def _bloc():
    return I[I.index(DEBUT):I.index(FIN)]


def test_morceaux_de_page():
    b = _bloc()
    assert "W: 1080, H: 1350, bg: '#0E0A24'" in b and "acc: '#D4FF3A'" in b and '"Barlow Condensed"' in b
    assert "navigator.share({ files: [f] })" in b and 'a.download = nom' in b and "c.toBlob(" in b
    assert "closest('button[data-cfimg]')" in b and '!SELECTION || !SELECTION.image' in b   # administrateur seulement
    for interdit in ('fetch(', 'http', 'XMLHttpRequest', 'import(', '<script', 'src='):
        assert interdit not in b, interdit                                          # aucune requête, aucune bibliothèque
    rs = I[I.index('function rendSelection(){'):I.index(DEBUT)]
    # 1056 : le bouton du combiné (sous le ticket) devient celui de l'en-tête de chaque catégorie, combiné compris
    assert 'data-cfimg="tout">${esc(S.image.bouton' in rs and 'data-cfimg="${esc(b.cle)}">${esc(S.image.bouton_categorie' in rs
    assert 'data-cfimg="combine"' not in rs
    assert "${b.total.prix ? ' · ' + esc(b.total.prix) : ''}" in rs
    # 599 : le code de la section ne contient pas le vocabulaire des paris (tous les textes viennent du fichier privé)
    i = I.index('// 01/12/2026 (paquet 599, Lucas)')
    bout = I[i:I.index(FIN, i)].lower().replace('paquet', '')
    for mot in ('pinnacle', 'cote', 'marché', 'pari', 'odds', 'mise', 'value'):
        assert mot not in bout, mot
    assert I.count('href="methode.html"') == 2 and 'capture' not in I


def _image():
    x = lambda rub, uid, h, a, pari, **kw: dict({'rubrique': rub, 'uid': uid, 'debut': '2026-12-17T14:00:00+00:00',  # noqa: E731
                                                 'circuit': 'ATP', 'tournoi': 'T', 'home': h, 'away': a, 'pari': pari,
                                                 'p_algo': 0.6, 'reussite': 0.64, 'n_reussite': 412, 'cote_juste': 1.56}, **kw)
    v = x('victoire', 'v1', 'Valerio Aboian', 'Bob Brun', 'Valerio Aboian gagne', cote_pinnacle=1.72, p_pinnacle=0.57)
    w = x('victoire', 'v2', 'Cid Coste', 'Dan Durand', 'Dan Durand gagne', cote_pinnacle=1.9, p_pinnacle=0.51, circuit='CH')
    j = x('jeux', 'j1', 'Eva Ernst', 'Fay Fox', 'plus de 18,5 jeux', circuit='WTA')
    a = x('aces', 'a1', 'Gus Grand', 'Hal Hart', 'moins de 4,5 aces dans le match')
    S = {'jour': '2026-12-17', 'victoire': [v, w], 'jeux': [j], 'aces': [a],
         'combine': {'jambes': [dict(v, score=0.74), dict(w, score=0.72)], 'reussite': 0.53, 'cote_juste': 1.88}}
    V = SD.vue_site(S, {}, True, [S], {}, {}, dt.datetime(2026, 12, 17, 9, 0, tzinfo=dt.timezone.utc))
    return V


BOUCHONS = r"""
const TEXTES = [], PARTAGES = [], TELECH = [];
const pxDe = f => +((/(\d+(?:\.\d+)?)px/.exec(f) || [0, 20])[1]);
function toile(){ const g = { font: '10px Barlow', fillStyle: '', strokeStyle: '', lineWidth: 1, textAlign: 'left',
  fillRect(){}, beginPath(){}, moveTo(){}, arcTo(){}, closePath(){}, fill(){}, stroke(){}, arc(){},
  createRadialGradient(){ return { addColorStop(){} }; },
  fillText(s){ TEXTES.push(String(s)); }, measureText(s){ return { width: String(s).length * pxDe(this.font) * 0.5 }; } };
  return { width: 0, height: 0, getContext(){ return g; }, toBlob(cb){ cb({ taille: 1 }); } }; }
let SELECTION = null;
const LISTE = [];
const document = { fonts: { load: () => Promise.resolve() }, body: { appendChild(){} },
  addEventListener(t, f){ LISTE.push(f); },
  createElement(t){ return t === 'canvas' ? toile() : { click(){ TELECH.push(this.download); }, remove(){} }; } };
const URL = { createObjectURL: () => 'blob:x', revokeObjectURL(){} };
class File { constructor(p, n, o){ this.name = n; this.type = o.type; } }
let PEUT = true;
const navigator = { canShare: () => PEUT, share: o => { PARTAGES.push(o.files[0].name); return Promise.resolve(); } };
const setTimeout = () => 0;
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_texte_dessine_sans_pourcentage_ni_reussite(tmp_path):
    V = _image()
    pollue = json.loads(json.dumps(V['image']))
    pollue['rubriques'][0]['lignes'][0]['choix'] = 'Valerio Aboian gagne · 64 % de réussite'   # le garde-fou de la page
    pollue['rubriques'][1]['lignes'][0]['prix'] = 'cote juste 1,56'
    js = BOUCHONS + _bloc() + f"""
const V = {json.dumps(V, ensure_ascii=False)}, P = {json.dumps(pollue, ensure_ascii=False)};
SELECTION = V;
const etapes = [];
imageSelection(V.image, 'tout', () => {{
  etapes.push({{ mode: 'tout', textes: TEXTES.splice(0) }});
  PEUT = false;
  imageSelection(V.image, 'combine', () => {{
    etapes.push({{ mode: 'combine', textes: TEXTES.splice(0) }});
    imageSelection(P, 'tout', () => {{
      etapes.push({{ mode: 'pollue', textes: TEXTES.splice(0) }});
      console.log(JSON.stringify({{ etapes, PARTAGES, TELECH }}));
    }});
  }});
}});
"""
    f = tmp_path / 'img.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True, timeout=60).stdout)
    tout, comb, pol = (e['textes'] for e in o['etapes'])
    for textes in (tout, comb, pol):
        assert textes
        for s in textes:
            b = s.lower()
            assert '%' not in b and 'réussite' not in b and 'cote juste' not in b and 'pinnacle' not in b, s
            assert 'sur 412 cas' not in b and '1,56' not in b and '1,88' not in b, s
    j = ' | '.join(tout)
    for attendu in ("La sélection de l'algo", 'Jeudi 17 décembre', 'VICTOIRE', 'NOMBRE DE JEUX', 'ACES', 'COMBINÉ',
                    'Valerio Aboian – Bob Brun', 'Valerio Aboian gagne', 'plus de 18,5 jeux', 'cote 1,72', 'cote 3,27',
                    '15:00', 'Challenger', 'gamesetalgo.com', '18+ · Jouer comporte des risques'):
        assert attendu in j, attendu
    assert '09 74 75 13 13' in j and '(appel non surtaxé).' in j
    jc = ' | '.join(comb)
    # 1056 : l'image du combiné suit la charte des catégories (« La sélection de l'algo », « Combiné · Jeudi 17 décembre »)
    assert "La sélection de l'algo" in jc and 'Combiné · jeudi 17 décembre' in jc and 'cote 3,27' in jc
    assert 'VICTOIRE' not in jc and 'plus de 18,5 jeux' not in jc
    assert tout.count('Valerio Aboian gagne') == 2 and pol.count('Valerio Aboian gagne') == 1   # pollué : jamais dessiné
    assert o['PARTAGES'] == ['selection-2026-12-17.png']                             # Android : partage du fichier
    assert o['TELECH'] == ['selection-2026-12-17-combine.png', 'selection-2026-12-17.png']   # sinon téléchargement


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_page_sans_image_sans_bouton(tmp_path):
    """Sans S.image (fichier privé absent ou image refusée côté Python), aucun bouton et le clic ne fabrique rien."""
    rs = I[I.index('function rendSelection(){'):I.index(DEBUT)]
    assert "${S.image ? `<p style=\"margin:10px 0\"><button" in rs and 'S.image && S.image.categories && b.cle' in rs   # 1056
    js = BOUCHONS + _bloc() + """
let n = 0; const vieux = imageSelection;
const clic = { target: { closest: () => ({ disabled: false, dataset: { cfimg: 'tout' } }) } };
LISTE.forEach(f => f(clic));
console.log(JSON.stringify({ textes: TEXTES.length, partages: PARTAGES.length, telech: TELECH.length }));
"""
    f = tmp_path / 'vide.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True, timeout=60).stdout)
    assert o == {'textes': 0, 'partages': 0, 'telech': 0}
    assert os.path.basename(__file__).endswith('_1055.py')
