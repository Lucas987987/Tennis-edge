#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r2_io.py — LECTEUR / ÉCRIVAIN R2 UNIQUE du dépôt (créé le 15/10/2026).

POURQUOI
Le dépôt pèse 5,24 Go et grossit surtout à cause des partitions qui changent
à chaque run : ticks Polymarket/Kalshi (parts/pm_ticks_*, parts/kx_ticks_*)
et courbes live (parts/live_*). Ce module est le SEUL point d'accès à R2 pour
ces données : get / put / list / exists, un manifeste par famille, et
`materialize()` qui rapatrie dans parts/ une partition absente du checkout.

TROIS MODES — variable de dépôt R2_PRIMARY (env du même nom) :
  off     : R2 ignoré. Tout vient de git (comportement d'avant).
  double  : git reste la source de vérité ; chaque écrivain copie AUSSI ses
            partitions dans R2 (une écriture par partition et par run).
  on      : R2 est la source de vérité pour ces partitions ; git ne les
            reçoit plus (r2_parts.py gate), les lecteurs les rapatrient.
Sans variable (exécution locale, Codespace, tests) : off.

SANS SECRETS, RIEN NE CASSE
Si R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY / R2_ENDPOINT manquent, client()
renvoie None avec UN message clair, et chaque fonction se replie sur les
copies git : aucun script ne doit échouer parce que R2 est absent.

CLIENT
boto3 s'il est installé (même configuration que r2_storage.create_client,
éprouvée sur R2), sinon un client S3 minimal en bibliothèque standard
(signature AWS SigV4, testée sur le vecteur officiel AWS) : les workflows
qui ne font que LIRE n'ont rien à installer.

COÛT (offre gratuite R2 : 1 M opérations classe A/mois, 10 M classe B/mois)
Chaque appel est compté : classe A = PUT/LIST, classe B = GET/HEAD.
`ops_summary()` est imprimé par les commandes de r2_parts.py.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import gzip
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from xml.etree import ElementTree

DEFAULT_BUCKET = "tennis-edge-courbes"
MODES = ("off", "double", "on")

# Familles de partitions servies par R2. Clés : <prefix><nom de fichier>.
# Un manifeste PAR ÉCRIVAIN (pm, kx, live) : les deux collecteurs tournent en
# parallèle, ils ne se disputent jamais le même objet.
FAMILIES = {
    "pm": {
        "regex": re.compile(r"^pm_ticks_(\d{4}-\d{2}-\d{2})(?:_\d+)?\.jsonl\.gz$"),
        "prefix": "parts/ticks/",
        "manifest": "parts/ticks/_manifest_pm.json",
        "glob": "parts/pm_ticks_*.jsonl.gz",
        "window_env": "R2_WINDOW_DAYS_TICKS", "window_default": 7,
    },
    "kx": {
        "regex": re.compile(r"^kx_ticks_(\d{4}-\d{2}-\d{2})(?:_\d+)?\.jsonl\.gz$"),
        "prefix": "parts/ticks/",
        "manifest": "parts/ticks/_manifest_kx.json",
        "glob": "parts/kx_ticks_*.jsonl.gz",
        "window_env": "R2_WINDOW_DAYS_TICKS", "window_default": 7,
    },
    "live": {
        "regex": re.compile(r"^live_(?:match|set1|set2)_(\d{4}-\d{2}-\d{2})\.jsonl\.gz$"),
        "prefix": "parts/live/",
        "manifest": "parts/live/_manifest.json",
        "glob": "parts/live_*.jsonl.gz",
        # 3 jours = rétention git de purge_data (LIVE_DAYS) : jamais plus.
        "window_env": "R2_WINDOW_DAYS_LIVE", "window_default": 3,
    },
    # 16/10/2026 (étape 4) : historique des courbes. Les partitions FIGÉES
    # (semaines/mois clos) quittent git (scripts/hist_r2.py) ; la partition
    # en cours reste dans git. Hors de l'alias « all » : pull/push/gate des
    # collecteurs n'y touchent jamais. Fenêtre 0 = tout l'historique.
    "hist": {
        "regex": re.compile(r"^hist_(?:book|set1|set2)_(\d{4}-(?:W\d{2}|\d{2}))(?:_\d+)?\.jsonl(?:\.gz)?$"),
        "prefix": "parts/hist/",
        "manifest": "parts/hist/_manifest.json",
        "glob": "parts/hist_*",
        "window_env": "R2_WINDOW_DAYS_HIST", "window_default": 0,
    },
}
ALIASES = {"ticks": ("pm", "kx"), "all": ("pm", "kx", "live")}
STREAM_FAMILIES = ("pm", "kx", "live")       # familles gérées par pull/push/gate
PARTS_DIR = "parts"

# Compteur d'opérations du PROCESSUS (imprimé en fin de commande).
OPS = {"A": 0, "B": 0, "bytes_in": 0, "bytes_out": 0}
_WARNED = set()


def log(msg: str) -> None:
    print(f"[r2] {msg}", flush=True)


def warn_once(key: str, msg: str) -> None:
    if key not in _WARNED:
        _WARNED.add(key)
        log(msg)


def ops_summary() -> str:
    return (f"opérations R2 : classe A={OPS['A']} classe B={OPS['B']} "
            f"(reçu {OPS['bytes_in']/1e6:.1f} Mo, envoyé {OPS['bytes_out']/1e6:.1f} Mo)")


def mode(environ=None) -> str:
    environ = os.environ if environ is None else environ
    value = (environ.get("R2_PRIMARY") or "off").strip().lower()
    if value not in MODES:
        warn_once("mode", f"R2_PRIMARY={value!r} inconnu — traité comme 'off'")
        return "off"
    return value


