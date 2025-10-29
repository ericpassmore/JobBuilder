"""Keyword extraction heuristics for job descriptions."""

from __future__ import annotations

import re
from collections import Counter
from typing import Iterable, List

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "that",
    "this",
    "will",
    "your",
    "have",
    "are",
    "you",
    "our",
    "about",
    "into",
    "work",
    "team",
    "role",
    "skills",
    "experience",
    "years",
    "when",
    "where",
    "what",
    "who",
    "how",
    "must",
    "should",
    "ability",
    "strong",
    "good",
    "other",
    "per",
    "using",
    "across",
    "able",
    "least",
    "including",
    "preferred",
}


TOKEN_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+/#.\-]{2,}")


def tokenize(text: str) -> Iterable[str]:
    for token in TOKEN_PATTERN.findall(text):
        yield token.strip()


def extract_keywords(text: str, max_keywords: int = 15) -> List[str]:
    """Return top keywords extracted from the provided text."""

    counter = Counter()
    canonical_to_original: dict[str, str] = {}

    for token in tokenize(text):
        canonical = token.lower()
        if canonical in STOPWORDS:
            continue
        counter[canonical] += 1
        canonical_to_original.setdefault(canonical, token)

    most_common = counter.most_common(max_keywords * 3)

    keywords: List[str] = []
    for canonical, _ in most_common:
        original = canonical_to_original[canonical]
        if original.upper() == original and len(original) <= 2:
            # Skip tiny acronyms that offer little value.
            continue
        keywords.append(original)
        if len(keywords) >= max_keywords:
            break

    return keywords
