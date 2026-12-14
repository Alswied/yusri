# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What each preparing step (ML5) actually does to a receipt photo, with no model and no AI call.

    .venv/bin/python proof/bench_prep.py LABEL [--set real|synth] [--count 20]

`bench_receipts.py --configs prep_crop,...` says whether a step helps the reading. This says whether the step changed
the picture at all, so a config that scored the same as the shipped one can be told apart from a step that quietly did
nothing: per photo and per step, whether the picture changed, how much of it was cut away, the tilt it found, and the
number of strips. Pillow only, in memory; no picture is written anywhere.

Results go to proof/results/prep-LABEL.private.json (the real set names the family's own photos) and the summary is
printed for the proof test.
"""

import argparse
import io
import json
import pathlib
import sys

from PIL import Image, ImageOps

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from household import prep, synth  # noqa: E402

FOLDER = pathlib.Path(__file__).parent / "receipts"
OUT = pathlib.Path(__file__).parent / "results"


def photos(which: str, count: int) -> list[tuple[str, bytes]]:
    if which == "synth":
        return [(f"made-up-{seed}", synth.receipt(seed)[0]) for seed in range(1, count + 1)]
    out = []
    for path in sorted(p for p in FOLDER.glob("*") if p.suffix.casefold() not in (".json", ".pdf")):
        if path.with_suffix(".json").exists():
            out.append((path.stem, path.read_bytes()))
    return out


def one(data: bytes) -> dict:
    """Each step on its own, measured against the photo as the reader would send it without any step."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    plain = image.tobytes()
    cropped = prep.crop(image)
    angle = prep.skew_angle(image)
    turned = prep.deskew(image)
    stretched = prep.contrast(image)
    pieces = prep.strips(image)
    area = image.width * image.height
    return {"size": list(image.size),
            "crop": {"changed": cropped.size != image.size, "kept_share": round(cropped.width * cropped.height / area, 3)},
            "deskew": {"changed": turned.tobytes() != plain, "angle": round(angle, 2)},
            "contrast": {"changed": stretched.tobytes() != plain},
            "strips": {"changed": len(pieces) > 1, "pieces": len(pieces), "tall_share": round(image.height / image.width, 2)}}


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("label")
    args.add_argument("--set", dest="which", choices=("real", "synth"), default="real")
    args.add_argument("--count", type=int, default=20)
    a = args.parse_args()
    results = {}
    for name, data in photos(a.which, a.count):
        results[name] = one(data)
        r = results[name]
        print(f"{name}: crop {'cut to ' + str(int(r['crop']['kept_share'] * 100)) + '%' if r['crop']['changed'] else 'unchanged'}, "
              f"deskew {r['deskew']['angle']}° {'turned' if r['deskew']['changed'] else 'unchanged'}, "
              f"contrast {'stretched' if r['contrast']['changed'] else 'unchanged'}, strips {r['strips']['pieces']}")
    print(f"\n{len(results)} photos in the {a.which} set")
    for step in prep.STEPS:
        changed = [n for n, r in results.items() if r[step]["changed"]]
        print(f"  {step}: changed {len(changed)} of {len(results)} photos")
    OUT.mkdir(exist_ok=True)
    (OUT / f"prep-{a.label}.private.json").write_text(json.dumps({"set": a.which, "photos": results}, indent=1))


if __name__ == "__main__":
    main()
