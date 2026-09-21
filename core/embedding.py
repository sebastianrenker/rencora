"""core/embedding.py — dependency-free text embedding for the semantic
knowledge search (part 6).

Deliberately NO neural model: heavy dependencies (torch/transformers) are
excluded from the build. Instead, deterministic feature hashing over
signed uni- and bigrams, L2-normalized. This yields real,
reproducible similarity ranking (close to lexical semantics) and can
later be swapped 1:1 for real embeddings — the interface
(embed / to_blob / from_blob / cosine) stays the same.
"""

from __future__ import annotations

import hashlib
import math
import re
import struct

DIM = 256
_TOKEN = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall((text or "").lower())


def _hash(feature: str) -> int:
    return int.from_bytes(hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest(), "big")


def embed(text: str) -> list[float]:
    """Deterministischer, L2-normalisierter Vektor der Laenge DIM."""
    vec = [0.0] * DIM
    toks = _tokens(text)
    feats = list(toks)
    feats += [f"{a}_{b}" for a, b in zip(toks, toks[1:])]  # Bigramme fuer Kontext
    for f in feats:
        h = _hash(f)
        idx = h % DIM
        sign = 1.0 if (h >> 1) & 1 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def to_blob(vec: list[float]) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def from_blob(blob: bytes) -> list[float]:
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}f", blob))


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))  # bereits normalisiert
