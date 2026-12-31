# BM25 Search (`blocker1/bm25-search`)

Reads the single shared `slices.json` created by `heading-aware-slicing`, indexes all slices with `BM25Okapi` (`rank-bm25`), retrieves the most relevant slices for a natural-language query, extracts **exact original** sentences, list items, code blocks, or table rows (with headers), and measures token savings with `tiktoken`.

## How to Run

From the repository root (`search-engine-for-agents`):

```powershell
.\.venv\Scripts\python.exe blocker1/bm25-search/main.py "How do boolean operations short-circuit?"
```

Optional `--top-k` (number of slices, default `3`) and `--max-evidence` (evidence snippets per slice, default `3`):

```powershell
.\.venv\Scripts\python.exe blocker1/bm25-search/main.py "Operation Result Notes x in s" --top-k 2 --max-evidence 2
```

### Python Library Usage (for AI Agents)

```python
from main import search_for_agent

response = search_for_agent(
    "How do boolean operations short-circuit?",
    top_k=2,
    max_evidence=2,
)
```

### Run Automated Tests (`pytest`)

See [tests/README.md](../../tests/README.md):

```powershell
.\.venv\Scripts\pytest.exe -v
```

Interactive mode (omit the query):

```powershell
.\.venv\Scripts\python.exe blocker1/bm25-search/main.py
```

Also works from inside `blocker1/bm25-search/` because `SLICES_PATH` uses `Path(__file__).resolve()`:

```powershell
..\..\.venv\Scripts\python.exe main.py "How do boolean operations short-circuit?"
```

## Pipeline Overview

```mermaid
flowchart LR
    J["../heading-aware-slicing/data/slices.json"] --> SR["search.py\nload_shared_slices() + BM25SliceIndex"]
    TK["tokenizer.py\ntokenize()"] --> SR
    TK --> EV["evidence.py\nextract_evidence()"]
    Q["Natural-language query"] --> M["main.py\nrun_query()"]
    M --> SR
    SR --> EV
    EV --> TC["token_counter.py\ncount_tokens() + compute_reduction()"]
    TC --> OUT["Ranked evidence + heading_path + source_url + token report"]
```

---

## File-by-File Algorithm, Inputs & Outputs

### 1. `tokenizer.py` — Normalize Text to Word/Number Tokens

Converts headings, slice content, and user queries into lowercase alphanumeric tokens used by both `search.py` and `evidence.py`.

**Constant:**
- `TOKEN_PATTERN = re.compile(r"[a-z0-9]+")`

**Functions & Algorithm:**
1. `_normalize_text(text)`: converts input to lowercase (`text.lower()`).
2. `tokenize(text)`:
   - Returns `[]` if `text` is empty.
   - Splits lowercased text using `TOKEN_PATTERN.findall(...)`.
   - Intentionally keeps short condition words (`not`, `only`, `per`) and numbers/units instead of stripping stopwords.

**Example Input → Output:**
- Input: `"Allow 100 uploads/min (NOT more)."`
- Output: `["allow", "100", "uploads", "min", "not", "more"]`
- Empty input: `""` → `[]`

---

### 2. `search.py` — Load Shared Slices & Rank with BM25

Loads the single shared `slices.json` and builds a `rank_bm25.BM25Okapi` index over headings and content.

**Constant:**
```python
SLICES_PATH = (
    Path(__file__).resolve().parent.parent
    / "heading-aware-slicing"
    / "data"
    / "slices.json"
)
```

**Functions & Algorithm:**
1. `load_shared_slices(path=SLICES_PATH)`:
   - Raises `FileNotFoundError` with instructions if `slices.json` is missing.
   - Loads and returns the UTF-8 JSON dict (`source_url`, `original_tokens`, `slices`).
2. `_rank_score_indices(scores)`:
   - Returns slice indices sorted from highest BM25 score to lowest.
