"""Python library & CLI entrypoint for in-memory BM25 search on any webpage URL.

Never writes ``data/slices.json`` to disk. Fetches, parses, slices, searches,
and extracts exact evidence completely in memory.

Example library usage:
    from main import search_for_agent
    response = search_for_agent(
        "https://docs.python.org/3/library/stdtypes.html",
        "How do boolean operations short-circuit?",
        top_k=2,
        max_evidence=2,
    )

Example CLI usage:
    python blocker1/bm25-search/main.py https://docs.python.org/3/library/stdtypes.html "How do boolean operations short-circuit?" --top-k 2 --max-evidence 2
"""

import argparse
import sys
from pathlib import Path

from evidence import extract_evidence
from search import BM25SliceIndex
from token_counter import compute_reduction, count_tokens

# Add heading-aware-slicing to sys.path so we can reuse crawler, parser, and slicer directly
# without colliding with this folder's own main.py module name.
SLICING_DIR = Path(__file__).resolve().parent.parent / "heading-aware-slicing"
if str(SLICING_DIR) not in sys.path:
    sys.path.insert(0, str(SLICING_DIR))

from crawler import fetch_html
from parser import extract_full_text, get_page_title, parse_html
from slicer import slice_document

# Visual divider used between sections of terminal output.
DIVIDER = "-" * 60


def _validate_search_limits(top_k: int, max_evidence: int) -> None:
    """Validate that slice and evidence limits are positive integers.

    Args:
        top_k: Requested number of top slices to return.
        max_evidence: Requested maximum number of evidence items per slice.

    Returns:
        None.

    Raises:
        ValueError: If ``top_k < 1`` or ``max_evidence < 1``.
    """
    if top_k < 1:
        raise ValueError(f"top_k must be >= 1, got {top_k}")
    if max_evidence < 1:
        raise ValueError(f"max_evidence must be >= 1, got {max_evidence}")


def _fetch_and_slice(url: str) -> dict:
    """Fetch, parse, and slice a webpage URL completely in memory.

    Args:
        url: HTTP/HTTPS webpage URL to fetch and slice.

    Returns:
        Dictionary with ``source_url``, ``title``, ``original_tokens``, and ``slices``.

    Raises:
        ValueError: If ``url`` is empty or not an HTTP/HTTPS URL.
        RuntimeError: If fetching the webpage fails.
    """
    html = fetch_html(url)
    soup = parse_html(html)
    title = get_page_title(soup)
    original_tokens = count_tokens(extract_full_text(soup))
    slices = slice_document(soup, source_url=url.strip())
    return {
        "source_url": url.strip(),
        "title": title,
        "original_tokens": original_tokens,
        "slices": slices,
    }


def _format_hit_result(
    hit: dict,
    query: str,
    default_source_url: str,
    max_evidence: int,
) -> dict:
    """Convert one BM25 hit into a structured dictionary for an AI agent.

    Args:
        hit: Dictionary with ``slice`` and ``score`` keys from ``BM25SliceIndex.search``.
        query: Natural-language search query string.
        default_source_url: Fallback URL if the slice lacks its own ``source_url``.
        max_evidence: Maximum number of evidence snippets to extract from this slice.

    Returns:
        Structured dictionary ready for AI agents or JSON serialization.
    """
    slice_obj = hit["slice"]
    evidence_items = extract_evidence(slice_obj, query, max_items=max_evidence)
    return {
        "slice_id": slice_obj.get("slice_id"),
        "score": hit["score"],
        "heading_path": slice_obj.get("heading_path", []),
        "source_url": slice_obj.get("source_url", default_source_url),
        "evidence": evidence_items,
    }


def search_for_agent(
    url: str,
    query: str,
    top_k: int = 3,
    max_evidence: int = 3,
) -> dict:
    """Fetch a URL in memory, rank slices with BM25, and return exact evidence.

    Algorithm:
        1. Validate ``top_k >= 1`` and ``max_evidence >= 1``.
        2. Fetch, parse, and slice ``url`` in memory via ``_fetch_and_slice``.
        3. Rank slices with ``BM25SliceIndex.search(query, top_k=top_k)``.
        4. Extract up to ``max_evidence`` exact snippets per hit via ``_format_hit_result``.
        5. Measure returned tokens and savings using ``count_tokens`` and ``compute_reduction``.

    Args:
        url: HTTP/HTTPS webpage URL to fetch and search.
        query: Natural-language search query string.
        top_k: Number of top matching slices to return. Defaults to 3.
        max_evidence: Maximum evidence snippets extracted per slice. Defaults to 3.

    Returns:
        Dictionary containing ``query``, ``source_url``, ``top_k``,
        ``max_evidence``, ``results``, and ``token_report``.

    Raises:
        ValueError: If ``url`` is invalid or ``top_k`` / ``max_evidence`` is < 1.
        RuntimeError: If fetching the webpage fails.
    """
    _validate_search_limits(top_k, max_evidence)

    data = _fetch_and_slice(url)
    source_url = data["source_url"]
    original_tokens = data["original_tokens"]

    hits = BM25SliceIndex(data["slices"]).search(query, top_k=top_k)
    results = [
        _format_hit_result(hit, query, source_url, max_evidence)
        for hit in hits
    ]

    evidence_blocks = [item for result in results for item in result["evidence"]]
    returned_tokens = count_tokens("\n\n".join(evidence_blocks))
    stats = compute_reduction(original_tokens, returned_tokens)

    return {
        "query": query,
        "source_url": source_url,
        "top_k": top_k,
        "max_evidence": max_evidence,
        "results": results,
        "token_report": stats,
    }


