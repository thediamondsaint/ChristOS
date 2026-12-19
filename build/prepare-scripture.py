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


def prepare(archive_path, output_path):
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


if __name__ == "__main__":
    prepare(*sys.argv[1:])
