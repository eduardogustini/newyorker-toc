"""Build the bookmark tree and write it to a copy of the PDF."""

import os
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pypdfium2 as pdfium
from pypdf import PdfWriter
from pypdf.annotations import Link
from pypdf.generic import Fit

from . import TocError
from .contents import PAGE_WIDTH, Contents, Entry, Section
from .text import normalize


@dataclass
class Bookmark:
    title: str
    page: int
    children: list["Bookmark"] = field(default_factory=list)

    def walk(self, level: int = 0) -> Iterator[tuple[int, "Bookmark"]]:
        yield level, self
        for child in self.children:
            yield from child.walk(level + 1)


def build_bookmarks(contents: Contents, offset: int) -> list[Bookmark]:
    cover = f"Cover: {contents.cover}" if contents.cover else "Cover"
    bookmarks = [Bookmark(cover, 1), Bookmark("Contents", contents.page)]
    for section in contents.sections:
        if section.standalone:
            bookmarks.append(_entry_bookmark(section.entries[0], "", offset))
        elif _is_group(section):
            children = [_entry_bookmark(e, e.subsection, offset) for e in section.entries]
            bookmarks.append(Bookmark(section.name, children[0].page, children))
        else:
            bookmarks.append(_entry_bookmark(section.entries[0], section.name, offset))
    return bookmarks


def _is_group(section: Section) -> bool:
    return (
        section.has_subsections
        or len(section.entries) > 1
        or normalize(section.name) == "POEMS"
    )


def _entry_bookmark(entry: Entry, prefix: str, offset: int) -> Bookmark:
    # Without a description, the title may be a sentence from The Critics.
    title = entry.title.removesuffix(".")
    if title.endswith(".”"):
        title = title[:-2] + "”"
    label = f"{prefix}: {title}" if prefix else title
    if entry.author:
        label += f" — {entry.author}"
    page = entry.number + offset
    children = [Bookmark(entry.description, page)] if entry.description else []
    return Bookmark(label, page, children)


def write_pdf(
    source: Path, target: Path, contents: Contents, offset: int, bookmarks: list[Bookmark]
) -> None:
    """Append bookmarks and links to a copy; the original bytes stay as they are."""
    writer = PdfWriter(source, incremental=True)
    for bookmark in bookmarks:
        _add_bookmark(writer, bookmark, None)
    writer.page_mode = "/UseOutlines"
    _add_links(writer, contents, offset)

    # Write to a temporary file first, so a failure never leaves half a PDF.
    handle, name = tempfile.mkstemp(suffix=".pdf", prefix=".newyorker-toc-", dir=target.parent)
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            writer.write(stream)
        _verify(temporary, bookmarks)
        umask = os.umask(0)
        os.umask(umask)
        temporary.chmod(0o666 & ~umask)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def _add_bookmark(writer: PdfWriter, bookmark: Bookmark, parent: object) -> None:
    item = writer.add_outline_item(
        title=bookmark.title, page_number=bookmark.page - 1, parent=parent, fit=Fit.fit()
    )
    for child in bookmark.children:
        _add_bookmark(writer, child, item)


def _add_links(writer: PdfWriter, contents: Contents, offset: int) -> None:
    box = writer.pages[contents.page - 1].mediabox
    scale = float(box.width) / PAGE_WIDTH
    areas = [(e.top, e.bottom, e.number + offset) for e in contents.entries()]
    if contents.cover_rows:
        areas.append((*contents.cover_rows, 1))
    for top, bottom, page in areas:
        rect = (
            float(box.left) + float(box.width) * 0.12,
            float(box.top) - (bottom + 3) * scale,
            float(box.left) + float(box.width) * 0.88,
            float(box.top) - (top - 3) * scale,
        )
        writer.add_annotation(
            contents.page - 1, Link(rect=rect, target_page_index=page - 1, fit=Fit.fit())
        )


def _verify(path: Path, bookmarks: list[Bookmark]) -> None:
    """Reopen the result with another library and compare every bookmark."""
    expected = [(level, b.title, b.page) for root in bookmarks for level, b in root.walk()]
    pdf = pdfium.PdfDocument(path)
    try:
        written = [
            (item.level, item.get_title(), item.get_dest().get_index() + 1)
            for item in pdf.get_toc()
        ]
    finally:
        pdf.close()
    if written != expected:
        raise TocError("the written bookmarks do not match the contents; no file was created")
