"""CLI entrypoint for fetching a webpage and saving heading-aware slices.

Example usage:
    python blocker1/heading-aware-slicing/main.py https://docs.python.org/3/library/stdtypes.html
"""

import sys
from pathlib import Path

import tiktoken

from crawler import fetch_html
from parser import extract_full_text, get_page_title, parse_html
from slicer import slice_document
from storage import save_slices


def count_original_tokens(text: str) -> int:
    """Count the number of tokens in a text string using tiktoken.

    Loads the ``cl100k_base`` encoding and encodes the full readable text
    to measure the baseline token count of the original webpage before slicing.

    Example:
        count_original_tokens("Hello world") -> 2

    Args:
        text: The full readable text extracted from the parsed HTML page.

    Returns:
        The total number of tokens in ``text``.
    """
    encoding = tiktoken.get_encoding("cl100k_base")
    return len(encoding.encode(text))


def _build_payload(
    url: str,
    title: str,
    original_tokens: int,
    slices: list[dict],
) -> dict:
    """Assemble the top-level dictionary saved to the shared ``slices.json``.

    Args:
        url: Original webpage URL that was fetched.
        title: Cleaned page title extracted from the HTML.
        original_tokens: Baseline token count of the full page text.
        slices: List of heading-aware slice dictionaries.

    Returns:
        Dictionary ready to be serialized as JSON by ``save_slices``.
    """
    return {
        "source_url": url,
        "title": title,
        "original_tokens": original_tokens,
        "slice_count": len(slices),
        "slices": slices,
    }


def _print_summary(title: str, original_tokens: int, slice_count: int, output_path: Path) -> None:
    """Print a concise summary after saving ``slices.json``.

    Args:
        title: Cleaned title of the sliced webpage.
        original_tokens: Baseline token count measured with ``tiktoken``.
        slice_count: Total number of slices written.
        output_path: Filesystem path of the saved ``slices.json`` file.

    Returns:
        None.
    """
    print(f"Title: {title}")
    print(f"Original tokens: {original_tokens:,}")
    print(f"Slices saved: {slice_count}")
    print(f"Output file: {output_path}")


def run(url: str) -> None:
    """Run the full heading-aware slicing pipeline for a webpage URL.

    Algorithm:
        1. Fetch raw HTML via ``fetch_html``.
        2. Parse and strip boilerplate via ``parse_html``.
        3. Extract the page title and baseline token count.
        4. Slice the document by heading hierarchy via ``slice_document``.
        5. Build the JSON payload, save it to ``slices.json``, and print a summary.

    Args:
        url: The HTTP/HTTPS webpage URL to fetch and slice.

    Returns:
        None.
    """
    print(f"Fetching: {url}")
    html = fetch_html(url)
    soup = parse_html(html)

    title = get_page_title(soup)
    original_tokens = count_original_tokens(extract_full_text(soup))
    slices = slice_document(soup, source_url=url)

    payload = _build_payload(url, title, original_tokens, slices)
    output_path = save_slices(payload)
    _print_summary(title, original_tokens, len(slices), output_path)


def _read_url_input() -> str:
    """Read the target URL from CLI arguments or an interactive prompt.

    Uses ``sys.argv[1]`` when provided; otherwise asks the user with ``input()``.

    Args:
        None.

    Returns:
        The stripped URL string (may be empty if the user pressed Enter).
    """
    if len(sys.argv) >= 2:
        return sys.argv[1].strip()
    return input("Enter webpage URL to slice: ").strip()


def main() -> None:
    """Parse CLI arguments or prompt for a URL and execute the slicing pipeline.

    Exits with a clear error message if the resulting URL is empty; otherwise
    delegates execution to ``run(url)``.

    Args:
        None.

    Returns:
        None.
    """
    url = _read_url_input()
    if not url:
        raise SystemExit("Error: URL cannot be empty.")
    run(url)


if __name__ == "__main__":
    main()