def families(spec: str | None) -> list[str]:
    out = []
    for part in (spec or "all").split(","):
        part = part.strip()
        if not part:
            continue
        for fam in ALIASES.get(part, (part,)):
            if fam not in FAMILIES:
                raise ValueError(f"famille R2 inconnue : {fam}")
            if fam not in out:
                out.append(fam)
    return out


def family_of(name: str) -> str | None:
    base = os.path.basename(name)
    for fam, spec in FAMILIES.items():
        if spec["regex"].match(base):
            return fam
    return None


def day_of(name: str) -> str | None:
    fam = family_of(name)
    if not fam:
        return None
    return FAMILIES[fam]["regex"].match(os.path.basename(name)).group(1)


class PreconditionFailed(Exception):
    """Écriture conditionnelle refusée (If-Match / If-None-Match)."""


class DivergentData(Exception):
    """Deux versions d'une partition qui ne se prolongent pas l'une l'autre."""


def _error_code(exc) -> str | None:
    return (getattr(exc, "response", None) or {}).get("Error", {}).get("Code")


# ── client S3 minimal (bibliothèque standard, SigV4) ─────────────────────────

def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sigv4_headers(method, url, headers, payload, access_key, secret_key,
                  region="auto", service="s3", now=None):
    """Renvoie les en-têtes signés (AWS Signature V4) pour une requête S3.

    `headers` : en-têtes à signer en plus de host/x-amz-*. Testé contre
    l'exemple officiel AWS « GET Object » (tests/test_r2_io.py)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    datestamp = now.strftime("%Y%m%d")
    parsed = urllib.parse.urlsplit(url)
    payload_hash = _sha256_hex(payload or b"")
    signed = {k.lower(): str(v).strip() for k, v in (headers or {}).items()}
    signed["host"] = parsed.netloc
    signed["x-amz-content-sha256"] = payload_hash
    signed["x-amz-date"] = amz_date
    canonical_uri = urllib.parse.quote(urllib.parse.unquote(parsed.path or "/"),
                                       safe="/-_.~")
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    canonical_query = "&".join(
        f"{urllib.parse.quote(k, safe='-_.~')}={urllib.parse.quote(v, safe='-_.~')}"
        for k, v in sorted(query))
    names = sorted(signed)
    canonical_headers = "".join(f"{n}:{signed[n]}\n" for n in names)
    signed_headers = ";".join(names)
    canonical_request = "\n".join([method, canonical_uri, canonical_query,
                                   canonical_headers, signed_headers, payload_hash])
    scope = f"{datestamp}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope,
                         _sha256_hex(canonical_request.encode("utf-8"))])
    k = _hmac(("AWS4" + secret_key).encode("utf-8"), datestamp)
    k = _hmac(k, region)
    k = _hmac(k, service)
    k = _hmac(k, "aws4_request")
    signature = hmac.new(k, to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    out = dict(signed)
    out["authorization"] = (f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
                            f"SignedHeaders={signed_headers}, Signature={signature}")
    return out


class _HTTPError(Exception):
    def __init__(self, status, code, body=b""):
        super().__init__(f"HTTP {status} {code}")
        self.response = {"Error": {"Code": code},
                         "ResponseMetadata": {"HTTPStatusCode": status}}
        self.body = body


def _date_iso(txt):
    """« 2026-12-18T10:00:00.000Z » (liste S3) → datetime UTC, ou None."""
    if not txt:
        return None
    try:
        return dt.datetime.fromisoformat(txt.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


class MiniS3:
    """Sous-ensemble compatible boto3 (head_object, get_object, put_object,
    get_paginator('list_objects_v2')) en bibliothèque standard."""

    def __init__(self, endpoint, access_key, secret_key, timeout=60):
        self.endpoint = endpoint.rstrip("/")
        self.ak, self.sk, self.timeout = access_key, secret_key, timeout

    def _url(self, bucket, key="", query=None):
        url = f"{self.endpoint}/{bucket}"
        if key:
            url += "/" + urllib.parse.quote(key, safe="/-_.~")
        if query:
            url += "?" + urllib.parse.urlencode(sorted(query.items()))
        return url

    def _request(self, method, url, body=b"", headers=None):
        hdrs = sigv4_headers(method, url, headers or {}, body, self.ak, self.sk)
        hdrs.pop("host", None)
        req = urllib.request.Request(url, data=body if method == "PUT" else None,
                                     method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            data = exc.read() if hasattr(exc, "read") else b""
            code = str(exc.code)
            try:
                node = ElementTree.fromstring(data).find("Code")
                if node is not None and node.text:
                    code = node.text
            except ElementTree.ParseError:
                pass
            if exc.code == 404 and code == "404":
                code = "NoSuchKey"
            if exc.code == 412:
                code = "PreconditionFailed"
            raise _HTTPError(exc.code, code, data) from None

    def head_object(self, Bucket, Key):
        _, headers, _ = self._request("HEAD", self._url(Bucket, Key))
        low = {k.lower(): v for k, v in headers.items()}
        out = {"ContentLength": int(low.get("content-length", 0)),
               "ETag": low.get("etag", "")}
        if low.get("last-modified"):                 # 351 : fraîcheur d'un fichier du coffre (observateur)
            from email.utils import parsedate_to_datetime
            try:
                out["LastModified"] = parsedate_to_datetime(low["last-modified"])
            except (TypeError, ValueError):
                pass
        return out

    def get_object(self, Bucket, Key):
        import io
        _, headers, data = self._request("GET", self._url(Bucket, Key))
        low = {k.lower(): v for k, v in headers.items()}
        return {"Body": io.BytesIO(data), "ETag": low.get("etag", ""),
                "ContentLength": len(data)}

    def put_object(self, Bucket, Key, Body, IfMatch=None, IfNoneMatch=None,
                   Metadata=None, ContentType=None):
        headers = {}
        if IfMatch:
            headers["if-match"] = IfMatch
        if IfNoneMatch:
            headers["if-none-match"] = IfNoneMatch
        for k, v in (Metadata or {}).items():
            headers[f"x-amz-meta-{k}"] = v
        if ContentType:
            headers["content-type"] = ContentType
        _, rh, _ = self._request("PUT", self._url(Bucket, Key), bytes(Body), headers)
        low = {k.lower(): v for k, v in rh.items()}
        return {"ETag": low.get("etag", "")}

    def delete_object(self, Bucket, Key):
        """1075 (18/12/2026, Lucas : « purge automatique du cache privé ») : DELETE d'un objet (même signature
        que boto3 : delete_object(Bucket=…, Key=…)). S3/R2 rend 204, y compris pour un objet déjà absent."""
        self._request("DELETE", self._url(Bucket, Key))
        return {}

    def get_paginator(self, operation):
        if operation != "list_objects_v2":
            raise ValueError(operation)
        client = self

        class _Pages:
            def paginate(self, Bucket, Prefix=""):
                token = None
                while True:
                    q = {"list-type": "2", "prefix": Prefix}
                    if token:
                        q["continuation-token"] = token
                    _, _, data = client._request("GET", client._url(Bucket, query=q))
                    root = ElementTree.fromstring(data)
                    ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
                    contents = [{"Key": c.findtext(f"{ns}Key"),
                                 "Size": int(c.findtext(f"{ns}Size") or 0),
                                 # 1075 : date d'écriture et ETag (purge du cache commun, cache_oddspapi.purger)
                                 "LastModified": _date_iso(c.findtext(f"{ns}LastModified")),
                                 "ETag": c.findtext(f"{ns}ETag") or ""}
                                for c in root.findall(f"{ns}Contents")]
                    yield {"Contents": contents}
                    if root.findtext(f"{ns}IsTruncated") != "true":
                        return
                    token = root.findtext(f"{ns}NextContinuationToken")

        return _Pages()


# ── façade R2 ────────────────────────────────────────────────────────────────

class R2:
    """get / put / list / exists sur un bucket, avec compteur d'opérations."""

    def __init__(self, client, bucket=None, retries=3):
        self.client = client
        self.bucket = bucket or os.environ.get("R2_BUCKET") or DEFAULT_BUCKET
        self.retries = retries

    def _retry(self, fn):
        for attempt in range(self.retries):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                code = _error_code(exc)
                transient = code in {"InternalError", "ServiceUnavailable", "SlowDown",
                                     "RequestTimeout", "500", "502", "503", "504"} \
                    or isinstance(exc, (TimeoutError, ConnectionError, urllib.error.URLError))
                if not transient or attempt + 1 >= self.retries:
                    raise
                time.sleep(0.5 * (2 ** attempt))

    def get_with_etag(self, key):
        """(octets, etag) ou None si l'objet n'existe pas."""
        def op():
            OPS["B"] += 1
            try:
                resp = self.client.get_object(Bucket=self.bucket, Key=key)
            except Exception as exc:  # noqa: BLE001
                if _error_code(exc) in {"NoSuchKey", "404", "NotFound"}:
                    return None
                raise
            data = resp["Body"].read()
            OPS["bytes_in"] += len(data)
            etag = (resp.get("ETag") or "").strip('"') or hashlib.md5(data).hexdigest()
            return data, etag
        return self._retry(op)

    def get(self, key):
        got = self.get_with_etag(key)
        return None if got is None else got[0]

    def exists(self, key) -> bool:
        def op():
            OPS["B"] += 1
            try:
                self.client.head_object(Bucket=self.bucket, Key=key)
                return True
            except Exception as exc:  # noqa: BLE001
                if _error_code(exc) in {"NoSuchKey", "404", "NotFound"}:
                    return False
                raise
        return self._retry(op)

    def list(self, prefix):
        """[(clé, taille)] — une opération classe A par page de 1 000."""
        out = []
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix)
        for page in pages:
            OPS["A"] += 1
            out.extend((o["Key"], o.get("Size", 0)) for o in page.get("Contents", []) or [])
        return out

    def list_details(self, prefix):
        """1075 : [(clé, taille, date d'écriture (datetime UTC ou None), etag)] — comme list(), une opération classe A
        par page de 1 000 ; pour la purge du cache commun (cache_oddspapi.purger)."""
        out = []
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix)
        for page in pages:
            OPS["A"] += 1
            for o in page.get("Contents", []) or []:
                lm = o.get("LastModified")
                if isinstance(lm, str):
                    lm = _date_iso(lm)
                if isinstance(lm, dt.datetime) and lm.tzinfo is None:
                    lm = lm.replace(tzinfo=dt.timezone.utc)
                out.append((o["Key"], o.get("Size", 0), lm if isinstance(lm, dt.datetime) else None,
                            str(o.get("ETag") or "").strip('"')))
        return out

    def delete(self, key) -> bool:
        """1075 : supprime un objet (boto3 / MiniS3 delete_object, même appel que le reste : Bucket=, Key=). Rend True
        si l'appel a réussi (un objet déjà absent compte comme supprimé). Jamais appelée sans préfixe vérifié par
        l'appelant (cache_oddspapi.purger ne supprime que sous prive/oddspapi/cache/)."""
        if not key or key.endswith("/"):
            raise ValueError("clé vide ou dossier : rien n'est supprimé")

        def op():
            OPS["A"] += 1
            try:
                self.client.delete_object(Bucket=self.bucket, Key=key)
            except Exception as exc:  # noqa: BLE001
                if _error_code(exc) in {"NoSuchKey", "404", "NotFound"}:
                    return True
                raise
            return True
        return self._retry(op)

    def put(self, key, data: bytes, create_only=False, if_match=None,
            content_type="application/octet-stream", metadata=None):
        """Écrit `data`. Contrôle d'intégrité : l'ETag renvoyé par R2 (MD5
        d'un envoi en une partie) doit égaler le MD5 local, sinon erreur.
        create_only=True : refuse d'écraser (If-None-Match: *).
        if_match=<etag> : n'écrit que si l'objet n'a pas changé depuis.
        Lève PreconditionFailed si la condition n'est pas remplie."""
        data = bytes(data)
        meta = {"sha256": _sha256_hex(data)}
        meta.update(metadata or {})
        kwargs = {"Bucket": self.bucket, "Key": key, "Body": data,
                  "Metadata": meta, "ContentType": content_type}
        if create_only:
            kwargs["IfNoneMatch"] = "*"
        if if_match:
            kwargs["IfMatch"] = if_match

        def op():
            OPS["A"] += 1
            try:
                resp = self.client.put_object(**kwargs)
            except Exception as exc:  # noqa: BLE001
                if _error_code(exc) in {"PreconditionFailed", "412",
                                        "ConditionalRequestConflict", "409"}:
                    raise PreconditionFailed(key) from exc
                raise
            OPS["bytes_out"] += len(data)
            etag = ((resp or {}).get("ETag") or "").strip('"')
            md5 = hashlib.md5(data).hexdigest()
            if etag and "-" not in etag and etag != md5:
                raise IOError(f"R2 : ETag {etag} ≠ MD5 local {md5} pour {key}")
            return etag or md5
        return self._retry(op)


