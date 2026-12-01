#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sceau.py — LES PRONOSTICS SCELLÉS (30/11/2026, paquet 597, Lucas : « mettre en avant » le travail de l'algo ; principe
validé : « Oui »).

But : prouver à tout le monde que les % de l'algo ne sont jamais retouchés après coup, sans dévoiler aux visiteurs les %
des matchs à venir (réservés à l'accès Plus).

  sceller  À chaque passage des pronostics : le texte de TOUS les % affichés pour les matchs pas encore commencés
           (ATP, WTA, Challenger ; une ligne « uid;% du 1er joueur », triées) reçoit son empreinte SHA-256.
             • l'empreinte (64 caractères, ne dévoile rien) part TOUT DE SUITE dans le dépôt public et sur le site :
               algo/sceaux.json (horodatage, empreinte, nombre de matchs) ; l'historique git la date publiquement ;
             • le texte scellé reste au coffre privé R2 (prive/sceaux/<jour>.json), jamais dans git.
           Rien de neuf (mêmes matchs, mêmes %) : pas de nouveau sceau.
  reveler  Quand TOUS les matchs d'une journée de sceaux sont commencés depuis au moins MARGE_H heures (et qu'aucun
           n'est annoncé plus tard sur le site : match retardé), les textes de cette journée sont publiés
           (algo/sceaux/<jour>.json.gz). N'importe qui peut alors recalculer l'empreinte (sha256sum, ou le bouton
           « Vérifier » du site) : identique = rien n'a été changé après le sceau.
Jamais de cote. Le journal Actions n'affiche que des nombres. Un échec ne bloque jamais la publication des pronostics.
Usage : python scripts/sceau.py sceller|reveler [racine]
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

PARIS = ZoneInfo('Europe/Paris')
PREFIXE = 'prive/sceaux/'
INDEX = 'algo/sceaux.json'
DOSSIER = 'algo/sceaux'
CIRCUITS = ('ATP', 'WTA', 'CH')
MARGE_H = 6
GARDE_JOURS = 90
CHERCHE_JOURS = 10
ENTETE = 'Game Set Algo — pronostics scellés'


def maintenant_utc():
    return dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)


def iso(t):
    return t.strftime('%Y-%m-%dT%H:%MZ')


