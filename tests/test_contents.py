import pytest

from newyorker_toc import TocError
from newyorker_toc.articles import article_title
from newyorker_toc.contents import Contents, Entry, Row, Section, build_contents, check_numbers, vote
from newyorker_toc.outline import build_bookmarks
from newyorker_toc.pages import Line


def row(text, number=None, author="", colored=False):
    return Row(0, 10, text, number, author, colored)


def test_black_section_after_fiction_is_not_a_subsection():
    contents = build_contents(
        [
            row("FICTION", colored=True),
            row("“Harbor Lights”", 8, "Sam Mockup"),
            row("PROFILES"),
            row("The Hatter", 12, "Kim Example"),
        ],
        page=3,
    )
    assert [(s.name, s.has_subsections) for s in contents.sections] == [
        ("Fiction", False),
        ("Profiles", False),
    ]


def test_unnumbered_line_with_author_is_reported():
    contents = build_contents(
        [row("PROFILES"), row("The Hatter", 12, "A B"), row("Lost Line", author="C D")], page=3
    )
    assert len(contents.entries()) == 1
    assert "Lost Line" in contents.warnings[0]


def test_numbers_must_not_go_down_outside_poems():
    entries = [Entry("One", 20), Entry("Two", 12)]
    with pytest.raises(TocError, match="misread"):
        check_numbers(Contents(3, [Section("Books", entries)]))
    check_numbers(Contents(3, [Section("Books", [entries[0]]), Section("Poems", [entries[1]])]))


def test_vote_prefers_the_majority_over_confidence():
    assert vote([("ixer", 0.99), ("fixer", 0.95), ("fixer", 0.96)])[0] == "fixer"
    assert vote([("a", 0.5), ("b", 0.9), ("c", 0.7)])[0] == "b"


def test_article_title_joins_lines_and_needs_the_byline():
    lines = [
        Line(700, 100, 900, 130, "BOOKS"),
        Line(500, 150, 1100, 210, "UNDER THE"),
        Line(500, 220, 1100, 280, "BIG CANOPY"),
        Line(600, 300, 1000, 330, "What umbrellas tell us."),
        Line(650, 350, 950, 380, "BY PAT DUMMY"),
    ]
    entry = Entry("Umbrellas.", 10, "Pat Dummy", "Books")
    assert article_title(lines, entry) == "Under the Big Canopy"
    assert article_title(lines[:-1], entry) is None


def test_final_period_is_dropped_only_from_titles():
    entry = Entry("“Snow Day.”", 10, "Pat Dummy", "Books", "Two views of winter.")
    group = build_bookmarks(Contents(3, [Section("The Critics", [entry], True)]), 2)[-1]
    assert group.children[0].title == "Books: “Snow Day” — Pat Dummy"
    assert group.children[0].children[0].title == "Two views of winter."
