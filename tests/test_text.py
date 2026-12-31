import pytest

from newyorker_toc.text import clean, parse_number, similar, title_case


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('"Harbor Lights”', "“Harbor Lights”"),
        ('“"Hello, There!"', "“Hello, There!”"),
        ('"One," "Two."', "“One,” “Two.”"),
        ("“If 'Red Sky' Were Blue”", "“If ‘Red Sky’ Were Blue”"),
        ("Robin's  new shop", "Robin’s new shop"),
        ("\"'Tall' Hats\"", "“‘Tall’ Hats”"),
    ],
)
def test_clean(raw, expected):
    assert clean(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("A REPORTER AT LARGE", "A Reporter at Large"),
        ("U.S. JOURNAL", "U.S. Journal"),
        ("ON AND OFF THE MENU", "On and Off the Menu"),
        ("THE TWENTY-FIRST ROOM", "The Twenty-First Room"),
        ("DON’T LOOK", "Don’t Look"),
        ("“THE SEA”: A STORY", "“The Sea”: A Story"),
        ("ROCKY II AND THE A.I. BOOM", "Rocky II and the A.I. Boom"),
        ("WHAT WE LIVE FOR", "What We Live For"),
        ("ÉTUDES", "Études"),
    ],
)
def test_title_case(raw, expected):
    assert title_case(raw) == expected


def test_parse_number():
    assert parse_number("6O") == 60
    assert parse_number("l4") == 14
    assert parse_number("GO") is None
    assert parse_number("1234") is None


def test_similar():
    assert similar("BY ZOË SAMPLE", "By Zoe Sample")
    assert not similar("BY PAT DUMMY", "By Someone Else")
    assert not similar("", "")
