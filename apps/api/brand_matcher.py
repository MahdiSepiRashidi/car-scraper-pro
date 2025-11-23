"""
BM25-based fuzzy brand matching for car search.

Uses BM25 algorithm to match user input with database brands,
handling typos and variations like "alpharomeo" → "alfa romeo".
"""
import logging
from typing import Optional, List, Tuple
from rank_bm25 import BM25Okapi
from django.core.cache import cache

logger = logging.getLogger(__name__)


class BrandMatcher:
    """
    BM25-based fuzzy brand matcher.

    Caches brand list and BM25 index for performance.
    """

    def __init__(self):
        self.brands: List[str] = []
        self.bm25: Optional[BM25Okapi] = None
        self._cache_key = "brand_matcher_index"

    def load_brands(self, force_reload: bool = False) -> List[str]:
        """
        Load all brands from database and build BM25 index.

        Args:
            force_reload: If True, bypass cache and reload from DB

        Returns:
            List of brand names
        """
        # Try cache first
        if not force_reload:
            cached = cache.get(self._cache_key)
            if cached:
                self.brands, self.bm25 = cached
                logger.info(f"Loaded {len(self.brands)} brands from cache")
                return self.brands

        # Load from database
        from apps.cars.models import Car

        brand_names = (
            Car.objects
            .filter(brand__isnull=False)
            .values_list('brand__name', flat=True)
            .distinct()
            .order_by('brand__name')
        )

        self.brands = [str(b).lower() for b in brand_names if b]

        # Build BM25 index
        # Tokenize by splitting on spaces and special chars
        tokenized_brands = [self._tokenize(brand) for brand in self.brands]
        self.bm25 = BM25Okapi(tokenized_brands)

        # Cache for 1 hour
        cache.set(self._cache_key, (self.brands, self.bm25), timeout=3600)

        logger.info(f"Loaded and indexed {len(self.brands)} brands from database")
        return self.brands

    def _tokenize(self, text: str) -> List[str]:
        """
        Tokenize text for BM25.

        Splits on spaces, hyphens, and removes special chars.
        Also generates character n-grams for better fuzzy matching.

        Example: "alfa-romeo" → ["alfa", "romeo", "alf", "lfa", "rom", "ome"]
        """
        import re
        # Convert to lowercase, split on spaces/hyphens/special chars
        tokens = re.findall(r'\w+', text.lower())

        # Add character trigrams for better fuzzy matching
        # This helps match "alpharomeo" with "alfa romeo"
        all_tokens = tokens.copy()
        for token in tokens:
            if len(token) >= 3:
                # Generate overlapping trigrams
                for i in range(len(token) - 2):
                    all_tokens.append(token[i:i+3])

        return all_tokens

    def find_best_match(
        self,
        user_input: str,
        threshold: float = 0.01
    ) -> Optional[str]:
        """
        Find best matching brand using BM25.

        Args:
            user_input: User's brand input (e.g., "alpharomeo", "mercedes")
            threshold: Minimum BM25 score to accept (default 0.01)

        Returns:
            Best matching brand name, or None if no good match

        Examples:
            >>> matcher.find_best_match("alpharomeo")
            "alfa romeo"
            >>> matcher.find_best_match("mercedes")
            "mercedes-benz"
        """
        if not user_input:
            return None

        # Ensure brands are loaded
        if not self.brands or not self.bm25:
            self.load_brands()

        # Tokenize query
        query_tokens = self._tokenize(user_input)

        # Get BM25 scores for all brands
        scores = self.bm25.get_scores(query_tokens)

        # Find best match
        best_idx = scores.argmax()
        best_score = scores[best_idx]

        if best_score < threshold:
            logger.warning(f"No good match for '{user_input}' (best score: {best_score:.3f})")
            return None

        best_brand = self.brands[best_idx]
        logger.info(f"Matched '{user_input}' → '{best_brand}' (score: {best_score:.3f})")

        return best_brand

    def find_top_matches(
        self,
        user_input: str,
        top_n: int = 5
    ) -> List[Tuple[str, float]]:
        """
        Find top N matching brands with scores.

        Args:
            user_input: User's brand input
            top_n: Number of top matches to return

        Returns:
            List of (brand_name, score) tuples, sorted by score descending
        """
        if not user_input:
            return []

        # Ensure brands are loaded
        if not self.brands or not self.bm25:
            self.load_brands()

        # Tokenize query
        query_tokens = self._tokenize(user_input)

        # Get BM25 scores
        scores = self.bm25.get_scores(query_tokens)

        # Get top N indices
        top_indices = scores.argsort()[-top_n:][::-1]

        # Return (brand, score) tuples
        results = [
            (self.brands[idx], scores[idx])
            for idx in top_indices
        ]

        return results


# Global singleton instance
_brand_matcher: Optional[BrandMatcher] = None


def get_brand_matcher() -> BrandMatcher:
    """Get or create the global BrandMatcher instance."""
    global _brand_matcher
    if _brand_matcher is None:
        _brand_matcher = BrandMatcher()
        _brand_matcher.load_brands()
    return _brand_matcher


def match_brand(user_input: str) -> Optional[str]:
    """
    Convenience function to match a brand.

    Args:
        user_input: User's brand input

    Returns:
        Best matching brand name, or None
    """
    matcher = get_brand_matcher()
    return matcher.find_best_match(user_input)
