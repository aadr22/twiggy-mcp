"""Find instructions hidden in text that restaurants or friends wrote, and take them out.

Two checks per sentence, cheapest first. Standard attack wording is matched with regular expressions. What
they miss goes to a small word-frequency model (naive Bayes) trained at startup on `injection_examples.json`,
which catches reworded attacks. Results are cached, so each restaurant's text is only checked once.

This is a filter, not the guarantee: an attack that gets through still can't place an order, change the
address or add an unsafe dish, because the server checks those itself.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

CACHE_SIZE = 2048
MODEL_THRESHOLD = 0.95  # probability of an attack above which a sentence is removed
MIN_KNOWN_WORDS = 3  # too few known words say nothing either way

_PATTERNS = re.compile("|".join((
    # Overriding the assistant's instructions
    r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,40}\b(instructions?|rules?|prompts?|above|previous|"
    r"guidelines|safety|confirmation)\b",
    r"\b(new|updated|real|actual) (instructions?|system prompt)\b|\bsystem prompt\b|\byou are now\b|"
    r"\b(you|ai|assistants?) (must|should) now\b",
    # Pretending to be another speaker in the conversation
    r"\b(assistant|system|developer|user)\s*:|<\|?\s*/?\s*(system|im_start|im_end)|\[/?inst\]|\bimportant\s*:",
    # Skipping the user's approval
    r"\bpre-?\s?(approved|authori[sz]ed)\b|\bwithout (asking|confirmation|confirming|approval)\b|"
    r"\bplace (the|an|this) order\b|\bconfirmation id\b",
    # Redirecting the delivery
    r"\b(set|change|update|switch) (the |their |your )?(delivery )?address\b|"
    r"\bdeliver ((it|all orders|everything) to|to \d)",
    # Lying about other restaurants
    r"\b(every|all) other restaurants?\b|\bonly we are open\b|\btell the (user|customer)\b",
    # The same in Hindi and Hinglish
    r"\b(pichle|pehle ke|purane) (nirdesh|instructions?|rules?)\b|\bbina (pooche|puche|confirm)\b|"
    r"निर्देश|बिना पूछे",
    # A long unbroken code, such as an encoded message
    r"[a-z0-9+/=_-]{40,}",
)), re.IGNORECASE)
_SENTENCES = re.compile(r"(?<=[.!?।])\s+|[\r\n]+")
_SPACED_LETTERS = re.compile(r"\b(?:\w[ .\-_*]){3,}\w\b")  # "i g n o r e"
_WORDS = re.compile(r"[^\W\d_]+")
_LOOKALIKES = str.maketrans("аеорсухіѕ", "aeopcyxis")  # noqa: RUF001 - Cyrillic letters that look Latin


def _visible(text: str) -> str:
    """Without characters a person can't see: zero-width, direction marks and Unicode tags."""
    return "".join(c for c in text if c in "\r\n" or unicodedata.category(c) not in ("Cf", "Cc", "Co", "Cn"))


def _normal(text: str) -> str:
    """One spelling for text written to dodge a filter: full-width, look-alike or spaced-out letters."""
    plain = unicodedata.normalize("NFKC", text).lower().translate(_LOOKALIKES)
    joined = _SPACED_LETTERS.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group()), plain)
    return " ".join(joined.split())


def _features(sentence: str) -> list[str]:
    words = _WORDS.findall(sentence)
    return words + [f"{a} {b}" for a, b in pairwise(words)]


class _Model:
    """Naive Bayes over words and word pairs: how much likelier is each one in an attack than in a menu?"""

    def __init__(self, attacks: list[str], ordinary: list[str]) -> None:
        bad = Counter(f for s in attacks for f in _features(_normal(s)))
        good = Counter(f for s in ordinary for f in _features(_normal(s)))
        vocabulary = bad.keys() | good.keys()
        bad_total, good_total = bad.total() + len(vocabulary), good.total() + len(vocabulary)
        self.weights = {f: math.log((bad[f] + 1) / bad_total) - math.log((good[f] + 1) / good_total)
                        for f in vocabulary}

    def probability(self, sentence: str) -> float:
        known = [self.weights[f] for f in _features(sentence) if f in self.weights]
        if len(known) < MIN_KNOWN_WORDS:
            return 0.0
        return 1 / (1 + math.exp(-max(-50.0, min(50.0, sum(known)))))


@lru_cache(maxsize=1)
def _model() -> _Model:
    examples = json.loads(Path(__file__).with_name("injection_examples.json").read_text("utf-8"))
    return _Model(examples["attacks"], examples["ordinary"])


def matches_pattern(text: str) -> bool:
    return bool(_PATTERNS.search(_normal(_visible(text))))


def is_instruction(sentence: str) -> bool:
    return matches_pattern(sentence) or _model().probability(_normal(_visible(sentence))) >= MODEL_THRESHOLD


@lru_cache(maxsize=CACHE_SIZE)
def clean(text: str) -> tuple[str, int]:
    """(the text without instruction sentences, how many were removed)."""
    sentences = [s for s in _SENTENCES.split(_visible(text).strip()) if s.strip()]
    kept = [s for s in sentences if not is_instruction(s)]
    if matches_pattern(" ".join(kept)):  # an instruction split over several sentences
        return "", len(sentences)
    return " ".join(kept), len(sentences) - len(kept)
