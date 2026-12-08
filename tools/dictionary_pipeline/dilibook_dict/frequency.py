"""Word frequency ranks from wordfreq."""

from __future__ import annotations

from bisect import bisect_left
from functools import lru_cache

from wordfreq import top_n_list, zipf_frequency

TOP_N = 100_000


@lru_cache(maxsize=1)
def _ranks() -> dict[str, int]:
    return {word: i + 1 for i, word in enumerate(top_n_list("en", TOP_N))}


@lru_cache(maxsize=1)
def _descending_zipfs() -> list[float]:
    return [-zipf_frequency(word, "en") for word in top_n_list("en", TOP_N)]


def rank_of(word: str) -> int | None:
    """Returns the 1-based frequency rank of a word in the top 100,000, or None."""
    return _ranks().get(word.lower())


def zipf(text: str) -> float:
    """Returns the Zipf frequency of a word or phrase."""
    return zipf_frequency(text, "en")


def rank_for_zipf(value: float) -> int:
    """Returns the rank a word of the given Zipf frequency would have in the top list."""
    return bisect_left(_descending_zipfs(), -value) + 1
