"""Fetch raw HTML from a webpage URL using requests.

Example:
    html = fetch_html("https://docs.python.org/3/library/stdtypes.html")
"""

from urllib.parse import urlparse

import requests

# Identify our script politely so websites treat requests cleanly.
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; ProduckQuackathonBot/1.0; "
        "+https://github.com/search-engine-for-agents)"
    )
}


def _validate_url(url: str) -> str:
    """Validate and clean an HTTP/HTTPS webpage URL.

    Checks that the URL uses the ``http`` or ``https`` scheme and includes a
    network host (domain name).

    Example:
        " https://example.com/docs " -> "https://example.com/docs"
        "ftp://example.com"          -> raises ValueError

    Args:
        url: Raw URL string supplied by the caller or user.

    Returns:
        The stripped, validated URL string.

    Raises:
        ValueError: If the URL is empty, missing a host, or not http/https.
    """
    cleaned_url = url.strip()
    parsed = urlparse(cleaned_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid URL (expected http/https): {url!r}")
    return cleaned_url


def _resolve_encoding(response: requests.Response) -> None:
    """Fix missing or fallback ISO-8859-1 encoding on an HTTP response.

    Requests defaults to ``iso-8859-1`` for ``text/*`` responses that omit a
    charset header, which can corrupt symbols like ``—`` or ``¶``. When that
    happens, switch to ``apparent_encoding`` (or UTF-8) before reading ``.text``.

    Args:
        response: A completed ``requests.Response`` object.

    Returns:
        None. Updates ``response.encoding`` in place when needed.
    """
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        response.encoding = response.apparent_encoding or "utf-8"


def fetch_html(url: str, timeout: int = 15) -> str:
    """Download HTML content from an HTTP/HTTPS URL.

    Algorithm:
        1. Validate and strip the URL via ``_validate_url``.
        2. Send an HTTP GET request with ``DEFAULT_HEADERS`` and ``timeout``.
        3. Raise a ``RuntimeError`` on network failures or HTTP 4xx/5xx status.
        4. Ensure accurate text decoding via ``_resolve_encoding``.

    Args:
        url: The webpage URL to fetch (must start with http:// or https://).
        timeout: Maximum seconds to wait for a response. Defaults to 15.

    Returns:
        The decoded HTML response body as a string.

    Raises:
        ValueError: If the URL does not use http or https.
        RuntimeError: If the request fails or returns an error status.
    """
    target_url = _validate_url(url)

    try:
        response = requests.get(target_url, headers=DEFAULT_HEADERS, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to fetch {target_url}: {exc}") from exc

    _resolve_encoding(response)
    return response.text
