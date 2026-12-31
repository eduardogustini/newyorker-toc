"""Draws a small fictional issue; no real magazine content is used."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 2400, 3406
TITLE_X = 1018
RED, BLACK = (227, 27, 35), (30, 30, 30)
CONTENTS_PAGE = 3
OFFSET = 2
PAGES = 16

# (author, number, text, colour, extra space above)
CONTENTS = [
    ("", "2", "GOINGS ON", RED, 0),
    ("", "3", "THE TALK OF THE TOWN", RED, 0),
    ("", "", "Ann Sample on paper boats; a quiet", BLACK, 0),
    ("", "", "lighthouse; the last typewriter.", BLACK, 0),
    ("", "", "ANNALS OF GARDENING", BLACK, 30),
    ("Robin Placeholder", "4", "The Patient Fern", BLACK, 0),
    ("", "", "A greenhouse at the edge of town.", BLACK, 0),
    ("", "", "COMIC STRIPS", BLACK, 30),
    ("Kim Example", "6", "Moon Dogs", BLACK, 0),
    ("Lee Specimen", "7", "Tall Hats", BLACK, 0),
    ("", "", "FICTION", RED, 30),
    ("Sam Mockup", "8", "“Harbor Lights”", BLACK, 0),
    ("", "", "THE CRITICS", RED, 30),
    ("", "", "BOOKS", BLACK, 0),
    ("Pat Dummy", "10", "A new history of umbrellas.", BLACK, 0),
    ("", "11", "Briefly Noted", BLACK, 0),
    ("", "", "THE THEATRE", BLACK, 30),
    ("Alex Stand", "12", "Puppets on a grand scale.", BLACK, 0),
    ("", "", "POEMS", RED, 30),
    ("Jo Filler", "5", "“Rain Song”", BLACK, 0),
    ("", "", "COVER", RED, 30),
    ("Max Proxy", "", "“Snow Day”", BLACK, 0),
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size)


def _blank() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, HEIGHT), "white")
    return image, ImageDraw.Draw(image)


def _contents_page() -> Image.Image:
    image, draw = _blank()
    draw.text((WIDTH / 2, 260), "THE NEW YORKER", BLACK, _font(90), anchor="ms")
    draw.text((WIDTH / 2, 400), "JUNE 31, 2099", BLACK, _font(38), anchor="ms")
    y = 600
    for author, number, text, color, space in CONTENTS:
        y += 58 + space
        if author:
            draw.text((TITLE_X - 118, y), author, BLACK, _font(38), anchor="rs")
        if number:
            draw.text((TITLE_X - 30, y), number, BLACK, _font(34), anchor="rs")
        draw.text((TITLE_X, y), text, color, _font(38), anchor="ls")
    draw.line((150, y + 110, WIDTH - 150, y + 110), BLACK, 5)
    draw.text((WIDTH / 2, y + 180), "DRAWINGS Nobody at All", BLACK, _font(38), anchor="ms")
    return image


def _page(page: int, footer_shift: int) -> Image.Image:
    image, draw = _blank()
    number = page - OFFSET
    articles = {
        10: ("BOOKS", "UNDER THE CANOPY", "What umbrellas tell us.", "BY PAT DUMMY"),
        # The byline differs from the contents page, so the title is not certain.
        12: ("THE THEATRE", "STRINGS ATTACHED", "Puppets, enlarged.", "BY SOMEONE ELSE"),
    }
    for i, text in enumerate(articles.get(number, ())):
        size = 90 if i == 1 else 40
        draw.text((WIDTH / 2, 300 + 130 * i), text, BLACK, _font(size), anchor="ms")
    for i in range(12):
        draw.text((200, 1000 + 60 * i), "Plain filler text for a made-up page.", BLACK, _font(38))
    if number > 0 and number != 6:  # Page 6 has no printed number, as real ones may not.
        shown, y = str(number + footer_shift), HEIGHT * 0.94
        title = "THE NEW YORKER, JUNE 31, 2099"
        if number % 2:
            draw.text((WIDTH - 150, y), shown, BLACK, _font(28), anchor="rs")
            draw.text((WIDTH - 230, y), title, BLACK, _font(26), anchor="rs")
        else:
            draw.text((150, y), shown, BLACK, _font(28), anchor="ls")
            draw.text((230, y), title, BLACK, _font(26), anchor="ls")
    return image


def draw_issue(path: Path, shifted_from: int = PAGES + 1, contents: bool = True) -> Path:
    pages = [
        _contents_page()
        if contents and page == CONTENTS_PAGE
        else _page(page, 1 if page >= shifted_from else 0)
        for page in range(1, PAGES + 1)
    ]
    pages[0].save(path, save_all=True, append_images=pages[1:], resolution=412)
    return path


@pytest.fixture(scope="session")
def issue(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return draw_issue(tmp_path_factory.mktemp("issue") / "Fictional Issue.pdf")
