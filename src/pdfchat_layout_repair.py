"""Conservative local repair of already detected PDF headings.

This is not a general page-layout model. It only moves an existing Markdown
heading line if one unique PDF line and the immediately following aligned
body line can both be verified on the same physical page. Non-heading text is
never deleted, reordered, or synthesized. Ambiguity leaves the page unchanged.
"""
from __future__ import annotations

from collections import Counter
import math
import re
from typing import Any

# aday-91 F8: modül tek-başına import edildiğinde de motor-kapısı çalışır
import pdfchat_fitz_compat as _fitz_compat
_fitz_compat.uygula()

_HEADING = re.compile(r'^[ \t]*#{1,6}[ \t]+(.+?)[ \t]*\r?\n?$')


def _normalized(text: str) -> str:
    return ' '.join(text.split())


def _source_lines(page: Any) -> list[tuple[str, tuple[float, float, float, float]]]:
    import fitz
    # TEXT flags avoid extracting image binaries into the page dictionary.
    blocks = page.get_text('dict', flags=fitz.TEXTFLAGS_TEXT).get('blocks', [])
    result = []
    for block in blocks:
        if block.get('type') != 0:
            continue
        for line in block.get('lines', []):
            value = _normalized(''.join(span.get('text', '') for span in line.get('spans', [])))
            box = line.get('bbox', ())
            if not value or len(box) != 4:
                continue
            try:
                box = tuple(float(n) for n in box)
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(n) for n in box) or box[2] <= box[0] or box[3] <= box[1]:
                continue
            result.append((value, box))
            if len(result) > 2000:
                return []  # Unusually dense pages are left unmodified.
    return result


def repair_page_heading_order(page: Any, text: str) -> tuple[str, int]:
    """Move unambiguous existing headings into their locally verified positions.

    Headings and first following lines must be unique and text-matched.  A
    near-aligned body line within 24 PDF points and no side-by-side text in
    the critical vertical band are required. Other content and page assignment
    remain unchanged; no claim is made about the whole-page reading order.
    """
    lines = text.splitlines(keepends=True)
    if len(lines) > 2000:
        return text, 0
    normalized = [_normalized(line) for line in lines]
    marked = [(i, _normalized(match.group(1)), line)
              for i, line in enumerate(lines)
              if (match := _HEADING.match(line))]
    if not marked or len(marked) > 100:
        return text, 0
    source = _source_lines(page)
    if not source:
        return text, 0
    physical_counts = Counter(value for value, _ in source)
    text_counts = Counter(normalized)
    geometry: dict[str, list[tuple[float, float, float, float]]] = {}
    for value, bbox in source:
        geometry.setdefault(value, []).append(bbox)
    headings = []
    marked_titles = Counter(title for _, title, _ in marked)
    for i, title, line in marked:
        boxes = geometry.get(title, [])
        if len(boxes) == 1 and marked_titles[title] == 1 and text_counts[normalized[i]] == 1:
            headings.append((title, boxes[0], line))
    titles = {title for title, _, _ in headings}
    changes = 0
    # Work from bottom to top so independently verified heading moves stay local.
    for title, box, heading_line in sorted(headings, key=lambda row: row[1][1], reverse=True):
        x0, _, _, bottom = box
        nearby = [(rect[1], value, rect) for value, rect in source
                  if value != title and abs(rect[0] - x0) <= 5
                  and bottom - 1 <= rect[1] <= bottom + 24]
        if not nearby:
            continue
        nearby.sort()
        if len(nearby) > 1 and nearby[1][0] - nearby[0][0] < 1:
            continue
        _, anchor, body = nearby[0]
        # Do not jump over short, duplicate, or another heading line.
        if anchor in titles or physical_counts[anchor] != 1 or len(anchor) < 20:
            continue
        matching_lines = [i for i, line in enumerate(lines)
                          if _normalized(line).startswith(anchor)
                          and not _HEADING.match(line)]
        if len(matching_lines) != 1:
            continue
        # Text in another horizontal lane at the relevant height is ambiguous.
        if any((rect[0] > max(box[2], body[2]) + 8 or rect[2] < min(box[0], body[0]) - 8)
               and rect[1] < body[3] and rect[3] > box[1]
               for value, rect in source if value not in (title, anchor)):
            continue
        try:
            heading_pos = lines.index(heading_line)
        except ValueError:
            continue
        body_pos = matching_lines[0]
        if heading_pos < body_pos:
            continue
        lines.pop(heading_pos)
        # A terminal heading may not have a newline until it is moved.
        if not heading_line.endswith(('\n', '\r')):
            heading_line += '\n'
        lines.insert(body_pos, heading_line)
        changes += 1
    return (''.join(lines), changes) if changes else (text, 0)


def repair_pdf_heading_order(path: str, pages: list[str]) -> tuple[list[str], int]:
    """Apply page-local repair; on failure preserve every original page."""
    import fitz
    result = list(pages)
    changes = 0
    try:
        with fitz.open(path) as doc:
            if len(doc) != len(pages) or doc.is_encrypted:
                return list(pages), 0
            for i, page in enumerate(doc):
                if not any(_HEADING.match(line) for line in pages[i].splitlines(keepends=True)):
                    continue
                try:
                    result[i], count = repair_page_heading_order(page, pages[i])
                    changes += count
                except Exception:
                    # One ambiguous/damaged page must never abort the PDF.
                    result[i] = pages[i]
        return result, changes
    except Exception:
        return list(pages), 0
