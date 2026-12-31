"""Rank in-memory heading-aware document slices using BM25Okapi."""

from rank_bm25 import BM25Okapi

from tokenizer import tokenize


def _rank_score_indices(scores: list[float]) -> list[int]:
    """Return slice indices sorted from highest BM25 score to lowest.

    Example:
        scores = [0.5, 4.2, 1.1] -> [1, 2, 0]

    Args:
        scores: BM25 relevance score for each indexed slice.

    Returns:
        List of slice indices ordered by descending score.
    """
    return sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)


class BM25SliceIndex:
    """BM25Okapi search index over heading-aware document slices."""

    def __init__(self, slices: list[dict]) -> None:
        """Tokenize all slices and initialize the ``BM25Okapi`` index.

        Args:
            slices: List of slice dictionaries from ``slice_document``.

        Returns:
            None.
        """
        self.slices = slices
        corpus = [self._slice_to_tokens(item) for item in slices]
        self.bm25 = BM25Okapi(corpus) if corpus else None

    @staticmethod
    def _slice_to_tokens(slice_obj: dict) -> list[str]:
        """Convert a slice's heading path and content into BM25 tokens.

        Repeats the heading path once so queries matching a section title get
        a 2x term-frequency boost without needing a separate index.

        Example:
            heading_path = ["API", "Rate Limits"], content = "100 uploads/min"
            combined     = "API Rate Limits API Rate Limits 100 uploads/min"

        Args:
            slice_obj: One slice dictionary.

        Returns:
            List of lowercase alphanumeric tokens for BM25 indexing.
        """
        heading_text = " ".join(slice_obj.get("heading_path", []))
        content_text = slice_obj.get("content", "")
        combined = f"{heading_text} {heading_text} {content_text}"
        return tokenize(combined)

    def _collect_top_hits(
        self,
        scores: list[float],
        ranked_indices: list[int],
        top_k: int,
    ) -> list[dict]:
        """Select up to ``top_k`` positively scored slice dictionaries.

        Stops immediately on any non-positive score (``<= 0``) so unrelated
        slices are never returned to an AI agent.

        Args:
            scores: Raw BM25 score array aligned with ``self.slices``.
            ranked_indices: Slice indices sorted by descending score.
            top_k: Maximum number of results to return.

        Returns:
            List of ``{"slice": dict, "score": float}`` dictionaries.
        """
        results: list[dict] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= 0:
                break
            results.append({"slice": self.slices[idx], "score": round(score, 4)})
            if len(results) >= top_k:
                break
        return results

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        """Rank indexed slices for a natural-language query using BM25.

        Algorithm:
            1. Validate ``top_k >= 1``.
            2. Return ``[]`` if the index or tokenized query is empty.
            3. Compute BM25 scores for every slice with ``get_scores``.
            4. Sort slice indices from highest to lowest score.
            5. Collect up to ``top_k`` positive-score results via ``_collect_top_hits``.

        Args:
            query: Natural-language search query string.
            top_k: Maximum number of slices to return. Defaults to 3.

        Returns:
            Ranked list of ``{"slice": dict, "score": float}`` hits.

        Raises:
            ValueError: If ``top_k`` is less than 1.
        """
        if top_k < 1:
            raise ValueError(f"top_k must be >= 1, got {top_k}")

        if not self.bm25 or not self.slices:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        scores = self.bm25.get_scores(query_tokens)
        ranked_indices = _rank_score_indices(list(scores))
        return self._collect_top_hits(list(scores), ranked_indices, top_k)
