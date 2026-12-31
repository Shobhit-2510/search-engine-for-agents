# Tests (`tests/`)

Automated `pytest` suite for **Blocker 1** (`search_for_agent()`, `BM25SliceIndex.search()`, `extract_evidence()`, and `compute_reduction()`).

## How to Run

From the repository root (`search-engine-for-agents`):

```powershell
.\.venv\Scripts\pytest.exe -v
```

*(If `pytest` is not installed in `.venv` yet, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` first.)*

## What `test_bm25_search.py` Verifies

| Test | Edge Case / Behavior Verified |
| --- | --- |
| `test_search_for_agent_returns_structured_results` | `top_k=2, max_evidence=2` returns structured dict, respects limits, and achieves `>=70%` token reduction |
| `test_invalid_limits_raise_value_error` | `top_k <= 0` or `max_evidence <= 0` raises `ValueError` |
| `test_zero_score_query_returns_empty` | Query matching no words on the page returns `results == []` and `returned_tokens == 0` |
| `test_empty_and_punctuation_query_returns_empty` | `""`, `"   "`, and `"???"` return empty results without crashing |
| `test_oversized_limits_do_not_crash` | `top_k=999, max_evidence=999` returns available items with no `IndexError` |
| `test_empty_slices_and_zero_original_tokens` | Empty index returns `[]`; `original_tokens=0` returns `0.0%` reduction |
| `test_heading_only_match_returns_opening_snippets` | Heading-only match falls back to opening snippets so `evidence` is never empty |
| `test_returned_tokens_exceeding_original_clamps_to_zero` | `tokens_saved` and `reduction_percent` clamp at `0` |
| `test_relative_path_resolves_shared_slices_file` | `SLICES_PATH` reliably locates `blocker1/heading-aware-slicing/data/slices.json` |
