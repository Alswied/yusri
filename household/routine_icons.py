# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Safe user artwork for custom routines; bundled everyday artwork stays read-only."""

import io
import re
import unicodedata
import warnings

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # a PNG as sent; it is made smaller before it is kept
MAX_ICON_BYTES = 312 * 1024          # a picture as kept (the database also checks this)
MAX_ICON_SIDE = 312                  # longer side as kept, in pixels: bigger pictures are scaled down
MAX_SOURCE_PIXELS = 40_000_000       # refuse anything bigger before decoding it, so a crafted file can't fill the memory
MAX_ICON_STORAGE = 16 * 1024 * 1024
CLEANED_KEY = "routine_icons_cleaned"  # set once the saved pictures have had their plain background taken off

# Keep these labels in step with ROUTINE_PRESETS and routine_preset_* in both locales.
PRESET_LABELS = {
    "make bed": "bett machen", "brush teeth": "zähne putzen", "wash face": "gesicht waschen",
    "get dressed": "anziehen", "breakfast": "frühstück", "pack bag": "schultasche packen",
    "fill bottle": "flasche füllen", "go to school": "zur schule gehen", "hang coat": "mantel aufhängen",
    "snack": "snack", "homework": "hausaufgaben machen", "play outside": "draußen spielen",
    "feed pet": "haustier füttern", "tidy toys": "spielzeug wegräumen", "pajamas": "schlafanzug anziehen",
    "read": "lesen", "cleaning": "putzen", "shower": "duschen", "bedtime": "abendroutine",
    "tidy the home": "wohnung aufräumen", "do laundry": "wäsche waschen", "wash dishes": "geschirr spülen",
    "clean the bathroom": "bad putzen",
}
_PRESET_LABELS = {label.casefold() for pair in PRESET_LABELS.items() for label in pair}
# The French, Spanish and Arabic preset names, as in routine_preset_* (tests/test_routines.py keeps them in step).
MORE_LABELS = (
    "Préparer le sac", "Se brosser les dents", "Nettoyage", "Prendre une douche", "Heure du coucher", "Ranger les jouets", "Lire",
    "Faire le lit", "Devoirs", "Préparer les vêtements", "Ranger la chambre", "Ranger la maison", "Faire la lessive",
    "Faire la vaisselle", "Nettoyer la salle de bain", "Se laver le visage", "S'habiller", "Petit-déjeuner", "Remplir la gourde",
    "Aller à l'école", "Accrocher le manteau", "Collation", "Jouer dehors", "Nourrir l'animal", "Pyjama",
    "Preparar la mochila", "Lavar los dientes", "Limpieza", "Bañarse", "Hora de dormir", "Ordenar juguetes", "Leer", "Hacer la cama",
    "Deberes", "Preparar la ropa", "Ordenar habitación", "Ordenar la casa", "Hacer la colada", "Lavar los platos", "Limpiar el baño",
    "Lavarse la cara", "Vestirse", "Desayuno", "Llenar la botella", "Ir al colegio", "Colgar el abrigo", "Merienda", "Jugar fuera",
    "Dar de comer a la mascota", "Pijama",
    "تجهيز الحقيبة", "تنظيف الأسنان", "التنظيف", "استحمام", "وقت النوم", "ترتيب الألعاب", "قراءة", "ترتيب السرير", "القراءة",
    "الواجب المدرسي", "ارتداء الملابس", "ترتيب الغرفة", "ترتيب البيت", "غسل الملابس", "غسل الصحون", "تنظيف الحمام", "غسل الوجه",
    "الفطور", "تعبئة الزجاجة", "الذهاب إلى المدرسة", "تعليق المعطف", "وجبة خفيفة", "اللعب في الخارج", "إطعام الحيوان الأليف",
    "ارتداء البيجاما",
)  # not "Wake up": the English name has never been locked here, and the other languages follow it
_EVERYDAY_PATTERNS = tuple(re.compile(pattern) for pattern in (
    r"tidy home|home tid|wohnung.*aufram|zuhause.*aufr",
    r"laundry|wasch.*wasche|wasche.*wasch",
    r"wash dish|dishwash|geschirr.*spul|spul.*geschirr",
    r"clean bathroom|bathroom clean|bad.*putz|bad.*rein",
    r"bedtime|bettzeit|abendroutine|schlafenszeit|zu bett gehen",
    r"pajama|schlafanzug",
    r"make bed|bett machen|bett beziehen",
    r"clean|putz|reinig",
    r"zahn|tooth|brush",
    r"gesicht|face|wash face",
    r"anzieh|dress|kleidung|clothes",
    r"fruhstuck|breakfast",
    r"tasche|bag|schul",
    r"flasche|bottle",
    r"schule|school",
    r"mantel|coat|jacke",
    r"snack|zwischenmahlzeit",
    r"hausaufgabe|homework|lernen",
    r"draussen|outside|outdoor",
    r"haustier|pet|hund|katze",
    r"spiel|toy|aufraum|tidy",
    r"lesen|read|buch|story|geschichte",
))


def _fold(value: str) -> str:
    plain = "".join(char for char in unicodedata.normalize("NFD", value.casefold()) if unicodedata.category(char) != "Mn")
    plain = plain.replace("ـ", "").replace("’", "'")  # tatweel, and either apostrophe
    return re.sub(r"\s+", " ", plain.strip())


def is_everyday(name: str) -> bool:
    """Whether this routine uses one of the packaged, non-editable everyday icons."""
    return blocks_own_picture(name) or _fold(name) in {_fold(label) for label in MORE_LABELS}


