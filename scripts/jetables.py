#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/jetables.py — paquet 971 : la liste des domaines d'adresses e-mail jetables, au coffre (prive/comptes/jetables.json).

Source : la liste publique disposable-email-domains (GitHub, plusieurs milliers de domaines, tenue à jour par la
communauté), plus les ajouts maison (scripts/jetables_maison.txt), moins les domaines à ne JAMAIS bloquer (grands
fournisseurs ; et la liste d'autorisation du même projet). Le worker la relit au plus une fois par heure
(comptes.listeJetables) : inscription refusée, et balayage quotidien des comptes déjà créés.

    python scripts/jetables.py            # télécharge, contrôle, envoie au coffre
    python scripts/jetables.py --essai    # télécharge et contrôle seulement
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
SRC = "https://raw.githubusercontent.com/disposable-email-domains/disposable-email-domains/main/disposable_email_blocklist.conf"
AUTORISES = "https://raw.githubusercontent.com/disposable-email-domains/disposable-email-domains/main/allowlist.conf"
CLE = "prive/comptes/jetables.json"
JAMAIS = {"gmail.com", "googlemail.com", "outlook.com", "outlook.fr", "hotmail.com", "hotmail.fr", "live.com", "live.fr",
          "msn.com", "yahoo.com", "yahoo.fr", "icloud.com", "me.com", "mac.com", "orange.fr", "wanadoo.fr", "free.fr",
          "sfr.fr", "neuf.fr", "laposte.net", "bbox.fr", "gmx.fr", "gmx.com", "gmx.de", "proton.me", "protonmail.com",
          "aol.com", "yandex.ru", "mail.ru", "zoho.com", "edu.pl"}
MIN_DOMAINES = 1000


def lire(url: str) -> list[str]:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "gamesetalgo"}), timeout=60) as r:
        txt = r.read().decode("utf-8", "replace")
    return [l.strip().lower() for l in txt.splitlines() if l.strip() and not l.startswith("#")]


def maison() -> list[str]:
    p = os.path.join(ICI, "jetables_maison.txt")
    if not os.path.exists(p):
        return []
    return [l.strip().lower() for l in open(p, encoding="utf-8") if l.strip() and not l.startswith("#")]


def construire(liste: list[str], autorises: list[str], ajouts: list[str]) -> list[str]:
    s = {d for d in liste + ajouts if "." in d and " " not in d}
    return sorted(s - JAMAIS - set(autorises))


def main(argv: list[str]) -> int:
    try:
        autorises = lire(AUTORISES)
    except Exception:  # noqa: BLE001
        autorises = []
    doms = construire(lire(SRC), autorises, maison())
    if len(doms) < MIN_DOMAINES:
        print(f"::error::liste trop courte ({len(doms)} domaines) : rien n'est envoyé")
        return 1
    print(f"{len(doms)} domaines jetables (dont {len(maison())} ajouts maison)")
    if "--essai" in argv:
        return 0
    sys.path.insert(0, ICI)
    import r2_io
    r2 = r2_io.client(quiet=True)
    doc = {"maj": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "source": SRC, "domaines": doms}
    r2.put(CLE, json.dumps(doc, separators=(",", ":")).encode("utf-8"), content_type="application/json; charset=utf-8")
    print("✅ envoyée au coffre")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
