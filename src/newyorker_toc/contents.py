"""Find the printed contents page and turn it into structured entries.

The page has three columns (author, page number, title). Blank space splits it
into rows and columns, and each piece is then read on its own, which is faster
and far more reliable than running OCR on the page as a whole.
"""

from collections import Counter
from dataclasses import dataclass, field
from statistics import median

import numpy as np

from . import TocError
from .pages import INK_LEVEL, Document, Ocr, runs
from .text import clean, is_upper, normalize, parse_number, title_case

LANDMARKS = ("Goings On", "The Talk of the Town", "Fiction", "The Critics", "Poems", "Cover")
MIN_LANDMARKS = 4
LAST_CANDIDATE = 12
SEARCH_WIDTH = 1200

# All distances below are pixels at this rendering width.
PAGE_WIDTH = 2400
COLUMN_GAP = 26
MIN_ROW_HEIGHT = 14
COLUMN_TOLERANCE = 14
NUMBER_REACH = 130
COLOR_SPREAD = 50
LOW_CONFIDENCE = 0.85
# Each piece is read at these scales and the majority wins, because an isolated
# slip such as "ixer" for "fixer" rarely happens at more than one of them.
READING_SCALES = (1.0, 0.75, 1.25)


@dataclass
class Entry:
    title: str
    number: int
    author: str = ""
    subsection: str = ""
    description: str = ""
    top: int = 0
    bottom: int = 0


@dataclass
class Section:
    name: str
    entries: list[Entry] = field(default_factory=list)
    has_subsections: bool = False
    # A line such as "6 GOINGS ON" is a section and an entry at the same time.
    standalone: bool = False


@dataclass
class Contents:
    page: int
    sections: list[Section]
    cover: str = ""
    cover_rows: tuple[int, int] | None = None
    warnings: list[str] = field(default_factory=list)

    def entries(self) -> list[Entry]:
        return [entry for section in self.sections for entry in section.entries]


@dataclass
class Row:
    top: int
    bottom: int
    text: str
    number: int | None
    author: str
    colored: bool


def find_contents_page(document: Document, ocr: Ocr) -> int:
    """Return the first page, from page 2 on, that looks like the contents."""
    for page in range(2, min(LAST_CANDIDATE, len(document)) + 1):
        lines = ocr.read(document.render(page, SEARCH_WIDTH))
        # A page number may be glued to the heading, as in "6GOINGS ON".
        found = {normalize(line.text).lstrip("0123456789") for line in lines}
        if sum(normalize(name) in found for name in LANDMARKS) >= MIN_LANDMARKS:
            return page
    raise TocError(
        f"no contents page found between pages 2 and {LAST_CANDIDATE}; "
        "use --index-page to say where it is"
    )


def read_contents(document: Document, ocr: Ocr, page: int) -> Contents:
    images = [document.render(page, round(PAGE_WIDTH * scale)) for scale in READING_SCALES]
    warnings: list[str] = []
    rows = _read_rows(images, ocr, warnings)
    contents = build_contents(rows, page)
    contents.warnings = warnings + contents.warnings
    return contents


def build_contents(rows: list[Row], page: int) -> Contents:
    """Classify rows into sections, entries and descriptions."""
    contents = Contents(page, [])
    section: Section | None = None
    subsection = ""
    colored_section = False
    entry: Entry | None = None
    in_cover = False

    for row in rows:
        if row.number is not None:
            heading = is_upper(row.text) and row.colored
            title = title_case(row.text) if heading else row.text
            if heading:
                section = Section(title, standalone=True)
                contents.sections.append(section)
                subsection, colored_section = "", False
            elif section is None or section.standalone:
                raise TocError(f'entry "{row.text}" has no section above it')
            entry = Entry(title, row.number, row.author, subsection, "", row.top, row.bottom)
            section.entries.append(entry)
        elif is_upper(row.text) and not row.author and not in_cover:
            name = title_case(row.text)
            entry = None
            if normalize(name) == "COVER":
                in_cover = True
            elif (
                not row.colored
                and colored_section
                and (section.has_subsections or not section.entries)
            ):
                # A black heading right below a coloured one, as in The Critics.
                section.has_subsections = True
                subsection = name
            else:
                section = Section(name)
                contents.sections.append(section)
                subsection, colored_section = "", row.colored
        elif in_cover:
            contents.cover = " — ".join(part for part in (row.text, row.author) if part)
            contents.cover_rows = (row.top, row.bottom)
            break
        elif row.author:
            contents.warnings.append(f'"{row.text}" has no page number and was left out')
            entry = None
        elif entry is not None:
            entry.description = f"{entry.description} {row.text}".strip()
            entry.bottom = row.bottom
        else:
            contents.warnings.append(f'"{row.text}" was not understood and was left out')

    contents.sections = [s for s in contents.sections if s.entries]
    if not contents.sections:
        raise TocError("the contents page has no entries")
    return contents