3. `BM25SliceIndex`:
   - `__init__(slices)`: converts every slice to tokens via `_slice_to_tokens` and builds `self.bm25 = BM25Okapi(corpus) if corpus else None` (prevents crashing on empty `slices`).
   - `_slice_to_tokens(slice_obj)`:
     - Joins `heading_path` into `heading_text`.
     - Combines as **`f"{heading_text} {heading_text} {content_text}"`** to give section headings a **2× term-frequency boost** in BM25 without a second index.
     - Tokenizes the combined string with `tokenize()`.
   - `_collect_top_hits(scores, ranked_indices, top_k)`:
     - Walks ranked indices, stops immediately on any non-positive score (`if score <= 0: break`) so unrelated zero-score slices are never returned, rounds scores to 4 decimals, and returns up to `top_k` hits.
   - `search(query, top_k=3)`:
     - Raises `ValueError` if `top_k < 1`.
     - Returns `[]` if index or tokenized query is empty.
     - Computes scores with `self.bm25.get_scores(query_tokens)`.
     - Sorts indices via `_rank_score_indices` and returns top hits via `_collect_top_hits`.

**Example Input → Output:**
- `_rank_score_indices([0.5, 4.2, 1.1])` → `[1, 2, 0]`
- `_slice_to_tokens({"heading_path": ["API", "Rate Limits"], "content": "100 uploads/min"})` →
  `["api", "rate", "limits", "api", "rate", "limits", "100", "uploads", "min"]`
- `index.search("Standard limit", top_k=1)` →
  ```python
  [
      {
          "slice": {"slice_id": "slice_001", "heading_path": ["API", "Limits"], ...},
          "score": 1.2345,
      }
  ]
  ```

---

### 3. `evidence.py` — Exact Verbatim Evidence Extraction

Narrows each winning slice down to only the best-matching original sentences, list items, table rows (always with header row), or code blocks. Never rewrites, summarizes, or invents text.

**Constant:**
- `SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")`

**Functions & Algorithm:**
1. `_split_sentences(text)`: splits a paragraph on whitespace after `.`, `!`, or `?` and drops empties.
2. `_overlap_score(text, query_tokens)`: counts unique matching tokens via `len(query_tokens.intersection(tokenize(text)))`.
3. Candidate builders (each returns `(overlap_score, order, snippet)` tuples):
   - `_paragraph_candidates`: scores each original sentence.
   - `_list_candidates`: scores each bullet item and formats `"- <item>"`.
   - `_table_candidates`: scores each row and always attaches the header line (`"<headers>\n<row>"`). Header overlap is added only when the row itself already matches ≥1 query token.
   - Code blocks inside `_collect_candidates`: scores the full code block intact.
4. `_collect_candidates(slice_obj, query_tokens)`: gathers scored candidates from every block in reading order.
5. `_select_top_snippets(candidates, max_items)`:
   - Keeps candidates with `score > 0` (falls back to the first `max_items` candidates if a slice matched only by heading).
   - Sorts by `(-score, order)`, picks the top `max_items`, then re-sorts by `order` to restore original reading order.
6. `extract_evidence(slice_obj, query, max_items=3)`:
   - Raises `ValueError` if `max_items < 1`.
   - Tokenizes query into `set(tokenize(query))`.
   - Calls `_collect_candidates`; if empty, falls back to `slice_obj["content"]`.
   - Returns `_select_top_snippets(candidates, max_items)`.

**Example Input → Output:**
- `_split_sentences("Allow 100/min. Burst is 20.")` → `["Allow 100/min.", "Burst is 20."]`
- `_overlap_score("Standard plans allow 100 uploads per minute.", {"uploads", "minute"})` → `2`
- Table match for `"Standard"` on `headers=["Plan", "Uploads/min"]`, `rows=[["Standard", "100"], ["Free", "10"]]`:
  ```text
  Plan | Uploads/min
  Standard | 100
  ```

---

### 4. `token_counter.py` — Token Counting & Reduction Report

Measures exact token counts with OpenAI's `cl100k_base` encoding via `tiktoken`.

**Constant:**
- `ENCODING = tiktoken.get_encoding("cl100k_base")`

**Functions & Algorithm:**
1. `count_tokens(text)`: returns `0` for empty strings, otherwise `len(ENCODING.encode(text))`.
2. `_zero_reduction(original_tokens, returned_tokens)`: returns `tokens_saved=0` and `reduction_percent=0.0` when `original_tokens <= 0` to prevent division by zero.
3. `compute_reduction(original_tokens, returned_tokens)`:
   - Calls `_zero_reduction` if `original_tokens <= 0`.
   - Computes `tokens_saved = max(0, original_tokens - returned_tokens)`.
   - Computes `reduction_percent = round((tokens_saved / original_tokens) * 100, 2)`.

