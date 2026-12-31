# Search Engine for Agents (Produck Quackathon)

Lightweight document retrieval engine for AI agents, solving **Blocker 1 ("The whole page comes back")**: instead of returning an entire 40,000+ token webpage, it slices pages by heading hierarchy and returns only exact matching evidence with **≥70% fewer tokens**.

## Project Structure

```text
search-engine-for-agents/
├── AGENTS.md
├── README.md
├── requirements.txt
├── blocker1/
│   ├── heading-aware-slicing/   # Fetches, parses, and slices HTML into slices.json
│   │   ├── README.md
│   │   └── data/slices.json     # Single shared slices file
│   └── bm25-search/             # Searches slices.json with BM25 and extracts exact evidence
│       └── README.md
└── tests/                       # Automated pytest suite
    ├── README.md
    └── test_bm25_search.py
```

## Setup

Create the virtual environment and install dependencies from the root `requirements.txt`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## How to Run

### 1. Slice a webpage into `slices.json`

```powershell
.\.venv\Scripts\python.exe blocker1/heading-aware-slicing/main.py https://docs.python.org/3/library/stdtypes.html
```

### 2. Search with BM25 (CLI)

```powershell
.\.venv\Scripts\python.exe blocker1/bm25-search/main.py "How do boolean operations short-circuit?" --top-k 2 --max-evidence 2
```

- `--top-k` (default `3`): number of top matching slices to return.
- `--max-evidence` (default `3`): max exact evidence snippets extracted per slice.

### 3. Search from an AI agent / Python library

```python
import sys
sys.path.insert(0, "blocker1/bm25-search")

from main import search_for_agent

response = search_for_agent(
    "How do boolean operations short-circuit?",
    top_k=2,
    max_evidence=2,
)
```

Returns a structured `dict` containing `query`, `source_url`, `top_k`, `max_evidence`, `results` (each with `slice_id`, `score`, `heading_path`, `source_url`, `evidence`), and `token_report`.

### 4. Run Tests (`pytest`)

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Documentation

- [Heading-Aware Slicing README](blocker1/heading-aware-slicing/README.md) — HTML fetching, boilerplate removal, heading hierarchy slicing, and `slices.json` format.
- [BM25 Search README](blocker1/bm25-search/README.md) — tokenization, 2× heading weighting, `search_for_agent()`, exact evidence extraction, edge cases, and token-reduction reporting.
- [Tests README](tests/README.md) — `pytest` commands and edge-case test coverage.
