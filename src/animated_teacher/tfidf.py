"""Small local TF-IDF key-term extraction (standard library only).

The planner uses this to pull the terms that actually carry a chunk of
pasted text, so a generic lesson highlights vocabulary instead of
guessing. It is fitted fresh on each lesson's own chunks, works fully
offline, and is deterministic: the same input gives the same terms.
"""
from __future__ import annotations

import math
import re
from collections import Counter

STOPWORDS = frozenset(
    """
    a an the and or but if then else when while of at by for with about into
    through after over between out against during without before under around
    among is are was were be been being have has had do does did will would
    shall should can could may might must this that these those it its as
    from to in on not no yes so such than too very just also each other more
    most many much own same only over under again further once here there all
    any both few nor own how what why which who whom whose where
    """.split()
)

_TOKEN_RE = re.compile(r"[a-z][a-z0-9\-]{2,}")


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens with stopwords removed and plurals folded."""
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text.lower()):
        token = raw.strip("-")
        if token in STOPWORDS or len(token) < 3:
            continue
        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif token.endswith("ses") and len(token) > 4:
            token = token[:-2]
        elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
            token = token[:-1]
        tokens.append(token)
    return tokens


def _idf(documents: list[list[str]]) -> dict[str, float]:
    total = len(documents) or 1
    df: Counter[str] = Counter()
    for doc in documents:
        df.update(set(doc))
    return {
        term: math.log((1 + total) / (1 + count)) + 1.0
        for term, count in df.items()
    }


def key_terms_for_chunks(chunks: list[str], per_chunk: int = 4) -> list[list[str]]:
    """Top TF-IDF terms for each chunk, ranked within that chunk."""
    tokenised = [tokenize(chunk) for chunk in chunks]
    idf = _idf(tokenised)
    results: list[list[str]] = []
    for tokens in tokenised:
        counts = Counter(tokens)
        scored = sorted(
            counts.items(),
            key=lambda item: (-(1 + math.log(item[1])) * idf.get(item[0], 1.0), item[0]),
        )
        results.append([term for term, _ in scored[:per_chunk]])
    return results


def overall_key_terms(text: str, limit: int = 10) -> list[str]:
    """Most characteristic terms of a whole document."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    if not sentences:
        return []
    per_sentence = key_terms_for_chunks(sentences, per_chunk=3)
    counts: Counter[str] = Counter()
    for terms in per_sentence:
        counts.update(terms)
    return [term for term, _ in counts.most_common(limit)]
