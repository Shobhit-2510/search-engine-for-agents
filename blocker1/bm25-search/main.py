"""Python library & CLI entrypoint for BM25 search over the shared slices.json.

Example library usage:
    from main import search_for_agent
    response = search_for_agent("How do boolean operations short-circuit?", top_k=2, max_evidence=2)

Example CLI usage:
    python blocker1/bm25-search/main.py "How do boolean operations short-circuit?" --top-k 2 --max-evidence 2
"""

import argparse

from evidence import extract_evidence
from search import BM25SliceIndex, SLICES_PATH, load_shared_slices
from token_counter import compute_reduction, count_tokens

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


def _format_hit_result(
    hit: dict,
    query: str,
    default_source_url: str,
    max_evidence: int,
) -> dict:
    """Convert one BM25 hit into a structured dictionary for an AI agent.

    Calls ``extract_evidence`` to select up to ``max_evidence`` exact original
    snippets (sentences, list items, code blocks, or header-prefixed table rows).

    Example output:
        {
            "slice_id": "slice_004",
            "score": 17.1327,
            "heading_path": ["Built-in Types", "Boolean Operations"],
            "source_url": "https://docs.python.org/3/library/stdtypes.html",
            "evidence": ["These are the Boolean operations..."],
        }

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


def search_for_agent(query: str, top_k: int = 3, max_evidence: int = 3) -> dict:
    """Search the shared slices and return structured evidence with token metrics.

    Algorithm:
        1. Validate ``top_k >= 1`` and ``max_evidence >= 1``.
        2. Load the single shared ``slices.json`` via ``load_shared_slices``.
        3. Rank slices with ``BM25SliceIndex.search(query, top_k=top_k)``.
        4. Extract up to ``max_evidence`` exact snippets per hit via ``_format_hit_result``.
        5. Measure returned tokens and savings using ``count_tokens`` and ``compute_reduction``.

    Args:
        query: Natural-language search query string.
        top_k: Number of top matching slices to return. Defaults to 3.
        max_evidence: Maximum evidence snippets extracted per slice. Defaults to 3.

    Returns:
        Dictionary containing ``query``, ``source_url``, ``top_k``,
        ``max_evidence``, ``results``, and ``token_report``.

    Raises:
        ValueError: If ``top_k < 1`` or ``max_evidence < 1``.
        FileNotFoundError: If ``slices.json`` does not exist yet.
    """
    _validate_search_limits(top_k, max_evidence)

    data = load_shared_slices(SLICES_PATH)
    source_url = data.get("source_url", "")
    original_tokens = data.get("original_tokens", 0)

    hits = BM25SliceIndex(data.get("slices", [])).search(query, top_k=top_k)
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
        source_url: The original webpage URL saved in ``slices.json``.

    Returns:
        None.
    """
    print(f"Query: {query}")
    print(f"Source: {source_url}")
    print(f"Shared slices file: {SLICES_PATH}")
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
    """Define and parse CLI arguments for BM25 search.

    Args:
        None.

    Returns:
        Parsed ``argparse.Namespace`` with ``query``, ``top_k``, and ``max_evidence``.
    """
    parser = argparse.ArgumentParser(description="Search heading-aware slices with BM25.")
    parser.add_argument("query", nargs="?", help="Natural-language search query")
    parser.add_argument("--top-k", type=int, default=3, help="Number of slices to return")
    parser.add_argument(
        "--max-evidence",
        type=int,
        default=3,
        help="Max evidence snippets extracted per slice",
    )
    return parser.parse_args()


def run_query(query: str, top_k: int = 3, max_evidence: int = 3) -> None:
    """Search the shared slices and print formatted results to the terminal.

    Reuses ``search_for_agent`` so CLI output and AI-agent library output share
    the exact same ranking, evidence extraction, and token-counting logic.

    Args:
        query: Natural-language search query string.
        top_k: Number of top slices to return. Defaults to 3.
        max_evidence: Max evidence snippets extracted per slice. Defaults to 3.

    Returns:
        None.
    """
    response = search_for_agent(query, top_k=top_k, max_evidence=max_evidence)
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

    Exits with a clear error message if the query is blank or if ``--top-k``
    or ``--max-evidence`` is less than 1.

    Args:
        None.

    Returns:
        None.
    """
    args = _parse_args()
    query = args.query.strip() if args.query else input("Enter your search query: ").strip()
    if not query:
        raise SystemExit("Error: query cannot be empty.")

    try:
        run_query(query, top_k=args.top_k, max_evidence=args.max_evidence)
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}") from exc


if __name__ == "__main__":
    main()