**Example Input → Output:**
- `count_tokens("100 uploads per minute")` → `4`
- `compute_reduction(40000, 400)` →
  ```python
  {
      "original_tokens": 40000,
      "returned_tokens": 400,
      "tokens_saved": 39600,
      "reduction_percent": 99.0,
  }
  ```

---

### 5. `main.py` — Python Library & CLI Search Orchestrator

Connects slice loading, BM25 ranking, evidence extraction, and token-reduction reporting.

**Functions & Algorithm:**
1. `_validate_search_limits(top_k, max_evidence)`: raises `ValueError` if either value is `< 1`.
2. `_format_hit_result(hit, query, default_source_url, max_evidence)`: calls `extract_evidence(slice_obj, query, max_items=max_evidence)` and returns `{slice_id, score, heading_path, source_url, evidence}`.
3. `search_for_agent(query, top_k=3, max_evidence=3) -> dict`:
   - Validates limits via `_validate_search_limits`.
   - Loads `slices.json` via `load_shared_slices`.
   - Runs `BM25SliceIndex.search(query, top_k=top_k)`.
   - Formats hits via `_format_hit_result`.
   - Measures returned tokens via `count_tokens` and `compute_reduction`.
   - Returns `{query, source_url, top_k, max_evidence, results, token_report}`.
4. `_parse_args()`: configures optional positional `query`, `--top-k` (default `3`), and `--max-evidence` (default `3`).
5. `_print_header(query, source_url)`: prints query, source URL, shared `slices.json` path, and divider.
6. `_print_result(rank, result)`: prints one structured hit from `response["results"]`.
7. `_print_token_report(stats)`: prints the `tiktoken` reduction summary and whether `>=70%` target is met.
8. `run_query(query, top_k=3, max_evidence=3)`: calls `search_for_agent` and prints the header, hits, and token report (zero duplicated logic).
9. `main()`: parses args (or prompts interactively via `input()`), exits on empty query or `ValueError` from invalid limits, and calls `run_query`.

**Edge Cases Handled:**
- `top_k < 1` or `max_evidence < 1` → raises `ValueError` (CLI exits cleanly with error message).
- All BM25 scores `<= 0` → returns `results: []` (no unrelated slices).
- Empty, whitespace, or punctuation-only query → returns `results: []`, `returned_tokens: 0`.
- Oversized `top_k` / `max_evidence` → returns available slices/items without error.
- Heading-only match → falls back to opening `max_evidence` snippets.
- Returned tokens > `original_tokens` or `original_tokens <= 0` → clamps savings/reduction safely at `0`.

**Example Output (`--top-k 2 --max-evidence 2`):**
```text
Query: How do boolean operations short-circuit?
Source: https://docs.python.org/3/library/stdtypes.html
Shared slices file: D:\...\blocker1\heading-aware-slicing\data\slices.json
------------------------------------------------------------
[1] slice_004 (score=17.1327)
Heading path: Built-in Types > Boolean Operations — and , or , not
Source URL:   https://docs.python.org/3/library/stdtypes.html
Evidence:
These are the Boolean operations, ordered by ascending priority:
- This is a short-circuit operator, so it only evaluates the second argument if the first one is false.
------------------------------------------------------------
[2] slice_051 (score=6.3311)
Heading path: Built-in Types > Type Annotation Types — Generic Alias , Union > Union Type
Source URL:   https://docs.python.org/3/library/stdtypes.html
Evidence:
>>> isinstance(1, int | list[int])  # short-circuit evaluation
True
>>> isinstance([1], int | list[int])
Traceback (most recent call last):
  ...
TypeError: isinstance() argument 2 cannot be a parameterized generic
------------------------------------------------------------
Token Reduction Report (tiktoken cl100k_base):
  Original page tokens: 54,976
  Returned tokens:      86
  Tokens saved:         54,890
  Reduction:            99.84%
  >=70% target met:     YES
```
