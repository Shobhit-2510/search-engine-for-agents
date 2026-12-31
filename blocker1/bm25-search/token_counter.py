"""Count tokens with tiktoken and measure token reduction.

Uses OpenAI's ``cl100k_base`` encoding so token savings are measured
consistently across both slicing and search.
"""

import tiktoken

# Shared encoder instance loaded once when this module is imported.
ENCODING = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Return the exact token count for a string using ``cl100k_base``.

    Example:
        count_tokens("100 uploads per minute") -> 4

    Args:
        text: Input string whose tokens should be counted.

    Returns:
        Integer token count (``0`` for empty strings).
    """
    if not text:
        return 0
    return len(ENCODING.encode(text))


def _zero_reduction(original_tokens: int, returned_tokens: int) -> dict:
    """Build a default reduction report when ``original_tokens`` is not positive.

    Prevents division-by-zero errors on empty or unmeasured documents.

    Args:
        original_tokens: Baseline token count (<= 0).
        returned_tokens: Token count of the returned evidence.

    Returns:
        Dictionary with ``tokens_saved=0`` and ``reduction_percent=0.0``.
    """
    return {
        "original_tokens": original_tokens,
        "returned_tokens": returned_tokens,
        "tokens_saved": 0,
        "reduction_percent": 0.0,
    }


def compute_reduction(original_tokens: int, returned_tokens: int) -> dict:
    """Calculate token savings and percentage reduction compared to the full page.

    Formula:
        ``tokens_saved = max(0, original_tokens - returned_tokens)``
        ``reduction_percent = (tokens_saved / original_tokens) * 100``

    Example:
        compute_reduction(40000, 400) ->
            {
                "original_tokens": 40000,
                "returned_tokens": 400,
                "tokens_saved": 39600,
                "reduction_percent": 99.0,
            }

    Args:
        original_tokens: Total token count of the original webpage text.
        returned_tokens: Token count of the evidence returned to the agent.

    Returns:
        Dictionary containing ``original_tokens``, ``returned_tokens``,
        ``tokens_saved``, and ``reduction_percent`` (rounded to 2 decimals).
    """
    if original_tokens <= 0:
        return _zero_reduction(original_tokens, returned_tokens)

    # Clamp at 0 so reduction is never negative if returned text exceeds original.
    tokens_saved = max(0, original_tokens - returned_tokens)
    reduction_percent = (tokens_saved / original_tokens) * 100
    return {
        "original_tokens": original_tokens,
        "returned_tokens": returned_tokens,
        "tokens_saved": tokens_saved,
        "reduction_percent": round(reduction_percent, 2),
    }
