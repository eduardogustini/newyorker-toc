# newyorker-toc

Adds a navigable table of contents to image-only (facsimile) PDFs of *The New Yorker*.

The script finds the printed contents page, reads it with local OCR and writes a
copy of the PDF with standard bookmarks, so the table of contents works in any PDF
reader that shows bookmarks. It is rule-based: no language model, no API key, and
nothing is sent over the network.

```
The Talk of the Town
    Ann Sample on paper boats; a quiet lighthouse; the last typewriter.
Annals of Gardening: The Patient Fern — Robin Placeholder
    A greenhouse at the edge of town.
The Critics
    Books: Under the Canopy — Pat Dummy
        A new history of umbrellas.
Poems
    “Rain Song” — Jo Filler
```

The lines on the printed contents page also become links to their articles.

## Install

You need Python 3.11 or newer.

With [pipx](https://pipx.pypa.io/):

```
pipx install git+https://github.com/eduardogustini/newyorker-toc
```

Or with pip, inside a virtual environment:

```
pip install git+https://github.com/eduardogustini/newyorker-toc
```

## Use

```
newyorker-toc "My Issue.pdf"
```

This creates `My Issue (TOC).pdf` in the same folder. The original file is never
modified.

| Option | What it does |
| --- | --- |
| `-o FILE`, `--output FILE` | Choose the name and place of the copy |
| `--dry-run` | Print the table of contents and write nothing |
| `--index-page N` | Give the PDF page of the printed contents if it is not found |
| `--offset N` | Give the PDF page minus the printed page number |
| `--force` | Overwrite the output file if it exists |

An issue takes about a minute, depending on the computer.

## How it works

1. Starting at page 2 (page 1 is the cover), look for the contents page by its
   usual headings, such as *Goings On*, *Fiction* and *The Critics*.
2. Split that page into rows and columns by its blank space, and read each author,
   page number and title separately, at three sizes. The majority reading wins.
3. Classify each row as a section, an entry or a description.
4. Read the page numbers printed in the footers to match them to PDF pages.
5. For *The Critics*, where the contents page prints only descriptions, read the
   article titles from the article pages. A title is used only if the section and
   the author match; otherwise the description stays as the title.
6. Append the bookmarks and links to a copy, then reopen it and check them.

If the page numbers cannot be trusted, the script says why and writes nothing.
Smaller doubts are printed as warnings.

## Limits

- The rules were developed with three issues, from December 2026 and January 2027.
  Issues with a different contents page may need changes.
- Each PDF page must hold one magazine page, and the PDF must not have bookmarks yet.
- OCR may still misread a letter now and then.

## Development

```
pip install -e ".[dev]"
pytest
```

The tests draw a fictional issue. Please do not add PDFs, page images or text from
the magazine to this repository.

## License

[PolyForm Noncommercial 1.0.0](LICENSE): you may use, change and share this
software for any noncommercial purpose. Commercial use is not allowed.

This is an independent project, not affiliated with or endorsed by *The New Yorker*
or Condé Nast. It does not include or provide any magazine content; use it with your
own copies.