_CLIENT_CACHE = {}


def client(environ=None, quiet=False):
    """R2 prêt à l'emploi, ou None (secrets absents / client impossible)."""
    environ = os.environ if environ is None else environ
    if "client" in _CLIENT_CACHE and environ is os.environ:
        return _CLIENT_CACHE["client"]
    required = ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT")
    missing = [n for n in required if not environ.get(n)]
    result = None
    if missing:
        if not quiet:
            warn_once("creds", "R2 indisponible : secrets absents ("
                      + ", ".join(missing) + ") — lecture depuis les copies git.")
    else:
        raw = None
        try:
            import boto3  # noqa: F401
            from botocore.config import Config
            raw = boto3.client(
                "s3", endpoint_url=environ["R2_ENDPOINT"].rstrip("/"),
                aws_access_key_id=environ["R2_ACCESS_KEY_ID"],
                aws_secret_access_key=environ["R2_SECRET_ACCESS_KEY"],
                region_name="auto",
                config=Config(request_checksum_calculation="when_required",
                              response_checksum_validation="when_required",
                              connect_timeout=10, read_timeout=60,
                              retries={"max_attempts": 3, "mode": "standard"}))
        except ImportError:
            raw = MiniS3(environ["R2_ENDPOINT"], environ["R2_ACCESS_KEY_ID"],
                         environ["R2_SECRET_ACCESS_KEY"])
        except Exception as exc:  # noqa: BLE001
            warn_once("client", f"R2 indisponible : client impossible ({type(exc).__name__})")
        if raw is not None:
            result = R2(raw, environ.get("R2_BUCKET") or DEFAULT_BUCKET)
    if environ is os.environ:
        _CLIENT_CACHE["client"] = result
    return result


