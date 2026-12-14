# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Made-up plans for testing Import a plan (F3) without anyone's real papers.

    .venv/bin/python proof/synth_plans.py [--out proof/imports-synth] [--seed 1]

It writes four documents of the kind families bring - a KITA year, a school holiday list, a club training plan and a
parents' letter - as PDFs with text, plus one of them again as a photo (a PNG of the same page), and beside each the
`<file>.answers.json` that `bench_imports.py` scores against. Everything comes from the seed, so the set is rebuilt
exactly instead of committed.

**Read this before trusting a number it produces.** These plans are written by us, in the date formats
`household/plans.py` was built for, so a benchmark on them measures the parser against our own writing - it cannot say
how well Yusri reads the layouts a real school or club prints. `tests/test_plans.py` already covers the same ground as
unit tests. Its one honest use is as a floor: if the reader cannot manage made-up plans, it certainly cannot manage
real ones, and a prompt change that breaks the floor is caught before anyone's own papers are needed.
"""

import argparse
import io
import json
import pathlib
import random
from datetime import date, timedelta

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).parent / "imports-synth"
TODAY = date(2026, 9, 1)  # the documents are written as if the school year is starting
MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")
WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

# Made-up names only (the house rules: no real school, club or family name anywhere in the repository).
KITA = ["Elternabend", "Laternenfest", "Fotograf im Haus", "Sommerfest", "Pädagogischer Tag", "Zahnarzt-Besuch"]
SCHOOL = ["Herbstferien", "Weihnachtsferien", "Winterferien", "Osterferien", "Pfingstferien"]
CLUB = ["Training Bambini", "Hallenturnier", "Punktspiel Auswärts", "Punktspiel Heim", "Vereinsversammlung"]


def day(d: date, how: str) -> str:
    """One date in one of the printed shapes plans.py must find."""
    if how == "dotted":
        return f"{d.day:02d}.{d.month:02d}.{d.year}"
    if how == "short":
        return f"{d.day:02d}.{d.month:02d}."
    if how == "weekday":
        return f"{WEEKDAYS[d.weekday()]} {d.day:02d}.{d.month:02d}.{d.year}"
    if how == "worded":
        return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"
    raise ValueError(how)


def span(a: date, b: date) -> str:
    return f"{a.day:02d}.{a.month:02d}. - {b.day:02d}.{b.month:02d}.{b.year}"


def kita_year(rng: random.Random) -> tuple[list[str], list[dict]]:
    lines, rows = ["Kita Sonnenblume - Termine im Jahr 2026/2027", "", "Bitte tragen Sie die Termine in Ihren Kalender ein.", ""], []
    when = date(2026, 9, 15)
    for n, title in enumerate(KITA):
        when += timedelta(days=rng.randint(18, 40))
        how = ("weekday", "dotted", "worded")[n % 3]
        time = f"  {rng.choice(('16:00', '19:00', '15:30'))} Uhr" if n % 2 == 0 else ""
        lines.append(f"{title}: {day(when, how)}{time}")
        rows.append({"title": title, "starts_on": when.isoformat(), "ends_on": None,
                     "kind": "closed" if "Pädagogischer" in title else "appointment" if "Zahnarzt" in title else "event"})
    lines += ["", "Die Kita bleibt am Pädagogischen Tag geschlossen."]
    return lines, rows


def holidays(rng: random.Random) -> tuple[list[str], list[dict]]:
    lines, rows = ["Grundschule Am Hügelweg", "Ferien und freie Tage im Schuljahr 2026/2027", ""], []
    starts = [date(2026, 10, 12), date(2026, 12, 23), date(2027, 2, 15), date(2027, 3, 29), date(2027, 5, 17)]
    for title, start in zip(SCHOOL, starts):
        end = start + timedelta(days=rng.choice((4, 11, 13)))
        lines.append(f"{title}  {span(start, end)}")
        rows.append({"title": title, "starts_on": start.isoformat(), "ends_on": end.isoformat(), "kind": "closed"})
    free = date(2027, 1, 29)
    lines += ["", f"Beweglicher Ferientag: {day(free, 'weekday')}", "Unterrichtsschluss an diesen Tagen: 11:30 Uhr"]
    rows.append({"title": "Beweglicher Ferientag", "starts_on": free.isoformat(), "ends_on": None, "kind": "closed"})
    return lines, rows


def club_plan(rng: random.Random) -> tuple[list[str], list[dict]]:
    lines, rows = ["TSV Lindenbach - Spielplan Herbstrunde", "", "Alle Spiele beginnen 10:00 Uhr, Treffen 45 Minuten vorher.", ""], []
    when = date(2026, 9, 5)
    for n, title in enumerate(CLUB):
        when += timedelta(days=rng.randint(7, 21))
        lines.append(f"{day(when, 'weekday')}   {title}")
        rows.append({"title": title, "starts_on": when.isoformat(), "ends_on": None,
                     "kind": "event" if "Training" not in title else "event"})
    camp_from = date(2026, 10, 19)
    camp_to = camp_from + timedelta(days=4)
    lines += ["", f"Herbstcamp: {span(camp_from, camp_to)}, jeweils 09:00 - 15:00 Uhr"]
    rows.append({"title": "Herbstcamp", "starts_on": camp_from.isoformat(), "ends_on": camp_to.isoformat(), "kind": "event"})
    return lines, rows


def letter(rng: random.Random) -> tuple[list[str], list[dict]]:
    meeting = date(2026, 11, 10)
    bring = date(2026, 11, 24)
    deadline = date(2026, 11, 30)
    lines = ["Grundschule Am Hügelweg", "", "Liebe Eltern,",
             f"am {day(meeting, 'worded')} findet um 18:00 Uhr der Elternsprechtag statt.",
             f"Bitte geben Sie Ihrem Kind bis {day(bring, 'dotted')} Turnschuhe mit.",
             f"Die Anmeldung für die Projektwoche ist bis zum {day(deadline, 'dotted')} abzugeben.", "",
             "Mit freundlichen Grüßen", "Die Schulleitung"]
    rows = [{"title": "Elternsprechtag", "starts_on": meeting.isoformat(), "ends_on": None, "kind": "appointment"},
            {"title": "Turnschuhe mitgeben", "starts_on": bring.isoformat(), "ends_on": None, "kind": "bring"},
            {"title": "Anmeldung Projektwoche abgeben", "starts_on": deadline.isoformat(), "ends_on": None, "kind": "deadline"}]
    return lines, rows


def pdf_bytes(lines: list[str]) -> bytes:
    """One A4 page of text as a small PDF, written by hand so no new dependency is needed."""
    def esc(s: str) -> str:
        return s.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    body = "BT /F1 11 Tf 56 780 Td 15 TL\n" + "".join(f"({esc(line)}) Tj T*\n" for line in lines) + "ET"
    stream = body.encode("cp1252", "replace")  # the font's own encoding, so umlauts come out as the reader sees them
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for n, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return bytes(out)


def photo_bytes(lines: list[str]) -> bytes:
    """The same page as a photo: a picture of paper, so the reader takes its AI-only path."""
    image = Image.new("RGB", (1240, 1754), (250, 249, 245))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    y = 110
    for line in lines:
        draw.text((100, y), line, fill=(30, 30, 35), font=font)
        y += 38
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


DOCS = (("kita-jahr", kita_year, "tuned", "pdf"), ("schulferien", holidays, "tuned", "pdf"),
        ("vereinsplan", club_plan, "held", "pdf"), ("elternbrief", letter, "held", "pdf"),
        ("elternbrief-foto", letter, "held", "png"))


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--out", default=str(OUT))
    args.add_argument("--seed", type=int, default=1)
    a = args.parse_args()
    folder = pathlib.Path(a.out)
    folder.mkdir(parents=True, exist_ok=True)
    for name, build, part, kind in DOCS:
        lines, rows = build(random.Random(a.seed))
        data = pdf_bytes(lines) if kind == "pdf" else photo_bytes(lines)
        (folder / f"{name}.{kind}").write_bytes(data)
        (folder / f"{name}.{kind}.answers.json").write_text(json.dumps(
            {"part": part, "today": TODAY.isoformat(), "made_up": True, "rows": rows}, indent=1, ensure_ascii=False))
        print(f"{name}.{kind}: {len(rows)} rows, {len(data) // 1024} KB")
    print(f"\n{folder} — made-up plans only. See the warning at the top of this file before quoting a score.")


if __name__ == "__main__":
    main()
