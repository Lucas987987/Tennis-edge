"""819 : « Pages » vert mais aucune page de match neuve depuis le 742 — scripts/pages_seo.py importe actus_gc, absent du
sparse-checkout de pages.yml (ModuleNotFoundError avalé par « || echo ::warning:: »). Garde-fou : chaque script lancé par
pages.yml trouve tous ses imports de premier niveau (scripts/, simulateur/) dans le sparse-checkout."""
import pathlib
import re

R = pathlib.Path(__file__).resolve().parents[1]
W = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')


def extraits():
    bloc = W.split('sparse-checkout: |', 1)[1]
    lignes = []
    for l in bloc.splitlines()[1:]:
        if l.strip() and not l.startswith(' ' * 12):
            break
        lignes.append(l.strip().lstrip('/'))
    return {x for x in lignes if x}


def imports_locaux(f, vus):
    if f in vus:
        return
    vus.add(f)
    src = (R / f).read_text(encoding='utf-8')
    for m in re.findall(r'^(?:import|from)\s+([A-Za-z_]\w*)', src, re.M):      # premier niveau seulement
        for d in ('scripts', 'simulateur'):
            if (R / d / f'{m}.py').exists() and (d == f.split('/')[0] or f"'{d}'" in src or f'"{d}"' in src or d == 'scripts'):
                imports_locaux(f'{d}/{m}.py', vus)
                break


def test_imports_de_pages_dans_le_sparse_checkout():
    pris = extraits()
    lances = set(re.findall(r'python3? (scripts/[\w]+\.py)', W))
    assert 'scripts/pages_seo.py' in lances and 'scripts/actus_gc.py' in pris
    manquants = set()
    for s in lances:
        vus = set()
        imports_locaux(s, vus)
        manquants |= {f for f in vus if f not in pris and not any(f.startswith(p.rstrip('/') + '/') for p in pris)}
    assert not manquants, f'absents du sparse-checkout de pages.yml : {sorted(manquants)}'
