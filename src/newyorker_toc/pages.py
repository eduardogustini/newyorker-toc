"""Page rendering and OCR."""

import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium

from . import TocError

# A pixel is ink when its darkest channel is below this level.
INK_LEVEL = 140


@dataclass(frozen=True)
class Line:
    """A line of text found on a page, in pixels of the rendered image."""

    left: float
    top: float
    right: float
    bottom: float
    text: str

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2


def runs(mask: np.ndarray, gap: int) -> list[tuple[int, int]]:
    """Group the true positions of a mask, bridging holes of up to `gap`."""
    positions = np.flatnonzero(mask)
    if not len(positions):
        return []
    cuts = np.flatnonzero(np.diff(positions) > gap)
    starts = np.r_[positions[0], positions[cuts + 1]]
    ends = np.r_[positions[cuts], positions[-1]] + 1
    return [(int(a), int(b)) for a, b in zip(starts, ends)]


class Document:
    """Read-only view of the source PDF. Page numbers start at 1."""

    def __init__(self, path: Path):
        try:
            self._pdf = pdfium.PdfDocument(path)
        except pdfium.PdfiumError as error:
            raise TocError(f"cannot open {path}: {error}") from error

    def __len__(self) -> int:
        return len(self._pdf)

    def has_outline(self) -> bool:
        return next(iter(self._pdf.get_toc()), None) is not None

    def render(self, page: int, width: int) -> np.ndarray:
        """Render a page as an RGB array that is `width` pixels wide."""
        pdf_page = self._pdf[page - 1]
        try:
            bitmap = pdf_page.render(scale=width / pdf_page.get_width(), rev_byteorder=True)
            return bitmap.to_numpy()[:, :, :3].copy()
        finally:
            pdf_page.close()

    def close(self) -> None:
        self._pdf.close()


class Ocr:
    """Local OCR. The models ship with the rapidocr package."""

    def __init__(self) -> None:
        from rapidocr import RapidOCR

        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
        self._engine = RapidOCR(params={"Global.log_level": "error"})

    def recognize(self, image: np.ndarray) -> tuple[str, float]:
        """Read an image that holds a single piece of text."""
        padded = np.pad(image, ((4, 4), (4, 4), (0, 0)), constant_values=255)
        result = self._engine(
            padded[:, :, ::-1], use_det=False, use_cls=False, use_rec=True
        )
        if not result.txts:
            return "", 0.0
        return result.txts[0], float(result.scores[0])

    def read(self, image: np.ndarray) -> list[Line]:
        """Find and read every line of text in an image."""
        result = self._engine(
            image[:, :, ::-1], use_det=True, use_cls=False, use_rec=True
        )
        if result.boxes is None or not result.txts:
            return []
        return [
            Line(
                float(box[:, 0].min()),
                float(box[:, 1].min()),
                float(box[:, 0].max()),
                float(box[:, 1].max()),
                text,
            )
            for box, text in zip(result.boxes, result.txts)
        ]
