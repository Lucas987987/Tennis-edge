"""1159 : être cité par les IA — questions fréquentes visibles et balisées (FAQPage) sur la page de l'Open, llms.txt à jour."""
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402

INTERDITS = [r'march[ée]', r'pinnacle', r'\bvalue\b', r'parier', r'bookmaker', r'\bcotes?\b', r'\bodds\b', r'\bmarket']


def faq_ld(h):
    for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
        d = json.loads(x)
        if d.get('@type') == 'FAQPage':
            return d
    return None


def test_1159_faq_visible_et_balisee():
    g = PS.GRANDS_CHELEMS[0]
    for L, jour in (('fr', '2027-01-05'), ('en', '2027-01-05')):
        h = PS.page_grand_chelem(g, PS.Site([]), L, jour)
        d = faq_ld(h)
        assert d and len(d['mainEntity']) == 5
        txt = h.replace('&#x27;', "'")
        for q in d['mainEntity']:                                 # chaque question balisée est écrite dans la page
            assert q['name'] in txt and q['acceptedAnswer']['text'][:60] in txt
        tout = json.dumps(d, ensure_ascii=False)
        assert 'Carlos Alcaraz' in tout and 'Elena Rybakina' in tout and 'Melbourne Park' in tout
        assert ('4,99 €' in tout) if L == 'fr' else ('€4.99' in tout)
        for x in INTERDITS:
            assert not re.search(x, tout, re.I), x
        assert h.index('gc-faq') < h.index('compte=inscription')
    apres = faq_ld(PS.page_grand_chelem(g, PS.Site([]), 'fr', '2027-02-02'))
    assert '4,99' not in json.dumps(apres, ensure_ascii=False)     # le pass n'est plus en vente : plus mentionné


def test_1159_llms_txt():
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    i = w.index('export const LLMS_TXT = `') + len('export const LLMS_TXT = `')
    t = w[i:w.index('`;', i)]
    assert "## Open d'Australie 2027" in t and '/grand-chelem/open-australie-2027/mon-tableau' in t
    assert '/en/grand-chelem/open-australie-2027' in t and 'sans renouvellement automatique' not in t
    assert "PASS_OPEN_JUSQU_AU = '2027-01-31'" in open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "vente_jusqu_au: '2027-01-31T22:59:59Z'" in open(os.path.join(R, 'workers', 'algo', 'comptes.js'), encoding='utf-8').read()
