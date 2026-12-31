"""Extract exact original sentences, list items, code blocks, or table rows.

This module never rewrites or invents text: every returned item comes verbatim
from the winning slice in ``slices.json``.
"""

import re

from tokenizer import tokenize

# Split on whitespace immediately following sentence-ending punctuation (. ! ?).
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")


def _split_sentences(text: str) -> list[str]:
    """Split a paragraph into exact original sentences.

    Example:
        "Allow 100/min. Burst is 20." -> ["Allow 100/min.", "Burst is 20."]

    Args:
        text: Paragraph string from a slice block.

    Returns:
        List of non-empty original sentence strings.
    """
    parts = [part.strip() for part in SENTENCE_SPLIT_PATTERN.split(text.strip())]
    return [part for part in parts if part]


def _overlap_score(text: str, query_tokens: set[str]) -> int:
    """Count how many unique query tokens appear inside a candidate snippet.

    Example:
        query_tokens = {"uploads", "minute"}
        text = "Standard plans allow 100 uploads per minute." -> 2

    Args:
        text: Candidate sentence, list item, table row, or code block.
        query_tokens: Set of unique lowercase query tokens.

    Returns:
        Integer count of overlapping tokens.
    """
    if not query_tokens:
        return 0
    return len(query_tokens.intersection(tokenize(text)))


def _paragraph_candidates(block: dict, query_tokens: set[str], start_order: int) -> list[tuple[int, int, str]]:
    """Score every sentence in a paragraph block.

    Args:
        block: Paragraph block dictionary with a ``text`` key.
        query_tokens: Set of unique lowercase query tokens.
        start_order: Starting position counter used to preserve document order.

    Returns:
        List of ``(overlap_score, order, sentence)`` tuples.
    """
    candidates: list[tuple[int, int, str]] = []
    for offset, sentence in enumerate(_split_sentences(block.get("text", ""))):
        score = _overlap_score(sentence, query_tokens)
        candidates.append((score, start_order + offset, sentence))
    return candidates


def _list_candidates(block: dict, query_tokens: set[str], start_order: int) -> list[tuple[int, int, str]]:
    """Score every bullet item in a list block.

    Args:
        block: List block dictionary with an ``items`` key.
        query_tokens: Set of unique lowercase query tokens.
        start_order: Starting position counter used to preserve document order.

    Returns:
        List of ``(overlap_score, order, bullet_item)`` tuples.
    """
    candidates: list[tuple[int, int, str]] = []
    for offset, item in enumerate(block.get("items", [])):
        score = _overlap_score(item, query_tokens)
        candidates.append((score, start_order + offset, f"- {item}"))
    return candidates


def _table_candidates(block: dict, query_tokens: set[str], start_order: int) -> list[tuple[int, int, str]]:
    """Score every table row while always attaching the original header row.

    Example:
        headers = ["Plan", "Uploads/min"]
        row     = ["Standard", "100"]
        snippet = "Plan | Uploads/min\\nStandard | 100"

    Header overlap is added only when the row itself already matches at least
    one query token, so non-matching rows are not promoted just by sharing headers.

    Args:
        block: Table block dictionary with ``headers`` and ``rows`` keys.
        query_tokens: Set of unique lowercase query tokens.
        start_order: Starting position counter used to preserve document order.

    Returns:
        List of ``(overlap_score, order, header_plus_row_text)`` tuples.
    """
    headers = block.get("headers", [])
    header_line = " | ".join(headers) if headers else ""
    candidates: list[tuple[int, int, str]] = []

    for offset, row in enumerate(block.get("rows", [])):
        row_line = " | ".join(row)
        score = _overlap_score(row_line, query_tokens)
        if header_line and score > 0:
            score += _overlap_score(header_line, query_tokens)
        snippet = f"{header_line}\n{row_line}" if header_line else row_line
        candidates.append((score, start_order + offset, snippet))

    return candidates


def _collect_candidates(slice_obj: dict, query_tokens: set[str]) -> list[tuple[int, int, str]]:
    """Gather scored candidate snippets from every block in a slice.

    Args:
        slice_obj: One slice dictionary containing a ``blocks`` list.
        query_tokens: Set of unique lowercase query tokens.

    Returns:
        Flat list of ``(overlap_score, order, snippet)`` tuples.
    """
    candidates: list[tuple[int, int, str]] = []
    order = 0

    for block in slice_obj.get("blocks", []):
        block_type = block.get("type")
        if block_type == "paragraph":
            new_items = _paragraph_candidates(block, query_tokens, order)
        elif block_type == "list":
            new_items = _list_candidates(block, query_tokens, order)
        elif block_type == "table":
            new_items = _table_candidates(block, query_tokens, order)
        elif block_type == "code" and block.get("text"):
            score = _overlap_score(block["text"], query_tokens)
            new_items = [(score, order, block["text"])]
        else:
            new_items = []

        candidates.extend(new_items)
        order += len(new_items)

    return candidates


def _select_top_snippets(candidates: list[tuple[int, int, str]], max_items: int) -> list[str]:
    """Pick the highest-scoring snippets and restore their original reading order.

    If a slice matched only by its heading (so no body item has overlap > 0),
    falls back to returning the slice's opening ``max_items`` snippets.

    Args:
        candidates: List of ``(overlap_score, order, snippet)`` tuples.
        max_items: Maximum number of snippets to return.

    Returns:
        Ordered list of exact original snippet strings.
    """
    matched = [item for item in candidates if item[0] > 0]
    if not matched:
        return [item[2] for item in candidates[:max_items]]

    # Rank by highest overlap first (tie-break by earlier position), then re-sort for reading.
    matched.sort(key=lambda item: (-item[0], item[1]))
    top_items = sorted(matched[:max_items], key=lambda item: item[1])
    return [item[2] for item in top_items]


def extract_evidence(slice_obj: dict, query: str, max_items: int = 3) -> list[str]:
    """Return exact original snippets from a slice that best match the query.

    Algorithm:\n
        1. Tokenize the query into a unique set of words/numbers.\n
        2. Collect scored candidates from all blocks via ``_collect_candidates``.\n
        3. Fall back to full slice ``content`` only if ``blocks`` is empty.\n
        4. Select the top ``max_items`` matches in reading order via ``_select_top_snippets``.\n

    Args:
        slice_obj: One slice dictionary from ``slices.json``.
        query: Natural-language search query string.
        max_items: Maximum number of evidence snippets to return. Defaults to 3.

    Returns:
        List of exact original sentences, list items, code blocks, or
        header-prefixed table rows.

    Raises:
        ValueError: If ``max_items`` is less than 1.
    """
    if max_items < 1:
        raise ValueError(f"max_items must be >= 1, got {max_items}")

    query_tokens = set(tokenize(query))
    candidates = _collect_candidates(slice_obj, query_tokens)

    if not candidates:
        content = slice_obj.get("content", "").strip()
        return [content] if content else []

    return _select_top_snippets(candidates, max_items)
