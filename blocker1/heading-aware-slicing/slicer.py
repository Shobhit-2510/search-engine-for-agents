"""Slice parsed HTML into heading-aware sections with exact original content.

Example flow:
    HTML:
        <h1>API Reference</h1>
        <h2>Rate Limits</h2>
        <p>Standard plans allow 100 uploads per minute.</p>
    Output slice:
        {
            "slice_id": "slice_001",
            "source_url": "https://example.com/docs",
            "heading_path": ["API Reference", "Rate Limits"],
            "heading": "Rate Limits",
            "content": "Standard plans allow 100 uploads per minute.",
            "blocks": [{"type": "paragraph", "text": "Standard plans allow 100 uploads per minute."}],
        }
"""

from bs4 import BeautifulSoup, Tag

# Map each HTML heading tag to its nesting depth (1 = broadest, 6 = most specific).
HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}

# HTML elements we extract as searchable content under each heading.
CONTENT_TAGS = ("p", "ul", "ol", "table", "pre")

# Combined tag list passed to BeautifulSoup so elements are visited in page order.
TARGET_TAGS = list(HEADING_TAGS.keys()) + list(CONTENT_TAGS)


def _clean_inline_text(text: str) -> str:
    """Normalize whitespace (spaces, tabs, newlines) in inline text without altering words or symbols.

    Splits on arbitrary whitespace and joins with single spaces so wording,
    numeric units, and condition operators remain intact.

    Example:
        "Max   rate:\\n  100  req/min" -> "Max rate: 100 req/min"

    Args:
        text: Raw inline text extracted from an HTML element.

    Returns:
        A single-line string with collapsed whitespace.
    """
    return " ".join(text.split())


def _extract_table_block(table: Tag) -> dict | None:
    """Extract a structured table block while preserving headers and rows.

    Algorithm:
        1. Look for a ``<thead>`` section and extract its cells as ``headers``.
        2. Walk every ``<tr>`` in the table (skipping rows already inside ``<thead>``).
        3. If ``headers`` is still empty and a row contains only ``<th>`` cells,
           treat that row as ``headers``; otherwise append it to ``rows``.
        4. Format a readable pipe-delimited ``text`` representation with headers first.

    Example:
        Input HTML:
            <table>
                <thead><tr><th>Plan</th><th>Limit</th></tr></thead>
                <tbody><tr><td>Free</td><td>10/min</td></tr></tbody>
            </table>
        Output dict:
            {
                "type": "table",
                "headers": ["Plan", "Limit"],
                "rows": [["Free", "10/min"]],
                "text": "Plan | Limit\\nFree | 10/min",
            }

    Args:
        table: A BeautifulSoup ``<table>`` Tag.

    Returns:
        A dictionary with ``type``, ``headers``, ``rows``, and ``text`` keys,
        or ``None`` if the table has no non-empty cells.
    """
    headers: list[str] = []
    rows: list[list[str]] = []

    # Step 1: Prefer explicit <thead> header cells when the HTML provides them.
    thead = table.find("thead")
    if thead:
        header_cells = thead.find_all(["th", "td"])
        if header_cells:
            headers = [_clean_inline_text(cell.get_text(" ", strip=True)) for cell in header_cells]

    # Step 2: Process each table row in order.
    for tr in table.find_all("tr"):
        # Skip rows we already read from <thead> so headers are not duplicated as data.
        if thead and tr.find_parent("thead") is not None:
            continue

        # Use recursive=False so nested tables inside a cell do not pollute this row.
        th_cells = tr.find_all("th", recursive=False)
        all_cells = tr.find_all(["th", "td"], recursive=False)
        if not all_cells:
            continue

        values = [_clean_inline_text(cell.get_text(" ", strip=True)) for cell in all_cells]
        if not any(values):
            continue

        # Step 3: Fallback header detection when a table omits <thead> and uses a <th> row.
        if not headers and len(th_cells) == len(all_cells):
            headers = values
        else:
            rows.append(values)

    if not headers and not rows:
        return None

    # Step 4: Build a readable plain-text copy with headers on the first line.
    lines: list[str] = []
    if headers:
        lines.append(" | ".join(headers))
    for row in rows:
        lines.append(" | ".join(row))

    return {
        "type": "table",
        "headers": headers,
        "rows": rows,
        "text": "\n".join(lines),
    }


