"""Canonical embedding client for the playground.

Every embedding call site goes through this module. It speaks HTTP to the
shared embed-server (BAAI/bge-small-en-v1.5, 384-dim, port 9001). Provider
selection — local sentence-transformers today, anything else later — is a
server-side concern; this module imports no provider SDK and reads no model
name.

Design notes
------------
* ``embed()`` takes a list of texts and returns one vector per text. The
  server accepts batches, so a whole corpus costs one request per chunk.
* Failures raise :class:`EmbeddingUnavailableError`. Callers that can degrade
  (BM25 fallback) catch it; callers that cannot exit with a readable message.
* ``embed_dim()`` asks the server. ``DEFAULT_DIM`` is the last-resort value and
  the single place the dimension is written down in this repo.
* Vectors are packed as raw float32 little-endian to match the existing
  ``agentdb.sqlite3`` BLOB format.

The module is importable as ``embed.embedder`` with ``/project/tooling`` on
``sys.path``. Submodules that need it carry a shim that adds that path.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import struct
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# --- Configuration ---------------------------------------------------------

#: Fallback dimension. The live value is read from the embed-server's /health.
DEFAULT_DIM = 384

#: Probing order when EMBED_SERVER_URL is unset. The first entry is the Docker
#: Compose DNS name (central-kb network); the others cover host networking on
#: Docker and Podman. Override with EMBED_SERVER_URL to skip probing.
CANDIDATE_URLS = (
    "http://embed-server:9001",
    "http://host.containers.internal:9001",
    "http://host.docker.internal:9001",
    "http://127.0.0.1:9001",
)

BATCH_SIZE = 32
REQUEST_TIMEOUT = 30.0
PROBE_TIMEOUT = 3.0
RETRY_DELAY = 0.5
DEFAULT_CACHE_DB = Path(
    os.environ.get("KB_EMBED_CACHE_DB", "/project/.agent/embed_cache.sqlite3")
)

# Module-level memo. Reset on failure so a restarted server is rediscovered.
_server_url: str | None = None
_server_url_forced = False
_dim: int | None = None


class EmbeddingUnavailableError(RuntimeError):
    """The embedding server could not produce vectors.

    Catch this to fall back to a lexical scorer. ``url`` is the endpoint that
    was tried (or None when no endpoint answered the probe) and ``cause`` keeps
    the underlying exception for logs.
    """

    def __init__(self, message: str, *, url: str | None = None, cause: BaseException | None = None):
        super().__init__(message)
        self.url = url
        self.cause = cause


# --- Endpoint discovery ----------------------------------------------------


def _get_json(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _probe(url: str) -> tuple[bool, int | None]:
    """Return (ready, dim) for one candidate endpoint."""
    try:
        data = _get_json(f"{url.rstrip('/')}/health", PROBE_TIMEOUT)
    except Exception:
        return False, None
    if data.get("model_ready") is False:
        return False, None
    dim = data.get("dim")
    return True, dim if isinstance(dim, int) else None


def _resolve_server_url(force: bool = False) -> str | None:
    global _server_url, _server_url_forced, _dim
    if _server_url and not force:
        return _server_url

    env_url = os.environ.get("EMBED_SERVER_URL")
    if env_url:
        # An explicit URL is authoritative: use it without probing so a
        # transient health-check failure cannot silently reroute embeddings.
        _server_url = env_url.rstrip("/")
        _server_url_forced = True
        return _server_url

    for candidate in CANDIDATE_URLS:
        ready, dim = _probe(candidate)
        if ready:
            _server_url = candidate
            _server_url_forced = False
            if dim is not None:
                _dim = dim
            return _server_url
    return None


def _forget_server() -> None:
    global _server_url, _dim
    if not _server_url_forced:
        _server_url = None
    _dim = None


def server_url() -> str | None:
    """Return the endpoint in use, or None when none answers."""
    return _resolve_server_url()


def embed_dim() -> int:
    """Return the embedder's vector dimension.

    Reads ``dim`` from the embed-server's health endpoint. Falls back to
    ``DEFAULT_DIM`` only when the server is unreachable, so a running server
    with a different model is always reported truthfully.
    """
    global _dim
    if _dim is not None:
        return _dim
    url = _resolve_server_url()
    if url:
        ready, dim = _probe(url)
        if ready and dim:
            _dim = dim
            return dim
    return DEFAULT_DIM


# --- HTTP client -----------------------------------------------------------


def _post_batch(url: str, texts: list[str]) -> list[list[float]]:
    payload = json.dumps({"texts": texts}).encode("utf-8")
    req = urllib.request.Request(
        f"{url.rstrip('/')}/batch",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        raise EmbeddingUnavailableError(
            f"embed-server returned HTTP {exc.code} for {len(texts)} text(s)",
            url=url,
            cause=exc,
        ) from exc
    except Exception as exc:
        raise EmbeddingUnavailableError(
            f"embed-server unreachable at {url}: {exc}", url=url, cause=exc
        ) from exc

    if isinstance(data, dict) and data.get("error"):
        raise EmbeddingUnavailableError(
            f"embed-server error: {data['error']}", url=url
        )
    embeddings = data.get("embeddings") if isinstance(data, dict) else None
    if not isinstance(embeddings, list) or len(embeddings) != len(texts):
        raise EmbeddingUnavailableError(
            "embed-server returned a malformed /batch response "
            f"(wanted {len(texts)} vectors)",
            url=url,
        )
    return embeddings


def embed(texts: list[str]) -> list[list[float]]:
    """Embed ``texts`` and return one vector per input.

    Raises :class:`EmbeddingUnavailableError` if no vector can be produced.
    Never returns a partial result.
    """
    if isinstance(texts, str):
        raise TypeError("embed() expects list[str]; use embed_text() for one string")
    items = [str(t) for t in texts]
    if not items:
        return []

    url = _resolve_server_url()
    if not url:
        raise EmbeddingUnavailableError(
            "embedding server unreachable; tried "
            + ", ".join(CANDIDATE_URLS)
            + ". Start it with: docker compose -f tooling/central-kb/docker-compose.yml up -d embed-server"
        )

    out: list[list[float]] = []
    for start in range(0, len(items), BATCH_SIZE):
        chunk = items[start:start + BATCH_SIZE]
        last_error: EmbeddingUnavailableError | None = None
        for attempt in range(2):
            try:
                out.extend(_post_batch(url, chunk))
                last_error = None
                break
            except EmbeddingUnavailableError as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(RETRY_DELAY)
        if last_error is not None:
            _forget_server()
            raise last_error
    return out


def embed_text(text: str) -> list[float]:
    """Embed a single string. Raises :class:`EmbeddingUnavailableError`."""
    return embed([text])[0]


# --- Vector helpers --------------------------------------------------------


def pack_vector(vec: list[float]) -> bytes:
    """Pack a float list into the float32 LE BLOB the KB index uses."""
    return struct.pack(f"{len(vec)}f", *vec)


def unpack_vector(blob: bytes) -> list[float]:
    """Unpack a float32 LE BLOB back into a float list."""
    return list(struct.unpack(f"{len(blob) // 4}f", blob))


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity. Returns 0.0 when either vector is empty/zero."""
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(x * x for x in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0


# --- Content-addressed cache ----------------------------------------------


def _init_cache(db: sqlite3.Connection) -> None:
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS embed_cache (
            content_hash TEXT PRIMARY KEY,
            vector BLOB NOT NULL,
            created_at TEXT DEFAULT (datetime('now'))
        )
        """
    )


def embed_cached(text: str, label: str = "") -> list[float]:
    """Embed ``text`` with a SHA-256 content cache.

    The cache keeps query embedding latency near zero on repeats. It stores the
    same float32 BLOB format as the index. Raises
    :class:`EmbeddingUnavailableError` on a cache miss with the server down.
    """
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    DEFAULT_CACHE_DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(DEFAULT_CACHE_DB))
    try:
        db.execute("PRAGMA journal_mode=WAL")
        _init_cache(db)
        row = db.execute(
            "SELECT vector FROM embed_cache WHERE content_hash = ?",
            (content_hash,),
        ).fetchone()
        if row is not None:
            return unpack_vector(row[0])
    finally:
        db.close()

    if label:
        print(f"    [embed] {label}...", end="", flush=True)
    vec = embed_text(text)
    if label:
        print(" done", flush=True)

    db = sqlite3.connect(str(DEFAULT_CACHE_DB))
    try:
        _init_cache(db)
        db.execute(
            "INSERT OR REPLACE INTO embed_cache (content_hash, vector, created_at) "
            "VALUES (?, ?, datetime('now'))",
            (content_hash, pack_vector(vec)),
        )
        db.commit()
    finally:
        db.close()
    return vec


__all__ = [
    "DEFAULT_DIM",
    "EmbeddingUnavailableError",
    "cosine",
    "embed",
    "embed_cached",
    "embed_dim",
    "embed_text",
    "pack_vector",
    "server_url",
    "unpack_vector",
]