def reset_cache():
    """Pour les tests."""
    _CLIENT_CACHE.clear()
    _MANIFEST_CACHE.clear()
    _HIST_LISTE.clear()
    _HIST_VU.clear()
    _SHA_LOCAL.clear()
    _WARNED.clear()
    for k in OPS:
        OPS[k] = 0


# ── gzip concaténé : lignes, frontières de membres, fusion ───────────────────

def _gz_members(data: bytes):
    """(fin du membre, texte décompressé) pour chaque membre gzip, en un seul
    passage (23/10/2026) : gzip.decompress recopie tout le reste des données à
    chaque membre — quadratique, plus de 100 s pour une partition de 7 800
    membres. Ici on avance par blocs de 64 Ko sur une vue sans copie."""
    mv, pos, n = memoryview(data), 0, len(data)
    while pos < n:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out = []
        while not d.eof:
            if pos >= n:
                raise DivergentData("membre gzip tronqué")
            chunk = mv[pos:pos + 65536]
            pos += len(chunk)
            out.append(d.decompress(chunk))
        pos -= len(d.unused_data)
        yield pos, b"".join(out)


def gz_lines(data: bytes) -> int:
    """Nombre de lignes non vides d'un gzip multi-membres (lecture COMPLÈTE :
    un décompresseur qui s'arrête au 1er membre en lirait 2 %). Lève une
    exception si les octets ne forment pas un gzip valide."""
    return sum(1 for _ in _gz_iter_lines(data))


def _gz_iter_lines(data: bytes):
    reste = b""
    for _, text in _gz_members(data or b""):
        parts = (reste + text).split(b"\n")
        reste = parts.pop()
        for line in parts:
            if line.strip():
                yield line
    if reste.strip():
        yield reste


def gz_boundaries(data: bytes) -> list[int]:
    """Positions (octets) où se termine chaque membre gzip : [0, b1, b2, …]."""
    return [0] + [end for end, _ in _gz_members(data)]


def gz_line_list(data: bytes) -> list[bytes]:
    """Lignes non vides d'un gzip multi-membres (sans le saut de ligne)."""
    return list(_gz_iter_lines(data))


def gz_member(lines) -> bytes:
    """Un membre gzip (mtime=0, comme les collecteurs) contenant ces lignes."""
    return gzip.compress(b"".join(line + b"\n" for line in lines), mtime=0)


def _empreinte(line: bytes) -> bytes:
    return hashlib.blake2b(line, digest_size=16).digest()