def _extract_list_block(list_tag: Tag) -> dict | None:
    """Extract direct ``<li>`` items from a ``<ul>`` or ``<ol>`` element.

    Uses ``recursive=False`` to avoid duplicating nested list items, cleans
    each item's inline whitespace, and formats a bulleted text version.

    Example:
        Input HTML:
            ```
            <ul><li>Step one</li><li>Step two</li></ul>
            ```
        Output dict:
            ```
            {
                "type": "list",
                "items": ["Step one", "Step two"],
                "text": "- Step one\\n- Step two",
            }
            ```

    Args:
        list_tag: A BeautifulSoup ``<ul>`` or ``<ol>`` Tag.

    Returns:
        A dictionary with ``type``, ``items``, and ``text`` keys, or ``None``
        if no non-empty list items are found.
    """
    items: list[str] = []
    # Only read direct child <li> tags so nested sublists are not counted twice.
    for li in list_tag.find_all("li", recursive=False):
        text = _clean_inline_text(li.get_text(" ", strip=True))
        if text:
            items.append(text)

    if not items:
        return None

    return {
        "type": "list",
        "items": items,
        "text": "\n".join(f"- {item}" for item in items),
    }


def _is_nested_inside_content(tag: Tag) -> bool:
    """Check whether a tag is nested inside a list item, table, or code block.

    Prevents elements such as ``<p>`` inside ``<li>`` or ``<table>`` from
    being extracted twice during document traversal.

    Example:
        In ``<li><p>Retry after 5 seconds.</p></li>``:
        - The ``<ul>`` is visited and extracts the full ``<li>`` text.
        - When the inner ``<p>`` is visited later, its parent chain includes
          ``<li>``, so this function returns ``True`` and the ``<p>`` is skipped.

    Args:
        tag: A BeautifulSoup Tag being visited.

    Returns:
        ``True`` if any ancestor of ``tag`` is ``<li>``, ``<table>``, or
        ``<pre>``; otherwise ``False``.
    """
    for parent in tag.parents:
        if isinstance(parent, Tag) and parent.name in {"li", "table", "pre"}:
            return True
    return False


def _get_content_root(soup: BeautifulSoup) -> BeautifulSoup | Tag:
    """Pick the most specific container element holding the main page content.

    Checks ``<main>``, then ``<article>``, then ``<body>``, and finally falls
    back to the full ``soup`` document if none of those tags exist.

    Args:
        soup: The parsed BeautifulSoup HTML document.

    Returns:
        The BeautifulSoup Tag (or document) to walk for headings and content.
    """
    return soup.find("main") or soup.find("article") or soup.body or soup



def _extract_heading_text(heading_tag: Tag) -> str:
    """Extract clean heading text and remove docs anchor symbols.

    Normalizes inline whitespace and strips trailing anchor characters such as
    Sphinx's pilcrow (``¶``) or Markdown-style ``#`` link icons.

    Example:
        ``<h2>Rate Limits<a class="headerlink">¶</a></h2>`` -> ``"Rate Limits"``

    Args:
        heading_tag: A BeautifulSoup heading Tag (``<h1>`` through ``<h6>``).

    Returns:
        The cleaned heading text, or an empty string if nothing remains.
    """
    text = _clean_inline_text(heading_tag.get_text(" ", strip=True))
    # Strip trailing pilcrow/hash anchor characters commonly appended by doc generators.
    return text.rstrip("¶# ").strip()


def _update_heading_stack(
    heading_stack: list[tuple[int, str]],
    level: int,
    heading_text: str,
) -> list[str]:
    """Update the active heading hierarchy stack and return the new heading path.

    Pops any headings at the same or deeper level (``>= level``) because the
    new heading starts a sibling or higher-level section, then pushes the new
    ``(level, heading_text)`` pair.

    Example:
        Start: ``[(1, "API"), (2, "Auth"), (3, "Tokens")]``
        Next heading is ``<h2>Rate Limits</h2>`` (level=2):
        - Pop ``(3, "Tokens")`` because 3 >= 2
        - Pop ``(2, "Auth")`` because 2 >= 2
        - Keep ``(1, "API")`` because 1 < 2
        - Push ``(2, "Rate Limits")``
        Result stack: ``[(1, "API"), (2, "Rate Limits")]``
        Returned path: ``["API", "Rate Limits"]``

    Args:
        heading_stack: Mutable list of ``(level, heading_text)`` tuples.
        level: Numeric heading level from 1 (``h1``) to 6 (``h6``).
        heading_text: Cleaned text of the newly encountered heading.

    Returns:
        The ordered list of heading titles representing the current section path.
    """
    while heading_stack and heading_stack[-1][0] >= level:
        heading_stack.pop()
    heading_stack.append((level, heading_text))
    return [text for _, text in heading_stack]


