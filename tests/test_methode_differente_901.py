"""901 (12/12/2026, Lucas : « on peut dire pourquoi tous les modèles se ressemblent alors que le nôtre est différent »)
— page « Comment l’algo calcule ses % » : après l'étape 3, deux colonnes (la plupart des modèles / Game Set Algo), en français et
en anglais. Jamais « cote », « marché », « odds », « market » sur le site public : on parle des « prix déjà affichés »."""
import pathlib
import re

M = (pathlib.Path(__file__).resolve().parent.parent / 'algo/methode.html').read_text(encoding='utf-8')


def test_section():
    assert "(i === 2 ? diffAlgo(T.diff) : '')" in M and 'function diffAlgo(D){' in M
    assert M.count("diff: { t: ") == 2 and '<div class="diff" id="different">' in M
    assert "Pourquoi l’algo ne ressemble pas aux autres" in M and "Why the algorithm doesn’t look like the others" in M


def test_vocabulaire():
    bloc = ''.join(re.findall(r"diff: \{.*?\},\n", M, re.S))
    assert bloc.count('fin:') == 2
    for mot in ('cote', 'marché', 'odds', 'market', 'pinnacle', 'value', 'pari', 'bet'):
        assert mot not in bloc.lower(), mot
