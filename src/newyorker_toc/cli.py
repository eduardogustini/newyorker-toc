"""Command line interface."""

import argparse
import sys
from pathlib import Path

from . import TocError, __version__
from .articles import add_article_titles, check_targets, find_offset
from .contents import check_numbers, find_contents_page, read_contents
from .outline import Bookmark, build_bookmarks, write_pdf
from .pages import Document, Ocr


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="newyorker-toc",
        description="Add a navigable table of contents to an image-only PDF of The New Yorker.",
    )
    parser.add_argument("pdf", type=Path, help="PDF of the issue; it is never modified")
    parser.add_argument(
        "-o", "--output", type=Path, help='output file (default: "<name> (TOC).pdf")'
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the table of contents and write nothing"
    )
    parser.add_argument(
        "--index-page", type=int, metavar="N", help="PDF page of the printed contents"
    )
    parser.add_argument(
        "--offset", type=int, metavar="N", help="PDF page minus printed page number"
    )
    parser.add_argument("--force", action="store_true", help="overwrite the output if it exists")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def run(args: argparse.Namespace) -> None:
    source: Path = args.pdf
    target: Path = args.output or source.with_name(f"{source.stem} (TOC).pdf")
    if not source.is_file():
        raise TocError(f"file not found: {source}")
    if not args.dry_run:
        if not target.parent.is_dir():
            raise TocError(f"folder not found: {target.parent}")
        if target.exists():
            if target.samefile(source):
                raise TocError("the output cannot be the original file")
            if not args.force:
                raise TocError(f"{target} already exists; use --force to overwrite it")

    document = Document(source)
    try:
        if document.has_outline():
            raise TocError("this PDF already has bookmarks")
        if args.index_page is not None and not 1 <= args.index_page <= len(document):
            raise TocError(f"--index-page must be between 1 and {len(document)}")
        ocr = Ocr()

        _log("Looking for the contents page...")
        page = args.index_page or find_contents_page(document, ocr)
        _log(f"Reading the contents on PDF page {page}...")
        contents = read_contents(document, ocr, page)
        check_numbers(contents)

        _log("Matching printed page numbers...")
        offset = args.offset if args.offset is not None else find_offset(document, ocr, contents)
        warnings = contents.warnings
        problems = check_targets(document, ocr, contents, offset)
        # One disagreement may be a misread footer; pages missing from the PDF or
        # added to it would shift several entries.
        if len(problems) > 1 and args.offset is None:
            raise TocError("; ".join(problems))
        warnings += problems

        _log("Looking up article titles...")
        warnings += add_article_titles(document, ocr, contents, offset)
    finally:
        document.close()

    bookmarks = build_bookmarks(contents, offset)
    for warning in warnings:
        _log(f"Warning: {warning}")
    if args.dry_run:
        _print(bookmarks)
        return
    _log("Writing the PDF...")
    write_pdf(source, target, contents, offset, bookmarks)
    print(target)


def _print(bookmarks: list[Bookmark]) -> None:
    for root in bookmarks:
        for level, bookmark in root.walk():
            print(f"{bookmark.page:>4}  {'    ' * level}{bookmark.title}")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        run(args)
    except TocError as error:
        _log(f"Error: {error}")
        return 1
    except KeyboardInterrupt:
        _log("Interrupted; nothing was written.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
