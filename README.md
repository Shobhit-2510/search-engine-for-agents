# Search Engine for Agents (Produck Quackathon)

Lightweight, **in-memory** document retrieval engine for AI agents solving **Blocker 1 ("The whole page comes back")**: given a URL and query, it slices the page by heading hierarchy and returns only exact matching evidence with **≥70% fewer tokens**—never writing `slices.json` to disk.

## Project Structure

```text
search-engine-for-agents/
├── AGENTS.md
├── README.md
├── requirements.txt
├── blocker1/
│   ├── heading-aware-slicing/   # Fetches, parses, and slices HTML in memory
│   │   └── README.md
│   └── bm25-search/             # Ranks in-memory slices with BM25 and extracts evidence
│       └── README.md
└── tests/                       # Offline pytest suite
    ├── README.md
    └── test_bm25_search.py
```

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## How to Run

### 1. Search a URL with BM25 (CLI)

```powershell
.\.venv\Scripts\python.exe blocker1/bm25-search/main.py https://docs.python.org/3/library/stdtypes.html "How do boolean operations short-circuit?" --top-k 2 --max-evidence 2
```

- `--top-k` (default `3`): number of top matching slices to return.
- `--max-evidence` (default `3`): max exact evidence snippets extracted per slice.

### 2. Search from an AI agent / Python library

```python
import sys
sys.path.insert(0, "blocker1/bm25-search")

from main import search_for_agent

response = search_for_agent(
    "https://docs.python.org/3/library/stdtypes.html",
    "How do boolean operations short-circuit?",
    top_k=2,
    max_evidence=2,
)
```

### 3. Run Tests (`pytest`)

```powershell
.\.venv\Scripts\pytest.exe -v
```

## Documentation

- [Heading-Aware Slicing README](blocker1/heading-aware-slicing/README.md) — HTML fetching, boilerplate removal, and heading hierarchy slicing in memory.
- [BM25 Search README](blocker1/bm25-search/README.md) — tokenization, 2× heading weighting, `search_for_agent(url, query, ...)`, exact evidence extraction, and edge cases.
- [Tests README](tests/README.md) — offline `pytest` commands and edge-case test coverage.
