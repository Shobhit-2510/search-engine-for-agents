"""CLI and in-memory entrypoint for fetching a webpage and slicing it by heading.

Example library usage:
    from main import slice_url
    payload = slice_url("https://docs.python.org/3/library/stdtypes.html")

Example CLI usage:
    python blocker1/heading-aware-slicing/main.py https://docs.python.org/3/library/stdtypes.html
"""

import sys

import tiktoken

from crawler import fetch_html
from parser import extract_full_text, get_page_title, parse_html
from slicer import slice_document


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
    """Assemble the in-memory dictionary representing a sliced webpage.

    Args:
        url: Original webpage URL that was fetched.
        title: Cleaned page title extracted from the HTML.
        original_tokens: Baseline token count of the full page text.
        slices: List of heading-aware slice dictionaries.

    Returns:
        Dictionary containing page metadata and ``slices``.
    """
    return {
        "source_url": url,
        "title": title,
        "original_tokens": original_tokens,
        "slice_count": len(slices),
        "slices": slices,
    }


def _print_summary(title: str, original_tokens: int, slice_count: int) -> None:
    """Print a concise summary of the in-memory slicing result.

    Args:
        title: Cleaned title of the sliced webpage.
        original_tokens: Baseline token count measured with ``tiktoken``.
        slice_count: Total number of slices produced.

    Returns:
        None.
    """
    print(f"Title: {title}")
    print(f"Original tokens: {original_tokens:,}")
    print(f"Slices created: {slice_count}")


def slice_url(url: str) -> dict:
    """Fetch, parse, and slice a webpage completely in memory.

    Algorithm:
        1. Fetch raw HTML via ``fetch_html``.
        2. Parse and strip boilerplate via ``parse_html``.
        3. Extract the page title and baseline token count.
        4. Slice the document by heading hierarchy via ``slice_document``.
        5. Return the payload dictionary without writing any files to disk.

    Args:
        url: The HTTP/HTTPS webpage URL to fetch and slice.

    Returns:
        Dictionary with ``source_url``, ``title``, ``original_tokens``,
        ``slice_count``, and ``slices``.
    """
    html = fetch_html(url)
    soup = parse_html(html)

    title = get_page_title(soup)
    original_tokens = count_original_tokens(extract_full_text(soup))
    slices = slice_document(soup, source_url=url)
    return _build_payload(url, title, original_tokens, slices)


def run(url: str) -> dict:
    """Run the in-memory slicing pipeline, print a summary, and return slices.

    Args:
        url: The HTTP/HTTPS webpage URL to fetch and slice.

    Returns:
        Dictionary produced by ``slice_url(url)``.
    """
    print(f"Fetching: {url}")
    payload = slice_url(url)
    _print_summary(payload["title"], payload["original_tokens"], payload["slice_count"])
    return payload


def _read_url_input() -> str:
    """Read the target URL from CLI arguments or an interactive prompt.

    Args:
        None.

    Returns:
        The stripped URL string (may be empty if the user pressed Enter).
    """
    if len(sys.argv) >= 2:
        return sys.argv[1].strip()
    return input("Enter webpage URL to slice: ").strip()


def main() -> None:
    """Parse CLI arguments or prompt for a URL and execute in-memory slicing.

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