def lignes_absentes(reference: bytes, data: bytes) -> list[bytes]:
    """Lignes de `data` que `reference` ne contient pas, en multiensemble (une
    ligne présente 2 fois dans data et 1 fois dans reference compte une fois),
    dans l'ordre de data. Empreintes de 16 octets : ~100 Mo pour 1 M de lignes."""
    reste = {}
    for line in gz_line_list(reference):
        k = _empreinte(line)
        reste[k] = reste.get(k, 0) + 1
    out = []
    for line in gz_line_list(data):
        k = _empreinte(line)
        if reste.get(k):
            reste[k] -= 1
        else:
            out.append(line)
    return out


def merge_gz(remote: bytes, local: bytes, base_size: int | None = None) -> bytes:
    """Version qui contient remote ET les ajouts de local.

    Deux cas simples : remote prolonge local -> remote ; local prolonge
    remote -> local. Sinon (les deux ont divergé) : remote + UN membre avec
    les lignes de local que remote n'a pas encore.

    CORRIGÉ LE 23/10/2026. Avant, on recollait tout local après l'« ancêtre
    commun » octet par octet. Dès que git et R2 divergeaient une fois (run
    dont le commit git est perdu après l'envoi R2), cet ancêtre restait figé
    au point de divergence et CHAQUE run suivant recollait toute la journée
    depuis ce point : 22/10, R2 = 1 092 430 lignes Kalshi pour 170 634 dans
    git (×6,4), 752 342 Polymarket pour 201 911. La comparaison se fait
    désormais ligne par ligne : une ligne déjà dans R2 n'est jamais réécrite,
    et une partition git inchangée ne provoque plus aucune écriture.
    base_size est gardé pour compatibilité (il n'est plus nécessaire)."""
    if remote.startswith(local):
        return remote
    if local.startswith(remote):
        return local
    try:
        tail = lignes_absentes(remote, local)
        n_remote = gz_lines(remote)
    except Exception as exc:  # noqa: BLE001
        raise DivergentData(f"fusion illisible ({type(exc).__name__})") from exc
    if not tail:
        return remote
    merged = remote + gz_member(tail)
    if gz_lines(merged) != n_remote + len(tail):
        raise DivergentData("fusion incohérente")
    return merged


# ── manifestes ───────────────────────────────────────────────────────────────

_MANIFEST_CACHE = {}


def empty_manifest(fam):
    return {"schema": 1, "family": fam, "updated_at": None, "files": {}}


def load_manifest(r2, fam, use_cache=True):
    """(manifeste, etag | None). Un manifeste illisible est traité comme
    vide, bruyamment : mieux vaut un rapatriement de moins qu'un crash."""
    if use_cache and fam in _MANIFEST_CACHE:
        return _MANIFEST_CACHE[fam]
    got = r2.get_with_etag(FAMILIES[fam]["manifest"])
    if got is None:
        result = (empty_manifest(fam), None)
    else:
        try:
            man = json.loads(got[0].decode("utf-8"))
            man.setdefault("files", {})
            result = (man, got[1])
        except ValueError:
            log(f"manifeste {fam} illisible — traité comme vide")
            result = (empty_manifest(fam), got[1])
    _MANIFEST_CACHE[fam] = result
    return result


