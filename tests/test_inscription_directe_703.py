"""Paquet 703 — sans compte, toucher un match verrouillé à venir ouvre directement l'inscription."""
from pathlib import Path

R = Path(__file__).resolve().parents[1]
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_inscription_directe():
    assert 'function inscriptionDirecte(uid, e){' in P
    assert "if (inscriptionDirecte(a.dataset.uid, e)) return;\n  if (ouvrirMatch(a.dataset.uid)) e.preventDefault();" in P   # liste des matchs
    assert 'if (inscriptionDirecte(a.dataset.uid, e)) return; mdjDeplie = true;' in P                                   # « Trouve-moi des matchs »
    assert "ouvrirCompte('inscription', t(GOOGLE ? 'verrou_ins_msg' : 'verrou_ins_msg2'), true);" in P
    for k in ('verrou_ins_msg', 'verrou_ins_msg2'):
        assert P.count(k + ':') == 2, k
    assert "'verrou_inscription'" in V and "verrou_inscription: 'matchs verrouillés → inscription ouverte'" in V
