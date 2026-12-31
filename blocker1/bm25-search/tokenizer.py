"""Simple tokenizer that preserves words, numbers, and condition terms.

Used by both ``search.py`` (for BM25 indexing/querying) and ``evidence.py``
(for matching individual sentences and table rows against a query).
"""

import re

# Matches lowercase ASCII letters and digits, splitting on punctuation/spaces.
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def _normalize_text(text: str) -> str:
    """Convert raw text to lowercase before splitting into tokens.

    Args:
        text: Raw input string (heading, content, or query).

    Returns:
        Lowercased string.
    """
    return text.lower()


def tokenize(text: str) -> list[str]:
    """Lowercase text and split it into alphanumeric word/number tokens.

    Intentionally avoids aggressive stopword removal so short condition words
    (such as ``not``, ``only``, ``per``) and numeric units remain searchable.

    Example:
        "Allow 100 uploads/min (NOT more)." -> ["allow", "100", "uploads", "min", "not", "more"]

    Args:
        text: Raw text string to tokenize.

    Returns:
        List of lowercase alphanumeric token strings, or ``[]`` if empty.
    """
    if not text:
        return []
    return TOKEN_PATTERN.findall(_normalize_text(text))
