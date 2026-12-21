#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
coffre_clv_1109.py — 1109 (21/12/2026, Lucas : « enlève du dépôt les cotes Pinnacle publiques ») : MIGRATION SANS PERTE
de clv_history/ (courbes complètes du book de référence, ≈ 122 Mo de partitions mensuelles) vers le coffre R2 privé.

Le paquet 1109 retire clv_history/ du dépôt au moment où il est appliqué (SUPPRIMER.txt). Les partitions sont donc
lues dans l'HISTORIQUE GIT : le dernier commit qui touche clv_history/ (git log -1 -- clv_history/) — s'il ne contient
plus le dossier (c'est le commit qui l'a retiré), son parent. Si clv_history/ est encore (ou de nouveau) dans HEAD, ou
si un autre retrait existe, ces versions sont lues aussi et FUSIONNÉES (ajout seul : aucune ligne perdue).

Pour chaque fichier (partitions clv_history_AAAA-MM[_n].jsonl et MIGRATION.json) :
  1. envoi au coffre sous prive/clv_history/<nom> (scripts/clv_prive.py : fusion par lignes, écriture conditionnelle) ;
  2. RELECTURE : la copie du coffre doit être identique au contenu git (sha256 et nombre de lignes égaux), ou le
     prolonger (lignes ajoutées par fetch_clv après la migration) ; sinon échec ;
  3. contrôle contre MIGRATION.json (migration d'origine du 15/10/2026) : chaque partition listée doit commencer par
     les octets notés (sha256, lignes) et la concaténation des partitions doit redonner l'ancien clv_history.jsonl
     (sha256, lignes). Un écart (réparation manuelle passée) n'empêche pas la copie, il est compté et signalé.
Si tout est vérifié : MARQUEUR prive/clv_history/_migration_1109.json (empreintes git et coffre de chaque fichier,
contrôles). Sans ce marqueur, aucun rédacteur n'écrit au coffre (scripts/clv_prive.py).

IDEMPOTENT : relancé, il relit l'historique git ; si le marqueur décrit déjà ces mêmes contenus (sha256 git) et que le
coffre les a toujours (tailles), rien n'est téléchargé ni réécrit. --verifier : relecture complète du coffre quand même.

pin_cotes (même paquet) : le champ quitte Tennis_Edge_Lab/live/pronostics_resultats.json. Ses valeurs (premier
pronostic figé de chaque match, octobre 2026) restent dans le journal des pronostics ; une copie de sûreté va au
coffre : prive/pin_cotes/pin_cotes_1109.json ({uid: valeurs}), lue dans HEAD:simulateur/pronostics_log.jsonl,
vérifiée par relecture. « tirer-pin-cotes » la rapatrie hors git (simulateur/pin_cotes_prives.json, ignoré par git)
pour simulateur/etude_desaccords_marche.py.

Journal d'Actions public : des NOMBRES seulement (lancé par scripts/discret.py).

Usage : python scripts/coffre_clv_1109.py migrer [--verifier] [--racine R] | tirer-pin-cotes [--racine R]
"""
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import clv_prive as CP  # noqa: E402
import r2_io  # noqa: E402

PAQUET = 1109
CLE_PIN = 'prive/pin_cotes/pin_cotes_1109.json'
LOG_PRONOSTICS = 'simulateur/pronostics_log.jsonl'
PIN_LOCAL = os.path.join('simulateur', 'pin_cotes_prives.json')


def _sha(data):
    return hashlib.sha256(data or b'').hexdigest()


def _git(racine, *args):
    r = subprocess.run(['git', '-C', racine, *args], capture_output=True)
    if r.returncode:
        raise RuntimeError('git ' + args[0])
    return r.stdout


def _arbre(racine, commit):
    """Noms des fichiers de la famille dans clv_history/ au commit donné."""
    try:
        sortie = _git(racine, 'ls-tree', '-r', '--name-only', commit, '--', CP.DOSSIER + '/').decode('utf-8', 'replace')
    except RuntimeError:
        return []
    out = []
    for p in sortie.splitlines():
        n = p[len(CP.DOSSIER) + 1:] if p.startswith(CP.DOSSIER + '/') else ''
        if n and '/' not in n and CP.est_fichier(n):
            out.append(n)
    return out


def commits_sources(racine):
    """Commits dont le contenu de clv_history/ est à recopier, du plus récent état final au moins sûr. Lève
    RuntimeError si l'historique n'en contient aucun (extrait trop court ?)."""
    def un(args):
        try:
            return _git(racine, 'log', '-1', '--format=%H', *args, '--', CP.DOSSIER + '/').decode().strip()
        except RuntimeError:
            return ''
    out = []
    dernier = un([])
    if dernier:
        out.append(dernier if _arbre(racine, dernier) else dernier + '^')
    retrait = un(['--diff-filter=D'])
    if retrait:
        out.append(retrait + '^')
    if _arbre(racine, 'HEAD'):
        out.append('HEAD')
    vus, res = set(), []
    for c in out:
        try:
            sha = _git(racine, 'rev-parse', '--verify', '-q', c + '^{commit}').decode().strip()
        except RuntimeError:
            continue
        if sha and sha not in vus and _arbre(racine, sha):
            vus.add(sha)
            res.append(sha)
    if not res:
        raise RuntimeError("historique git sans clv_history/ (extrait trop court ? fetch-depth: 0 attendu)")
    return res


def versions_git(racine):
    """({nom: octets fusionnés}, [commits]) — le premier commit fait la base, les autres n'ajoutent que des lignes."""
    commits = commits_sources(racine)
    out = {}
    for c in commits:
        for nom in _arbre(racine, c):
            data = _git(racine, 'cat-file', 'blob', f'{c}:{CP.DOSSIER}/{nom}')
            if nom not in out:
                out[nom] = data
            elif CP.est_partition(nom):
                out[nom] = CP.fusion(out[nom], data)
    return out, commits


def controle_migration(versions):
    """Contrôle contre MIGRATION.json (git). Rend {'listees', 'conformes', 'ancien_fichier', 'present'}."""
    res = {'present': False, 'listees': 0, 'conformes': 0, 'ancien_fichier': None}
    brut = versions.get('MIGRATION.json')
    if not brut:
        return res
    try:
        m = json.loads(brut.decode('utf-8'))
    except ValueError:
        return res
    res['present'] = True
    for p in m.get('partitions') or []:
        res['listees'] += 1
        data = versions.get(p.get('fichier')) or b''
        tete = data[:int(p.get('octets') or 0)]
        if len(tete) == p.get('octets') and _sha(tete) == p.get('sha256') and tete.count(b'\n') == p.get('lignes'):
            res['conformes'] += 1
    taille = m.get('legacy_size')
    if taille:
        concat = b''.join(versions[n] for n in sorted((n for n in versions if CP.est_partition(n)), key=CP.ordre))
        tete = concat[:int(taille)]
        res['ancien_fichier'] = (len(tete) == taille and _sha(tete) == m.get('legacy_sha256')
                                 and tete.count(b'\n') == m.get('legacy_lignes'))
    return res


def _deja_fait(marque, versions, liste):
    if not marque or marque.get('paquet') != PAQUET:
        return False
    f = marque.get('fichiers') or {}
    if set(f) != set(versions):
        return False
    for nom, data in versions.items():
        e = f.get(nom) or {}
        if e.get('sha256_git') != _sha(data) or liste.get(nom, -1) < len(data):
            return False
    return True


def verifier_un(r2, nom, data):
    """Relecture : (statut, octets du coffre). statut : identique | prolonge | fusionne | echec."""
    got = r2.get_with_etag(CP.cle(nom))
    if got is None:
        return 'echec', None
    v = got[0]
    if v == data:
        return 'identique', v
    if CP.est_partition(nom) and v.startswith(data) and (not data or data.endswith(b'\n')):
        return 'prolonge', v
    if CP.est_partition(nom) and not CP.manquantes(v, data):
        return 'fusionne', v
    return 'echec', v


def migrer(r2, racine='.', verifier=False, maintenant=None):
    """Rend (code, bilan). code 0 : tout est au coffre, vérifié, marqueur posé (ou déjà posé pour ces contenus)."""
    st = {'fichiers': 0, 'lignes_git': 0, 'octets_git': 0, 'identiques': 0, 'prolonges': 0, 'fusionnes': 0,
          'echecs': 0, 'deja': False, 'marqueur': False, 'commits': 0,
          'controle': {'present': False, 'listees': 0, 'conformes': 0, 'ancien_fichier': None}}
    versions, commits = versions_git(racine)
    st['commits'] = len(commits)
    st['fichiers'] = len(versions)
    st['lignes_git'] = sum(d.count(b'\n') for n, d in versions.items() if CP.est_partition(n))
    st['octets_git'] = sum(len(d) for d in versions.values())
    st['controle'] = controle_migration(versions)
    liste, _ = CP.liste_coffre(r2)
    marque = CP.marqueur(r2)
    if not verifier and _deja_fait(marque, versions, liste):
        st['deja'] = st['marqueur'] = True
        return 0, st
    fichiers = {}
    for nom in sorted(versions, key=lambda n: (not CP.est_partition(n), CP.ordre(n), n)):
        data = versions[nom]
        if CP.est_partition(nom):
            ok, _ = CP.envoyer_un(r2, nom, data)
        else:                                          # MIGRATION.json : posé tel quel s'il manque, jamais écrasé
            try:
                if r2.get(CP.cle(nom)) is None:
                    r2.put(CP.cle(nom), data, create_only=True, content_type='application/json')
                ok = True
            except Exception:  # noqa: BLE001
                ok = False
        statut, v = verifier_un(r2, nom, data) if ok else ('echec', None)
        st[{'identique': 'identiques', 'prolonge': 'prolonges', 'fusionne': 'fusionnes', 'echec': 'echecs'}[statut]] += 1
        fichiers[nom] = {'sha256_git': _sha(data), 'octets_git': len(data), 'lignes_git': data.count(b'\n'),
                         'sha256_coffre': _sha(v) if v is not None else None,
                         'octets_coffre': len(v) if v is not None else None,
                         'lignes_coffre': v.count(b'\n') if v is not None else None, 'statut': statut}
    if st['echecs']:
        return 1, st
    doc = {'paquet': PAQUET, 'le': (maintenant or dt.datetime.now(dt.timezone.utc)).isoformat(timespec='seconds'),
           'commits_sources': commits, 'fichiers': fichiers, 'controle_migration_json': st['controle'],
           'lignes_git': st['lignes_git'], 'octets_git': st['octets_git']}
    corps = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8')
    try:
        r2.put(CP.PREFIXE + CP.MARQUEUR, corps, content_type='application/json')
        st['marqueur'] = r2.get(CP.PREFIXE + CP.MARQUEUR) == corps
    except Exception:  # noqa: BLE001
        st['marqueur'] = False
    return (0 if st['marqueur'] else 1), st


# ── pin_cotes : copie de sûreté au coffre ────────────────────────────────────────────────────────────────────────────
def pin_cotes_du_journal(octets):
    """{uid: valeurs} — la première valeur non vide de chaque match (premier pronostic figé)."""
    out = {}
    for l in (octets or b'').splitlines():
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get('uid') and r.get('pin_cotes') is not None and r['uid'] not in out:
            out[r['uid']] = r['pin_cotes']
    return out


def sauver_pin_cotes(r2, racine='.'):
    """Rend (code, n). Fusion avec la copie du coffre (jamais une valeur perdue), relecture."""
    try:
        brut = _git(racine, 'cat-file', 'blob', f'HEAD:{LOG_PRONOSTICS}')
    except RuntimeError:
        brut = b''
    pin = pin_cotes_du_journal(brut)
    try:
        ancien = r2.get(CLE_PIN)
        doc = json.loads(ancien.decode('utf-8')) if ancien else {}
    except Exception:  # noqa: BLE001
        doc = {}
    cotes = dict(doc.get('cotes') or {})
    for u, v in pin.items():
        cotes.setdefault(u, v)
    if not cotes:
        return 0, 0
    neuf = {'paquet': PAQUET, 'source': 'premier pronostic figé (journal des pronostics)', 'n': len(cotes),
            'cotes': dict(sorted(cotes.items()))}
    corps = json.dumps(neuf, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    try:
        if doc != neuf:
            r2.put(CLE_PIN, corps, content_type='application/json')
        relu = json.loads((r2.get(CLE_PIN) or b'{}').decode('utf-8'))
    except Exception:  # noqa: BLE001
        return 1, 0
    ok = all((relu.get('cotes') or {}).get(u) == v for u, v in pin.items())
    return (0 if ok else 1), len(cotes)


def tirer_pin_cotes(r2, racine='.'):
    """Rapatrie la copie de sûreté hors git (simulateur/pin_cotes_prives.json, ignoré). Rend le nombre de matchs."""
    if r2 is None:
        return 0
    got = r2.get(CLE_PIN)
    if not got:
        return 0
    try:
        doc = json.loads(got.decode('utf-8'))
    except ValueError:
        return 0
    r2_io._write_atomic(os.path.join(racine, PIN_LOCAL), json.dumps(doc.get('cotes') or {}, ensure_ascii=False).encode('utf-8'))
    return len(doc.get('cotes') or {})


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    action = argv[0] if argv else ''
    racine = argv[argv.index('--racine') + 1] if '--racine' in argv[:-1] else '.'
    if action not in ('migrer', 'tirer-pin-cotes'):
        print(__doc__)
        return 2
    r2 = r2_io.client(quiet=True)
    if r2 is None:
        print("::error::coffre R2 indisponible (secrets absents) — rien n'est migré, rien n'est perdu (historique git)")
        return 1
    if action == 'tirer-pin-cotes':
        print(f"pin_cotes : {tirer_pin_cotes(r2, racine)} match(s) rapatrié(s) hors git")
        return 0
    try:
        code, st = migrer(r2, racine, verifier='--verifier' in argv)
    except RuntimeError as e:
        print(f"::error::migration impossible : {e}")
        return 1
    c = st['controle']
    print(f"Coffre clv_history : {st['fichiers']} fichier(s) lus dans {st['commits']} commit(s) git "
          f"({st['lignes_git']} lignes, {st['octets_git'] / 1e6:.1f} Mo)")
    if st['deja']:
        print("Coffre clv_history : déjà migré et vérifié pour ces mêmes contenus — rien à faire")
    else:
        print(f"Coffre clv_history : {st['identiques']} identique(s) (sha256), {st['prolonges']} prolongé(s), "
              f"{st['fusionnes']} fusionné(s), {st['echecs']} échec(s) ; marqueur {'posé' if st['marqueur'] else 'NON posé'}")
    print(f"Contrôle MIGRATION.json : {c['conformes']}/{c['listees']} partition(s) conformes, ancien fichier "
          f"{'retrouvé' if c['ancien_fichier'] else ('non vérifiable' if c['ancien_fichier'] is None else 'NON retrouvé')}")
    if c['present'] and (c['conformes'] < c['listees'] or c['ancien_fichier'] is False):
        print(f"::warning::contrôle MIGRATION.json : {c['listees'] - c['conformes']} écart(s) (réparation passée ?) — "
              f"la copie au coffre reste identique au contenu git")
    if code:
        print(f"::error::migration clv_history incomplète : {st['echecs']} fichier(s) non vérifié(s) au coffre, marqueur "
              f"non posé — relancer (rien n'est perdu : historique git)")
        return code
    cp, n = sauver_pin_cotes(r2, racine)
    print(f"pin_cotes : {n} match(s) au coffre{'' if cp == 0 else ' — ÉCHEC de vérification'}")
    if cp:
        print("::error::pin_cotes : copie de sûreté non vérifiée au coffre — relancer")
    return cp


if __name__ == '__main__':
    sys.exit(main())
