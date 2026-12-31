"""End-to-end runs, with real OCR, on a fictional issue."""

import pypdfium2 as pdfium
from conftest import draw_issue
from pypdf import PdfReader

from newyorker_toc.cli import main

EXPECTED = [
    (0, "Cover: “Snow Day” — Max Proxy", 1),
    (0, "Contents", 3),
    (0, "Goings On", 4),
    (0, "The Talk of the Town", 5),
    (1, "Ann Sample on paper boats; a quiet lighthouse; the last typewriter.", 5),
    (0, "Annals of Gardening: The Patient Fern — Robin Placeholder", 6),
    (1, "A greenhouse at the edge of town.", 6),
    (0, "Comic Strips", 8),
    (1, "Moon Dogs — Kim Example", 8),
    (1, "Tall Hats — Lee Specimen", 9),
    (0, "Fiction: “Harbor Lights” — Sam Mockup", 10),
    (0, "The Critics", 12),
    (1, "Books: Under the Canopy — Pat Dummy", 12),
    (2, "A new history of umbrellas.", 12),
    (1, "Books: Briefly Noted", 13),
    (1, "The Theatre: Puppets on a grand scale — Alex Stand", 14),
    (0, "Poems", 7),
    (1, "“Rain Song” — Jo Filler", 7),
]


def test_full_run(issue, capsys):
    original = issue.read_bytes()
    assert main([str(issue)]) == 0
    output = issue.with_name("Fictional Issue (TOC).pdf")
    assert capsys.readouterr().out.strip() == str(output)

    pdf = pdfium.PdfDocument(output)
    toc = [(b.level, b.get_title(), b.get_dest().get_index() + 1) for b in pdf.get_toc()]
    pdf.close()
    assert toc == EXPECTED

    links = PdfReader(output).pages[2]["/Annots"]
    assert len(links) == 11  # Ten numbered entries and the cover.
    assert issue.read_bytes() == original
    assert output.read_bytes().startswith(original)

    # It neither overwrites silently nor adds bookmarks twice.
    assert main([str(issue)]) == 1
    assert "--force" in capsys.readouterr().err
    assert main([str(output)]) == 1
    assert "already has bookmarks" in capsys.readouterr().err


def test_shifted_pages_stop_the_run(tmp_path, capsys):
    path = draw_issue(tmp_path / "shifted.pdf", shifted_from=12)
    assert main([str(path)]) == 1
    assert "Error" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [path]


def test_missing_contents_page(tmp_path, capsys):
    path = draw_issue(tmp_path / "none.pdf", contents=False)
    assert main([str(path), "--dry-run"]) == 1
    assert "--index-page" in capsys.readouterr().err


def test_missing_file(tmp_path, capsys):
    assert main([str(tmp_path / "absent.pdf")]) == 1
    assert "file not found" in capsys.readouterr().err
