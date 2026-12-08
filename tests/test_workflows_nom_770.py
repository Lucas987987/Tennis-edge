"""770 : un « name: » de workflow ou d'étape ne doit jamais contenir « : » sans guillemets (YAML invalide : GitHub
n'affiche alors que le chemin du fichier et ne lance plus rien — panne du 08/12 sur basket_quotidien.yml)."""
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]


def test_noms_sans_deux_points_nus():
    fautes = []
    for f in sorted((R / '.github' / 'workflows').glob('*.yml')):
        for i, ligne in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', ligne)
            if not m:
                continue
            v = m.group(1).strip()
            if v[:1] in ('"', "'"):
                continue
            v = v.split(' #')[0]
            if ': ' in v or v.endswith(':'):
                fautes.append(f'{f.name}:{i}')
    assert not fautes, fautes
