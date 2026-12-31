"""Read what is needed from article pages: printed numbers and titles."""

from collections import Counter

from . import TocError
from .contents import Contents, Entry
from .pages import INK_LEVEL, Document, Line, Ocr, runs
from .text import clean, is_upper, normalize, parse_number, similar, title_case

FOOTER_WIDTH = 1600
FOOTER = (0.915, 0.96)
FOOTER_GAP = 14
MIN_FOOTER_TEXT = 6
MAX_FOOTER_TEXT = 40
ARTICLE_WIDTH = 1600
SAMPLES = 8
MIN_AGREEING = 3


def printed_number(document: Document, ocr: Ocr, page: int) -> int | None:
    """Read the number printed beside "THE NEW YORKER" in the footer."""
    image = document.render(page, FOOTER_WIDTH)
    height = image.shape[0]
    strip = image[int(height * FOOTER[0]) : int(height * FOOTER[1])]
    ink = strip.min(axis=2) < INK_LEVEL
    for top, bottom in reversed(runs(ink.any(axis=1), 1)):
        if not MIN_FOOTER_TEXT <= bottom - top <= MAX_FOOTER_TEXT:
            continue
        band = strip[max(0, top - 4) : bottom + 4]
        pieces = runs(ink[top:bottom].any(axis=0), FOOTER_GAP)
        texts = [ocr.recognize(band[:, max(0, a - 5) : b + 5])[0] for a, b in pieces]
        for i, text in enumerate(texts):
            if "NEWYORKER" in normalize(text):
                # The number is on the outer side: left on even pages, right on odd.
                for neighbor in texts[max(0, i - 1) : i] + texts[i + 1 : i + 2]:
                    number = parse_number(neighbor)
                    if number is not None:
                        return number
    return None


def find_offset(document: Document, ocr: Ocr, contents: Contents) -> int:
    """Work out PDF page minus printed page from footers across the issue."""
    first, last = contents.page + 1, len(document)
    step = max(1, (last - first) // (SAMPLES + 1))
    # Consecutive pairs avoid sampling only left-hand or right-hand pages.
    pages = [p + (i % 2) for i, p in enumerate(range(first + step, last, step))][:SAMPLES]
    votes: Counter[int] = Counter()
    others = (p for p in range(first, last + 1) if p not in pages)
    for tried, page in enumerate([*pages, *others], 1):
        number = printed_number(document, ocr, page)
        if number is not None:
            votes[page - number] += 1
        if tried >= SAMPLES and votes:
            offset, count = votes.most_common(1)[0]
            if count >= MIN_AGREEING and count * 4 >= votes.total() * 3:
                return offset
    raise TocError(
        "cannot match printed page numbers to PDF pages; use --offset to give the difference"
    )


def check_targets(document: Document, ocr: Ocr, contents: Contents, offset: int) -> list[str]:
    """Return a message for each target page whose printed number disagrees."""
    problems = []
    for number in sorted({entry.number for entry in contents.entries()}):
        page = number + offset
        if not 1 <= page <= len(document):
            raise TocError(f"printed page {number} would be PDF page {page}, which does not exist")
        printed = printed_number(document, ocr, page)
        if printed is not None and printed != number:
            problems.append(f"PDF page {page} should be printed page {number} but shows {printed}")
    return problems


def article_title(lines: list[Line], entry: Entry) -> str | None:
    """Find the title between the section heading and the byline.

    Both have to match the contents page; otherwise there is no certainty that
    the text in between is the title, and nothing is returned.
    """
    bylines = [line for line in lines if similar(line.text, f"By {entry.author}")]
    headings = [line for line in lines if similar(line.text, entry.subsection)]
    for byline in bylines:
        for heading in sorted(headings, key=lambda line: -line.top):
            if heading.top >= byline.top or abs(heading.center_x - byline.center_x) > 60:
                continue
            between = [
                line
                for line in lines
                if heading.center_y < line.center_y < byline.center_y
                and line not in (heading, byline)
                and abs(line.center_x - heading.center_x) < 60
                and is_upper(line.text)
            ]
            if between:
                between.sort(key=lambda line: line.top)
                return title_case(clean(" ".join(line.text for line in between)))
    return None


def add_article_titles(document: Document, ocr: Ocr, contents: Contents, offset: int) -> list[str]:
    """In The Critics the index prints only descriptions: look the titles up."""
    warnings = []
    for section in contents.sections:
        if not section.has_subsections:
            continue
        for entry in section.entries:
            if not entry.author or entry.description:
                continue
            lines = ocr.read(document.render(entry.number + offset, ARTICLE_WIDTH))
            title = article_title(lines, entry)
            if title:
                entry.title, entry.description = title, entry.title
            else:
                warnings.append(f'no article title found for "{entry.title}"; kept the description')
    return warnings
