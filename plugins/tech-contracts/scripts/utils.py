"""Shared utility functions for tech-contracts scripts."""
import functools
import re


@functools.lru_cache(maxsize=256)
def _compile_word_pattern(kw_lower: str) -> re.Pattern:
    return re.compile(r"\b" + re.escape(kw_lower) + r"\b")


def check_keyword(text: str, keyword: str) -> bool:
    """
    Return True if keyword found in text (case-insensitive, word-boundary aware).

    Single-word keywords use word boundaries to prevent false positives (e.g. 'sla'
    matching inside 'translation'). Multi-word phrases use substring matching since
    word boundaries are implicit at phrase edges.
    """
    text_lower = text.lower()
    kw_lower = keyword.lower()
    if " " in kw_lower:
        # Multi-word phrase: substring match is appropriate
        return kw_lower in text_lower
    # Single word: require word boundary
    return bool(_compile_word_pattern(kw_lower).search(text_lower))
