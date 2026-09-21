"""Tests for the dependency-free text embedding."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import embedding


def test_deterministic():
    assert embedding.embed("Rencora builds software") == embedding.embed("Rencora builds software")


def test_self_similarity_is_one():
    v = embedding.embed("The build failed")
    assert abs(embedding.cosine(v, v) - 1.0) < 1e-6


def test_related_beats_unrelated():
    q = embedding.embed("build error in authentication service")
    related = embedding.embed("the authentication service build failed")
    unrelated = embedding.embed("a recipe for chocolate cake with strawberries")
    assert embedding.cosine(q, related) > embedding.cosine(q, unrelated)


def test_blob_roundtrip():
    v = embedding.embed("persist me")
    back = embedding.from_blob(embedding.to_blob(v))
    assert len(back) == embedding.DIM
    assert abs(embedding.cosine(v, back) - 1.0) < 1e-5
