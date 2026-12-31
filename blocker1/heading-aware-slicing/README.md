# Heading-Aware Slicing (`blocker1/heading-aware-slicing`)

Fetches a webpage, strips boilerplate HTML, slices the document by its `h1`–`h6` heading hierarchy while preserving exact original text, conditions, units, lists, tables (with headers), and code blocks, and saves everything to the single shared file:

```text
blocker1/heading-aware-slicing/data/slices.json
```

## How to Run

From the repository root (`search-engine-for-agents`):

```powershell
.\.venv\Scripts\python.exe blocker1/heading-aware-slicing/main.py https://docs.python.org/3/library/stdtypes.html
```

If you omit the URL, the script prompts you to enter one interactively.

## Pipeline Overview

```mermaid
flowchart LR
    U["Webpage URL"] --> C["crawler.py\nfetch_html()"]
    C --> P["parser.py\nparse_html() / get_page_title() / extract_full_text()"]
    P --> S["slicer.py\nslice_document()"]
    P --> T["main.py\ncount_original_tokens()"]
    S --> ST["storage.py\nsave_slices()"]
    T --> ST
    ST --> J["data/slices.json"]
```

---

## File-by-File Algorithm, Inputs & Outputs

### 1. `crawler.py` — Fetch Raw HTML

Downloads HTML from an HTTP/HTTPS webpage while validating the URL and fixing character encoding.

**Functions & Algorithm:**
1. `_validate_url(url)`:
   - Strips surrounding whitespace.
   - Parses the URL with `urllib.parse.urlparse`.
   - Raises `ValueError` if scheme is not `http`/`https` or if the host (`netloc`) is missing.
2. `fetch_html(url, timeout=15)`:
   - Validates the URL via `_validate_url`.
   - Sends `requests.get(target_url, headers=DEFAULT_HEADERS, timeout=timeout)`.
   - Calls `response.raise_for_status()`; wraps any `requests.RequestException` in a `RuntimeError`.
   - Fixes encoding via `_resolve_encoding(response)`.
   - Returns `response.text`.
3. `_resolve_encoding(response)`:
   - If `response.encoding` is missing or defaults to `"iso-8859-1"`, replaces it with `response.apparent_encoding or "utf-8"` so symbols like `—` or `¶` are decoded properly.

**Example Input → Output:**
- Input:
  ```python
  fetch_html(" https://example.com/docs ", timeout=15)
  ```
- Output:
  ```text
  "<!doctype html><html><head><title>API Docs</title></head><body>...</body></html>"
  ```
- Invalid input:
  ```python
  fetch_html("ftp://example.com")  # Raises ValueError: Invalid URL (expected http/https)
  ```

---

### 2. `parser.py` — Parse HTML & Remove Boilerplate

Converts raw HTML into a cleaned `BeautifulSoup` tree, extracts the page title, and extracts full readable text for baseline token counting.

**Constants:**
- `NOISE_TAGS = ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside")`

**Functions & Algorithm:**
1. `_remove_boilerplate(soup)`:
   - Finds every tag in `NOISE_TAGS` and calls `tag.decompose()` to remove it completely in place.
2. `parse_html(html)`:
   - Builds `BeautifulSoup(html, "html.parser")` (Python stdlib parser).
   - Calls `_remove_boilerplate(soup)` and returns the cleaned tree.
3. `_clean_text(text)`:
   - Collapses tabs, newlines, and repeated spaces via `" ".join(text.split())`.
4. `get_page_title(soup)`:
   - Checks `<title>` first and cleans it.
   - Falls back to the first `<h1>` heading if `<title>` is missing or empty.
   - Returns `"Untitled Page"` if neither exists.
5. `extract_full_text(soup)`:
   - Uses `soup.body` if present (otherwise `soup`).
   - Extracts text separated by newlines, cleans each line with `_clean_text`, drops empty lines, and joins with `"\n"`.

**Example Input → Output:**
- Input HTML:
  ```html
  <html>
    <head><title>  API   Docs  </title></head>
    <body>
      <nav>Home | Pricing</nav>
      <main><h1>API</h1><p>  100  req/min </p></main>
    </body>
  </html>
  ```
- `parse_html(html)` → `BeautifulSoup` with `<nav>Home | Pricing</nav>` removed.
- `get_page_title(soup)` → `"API Docs"`
- `extract_full_text(soup)` →
  ```text
  API
  100 req/min
  ```

---

### 3. `slicer.py` — Heading-Aware Document Slicing

Walks headings (`h1`–`h6`) and content tags (`p`, `ul`, `ol`, `table`, `pre`) in document order and groups exact original blocks under their active heading hierarchy.

**Constants:**
- `HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}`
- `CONTENT_TAGS = ("p", "ul", "ol", "table", "pre")`
- `TARGET_TAGS = list(HEADING_TAGS.keys()) + list(CONTENT_TAGS)`

