"""Pytest suite for Blocker 1 BM25 search, evidence extraction, and edge cases."""

import sys
from pathlib import Path

import pytest

# Add blocker1/bm25-search to sys.path so its modules can be imported directly.
BM25_DIR = Path(__file__).resolve().parent.parent / "blocker1" / "bm25-search"
if str(BM25_DIR) not in sys.path:
    sys.path.insert(0, str(BM25_DIR))

from evidence import extract_evidence
from main import search_for_agent
from search import BM25SliceIndex, SLICES_PATH
from token_counter import compute_reduction


def test_search_for_agent_returns_structured_results() -> None:
    """Normal call respects top_k, max_evidence, and >=70% token reduction."""
    res = search_for_agent(
        "How do boolean operations short-circuit?",
        top_k=2,
        max_evidence=2,
    )
    assert res["top_k"] == 2
    assert res["max_evidence"] == 2
    assert len(res["results"]) == 2
    assert all(len(item["evidence"]) <= 2 for item in res["results"])
    assert res["token_report"]["reduction_percent"] >= 70.0


@pytest.mark.parametrize("top_k,max_evidence", [(0, 3), (-1, 3), (3, 0), (3, -2)])
def test_invalid_limits_raise_value_error(top_k: int, max_evidence: int) -> None:
    """Non-positive slice or evidence limits are rejected up front."""
    with pytest.raises(ValueError):
        search_for_agent("boolean", top_k=top_k, max_evidence=max_evidence)


def test_zero_score_query_returns_empty() -> None:
    """Queries with no matching document words return no unrelated slices."""
    res = search_for_agent("zzzznonexistenttoken99999", top_k=3, max_evidence=3)
    assert res["results"] == []
    assert res["token_report"]["returned_tokens"] == 0


@pytest.mark.parametrize("bad_query", ["", "   ", "???"])
def test_empty_and_punctuation_query_returns_empty(bad_query: str) -> None:
    """Empty, whitespace, or punctuation-only queries return empty results cleanly."""
    res = search_for_agent(bad_query, top_k=3, max_evidence=3)
    assert res["results"] == []
    assert res["token_report"]["returned_tokens"] == 0


def test_oversized_limits_do_not_crash() -> None:
    """Large top_k and max_evidence safely return only available slices/items."""
    res = search_for_agent("boolean operations", top_k=999, max_evidence=999)
    assert len(res["results"]) >= 1
    assert all(len(item["evidence"]) >= 1 for item in res["results"])


def test_empty_slices_and_zero_original_tokens() -> None:
    """Empty slice list and zero baseline tokens do not crash or divide by zero."""
    hits = BM25SliceIndex([]).search("boolean", top_k=3)
    assert hits == []
    assert compute_reduction(0, 10)["reduction_percent"] == 0.0


def test_heading_only_match_returns_opening_snippets() -> None:
    """When only the heading matches (0 body overlap), opening items are returned."""
    slice_obj = {
        "slice_id": "s1",
        "heading_path": ["Rate Limits"],
        "content": "Standard plans allow 100 uploads.",
        "blocks": [
            {"type": "paragraph", "text": "Standard plans allow 100 uploads. Burst is 20."}
        ],
    }
    evidence = extract_evidence(slice_obj, "Rate Limits", max_items=1)
    assert evidence == ["Standard plans allow 100 uploads."]


def test_returned_tokens_exceeding_original_clamps_to_zero() -> None:
    """Token savings never go negative even if returned text is longer than original."""
    stats = compute_reduction(original_tokens=10, returned_tokens=25)
    assert stats["tokens_saved"] == 0
    assert stats["reduction_percent"] == 0.0


def test_relative_path_resolves_shared_slices_file() -> None:
    """SLICES_PATH points to the single shared slices.json regardless of cwd."""
    assert SLICES_PATH.name == "slices.json"
    assert SLICES_PATH.exists()
