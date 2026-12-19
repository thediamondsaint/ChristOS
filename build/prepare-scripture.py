"""Convert the vendored eBible verse-per-line edition to offline reader data."""

import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

VERSE = re.compile(r"([A-Z0-9]{3}) (\d+):(\d+) (.*)")
BOOKS = """GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB
PSA PRO ECC SOL ISA JER LAM EZE DAN HOS JOE AMO OBA JON MIC NAH HAB ZEP HAG ZEC
MAL MAT MAR LUK JOH ACT ROM 1CO 2CO GAL EPH PHI COL 1TH 2TH 1TI 2TI TIT PHM HEB
JAM 1PE 2PE 1JO 2JO 3JO JUD REV""".split()

DAILY_PASSAGES = [
    ("GEN", 1, 1, "Genesis"),
    ("DEU", 6, 5, "Deuteronomy"),
    ("JOS", 1, 9, "Joshua"),
    ("PSA", 23, 1, "Psalm"),
    ("PSA", 27, 1, "Psalm"),
    ("PSA", 46, 10, "Psalm"),
    ("PSA", 51, 10, "Psalm"),
    ("PSA", 119, 105, "Psalm"),
    ("PRO", 3, 5, "Proverbs"),
    ("PRO", 4, 23, "Proverbs"),
    ("ISA", 40, 31, "Isaiah"),
    ("ISA", 41, 10, "Isaiah"),
    ("MIC", 6, 8, "Micah"),
    ("MAT", 5, 16, "Matthew"),
    ("MAT", 6, 33, "Matthew"),
    ("MAT", 11, 28, "Matthew"),
    ("JOH", 3, 16, "John"),
    ("JOH", 8, 12, "John"),
    ("JOH", 14, 6, "John"),
    ("ROM", 8, 28, "Romans"),
    ("ROM", 12, 2, "Romans"),
    ("1CO", 16, 14, "1 Corinthians"),
    ("GAL", 5, 22, "Galatians"),
    ("EPH", 6, 10, "Ephesians"),
    ("PHI", 4, 13, "Philippians"),
    ("COL", 3, 23, "Colossians"),
    ("2TI", 1, 7, "2 Timothy"),
    ("HEB", 11, 1, "Hebrews"),
    ("JAM", 1, 5, "James"),
    ("1PE", 5, 7, "1 Peter"),
    ("1JO", 4, 19, "1 John"),
]


def prepare(archive_path, output_path, daily_path):
    books = {}
    with ZipFile(archive_path) as archive:
        for line in archive.read("engwebp_vpl.txt").decode("utf-8-sig").splitlines():
            if not line.strip():
                continue
            match = VERSE.fullmatch(line)
            if not match:
                raise ValueError(f"Invalid verse record: {line!r}")
            book, chapter, verse, passage = match.groups()
            books.setdefault(book, {}).setdefault(chapter, []).append([int(verse), passage])

    if set(books) != set(BOOKS) or sum(map(len, books.values())) != 1189:
        raise ValueError("Expected 66 Protestant books and 1,189 chapters")

    payload = json.dumps({book: books[book] for book in BOOKS}, ensure_ascii=False)
    Path(output_path).write_text(f"const scripture = {payload};\n", encoding="utf-8")
    daily = [
        f"{name} {chapter}:{verse}\t{dict(books[code][str(chapter)])[verse]}\n"
        for code, chapter, verse, name in DAILY_PASSAGES
    ]
    Path(daily_path).write_text("".join(daily), encoding="utf-8")


if __name__ == "__main__":
    prepare(*sys.argv[1:])