**Complete Algorithm (`slice_document`):**
1. Choose the main content container via `_get_content_root(soup)` (`<main>` → `<article>` → `<body>` → `soup`).
2. Initialize `heading_stack = []`, `slices = []`, `current_heading_path = ["Document"]`, and `current_blocks = []`.
3. Loop through every tag in `root.find_all(TARGET_TAGS)` in page order:
   - Skip the tag if `_is_nested_inside_content(element)` is `True` (ancestor is `<li>`, `<table>`, or `<pre>`), preventing duplicates such as `<p>` inside `<li>`.
   - **If heading tag (`h1`–`h6`):**
     1. Extract cleaned text via `_extract_heading_text` (strips trailing anchor symbols like `¶` and `#`).
     2. If `current_blocks` is non-empty, finalize them into a slice via `_build_slice` and clear `current_blocks`.
     3. Update `heading_stack` via `_update_heading_stack`: pop all entries whose level is `>=` the new level, push `(level, heading_text)`, and return `[text for _, text in heading_stack]`.
   - **If content tag (`p`, `ul`, `ol`, `table`, `pre`):**
     - Convert via `_extract_content_block(element)`:
       - `<p>` → `{"type": "paragraph", "text": ...}` (cleaned single line)
       - `<ul>` / `<ol>` → `_extract_list_block`: direct `<li>` children only (`recursive=False`)
       - `<table>` → `_extract_table_block`: `<thead>` cells as `headers` (or fallback to an all-`<th>` row), remaining rows as `rows`, plus pipe-delimited `text`
       - `<pre>` → `{"type": "code", "text": ...}` (preserves internal indentation and newlines)
     - Append non-empty block to `current_blocks`.
4. After the loop, flush any remaining `current_blocks` via `_build_slice`.

**Heading Stack Example (`_update_heading_stack`):**
- Current stack: `[(1, "API"), (2, "Auth"), (3, "Tokens")]`
- Next heading: `<h2>Rate Limits</h2>` (`level=2`)
  - Pop `(3, "Tokens")` (`3 >= 2`)
  - Pop `(2, "Auth")` (`2 >= 2`)
  - Keep `(1, "API")` (`1 < 2`)
  - Push `(2, "Rate Limits")`
- New `heading_path`: `["API", "Rate Limits"]`

**Example Input → Output:**
- Input HTML:
  ```html
  <main>
    <h1>API Reference¶</h1>
    <h2>Rate Limits</h2>
    <p>Standard plans allow 100 uploads per minute.</p>
    <ul><li><p>Retry after 5 seconds.</p></li></ul>
    <table>
      <thead><tr><th>Plan</th><th>Limit</th></tr></thead>
      <tbody><tr><td>Free</td><td>10/min</td></tr></tbody>
    </table>
  </main>
  ```
- Output (`list[dict]`):
  ```json
  [
    {
      "slice_id": "slice_001",
      "source_url": "https://example.com/docs",
      "heading_path": ["API Reference", "Rate Limits"],
      "heading": "Rate Limits",
      "content": "Standard plans allow 100 uploads per minute.\n\n- Retry after 5 seconds.\n\nPlan | Limit\nFree | 10/min",
      "blocks": [
        { "type": "paragraph", "text": "Standard plans allow 100 uploads per minute." },
        { "type": "list", "items": ["Retry after 5 seconds."], "text": "- Retry after 5 seconds." },
        {
          "type": "table",
          "headers": ["Plan", "Limit"],
          "rows": [["Free", "10/min"]],
          "text": "Plan | Limit\nFree | 10/min"
        }
      ]
    }
  ]
  ```

---

### 4. `storage.py` — Save Shared `slices.json`

Persists sliced document data to the single shared JSON file path.

**Constant:**
- `SLICES_PATH = Path(__file__).resolve().parent / "data" / "slices.json"`

**Functions & Algorithm:**
1. `_ensure_parent_dir(path)`: creates parent directories (`mkdir(parents=True, exist_ok=True)`).
2. `save_slices(payload, path=SLICES_PATH)`:
   - Calls `_ensure_parent_dir(path)`.
   - Writes UTF-8 JSON with `ensure_ascii=False` (keeps symbols like `—` readable) and `indent=2`.
   - Returns `path`.

**Example Input → Output:**
- Input:
  ```python
  save_slices({"source_url": "https://example.com", "title": "Docs", "original_tokens": 1200, "slice_count": 1, "slices": [...]})
  ```
- Output:
  ```text
  WindowsPath('.../blocker1/heading-aware-slicing/data/slices.json')
  ```

---

### 5. `main.py` — CLI Pipeline Orchestrator

Coordinates fetching, parsing, token counting, slicing, saving, and printing a summary.

**Functions & Algorithm:**
1. `_read_url_input()`: reads URL from `sys.argv[1]` if provided, otherwise prompts via `input()`.
2. `count_original_tokens(text)`: loads `tiktoken.get_encoding("cl100k_base")` and returns `len(encoding.encode(text))`.
3. `_build_payload(url, title, original_tokens, slices)`: builds the top-level JSON dictionary with `source_url`, `title`, `original_tokens`, `slice_count`, and `slices`.
4. `_print_summary(title, original_tokens, slice_count, output_path)`: prints title, formatted token count, slice count, and saved path.
5. `run(url)`: calls `fetch_html` → `parse_html` → `get_page_title` + `count_original_tokens(extract_full_text(soup))` → `slice_document` → `_build_payload` → `save_slices` → `_print_summary`.
6. `main()`: reads URL via `_read_url_input()`, exits if empty, then calls `run(url)`.

## Example Output
```text
Fetching: https://docs.python.org/3/library/stdtypes.html
Title: Built-in Types — Python 3.15.3 documentation
Original tokens: 54,976
Slices saved: 72
Output file: D:\...\blocker1\heading-aware-slicing\data\slices.json
```

## Related Docs
- [BM25 Search README](../bm25-search/README.md) — consumes the single shared `data/slices.json` produced by this module.
- [Tests README](../../tests/README.md) — run `.\.venv\Scripts\pytest.exe -v` to verify search and edge cases.
