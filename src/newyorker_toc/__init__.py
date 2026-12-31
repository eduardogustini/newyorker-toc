"""Add a navigable table of contents to image-only PDFs of The New Yorker."""

__version__ = "0.1.0"


class TocError(Exception):
    """The table of contents cannot be built reliably; nothing is written."""