def _debut(s):
    """« AAAA-MM-JJTHH:MM » (UTC) → datetime UTC, ou None."""
    try:
        return dt.datetime.strptime(str(s)[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def a_venir(doc, t):
    """[(uid, p_home, début)] des matchs pas encore commencés qui ont un % affiché, triés par uid."""
    out = {}
    for m in (doc or {}).get('matchs') or []:
        d, p = _debut(m.get('debut')), m.get('p_home')
        if m.get('circuit') not in CIRCUITS or not m.get('uid') or d is None or d <= t or p is None:
            continue
        try:
            out[m['uid']] = (float(p), str(m['debut'])[:16])
        except (TypeError, ValueError):
            continue
    return [(u, p, d) for u, (p, d) in sorted(out.items())]


def corps(lignes):
    return ''.join(f'{u};{p:.4f}\n' for u, p, _ in lignes)


def contenu(lignes, t):
    """Le texte scellé : en-tête, horodatage, puis une ligne par match."""
    return f'{ENTETE}\nle {iso(t)}\nuid;% de l\'algo pour le 1er joueur\n' + corps(lignes)


def empreinte(texte):
    return hashlib.sha256(texte.encode('utf-8')).hexdigest()


def jour_paris(t):
    return t.astimezone(PARIS).date().isoformat()


def lire_json(chemin, defaut):
    try:
        with open(chemin, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def ecrire_json(chemin, doc):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')


def ajouter(index, prive, lignes, t):
    """Ajoute un sceau (index public, journée privée). Renvoie le sceau, ou None si rien n'a changé depuis le dernier."""
    if not lignes:
        return None
    c = contenu(lignes, t)
    cle = empreinte(corps(lignes))
    der = (index.get('sceaux') or [None])[0]
    if der and der.get('cle') == cle:
        return None
    s = {'le': iso(t), 'empreinte': empreinte(c), 'n': len(lignes), 'jour': jour_paris(t), 'revele': False, 'cle': cle}
    index['sceaux'] = [s] + (index.get('sceaux') or [])
    prive.setdefault('sceaux', []).append({'le': s['le'], 'empreinte': s['empreinte'], 'contenu': c,
                                           'debuts': {u: d for u, _, d in lignes}})
    return s


def elaguer(index, t):
    limite = (t - dt.timedelta(days=GARDE_JOURS)).date().isoformat()
    index['sceaux'] = [s for s in index.get('sceaux') or [] if s.get('jour', '') >= limite]


def revelable(prive, t, reports):
    """Tous les matchs de la journée commencés depuis MARGE_H heures, et aucun annoncé plus tard (retardé)."""
    seuil = t - dt.timedelta(hours=MARGE_H)
    for s in prive.get('sceaux') or []:
        for u, d in (s.get('debuts') or {}).items():
            fins = [x for x in (_debut(d), _debut(reports.get(u) or '')) if x is not None]
            if not fins or max(fins) > seuil:
                return False
    return bool(prive.get('sceaux'))


def reports_du_site(doc):
    """{uid: début annoncé} de tous les matchs à l'affiche (site complet)."""
    return {m['uid']: m.get('debut') for m in (doc or {}).get('matchs') or [] if m.get('uid') and m.get('debut')}


def _r2():
    try:
        import r2_io
        return r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        return None


def sceller(racine, r2, t=None):
    t = t or maintenant_utc()
    doc = lire_json(os.path.join(racine, 'algo', 'donnees.json'), {})
    lignes = a_venir(doc, t)
    index = lire_json(os.path.join(racine, INDEX), {'sceaux': []})
    cle_r2 = PREFIXE + jour_paris(t) + '.json'
    got = r2.get_with_etag(cle_r2)
    prive, etag = (json.loads(got[0]), got[1]) if got else ({'jour': jour_paris(t), 'sceaux': []}, None)
    s = ajouter(index, prive, lignes, t)
    if not s:
        print(f'Sceau : rien de neuf ({len(lignes)} matchs à venir).')
        return 0
    data = json.dumps(prive, ensure_ascii=False).encode('utf-8')
    if etag:
        r2.put(cle_r2, data, if_match=etag, content_type='application/json')
    else:
        r2.put(cle_r2, data, create_only=True, content_type='application/json')
    elaguer(index, t)                      # le texte est au coffre AVANT que l'empreinte ne parte au dépôt public
    index['maj'] = iso(t)
    ecrire_json(os.path.join(racine, INDEX), index)
    print(f'Sceau : {s["n"]} matchs scellés.')
    return 0


def reveler(racine, r2, t=None):
    t = t or maintenant_utc()
    doc = lire_json(os.path.join(racine, 'algo', 'donnees.json'), {})
    reports = reports_du_site(doc)
    index = lire_json(os.path.join(racine, INDEX), {'sceaux': []})
    jours = sorted({s['jour'] for s in index.get('sceaux') or [] if not s.get('revele')})
    limite = (t - dt.timedelta(days=CHERCHE_JOURS)).date().isoformat()
    n = 0
    for j in jours:
        if j < limite or j >= jour_paris(t):
            continue
        got = r2.get(PREFIXE + j + '.json')
        if not got:
            continue
        prive = json.loads(got)
        if not revelable(prive, t, reports):
            continue
        sortie = os.path.join(racine, DOSSIER, j + '.json.gz')
        os.makedirs(os.path.dirname(sortie), exist_ok=True)
        publics = [{'le': x['le'], 'empreinte': x['empreinte'], 'contenu': x['contenu']} for x in prive['sceaux']]
        texte = json.dumps({'jour': j, 'sceaux': publics}, ensure_ascii=False, separators=(',', ':'))
        with open(sortie, 'wb') as f:
            f.write(gzip.compress(texte.encode('utf-8'), mtime=0))
        faits = {x['empreinte'] for x in prive['sceaux']}
        for s in index['sceaux']:
            if s['jour'] == j and s['empreinte'] in faits:
                s['revele'] = True
        n += 1
    if n:
        ecrire_json(os.path.join(racine, INDEX), index)
    print(f'Sceaux révélés : {n} journée(s).')
    return 0


def main(argv):
    action = argv[0] if argv else ''
    racine = argv[1] if len(argv) > 1 else '.'
    if action not in ('sceller', 'reveler'):
        print('Usage : sceau.py sceller|reveler [racine]')
        return 2
    r2 = _r2()
    if r2 is None:
        print('Sceau : coffre R2 indisponible, rien fait.')
        return 1
    return (sceller if action == 'sceller' else reveler)(racine, r2)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
