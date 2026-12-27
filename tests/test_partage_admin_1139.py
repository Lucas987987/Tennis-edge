# -*- coding: utf-8 -*-
"""1139 (27/12/2026, captures de Lucas) : images de partage aux trois sports ; « Admin » dans le menu sur téléphone."""
import os
import struct

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def test_images_de_partage():
    for n in ('partage.png', 'partage-ticket.png'):
        b = open(os.path.join(R, 'algo', n), 'rb').read()
        assert b[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', b[16:24]) == (1200, 630) and len(b) < 300000, n
    assert 'content="https://gamesetalgo.com/partage-ticket.png"' in lire('algo', 'ticket.html')
    assert "'/partage-ticket.png': 'partage-ticket.png'" in lire('workers', 'algo', 'worker.js')


def test_admin_dans_le_menu_sur_telephone():
    p = lire('algo', 'index.html')
    f = p[p.index('function lienAdmin(){'):]
    f = f[:f.index('\n}\n')]
    assert "getElementById('menu-sp')" in f and 'class="mn-admin" href="/compte/admin"' in f
    assert '#b-admin{display:none}' in p and '.mn-arena,.mn-admin{display:none!important}' in p