def _find_rows(ink: np.ndarray) -> list[tuple[int, int]]:
    height, width = ink.shape
    # The list ends at the horizontal rule above "Drawings".
    per_line = ink.sum(axis=1)
    rule = np.flatnonzero(per_line[height // 2 :] > width * 0.35)
    end = height // 2 + int(rule[0]) if len(rule) else height
    return [(a, b) for a, b in runs(per_line[:end] > 0, 1) if b - a >= MIN_ROW_HEIGHT]


def _title_column(rows: list[list[tuple[int, int]]]) -> int:
    """Left edge shared by the most rows: titles, headings and descriptions."""
    edges = sorted(left for segments in rows for left, _ in segments)
    if not edges:
        raise TocError("the contents page is blank")
    support = [sum(abs(e - other) <= 6 for other in edges) for e in edges]
    best = max(support)
    return int(median(e for e, s in zip(edges, support) if s == best))


def vote(readings: list[tuple[str, float]]) -> tuple[str, float]:
    """Pick the most frequent text; between equals, the most confident one."""
    votes = Counter(text for text, _ in readings)
    return max(readings, key=lambda reading: (votes[reading[0]], reading[1]))


def _read_rows(images: list[np.ndarray], ocr: Ocr, warnings: list[str]) -> list[Row]:
    image = images[0]
    ink = image.min(axis=2) < INK_LEVEL
    bands = _find_rows(ink)
    segments = [runs(ink[top:bottom].any(axis=0), COLUMN_GAP) for top, bottom in bands]
    column = _title_column(segments)

    def read(top: int, bottom: int, left: int, right: int) -> str:
        readings = []
        for scale, page_image in zip(READING_SCALES, images):
            y0, y1 = round(max(0, top - 6) * scale), round((bottom + 6) * scale)
            x0, x1 = round(max(0, left - 8) * scale), round((right + 8) * scale)
            text, score = ocr.recognize(page_image[y0:y1, x0:x1])
            readings.append((clean(text), score))
        text, score = vote(readings)
        if score < LOW_CONFIDENCE:
            warnings.append(f'low confidence reading "{text}"')
        return text

    rows: list[Row] = []
    for (top, bottom), pieces in zip(bands, segments):
        body = [p for p in pieces if p[0] >= column - COLUMN_TOLERANCE]
        before = [p for p in pieces if p[0] < column - COLUMN_TOLERANCE]
        if not body or body[0][0] > column + COLUMN_TOLERANCE:
            if rows:
                warnings.append(f"a line at {top / image.shape[0]:.0%} of the contents page was skipped")
            continue  # The masthead and the date are centred, not in a column.
        number = None
        has_number = bool(before) and before[-1][0] >= column - NUMBER_REACH
        if not rows and not has_number:
            continue  # Still above the first entry.
        if has_number:
            left, right = before.pop()
            raw = read(top, bottom, left, right)
            number = parse_number(raw)
            if number is None:
                raise TocError(f'cannot read the page number "{raw}" on the contents page')
        author = read(top, bottom, before[0][0], before[-1][1]) if before else ""
        text = read(top, bottom, body[0][0], body[-1][1])
        if normalize(text).startswith("DRAWINGS"):
            break
        pixels = image[top:bottom][ink[top:bottom]].astype(int)
        spread = float(np.median(pixels.max(axis=1) - pixels.min(axis=1)))
        rows.append(Row(top, bottom, text, number, author, spread > COLOR_SPREAD))
    return rows


def check_numbers(contents: Contents) -> None:
    """Outside Poems, which closes the list, page numbers never go down."""
    previous = 0
    for section in contents.sections:
        if normalize(section.name) == "POEMS":
            continue
        for entry in section.entries:
            if entry.number < previous:
                raise TocError(
                    f'page {entry.number} ("{entry.title}") comes after page {previous} '
                    "on the contents page; a number was probably misread"
                )
            previous = entry.number
