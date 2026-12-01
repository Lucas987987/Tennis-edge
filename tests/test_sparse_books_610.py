"""610 : l'étude 592 tombait (« Tennis_Edge_Lab/books.py » absent du checkout partiel : backtest_pronostic → nos_resultats
l'importe). Garde-fou : tout workflow qui lance un script de simulateur/ important backtest_pronostic ou nos_resultats
doit récupérer Tennis_Edge_Lab/books.py."""
import glob
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_books_present_quand_il_le_faut():
    manque = []
    for w in glob.glob(os.path.join(R, '.github', 'workflows', '*.yml')):
        s = open(w, encoding='utf-8').read()
        m = re.search(r'sparse-checkout: \|\n((?:\s+/.*\n)+)', s)
        if not m or '/simulateur/' not in m.group(1):
            continue
        sp = m.group(1)
        if 'Tennis_Edge_Lab/books.py' in sp or re.search(r'^\s+/Tennis_Edge_Lab/\s*$', sp, re.M):
            continue
        for x in re.findall(r'python3? (simulateur/\w+\.py)', s):
            f = os.path.join(R, x)
            if os.path.exists(f) and re.search(r'import (backtest_pronostic|nos_resultats)', open(f, encoding='utf-8').read()):
                manque.append((os.path.basename(w), x))
    assert not manque, manque