def _print_header(query: str, source_url: str) -> None:
    """Print query metadata before displaying search results.

    Args:
        query: The natural-language search query entered by the user.
        source_url: The webpage URL that was fetched and searched.

    Returns:
        None.
    """
    print(f"Query: {query}")
    print(f"Source: {source_url}")
    print(DIVIDER)


def _print_result(rank: int, result: dict) -> None:
    """Print one structured search result returned by ``search_for_agent``.

    Args:
        rank: 1-based result rank (1 = highest BM25 score).
        result: Structured hit dictionary from ``response["results"]``.

    Returns:
        None.
    """
    heading_path = " > ".join(result.get("heading_path", []))
    print(f"[{rank}] {result.get('slice_id')} (score={result['score']})")
    print(f"Heading path: {heading_path}")
    print(f"Source URL:   {result.get('source_url', '')}")
    print("Evidence:")
    for item in result.get("evidence", []):
        print(item)
    print(DIVIDER)


def _print_token_report(stats: dict) -> None:
    """Print the tiktoken token-reduction summary dictionary.

    Args:
        stats: Dictionary returned by ``compute_reduction``.

    Returns:
        None.
    """
    target_met = "YES" if stats["reduction_percent"] >= 70 else "NO"
    print("Token Reduction Report (tiktoken cl100k_base):")
    print(f"  Original page tokens: {stats['original_tokens']:,}")
    print(f"  Returned tokens:      {stats['returned_tokens']:,}")
    print(f"  Tokens saved:         {stats['tokens_saved']:,}")
    print(f"  Reduction:            {stats['reduction_percent']:.2f}%")
    print(f"  >=70% target met:     {target_met}")


def _parse_args() -> argparse.Namespace:
    """Define and parse CLI arguments for in-memory BM25 search.

    Args:
        None.

    Returns:
        Parsed ``argparse.Namespace`` with ``url``, ``query``, ``top_k``, and ``max_evidence``.
    """
    parser = argparse.ArgumentParser(description="Search a webpage URL with BM25.")
    parser.add_argument("url", nargs="?", help="HTTP/HTTPS webpage URL to fetch and search")
    parser.add_argument("query", nargs="?", help="Natural-language search query")
    parser.add_argument("--top-k", type=int, default=3, help="Number of slices to return")
    parser.add_argument(
        "--max-evidence",
        type=int,
        default=3,
        help="Max evidence snippets extracted per slice",
    )
    return parser.parse_args()


def run_query(url: str, query: str, top_k: int = 3, max_evidence: int = 3) -> None:
    """Search a webpage URL in memory and print formatted results to the terminal.

    Args:
        url: HTTP/HTTPS webpage URL to fetch and search.
        query: Natural-language search query string.
        top_k: Number of top slices to return. Defaults to 3.
        max_evidence: Max evidence snippets extracted per slice. Defaults to 3.

    Returns:
        None.
    """
    response = search_for_agent(url, query, top_k=top_k, max_evidence=max_evidence)
    _print_header(response["query"], response["source_url"])

    results = response["results"]
    if not results:
        print("No matching slices found.")
        return

    for rank, result in enumerate(results, start=1):
        _print_result(rank, result)

    _print_token_report(response["token_report"])


def main() -> None:
    """Parse CLI arguments (or prompt interactively) and execute BM25 search.

    Exits with a clear error message if ``url`` or ``query`` is blank, invalid,
    or if ``--top-k`` / ``--max-evidence`` is less than 1.

    Args:
        None.

    Returns:
        None.
    """
    args = _parse_args()
    url = args.url.strip() if args.url else input("Enter webpage URL: ").strip()
    query = args.query.strip() if args.query else input("Enter your search query: ").strip()
    if not url:
        raise SystemExit("Error: URL cannot be empty.")
    if not query:
        raise SystemExit("Error: query cannot be empty.")

    try:
        run_query(url, query, top_k=args.top_k, max_evidence=args.max_evidence)
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(f"Error: {exc}") from exc


if __name__ == "__main__":
    main()
