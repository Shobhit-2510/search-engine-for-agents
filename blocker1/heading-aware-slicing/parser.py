"""Parse raw HTML and strip boilerplate tags before slicing."""

from bs4 import BeautifulSoup

# Tags that normally contain scripts, styling, navigation, or ads rather than body facts.
NOISE_TAGS = ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside")


def _remove_boilerplate(soup: BeautifulSoup) -> None:
    """Remove non-content boilerplate tags from a BeautifulSoup tree in place.

    Calls ``tag.decompose()`` on every element matching ``NOISE_TAGS`` so its
    text is completely excluded from both slicing and token counting.

    Example:
        Before: ``<body><nav>Menu</nav><main><p>Limit: 100/min</p></main></body>``
        After:  ``<body><main><p>Limit: 100/min</p></main></body>``

    Args:
        soup: The parsed BeautifulSoup HTML document to clean.

    Returns:
        None. Modifies ``soup`` in place.
    """
    for tag in soup(NOISE_TAGS):
        tag.decompose()


def parse_html(html: str) -> BeautifulSoup:
    """Parse raw HTML into a BeautifulSoup document with boilerplate removed.

    Uses Python's built-in ``html.parser`` (no extra C dependency required) and
    calls ``_remove_boilerplate`` to drop scripts, styles, nav bars, and footers.

    Args:
        html: Raw HTML string downloaded from a webpage.

    Returns:
        A cleaned ``BeautifulSoup`` document ready for slicing and text extraction.
    """
    soup = BeautifulSoup(html, "html.parser")
    _remove_boilerplate(soup)
    return soup


def _clean_text(text: str) -> str:
    """Collapse repeated whitespace in a string into single spaces.

    Args:
        text: Raw text extracted from an HTML element.

    Returns:
        Single-line string with leading, trailing, and repeated spaces removed.
    """
    return " ".join(text.split())


def get_page_title(soup: BeautifulSoup) -> str:
    """Extract a clean title for the parsed HTML page.

    Checks the document's ``<title>`` tag first and collapses extra whitespace.
    If ``<title>`` is missing or empty, falls back to the text of the first
    ``<h1>`` heading. Returns ``"Untitled Page"`` if neither is available.

    Example:
        ``<title>  API   Docs  </title>`` -> ``"API Docs"``

    Args:
        soup: The parsed BeautifulSoup HTML document.

    Returns:
        The cleaned page title string.
    """
    if soup.title and soup.title.string:
        title = _clean_text(soup.title.string)
        if title:
            return title

    first_h1 = soup.find("h1")
    if first_h1:
        heading = _clean_text(first_h1.get_text(" ", strip=True))
        if heading:
            return heading

    return "Untitled Page"


def extract_full_text(soup: BeautifulSoup) -> str:
    """Extract all readable text from the parsed HTML page.

    Uses the ``<body>`` element if present, otherwise falls back to the full
    BeautifulSoup document. Splits text by newlines, collapses extra
    whitespace within each line, and drops empty lines. Used to measure the
    baseline original token count of the page.

    Example:
        ``<body><h1>API</h1><p>  100  req/min </p></body>`` -> ``"API\\n100 req/min"``

    Args:
        soup: The parsed BeautifulSoup HTML document.

    Returns:
        A newline-separated string of cleaned, non-empty text lines.
    """
    root = soup.body if soup.body else soup
    raw_text = root.get_text(separator="\n")
    lines = [_clean_text(line) for line in raw_text.splitlines()]
    return "\n".join(line for line in lines if line)