def _extract_content_block(element: Tag) -> dict | None:
    """Convert a single HTML content tag into a structured block dictionary.

    Handles four content types:
        - ``<p>``: cleaned single-line paragraph text.
        - ``<ul>`` / ``<ol>``: bulleted list via ``_extract_list_block``.
        - ``<table>``: header-preserving table via ``_extract_table_block``.
        - ``<pre>``: code block with original indentation and line breaks preserved.

    Args:
        element: A BeautifulSoup Tag matching one of ``CONTENT_TAGS``.

    Returns:
        A structured block dictionary, or ``None`` if the element is empty.
    """
    tag_name = element.name

    if tag_name == "p":
        text = _clean_inline_text(element.get_text(" ", strip=True))
        return {"type": "paragraph", "text": text} if text else None

    if tag_name in {"ul", "ol"}:
        return _extract_list_block(element)

    if tag_name == "table":
        return _extract_table_block(element)

    if tag_name == "pre":
        # Strip only leading/trailing blank newlines so inner indentation stays exact.
        text = element.get_text().strip("\r\n")
        return {"type": "code", "text": text} if text.strip() else None

    return None


def _build_slice(
    slice_number: int,
    source_url: str,
    heading_path: list[str],
    blocks: list[dict],
) -> dict:
    """Construct one finalized slice dictionary from accumulated blocks.

    Creates a zero-padded unique ``slice_id`` (e.g. ``slice_001``), joins all
    block text previews with blank lines into ``content``, and copies
    ``heading_path`` and ``blocks`` so later mutations cannot alter saved data.

    Args:
        slice_number: 1-based index of this slice in the document.
        source_url: Original webpage URL where the slice came from.
        heading_path: Ordered list of ancestor headings for this section.
        blocks: Non-empty list of extracted content block dictionaries.

    Returns:
        A dictionary representing one heading-aware document slice.
    """
    combined_text = "\n\n".join(block["text"] for block in blocks if block["text"])
    return {
        "slice_id": f"slice_{slice_number:03d}",
        "source_url": source_url,
        "heading_path": list(heading_path),
        "heading": heading_path[-1],
        "content": combined_text,
        "blocks": list(blocks),
    }


def slice_document(soup: BeautifulSoup, source_url: str) -> list[dict]:
    """Slice a parsed HTML document into heading-aware sections.

    Algorithm:
        1. Choose the main content root via ``_get_content_root``.
        2. Walk all heading and content tags in document order.
        3. Skip tags nested inside ``<li>``, ``<table>``, or ``<pre>`` to avoid duplicates.
        4. On a heading tag: finalize accumulated blocks into a slice, then update
           the heading hierarchy stack via ``_update_heading_stack``.
        5. On a content tag: convert it via ``_extract_content_block`` and append it.
        6. After the loop ends, finalize any remaining blocks under the last heading.

    If a page contains content before any heading (or has no headings at all),
    those blocks are grouped under the default heading path ``["Document"]``.

    Args:
        soup: The parsed BeautifulSoup HTML document.
        source_url: The original webpage URL stored on each slice.

    Returns:
        A list of non-empty slice dictionaries, each containing ``slice_id``,
        ``source_url``, ``heading_path``, ``heading``, ``content``, and
        ``blocks``.
    """
    root = _get_content_root(soup)
    heading_stack: list[tuple[int, str]] = []
    slices: list[dict] = []

    current_heading_path: list[str] = ["Document"]
    current_blocks: list[dict] = []

    for element in root.find_all(TARGET_TAGS):
        if _is_nested_inside_content(element):
            continue

        if element.name in HEADING_TAGS:
            heading_text = _extract_heading_text(element)
            if not heading_text:
                continue

            # Save the previous heading's blocks before switching to the new heading.
            if current_blocks:
                slices.append(
                    _build_slice(len(slices) + 1, source_url, current_heading_path, current_blocks)
                )
                current_blocks.clear()

            level = HEADING_TAGS[element.name]
            current_heading_path = _update_heading_stack(heading_stack, level, heading_text)
            continue

        block = _extract_content_block(element)
        if block:
            current_blocks.append(block)

    # Flush the final section so content after the last heading is not lost.
    if current_blocks:
        slices.append(
            _build_slice(len(slices) + 1, source_url, current_heading_path, current_blocks)
        )

    return slices