def blocks_own_picture(name: str) -> bool:
    """The English and German names, which never could have a picture of their own. A French, Spanish or Arabic
    preset name could until 14 December 2026, so a picture saved under one is kept and restored."""
    normalized = _fold(name)
    if normalized.startswith("routine_preset_"):
        return True
    return normalized in {_fold(label) for label in _PRESET_LABELS} or any(pattern.search(normalized) for pattern in _EVERYDAY_PATTERNS)


def _encode(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


PLAIN_BACKGROUND = 232   # a corner this bright, or brighter, counts as a plain light background
BACKGROUND_SPREAD = 26   # how far a neighbouring pixel may differ from it and still be background


def drop_plain_background(image: Image.Image) -> Image.Image:
    """Make a plain light background see-through. Pictures drawn for a white page (the routine icons that came as
    PNGs) showed as a white tile on Yusri's coloured cards. Only the background is taken away: the search starts at
    the picture's edge and stops at the drawing, so white inside it, a bed sheet or a sink, stays (Hadi, 4 Dec 2026).

    A picture whose four corners are see-through is searched too (Hadi, 5 Dec 2026): several of the family's pictures
    carry a pale rounded tile sitting inside clear corners, which no corner can show. The search then walks in from the
    clear edge and takes the tile away as well, stopping at the drawing exactly as before."""
    width, height = image.size
    pixels = image.load()
    corners = [pixels[0, 0], pixels[width - 1, 0], pixels[0, height - 1], pixels[width - 1, height - 1]]
    opaque = [c for c in corners if c[3] > 200]
    if not opaque:
        base = (255, 255, 255)  # clear corners: anything pale reached from the edge is the tile behind the drawing
    elif len(opaque) == 4 and all(min(c[:3]) >= PLAIN_BACKGROUND for c in opaque):
        base = tuple(sum(c[channel] for c in opaque) // len(opaque) for channel in range(3))
    else:
        return image  # no plain light background to take away
    seen = bytearray(width * height)
    edge = [(x, y) for x in range(width) for y in (0, height - 1)] + [(x, y) for y in range(height) for x in (0, width - 1)]
    stack = []
    for x, y in edge:
        here = y * width + x
        if not seen[here]:
            seen[here] = 1
            stack.append((x, y))
    background = []
    while stack:
        x, y = stack.pop()
        red, green, blue, alpha = pixels[x, y]
        if alpha > 200 and max(abs(red - base[0]), abs(green - base[1]), abs(blue - base[2])) > BACKGROUND_SPREAD:
            continue  # the drawing starts here
        background.append((x, y))
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                there = ny * width + nx
                if not seen[there]:
                    seen[there] = 1
                    stack.append((nx, ny))
    for x, y in background:
        pixels[x, y] = (0, 0, 0, 0)
    return image


def without_background(raw: bytes) -> bytes | None:
    """One stored picture with its plain light background taken away, or None when nothing changed or it can't be
    read. Used for pictures already in the database, which `prepare` never saw (Hadi, 5 Dec 2026)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.width * source.height > MAX_SOURCE_PIXELS:
                    return None
                source.load()
                image = source.convert("RGBA")
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        return None
    before = image.tobytes()
    if drop_plain_background(image).tobytes() == before:
        return None  # nothing to take away: the picture is left exactly as it is
    clean = Image.new("RGBA", image.size)
    clean.paste(image)
    encoded = _encode(clean)
    if len(encoded) > MAX_ICON_BYTES:
        encoded = _encode(clean.quantize(256, method=Image.Quantize.FASTOCTREE))
    return encoded if len(encoded) <= MAX_ICON_BYTES else None


def clean_stored(conn) -> tuple[int, int]:
    """Take a plain light background off every routine picture already saved, once. Returns (looked at, cleaned).
    Pictures uploaded before 0.1.162 never went through `prepare`, so they kept the white tile they were drawn with;
    it only showed on a theme whose cards aren't near-white, which is why Hadi saw it in Sticker Club alone. A picture
    that needs nothing, or that can't be read, is left untouched (Hadi, 5 Dec 2026)."""
    rows = conn.execute("SELECT routine_id, image FROM routine_custom_icons").fetchall()
    cleaned = 0
    for row in rows:
        better = without_background(row["image"])
        if better is None:
            continue
        conn.execute("UPDATE routine_custom_icons SET image = ? WHERE routine_id = ?", (better, row["routine_id"]))
        cleaned += 1
    return len(rows), cleaned


def prepare(raw: bytes) -> bytes:
    """Accept only PNGs. A plain light background is made see-through, a picture bigger than 312 × 312 px is scaled
    down to fit, keeping its shape, and every picture is saved again without its source metadata. A busy picture
    that is still too heavy is saved with 256 colours, so it always fits."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "routine_icon_too_large")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format != "PNG" or source.width * source.height > MAX_SOURCE_PIXELS:
                    raise ValueError
                source.load()
                image = source.convert("RGBA")
        if max(image.size) > MAX_ICON_SIDE:
            image.thumbnail((MAX_ICON_SIDE, MAX_ICON_SIDE), Image.Resampling.LANCZOS)
        image = drop_plain_background(image)
        clean = Image.new("RGBA", image.size)
        clean.paste(image)
        encoded = _encode(clean)
        if len(encoded) > MAX_ICON_BYTES:
            encoded = _encode(clean.quantize(256, method=Image.Quantize.FASTOCTREE))
        if len(encoded) > MAX_ICON_BYTES:  # can't happen at 312 px with 256 colours; kept as a guard
            raise HTTPException(413, "routine_icon_too_large")
        return encoded
    except HTTPException:
        raise
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        raise HTTPException(422, "routine_icon_invalid") from None
