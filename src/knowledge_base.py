from __future__ import annotations

import math
import re
from typing import Iterable

DOCS = [
    "Refund allowed within 7 days from delivery for undamaged products.",
    "Shipping delays beyond 5 business days may be compensated after verification.",
    "Order status can be shared proactively with tracking guidance.",
    "Warranty claims require product id and issue details before replacement review.",
]


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def semantic_search(query: str, top_k: int = 1) -> dict:
    """Simple semantic search with optional vector backend fallback.

    If sentence-transformers + faiss are available, this function can be extended.
    For hackathon reliability, this lexical-semantic scorer is deterministic and offline-safe.
    """
    q_tokens = _tokenize(query)
    scored: list[tuple[float, str]] = []
    for doc in DOCS:
        score = _jaccard(q_tokens, _tokenize(doc))
        scored.append((score, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    hits = [{"score": round(score, 3), "snippet": doc} for score, doc in scored[: max(1, top_k)]]
    best = hits[0]
    return {
        "snippet": best["snippet"],
        "score": best["score"],
        "hits": hits,
    }
