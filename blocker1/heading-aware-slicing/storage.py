"""Save and load heading-aware slices in the single shared JSON file."""

import json
from pathlib import Path

# Single shared slices.json path read by blocker1/bm25-search/search.py.
SLICES_PATH = Path(__file__).resolve().parent / "data" / "slices.json"


def _ensure_parent_dir(path: Path) -> None:
    """Create parent directories for an output file if they do not exist.

    Args:
        path: Target file path whose parent directory should exist.

    Returns:
        None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)


def save_slices(payload: dict, path: Path = SLICES_PATH) -> Path:
    """Write sliced document data as UTF-8 JSON and return the output path.

    Ensures the target directory exists via ``_ensure_parent_dir``, then writes
    ``payload`` with ``ensure_ascii=False`` (so Unicode symbols like ``—`` stay
    readable) and 2-space indentation.

    Example:
        saved_path = save_slices({"source_url": "...", "slices": [...]})

    Args:
        payload: Dictionary containing page metadata and the list of slices.
        path: Output JSON file path. Defaults to the shared ``SLICES_PATH``.

    Returns:
        The ``Path`` where the JSON file was saved.
    """
    _ensure_parent_dir(path)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)
    return path