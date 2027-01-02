"""Platform-neutral literal and whitespace-flexible quote search."""
from __future__ import annotations
from dataclasses import dataclass
from array import array
import unicodedata

MAX_QUOTE_CHARS = 500
MAX_EXAMPLES = 3
CONTEXT = 65


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    excerpt: str


@dataclass(frozen=True)
class Search:
    exact_count: int
    flexible_count: int
    exact: tuple[Match, ...]
    flexible: tuple[Match, ...]
    scanned: int
    truncated: bool


def _valid_quote(quote):
    return (isinstance(quote, str) and 1 <= len(quote) <= MAX_QUOTE_CHARS and bool(quote.strip()) and
            not any(unicodedata.category(c) in ('Cc', 'Cs', 'Zl', 'Zp') for c in quote))


def _normalize(text, cancelled=lambda: False):
    """Collapse every Unicode whitespace run to one ASCII space with exact offsets."""
    chars = []
    starts = array('I')
    ends = array('I')
    i = 0
    while i < len(text):
        if i % 4096 == 0 and cancelled():
            raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        begin = i
        if text[i].isspace():
            i += 1
            while i < len(text) and text[i].isspace():
                i += 1
            chars.append(' ')
        else:
            chars.append(text[i])
            i += 1
        starts.append(begin)
        ends.append(i)
    return ''.join(chars), starts, ends


def _find(text, needle, starts=None, ends=None, cancelled=lambda: False):
    pos = 0
    count = 0
    hits = []
    while True:
        if count % 4096 == 0 and cancelled():
            raise InterruptedError('İşlem durduruldu; kısmi sonuç gösterilmedi.')
        at = text.find(needle, pos)
        if at < 0:
            break
        begin = at if starts is None else starts[at]
        end = at + len(needle) if ends is None else ends[at + len(needle) - 1]
        count += 1
        if len(hits) < MAX_EXAMPLES:
            hits.append((begin, end))
        pos = at + 1  # count overlapping occurrences, unlike non-overlapping str.count
    return count, hits


def _search(text, quote, truncated=False, cancelled=lambda: False):
    exact_count, exact = _find(text, quote, cancelled=cancelled)
    normalized, starts, ends = _normalize(text, cancelled)
    needle, _, _ = _normalize(quote, cancelled)
    flexible_count, flexible = _find(normalized, needle, starts, ends, cancelled)

    def examples(hits):
        return tuple(
            Match(a, b, ('…' if a > CONTEXT else '') + text[max(0, a - CONTEXT):min(len(text), b + CONTEXT)] +
                  ('…' if b + CONTEXT < len(text) else ''))
            for a, b in hits
        )

    return Search(exact_count, flexible_count, examples(exact), examples(flexible), len(text), bool(truncated))
