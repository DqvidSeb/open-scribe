"""
Lightweight Markdown section indexer.

Splits an article into its heading-based sections so the agent can be fed
ONLY the relevant part for each group of criteria, instead of the whole
document. This is the core mechanism that keeps per-call token usage low.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


@dataclass(frozen=True)
class Section:
    level: int      # heading depth (1-6)
    title: str      # heading text (without the leading #'s)
    body: str       # text under the heading, excluding the heading line
    raw: str        # heading line + body (verbatim slice of the article)


def find_sections(markdown: str) -> list[Section]:
    """
    Parse the Markdown into a flat list of sections.

    A section runs from one heading until the next heading of the same or
    higher level. Nested subsections are included in their parent's body.
    Any text before the first heading is ignored here (see ``preamble``).
    """
    lines = markdown.split("\n")
    headings: list[tuple[int, int, str]] = []  # (line_index, level, title)
    for i, line in enumerate(lines):
        m = _HEADING_RE.match(line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))

    sections: list[Section] = []
    for pos, (start_idx, level, title) in enumerate(headings):
        # Find where this section ends: next heading of same-or-higher level.
        end_idx = len(lines)
        for next_idx, next_level, _ in headings[pos + 1:]:
            if next_level <= level:
                end_idx = next_idx
                break
        body_lines = lines[start_idx + 1:end_idx]
        raw_lines = lines[start_idx:end_idx]
        sections.append(
            Section(
                level=level,
                title=title,
                body="\n".join(body_lines).strip(),
                raw="\n".join(raw_lines).strip(),
            )
        )
    return sections


def preamble(markdown: str) -> str:
    """Return the text before the first Markdown heading (title, authors, etc.)."""
    lines = markdown.split("\n")
    collected: list[str] = []
    for line in lines:
        if _HEADING_RE.match(line):
            break
        collected.append(line)
    return "\n".join(collected).strip()


def extract_section(markdown: str, keyword: str) -> str | None:
    """
    Return the first section whose heading contains ``keyword`` (case-insensitive),
    including its nested subsections. ``None`` if no heading matches.
    """
    keyword_lower = keyword.lower().strip()
    if not keyword_lower:
        return None
    for section in find_sections(markdown):
        if keyword_lower in section.title.lower():
            return section.raw
    return None


def gather_sections(
    markdown: str,
    keywords: list[str],
    *,
    max_chars_per_section: int = 24_000,
    max_total_chars: int = 40_000,
) -> str:
    """
    Collect every section whose heading matches ANY of ``keywords`` and
    concatenate them (de-duplicated, original order), capped in size.

    Returns an empty string if nothing matched.
    """
    lowered = [k.lower().strip() for k in keywords if k.strip()]
    if not lowered:
        return ""

    chunks: list[str] = []
    seen_titles: set[str] = set()
    total = 0

    for section in find_sections(markdown):
        title_lower = section.title.lower()
        if title_lower in seen_titles:
            continue
        if not any(k in title_lower for k in lowered):
            continue
        seen_titles.add(title_lower)

        raw = section.raw
        if len(raw) > max_chars_per_section:
            raw = raw[:max_chars_per_section] + "\n\n[... section truncated ...]"
        if total + len(raw) > max_total_chars:
            break
        chunks.append(raw)
        total += len(raw)

    return "\n\n".join(chunks)


def build_outline(
    markdown: str,
    *,
    chars_per_section: int = 400,
    max_total_chars: int = 14_000,
) -> str:
    """
    Build a compact structural digest of the whole article: the preamble,
    every heading, and the first ``chars_per_section`` characters of each
    section's body.

    This gives transversal criteria (global coherence, writing quality) a
    view of the article's logical chain at a fraction of the token cost of
    the full text.
    """
    parts: list[str] = []
    total = 0

    pre = preamble(markdown)
    if pre:
        snippet = pre[:chars_per_section].strip()
        parts.append(f"[Preamble / front matter]\n{snippet}")
        total += len(snippet)

    for section in find_sections(markdown):
        heading = f"{'#' * section.level} {section.title}"
        body_snippet = section.body[:chars_per_section].strip()
        if len(section.body) > chars_per_section:
            body_snippet += " [...]"
        block = f"{heading}\n{body_snippet}" if body_snippet else heading
        if total + len(block) > max_total_chars:
            parts.append("\n[... outline truncated ...]")
            break
        parts.append(block)
        total += len(block)

    return "\n\n".join(parts)
