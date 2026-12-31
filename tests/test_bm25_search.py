"""Offline pytest suite for in-memory BM25 search, evidence extraction, and edge cases."""

import sys
from pathlib import Path

import pytest

# Add blocker1/bm25-search to sys.path so its modules can be imported directly.
BM25_DIR = Path(__file__).resolve().parent.parent / "blocker1" / "bm25-search"
if str(BM25_DIR) not in sys.path:
    sys.path.insert(0, str(BM25_DIR))

import main as bm25_main
from evidence import extract_evidence
from search import BM25SliceIndex
from token_counter import compute_reduction

TEST_URL = "https://example.com/docs"
SLICES_JSON_PATH = (
    Path(__file__).resolve().parent.parent
    / "blocker1"
    / "heading-aware-slicing"
    / "data"
    / "slices.json"
)

SAMPLE_PAYLOAD = {
    "source_url": TEST_URL,
    "title": "Example Docs",
    "original_tokens": 40000,
    "slices": [
        {
            "slice_id": "slice_001",
            "source_url": TEST_URL,
            "heading_path": ["API", "Boolean Operations"],
            "content": (
                "These are the Boolean operations. "
                "The operator or short-circuits if the first operand is true. "
                "The operator and short-circuits if the first operand is false."
            ),
            "blocks": [
                {
                    "type": "paragraph",
                    "text": (
                        "These are the Boolean operations. "
                        "The operator or short-circuits if the first operand is true. "
                        "The operator and short-circuits if the first operand is false."
                    ),
                }
            ],
        },
        {
            "slice_id": "slice_002",
            "source_url": TEST_URL,
            "heading_path": ["API", "Rate Limits"],
            "content": "Standard plans allow 100 uploads per minute.",
            "blocks": [
                {
                    "type": "table",
                    "headers": ["Plan", "Uploads/min"],
                    "rows": [["Standard", "100"], ["Free", "10"]],
                }
            ],
        },
        {
            "slice_id": "slice_003",
            "source_url": TEST_URL,
            "heading_path": ["API", "Authentication"],
            "content": "Include a Bearer token in the Authorization header.",
            "blocks": [
                {
                    "type": "paragraph",
                    "text": "Include a Bearer token in the Authorization header.",
                }
            ],
        },
    ],
}


@pytest.fixture
def mock_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace network fetching with an in-memory sample payload for fast offline tests."""
    monkeypatch.setattr(bm25_main, "_fetch_and_slice", lambda url: SAMPLE_PAYLOAD)


def test_search_for_agent_returns_structured_results(mock_fetch: None) -> None:
    """Normal call respects top_k, max_evidence, and >=70% token reduction."""
    res = bm25_main.search_for_agent(
        TEST_URL,
        "How do boolean operations short-circuit?",
        top_k=2,
        max_evidence=2,
    )
    assert res["source_url"] == TEST_URL
    assert res["top_k"] == 2
    assert res["max_evidence"] == 2
    assert len(res["results"]) == 1
    assert len(res["results"][0]["evidence"]) <= 2
    assert res["token_report"]["reduction_percent"] >= 70.0


@pytest.mark.parametrize("top_k,max_evidence", [(0, 3), (-1, 3), (3, 0), (3, -2)])
def test_invalid_limits_raise_value_error(top_k: int, max_evidence: int) -> None:
    """Non-positive slice or evidence limits are rejected up front."""
    with pytest.raises(ValueError):
        bm25_main.search_for_agent(TEST_URL, "boolean", top_k=top_k, max_evidence=max_evidence)


@pytest.mark.parametrize("bad_url", ["", "   ", "ftp://example.com"])
def test_invalid_url_raises_value_error(bad_url: str) -> None:
    """Empty or non-HTTP/HTTPS URLs raise ValueError before fetching."""
    with pytest.raises(ValueError):
        bm25_main.search_for_agent(bad_url, "boolean", top_k=2, max_evidence=2)


def test_zero_score_query_returns_empty(mock_fetch: None) -> None:
    """Queries with no matching document words return no unrelated slices."""
    res = bm25_main.search_for_agent(TEST_URL, "zzzznonexistenttoken99999", top_k=3, max_evidence=3)
    assert res["results"] == []
    assert res["token_report"]["returned_tokens"] == 0


@pytest.mark.parametrize("bad_query", ["", "   ", "???"])
def test_empty_and_punctuation_query_returns_empty(mock_fetch: None, bad_query: str) -> None:
    """Empty, whitespace, or punctuation-only queries return empty results cleanly."""
    res = bm25_main.search_for_agent(TEST_URL, bad_query, top_k=3, max_evidence=3)
    assert res["results"] == []
    assert res["token_report"]["returned_tokens"] == 0


def test_oversized_limits_do_not_crash(mock_fetch: None) -> None:
    """Large top_k and max_evidence safely return only available slices/items."""
    res = bm25_main.search_for_agent(TEST_URL, "boolean operations", top_k=999, max_evidence=999)
    assert len(res["results"]) == 1
    assert len(res["results"][0]["evidence"]) >= 1


def test_empty_slices_and_zero_original_tokens() -> None:
    """Empty slice list and zero baseline tokens do not crash or divide by zero."""
    assert BM25SliceIndex([]).search("boolean", top_k=3) == []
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
    assert extract_evidence(slice_obj, "Rate Limits", max_items=1) == [
        "Standard plans allow 100 uploads."
    ]


def test_returned_tokens_exceeding_original_clamps_to_zero() -> None:
    """Token savings never go negative even if returned text is longer than original."""
    stats = compute_reduction(original_tokens=10, returned_tokens=25)
    assert stats["tokens_saved"] == 0
    assert stats["reduction_percent"] == 0.0


def test_no_slices_json_file_is_created(mock_fetch: None) -> None:
    """Running search_for_agent never creates data/slices.json on disk."""
    bm25_main.search_for_agent(TEST_URL, "boolean operations", top_k=2, max_evidence=2)
    assert not SLICES_JSON_PATH.exists()
