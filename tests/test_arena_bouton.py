# -*- coding: utf-8 -*-
"""24/11/2026 (paquet 408, Lucas) — le bouton Arena ne mène plus vers l'ancienne page en construction.
29/11/2026 (paquet 556, Lucas : « l'Arena deviendrait un « Défie l'algo » ») — il ouvre /arena (Défie l'algo)."""
import pathlib

PAGE = (pathlib.Path(__file__).resolve().parent.parent / 'algo/index.html').read_text(encoding='utf-8')


def test_arena_mene_au_defi():
    assert 'Tennis-edge/arena' not in PAGE and 'href="https://lucas987987.github.io' not in PAGE
    assert '<a class="arena-nav" id="b-arena" href="/arena"><span class="ab-long" data-t="arena_btn">' in PAGE
    assert PAGE.count('arena_btn:') == 2 and 'arena_msg:' not in PAGE and 'id="arena-bulle"' not in PAGE
    assert "Arena · Défie l'algo" in PAGE and 'Arena · Beat the algo' in PAGE