def save_manifest(r2, fam, updates: dict, etag=None, attempts=5):
    """Fusionne `updates` {nom: entrée} dans le manifeste distant, en écriture
    conditionnelle (If-Match / If-None-Match). Sur conflit : relit, refusionne.
    Une écriture classe A par tentative."""
    key = FAMILIES[fam]["manifest"]
    man, cur = load_manifest(r2, fam, use_cache=etag is not None)
    if etag is not None:
        cur = etag
    for attempt in range(attempts):
        merged = dict(man)
        files = dict(merged.get("files") or {})
        files.update(updates)
        merged["files"] = dict(sorted(files.items()))
        merged["updated_at"] = now_iso()
        merged.setdefault("schema", 1)
        merged["family"] = fam
        body = json.dumps(merged, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8")
        try:
            new_etag = r2.put(key, body, create_only=cur is None, if_match=cur,
                              content_type="application/json")
            _MANIFEST_CACHE[fam] = (merged, new_etag)
            return merged
        except PreconditionFailed:
            _MANIFEST_CACHE.pop(fam, None)
            man, cur = load_manifest(r2, fam, use_cache=False)
    raise RuntimeError(f"manifeste {fam} : conflits répétés, abandon")


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def entry_for(fam, name, data: bytes, etag: str, lines: int):
    return {"key": FAMILIES[fam]["prefix"] + name, "size": len(data),
            "sha256": _sha256_hex(data), "lines": lines, "etag": etag,
            "updated_at": now_iso()}


def file_sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ── matérialisation (lecteurs) ───────────────────────────────────────────────

def _git_pristine(paths) -> set:
    """Chemins SUIVIS par git et NON modifiés localement (copie du checkout)."""
    if not paths:
        return set()
    try:
        tracked = subprocess.run(["git", "ls-files", "--", *paths], capture_output=True,
                                 text=True, timeout=30)
        modified = subprocess.run(["git", "diff", "--name-only", "--", *paths],
                                  capture_output=True, text=True, timeout=30)
        if tracked.returncode or modified.returncode:
            return set()
    except (OSError, subprocess.SubprocessError):
        return set()
    t = {os.path.normpath(p) for p in tracked.stdout.split()}
    m = {os.path.normpath(p) for p in modified.stdout.split()}
    return t - m


def _write_atomic(path, data: bytes):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.r2tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _in_window(name, days, today=None):
    if days is None or days <= 0:
        return True
    d = day_of(name)
    if not d:
        return False
    today = today or dt.datetime.now(dt.timezone.utc).date()
    try:
        return dt.date.fromisoformat(d) >= today - dt.timedelta(days=days)
    except ValueError:
        return False


def sync_from_r2(fams, parts_dir=PARTS_DIR, days=None, only_missing=False,
                 match=None, r2=None, environ=None, today=None) -> dict:
    """Rapatrie depuis R2 les partitions des familles `fams` dans parts/.

    - partition absente localement            -> téléchargée ;
    - copie git intacte mais plus ancienne    -> remplacée si R2 la prolonge
      (sauf only_missing=True) ;
    - fichier modifié localement (écrivain en cours de run) -> JAMAIS touché.
    Renvoie {nom: 'telecharge'|'rafraichi'|'a_jour'|'local_plus_recent'|'erreur'}.
    """
    r2 = r2 if r2 is not None else client(environ)
    if r2 is None:
        return {}
    report = {}
    for fam in fams:
        man, _ = load_manifest(r2, fam)
        win = days if days is not None else int(
            os.environ.get(FAMILIES[fam]["window_env"], FAMILIES[fam]["window_default"]))
        names = [n for n in man["files"]
                 if FAMILIES[fam]["regex"].match(n) and _in_window(n, win, today)
                 and (match is None or match(n))]
        paths = {n: os.path.join(parts_dir, n) for n in names}
        present = [p for p in paths.values() if os.path.exists(p)]
        pristine = _git_pristine(present) if (present and not only_missing) else set()
        for name, path in sorted(paths.items()):
            ent = man["files"][name]
            try:
                if not os.path.exists(path):
                    got = r2.get_with_etag(ent["key"])
                    if got is None:
                        report[name] = "erreur"
                        continue
                    # Le contenu peut être plus récent que le manifeste (un
                    # écrivain entre son PUT et son manifeste) : on l'accepte
                    # s'il est un gzip lisible, jamais un fichier corrompu.
                    # Un fichier non compressé (historique) doit avoir
                    # EXACTEMENT l'empreinte du manifeste.
                    if _sha256_hex(got[0]) != ent.get("sha256"):
                        if not name.endswith(".gz"):
                            raise IOError("empreinte différente du manifeste")
                        gz_lines(got[0])
                    _write_atomic(path, got[0])
                    report[name] = "telecharge"
                    continue
                if only_missing:
                    report[name] = "present"
                    continue
                if os.path.normpath(path) not in pristine:
                    # Modifié pendant ce run (ou hors git) : on n'y touche pas.
                    report[name] = "local_modifie"
                    continue
                if file_sha256(path) == ent.get("sha256"):
                    report[name] = "a_jour"
                    continue
                got = r2.get_with_etag(ent["key"])
                if got is None:
                    report[name] = "erreur"
                    continue
                with open(path, "rb") as f:
                    local = f.read()
                if got[0].startswith(local):
                    _write_atomic(path, got[0])
                    report[name] = "rafraichi"
                elif local.startswith(got[0]):
                    report[name] = "local_plus_recent"
                else:
                    _write_atomic(path, merge_gz(got[0], local))
                    report[name] = "rafraichi"
            except Exception as exc:  # noqa: BLE001
                log(f"{name} : rapatriement impossible ({type(exc).__name__}: {exc})")
                report[name] = "erreur"
    return report


def materialize_glob(pattern: str, environ=None) -> dict:
    """Appelé par les lecteurs centraux (load_partitions, curves_parts) :
    en mode 'on' uniquement, rapatrie les partitions R2 correspondant au motif
    (ex. 'parts/pm_ticks_*.jsonl', 'parts/live_match_*.jsonl.gz').
    No-op en 'off'/'double' (git fait foi) ou sans secrets."""
    if mode(environ) != "on":
        return {}
    base = os.path.basename(pattern)
    # 'pm_ticks_*.jsonl' doit aussi couvrir les .jsonl.gz (convention de
    # load_partitions : motif SANS .gz, résolution faite à la lecture).
    pats = {base, base + ".gz"}

    def match(name):
        return any(fnmatch.fnmatch(name, p) for p in pats)

    head = base.split("*")[0]
    fams = []
    for fam, spec in FAMILIES.items():
        if fam not in STREAM_FAMILIES:
            continue
        fam_head = os.path.basename(spec["glob"]).split("*")[0]
        if head.startswith(fam_head) or fam_head.startswith(head):
            fams.append(fam)
    if not fams:
        return {}
    parts_dir = os.path.dirname(pattern) or PARTS_DIR
    try:
        return sync_from_r2(fams, parts_dir=parts_dir, match=match, environ=environ)
    except Exception as exc:  # noqa: BLE001
        log(f"matérialisation {pattern} impossible ({type(exc).__name__}) — copies git")
        return {}


# 1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») : TOUTES les partitions
# parts/hist_book_*, hist_set1_*, hist_set2_* (semaine en cours comprise) ont le coffre R2 privé pour source
# (scripts/courbes_privees.py, mêmes clés parts/hist/<fichier> et même manifeste que scripts/hist_r2.py). Le bloc
# .gitignore posé par le rédacteur commence par COURBES_BLOC ; les lecteurs excluent ces fichiers de git sur leur
# runner (.git/info/exclude) dès qu'ils en rapatrient un.
COURBES_BLOC = "# >>> courbes_privees"
COURBES_EXCLUSIONS = ("/parts/hist_book_*", "/parts/hist_set1_*", "/parts/hist_set2_*")
_HIST_LISTE = {}          # {préfixe: {nom: taille}} — une LIST par processus (comme le manifeste)
_HIST_VU = {}             # {racine: {nom: taille}} quand .git n'existe pas


def _hist_vu_chemin(racine):
    d = os.path.join(racine, ".git")
    return os.path.join(d, "courbes_privees_vu.json") if os.path.isdir(d) else None


def hist_vu_lire(racine=".") -> dict:
    """{nom: taille} des versions du coffre déjà FUSIONNÉES dans la copie locale de ce runner (jamais publié :
    rangé sous .git/). Évite de retélécharger une partition courante qu'un rédacteur a prolongée localement."""
    p = _hist_vu_chemin(racine)
    if p is None:
        return dict(_HIST_VU.get(os.path.abspath(racine), {}))
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): int(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def hist_vu_ecrire(racine, vu: dict):
    p = _hist_vu_chemin(racine)
    if p is None:
        _HIST_VU[os.path.abspath(racine)] = dict(vu)
        return
    try:
        _write_atomic(p, json.dumps(vu, sort_keys=True).encode("utf-8"))
    except OSError:
        pass


def hist_vu_noter(racine, nom, taille):
    vu = hist_vu_lire(racine)
    vu[os.path.basename(nom)] = int(taille)
    hist_vu_ecrire(racine, vu)


def courbes_privees(racine=".") -> bool:
    """True une fois la migration des courbes faite (bloc .gitignore de scripts/courbes_privees.py présent)."""
    try:
        with open(os.path.join(racine, ".gitignore"), encoding="utf-8") as f:
            return COURBES_BLOC in f.read()
    except OSError:
        return False


def exclure_courbes(racine="."):
    """Les courbes rapatriées ne sont jamais republiées par ce runner (.git/info/exclude, jamais commité)."""
    p = os.path.join(racine, ".git", "info", "exclude")
    if not os.path.isdir(os.path.dirname(p)):
        return False
    try:
        with open(p, encoding="utf-8") as f:
            deja = f.read().splitlines()
    except OSError:
        deja = []
    manque = [e for e in COURBES_EXCLUSIONS if e not in deja]
    if manque:
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n# courbes de prix au coffre privé (scripts/courbes_privees.py)\n" + "\n".join(manque) + "\n")
    return True


def hist_liste(r2, use_cache=True) -> dict:
    """{nom: taille} des partitions d'historique réellement présentes au coffre (LIST, une par processus)."""
    pref = FAMILIES["hist"]["prefix"]
    if use_cache and pref in _HIST_LISTE:
        return _HIST_LISTE[pref]
    out = {}
    for k, taille in r2.list(pref):
        n = k[len(pref):]
        if "/" not in n and FAMILIES["hist"]["regex"].match(n):
            out[n] = int(taille or 0)
    _HIST_LISTE[pref] = out
    return out


def hist_oublier():
    """Après une écriture au coffre (rédacteur) : relire manifeste et liste au prochain appel."""
    _MANIFEST_CACHE.pop("hist", None)
    _HIST_LISTE.clear()


def _fusion_hist(name, distant, local):
    """Version qui contient distant ET les lignes de local (ajout seul, jamais plus courte que distant)."""
    if local is None or local == distant or distant.startswith(local):
        return distant
    if local.startswith(distant):
        return local
    if name.endswith(".gz"):
        return merge_gz(distant, local)
    if not local.endswith(b"\n"):
        raise DivergentData("copie locale tronquée")
    vues = set(distant.splitlines())
    ajout = [l for l in local.splitlines() if l.strip() and l not in vues]
    tete = distant if distant.endswith(b"\n") or not distant else distant + b"\n"
    return tete + b"".join(l + b"\n" for l in ajout)


_SHA_LOCAL = {}           # {chemin: (taille, mtime, sha256)} — une empreinte locale calculée une fois par processus


def _meme_version(path, taille, ent) -> bool:
    """La copie locale EST la version du coffre : même taille que l'objet listé ET même empreinte que le manifeste
    (quand le manifeste décrit bien cet objet). Deux versions de même taille mais de lignes différentes (un rédacteur
    et un autre run) ne passent donc jamais pour identiques."""
    st = os.stat(path)
    if st.st_size != taille or not ent or ent.get("size") != taille or not ent.get("sha256"):
        return False
    cle_ = (st.st_size, st.st_mtime_ns)
    deja = _SHA_LOCAL.get(path)
    if not deja or deja[0] != cle_:
        deja = (cle_, file_sha256(path))
        _SHA_LOCAL[path] = deja
    return deja[1] == ent["sha256"]


def _hist_lisible(name, data):
    """Contenu complet ? (gzip lisible jusqu'au bout ; .jsonl terminé par un saut de ligne)."""
    if name.endswith(".gz"):
        gz_lines(data)
    elif data and not data.endswith(b"\n"):
        raise IOError("partition tronquée")


def materialize_hist(market=None, environ=None, force=False, parts_dir=PARTS_DIR) -> dict:
    """Rapatrie depuis R2 les partitions d'historique (parts/hist_*) — INDÉPENDANT de R2_PRIMARY.

    Actif seulement si R2_HIST_MATERIALIZE=1 (posé par les workflows qui lisent l'historique) ou force=True, pour
    qu'un workflow qui excluait volontairement parts/hist_* ne télécharge pas tout l'historique par surprise.

    1058 (17/12/2026, Lucas : « passe entièrement en privé les courbes de prix des books ») : la semaine en cours
    n'est plus dans git non plus. Pour chaque partition du coffre (LIST : tailles réelles ; manifeste : empreintes) :
      - absente du runner                         -> téléchargée ;
      - copie SUIVIE par git (checkout, transition) -> jamais touchée ;
      - copie non suivie identique au coffre (taille de l'objet listé ET empreinte SHA-256 du manifeste), ou dont
        cette version du coffre est déjà fusionnée ici (.git/courbes_privees_vu.json : un rédacteur qui l'a
        prolongée) -> rien à télécharger ;
      - sinon (partition courante prolongée au coffre depuis, copie de cache périmée) -> téléchargée et FUSIONNÉE
        par lignes : la version à jour du coffre, sans jamais perdre une ligne locale (une copie locale illisible
        est remplacée par celle du coffre).
    Un téléchargement dont l'empreinte diffère du manifeste (rédacteur entre son envoi et son manifeste) n'est
    accepté que lisible en entier. Doublon .jsonl / .jsonl.gz que le rédacteur a vérifié (« couvre » au manifeste) :
    seul le .gz est rapatrié — et une copie locale identique du .jsonl est retirée — pour ne lire ses lignes qu'une
    fois. Journal : des NOMBRES seulement (jamais un nom de fichier). Ne lève jamais."""
    environ = os.environ if environ is None else environ
    if not force and environ.get("R2_HIST_MATERIALIZE") != "1":
        return {}
    racine = os.path.dirname(os.path.abspath(parts_dir))
    try:
        r2 = client(environ)
        if r2 is None:
            if courbes_privees(racine):
                warn_once("hist_sans_coffre", "historique récent des courbes NON rapatrié : coffre R2 indisponible")
                print("::warning::courbes de prix : coffre R2 indisponible — les semaines récentes manquent sur ce "
                      "runner (lecture partielle)", flush=True)
            return {}
        return _materialize_hist(r2, market, parts_dir, racine)
    except Exception as exc:  # noqa: BLE001
        log(f"historique R2 non rapatrié ({type(exc).__name__}) — copies locales seules")
        print("::warning::courbes de prix : historique du coffre non rapatrié (lecture partielle)", flush=True)
        return {}


def _materialize_hist(r2, market, parts_dir, racine) -> dict:
    spec = FAMILIES["hist"]
    man, _ = load_manifest(r2, "hist")
    files = man.get("files") or {}
    listed = hist_liste(r2)
    prefix = f"hist_{market}_" if market else "hist_"
    noms = {n for n in set(files) | set(listed) if n.startswith(prefix) and spec["regex"].match(n)}
    couverts = {}
    for n in noms:
        c = (files.get(n) or {}).get("couvre") if n.endswith(".gz") else None
        b = n[:-3]
        if isinstance(c, dict) and c.get("nom") == b and b in noms and listed.get(b) == c.get("size"):
            couverts[b] = c
    present = [n for n in noms if os.path.exists(os.path.join(parts_dir, n))]
    tracked = set()
    if present:
        out = subprocess.run(["git", "ls-files", "--", parts_dir], capture_output=True, text=True)
        tracked = {os.path.basename(p) for p in out.stdout.split()} if out.returncode == 0 else set(present)
    vu = hist_vu_lire(racine)
    vu_avant = dict(vu)
    report, erreurs, ecrits = {}, 0, 0
    for name in sorted(noms):
        path = os.path.join(parts_dir, name)
        try:
            if name in couverts:
                if (os.path.exists(path) and name not in tracked
                        and os.path.getsize(path) == couverts[name].get("size")):
                    os.remove(path)                    # la copie du coffre de ce .jsonl : toute dans son .gz
                report[name] = "couvert"
                continue
            existe = os.path.exists(path)
            taille = listed.get(name)
            if taille is None:                         # au manifeste, absent du coffre
                report[name] = "present" if existe else "erreur"
                erreurs += 0 if existe else 1
                continue
            if existe and (name in tracked or vu.get(name) == taille or _meme_version(path, taille, files.get(name))):
                report[name] = "present"
                continue
            got = r2.get_with_etag(spec["prefix"] + name)
            if got is None:
                report[name] = "present" if existe else "erreur"
                erreurs += 0 if existe else 1
                continue
            data = got[0]
            if _sha256_hex(data) != (files.get(name) or {}).get("sha256"):
                _hist_lisible(name, data)
            if not existe:
                _write_atomic(path, data)
                report[name] = "telecharge"
                ecrits += 1
            else:
                with open(path, "rb") as f:
                    local = f.read()
                try:
                    neuf = _fusion_hist(name, data, local)
                except Exception:  # noqa: BLE001 — copie locale illisible : celle du coffre
                    neuf = data
                if neuf != local:
                    _write_atomic(path, neuf)
                    report[name] = "rafraichi"
                    ecrits += 1
                else:
                    report[name] = "present"
            vu[name] = len(data)
        except Exception:  # noqa: BLE001
            report[name] = "erreur"
            erreurs += 1
    if vu != vu_avant:
        hist_vu_ecrire(racine, vu)
    if ecrits:
        exclure_courbes(racine)
    if erreurs:
        warn_once("hist_erreurs", f"historique R2 : {erreurs} partition(s) non rapatriée(s)")
        print(f"::warning::courbes de prix : {erreurs} partition(s) du coffre non rapatriée(s) (lecture partielle)",
              flush=True)
    return report


def materialize(path: str, environ=None) -> bool:
    """Une partition précise : True si elle existe localement au retour."""
    if os.path.exists(path):
        return True
    if mode(environ) != "on" or not family_of(path):
        return False
    name = os.path.basename(path)
    sync_from_r2([family_of(path)], parts_dir=os.path.dirname(path) or PARTS_DIR,
                 days=0, match=lambda n: n == name, environ=environ)
    return os.path.exists(path)


def get_object_to(key: str, path: str, environ=None) -> bool:
    """Télécharge un objet arbitraire (ex. parts/hist_* déposés par
    courbes_r2) vers `path`. False si R2 indisponible ou objet absent."""
    r2 = client(environ)
    if r2 is None:
        return False
    try:
        data = r2.get(key)
    except Exception as exc:  # noqa: BLE001
        log(f"{key} : lecture impossible ({type(exc).__name__})")
        return False
    if data is None:
        return False
    _write_atomic(path, data)
    return True


if __name__ == "__main__":
    print("Utiliser scripts/r2_parts.py (pull | push | gate | verify | status).",
          file=sys.stderr)
    sys.exit(2)
