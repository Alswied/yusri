# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The time of an appointment or a task as people write it: "at 10", "halb elf", "à 10h et demie", "a las tres", "الساعة العاشرة". The same rules
as the iPhone app's AskPlan.swift. "At 3" is 15:00: from one to six o'clock a home means the afternoon, unless it says morning or night or
writes 03:00. From seven to twelve the time is what was written (Hadi, 26 December 2026)."""

import re
import unicodedata

from .details import MONTHS, find_time

_NUMBERS = {w: i for words in (
    "one two three four five six seven eight nine ten eleven twelve", "eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf",
    "une deux trois quatre cinq six sept huit neuf dix onze", "una dos tres cuatro cinco seis siete ocho nueve diez once doce",
    "الواحدة الثانية الثالثة الرابعة الخامسة السادسة السابعة الثامنة التاسعة العاشرة") for i, w in enumerate(words.split(), 1)} | {"ein": 1, "الحادية عشرة": 11, "الثانية عشرة": 12}
_HALVES = {"demie", "media", "والنصف", "ونصف", "half"}
_MONTHS = "|".join(map(re.escape, sorted(MONTHS, key=len, reverse=True)))
# Not a time: "at 10 euros", "um 10 Prozent", "à 10 km", "at 10 Main Street", "before 5 March".
_NO_UNIT = (r"(?!\w|[.,:/]\d| ?(?:%|€|\$|£|km\b|kg\b|g\b|m\b|cm\b|euros?\b|cents?\b|dollars?\b|prozent\b|percent\b|pour cent\b|por ciento\b|years?\b|jahren?\b|ans\b|años\b|"
            r"days?\b|tagen?\b|jours?\b|días\b|weeks?\b|wochen?\b|minutes?\b|minuten\b|minutos\b|hours?\b|stunden?\b|persons?\b|people\b|personen\b|personnes\b|personas\b|"
            rf"guests?\b|gästen?\b|(?:\w+ )?(?:street|road|avenue|lane)\b|\.? ?(?:of |de )?(?:{_MONTHS})\b))")
_MIN = r"(?:[:.](?P<m>\d{2}))?"


def _made(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern})", re.I)


def _rules() -> list[tuple[re.Pattern, str]]:
    word = lambda words: r"(?P<h>\d{1,2}|" + words + ")"  # noqa: E731
    end = lambda hour: hour.replace("<h>", "<end>")  # noqa: E731
    en = word("one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve")
    de = word("eins?|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf")
    fr = word("une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze")
    es = word("una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce")
    ar = word("الحادية عشرة|الثانية عشرة|الواحدة|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة")
    return [(_made(p), kind) for p, kind in [
        # From and to: the beginning is the time.
        (r"(?:from |between )?" + en + _MIN + r" ?(?:to|until|till|and|-|–) ?(?P<end>\d{1,2})(?:[:.]\d{2})? ?(?P<ap>am|pm)\b", "plain"),
        (r"from " + en + _MIN + " (?:to|until|till) " + end(en) + r"(?:[:.]\d{2})?" + _NO_UNIT, "plain"),
        (r"(?:von |zwischen )?" + de + _MIN + r"(?: uhr)? ?(?:bis|und|-|–) ?" + end(de) + r"(?:[:.]\d{2})? ?uhr\b", "plain"),
        (r"von " + de + _MIN + " bis " + end(de) + r"(?:[:.]\d{2})?" + _NO_UNIT, "plain"),
        (r"(?:de |entre )" + fr + r" ?(?:heures?|h)?(?: ?(?P<m>\d{2}))? (?:à|et) " + end(fr) + r" ?(?:heures?|h)(?: ?\d{2})?(?!\w)", "plain"),
        (r"(?:de |desde las? |entre las? )(?:las? )?" + es + _MIN + r" (?:a|hasta|y) las? " + end(es) + r"(?:[:.]\d{2})?" + _NO_UNIT, "plain"),
        (r"من (?:الساعة )?" + ar + r"(?:[:.](?P<m>\d{2}))? (?:إلى|حتى) (?:الساعة )?" + end(ar) + r"(?!\w)", "plain"),
        (r"(?:at |around |about )?(?:a )?(?P<part>quarter|half) past " + en + _NO_UNIT, "plain"),
        (r"(?:at |around |about )?(?:a )?(?P<part>quarter) to " + en + _NO_UNIT, "before"),
        (r"(?:at |from |around )?(?P<h>\d{1,2})" + _MIN + r" ?(?P<ap>am|pm)\b", "plain"),
        (r"(?:at|from|around|by|before|until) (?:about )?" + en + _MIN + r"(?: o['’]?clock)?" + _NO_UNIT, "plain"),
        (en + r" o['’]?clock\b", "plain"),
        (r"(?:um |gegen |ab )?(?P<part>viertel) nach " + de + _NO_UNIT, "plain"),
        (r"(?:um |gegen |ab )?(?P<part>viertel) vor " + de + _NO_UNIT, "before"),
        (r"(?:um |gegen |ab )?halb " + de + _NO_UNIT, "half"),
        (r"(?:(?:um|gegen|ab|von|bis|vor) )?" + de + r"(?:[:.](?P<m>\d{2}))? ?uhr\b(?! \d)", "plain"),
        (r"(?:(?:um|gegen|ab|von) )?" + de + r" uhr (?P<m>\d{2})\b", "plain"),
        (r"(?:um|gegen) " + de + _MIN + _NO_UNIT, "plain"),
        (r"(?:(?:à|vers|dès) )?" + fr + r" ?(?:heures?|h)(?: ?(?P<m>\d{2}))?(?: et (?:quart|(?P<part>demie)))?(?!\w| moins)", "plain"),
        (r"(?:(?:à|vers|dès) )?" + fr + r" ?(?:heures?|h) moins le (?P<part>quart)\b", "before"),
        (r"(?:a |sobre |desde )las? " + es + _MIN + r" menos (?P<part>cuarto)\b", "before"),
        (r"(?:a |sobre |desde )las? " + es + _MIN + r"(?: y (?P<part>media|cuarto))?(?: horas)?" + _NO_UNIT, "plain"),
        (r"(?:في |عند )?الساعة " + ar + r"(?:[:.](?P<m>\d{2}))? (?P<part>إلا ربعا?)(?!\w)", "before"),
        (r"(?:في |عند )?الساعة " + ar + r"(?:[:.](?P<m>\d{2}))?(?: (?P<part>والنصف|ونصف|والربع|وربع))?(?!\w)", "plain"),
        (r"(?:(?:at|um|à|a las?|from|von) )?(?P<h>\d{1,2}):(?P<m>\d{2})(?!\d)", "plain")]]


RULES = _rules()
LATE = _made(r"(?:in the (?:afternoon|evening)|(?:this |tomorrow )?(?:afternoon|evening)|tonight|(?:am |heute |morgen )?(?:nachmittags?|abends?)|(?:de |du )?(?:l['’]après-midi|soir)|ce soir|de la (?:tarde|noche)|por la (?:tarde|noche)|esta (?:tarde|noche)|مساءا?|مساء|بعد الظهر|عصرا)(?!\w)")
# Said to be the morning or the night. "Morgen" and "mañana" alone are tomorrow.
EARLY = _made(r"(?:in the (?:early )?morning|(?:this|tomorrow|\w+day) morning|early|\d ?a\.m\.|frühmorgens|morgens|(?:in der |morgen |heute )?früh|(?:am|heute|gestern|\w+tag) ?(?:morgen|vormittag)|vormittags?|du matin|ce matin|\w+ matin|tôt|de la (?:mañana|madrugada)|(?:por|esta) la mañana|esta mañana|temprano|madrugada|صباحا?|الصباح|الصبح|فجرا?|الفجر|باكرا|مبكرا|بكير)(?!\w)")
NIGHT = _made(r"(?:at night|in the night|nachts|in der nacht|(?:de |dans |pendant )?la nuit|de noche|(?:de|por|en) la noche|ليلا|(?:في |ب)?الليل)(?!\w)")
NOON = _made(r"(?:at noon|zu mittag|um mittag|à midi|a mediodía|al mediodía|عند الظهر|ظهرا)(?!\w)")
MIDNIGHT = _made(r"(?:at midnight|um mitternacht|à minuit|a medianoche|عند منتصف الليل)(?!\w)")
_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def plan_time(text: str) -> str | None:
    """As HH:MM, or None when no time is written."""
    said = unicodedata.normalize("NFC", text).translate(_WESTERN)
    late, night, early = LATE.search(said), NIGHT.search(said), EARLY.search(said)
    for pattern, kind in RULES:
        for one in pattern.finditer(said):
            part = {k: v.lower() for k, v in one.groupdict().items() if v}
            number = lambda w: int(w) if w.isdigit() else _NUMBERS.get(w)  # noqa: E731
            hour, minute, ap = number(part["h"]), int(part.get("m", 0)), part.get("ap")
            if hour is None or hour > 24 or minute > 59:
                continue
            after = (30 if part["part"] in _HALVES else 15) if "part" in part else 0
            if kind == "plain":
                minute += after
            else:  # a quarter to ten, halb elf
                hour, minute = hour - 1, 30 if kind == "half" else 60 - max(after, 15)
            turns = "end" in part and (number(part["end"]) or 24) < hour  # "from 11 to 1 pm" begins in the morning
            if ap is None and night:  # at night three is 03:00, and ten is 22:00
                hour = hour + 12 if 6 <= hour <= 11 else 0 if hour == 12 else hour
            else:
                if (ap == "pm" and not turns or ap is None and late) and 1 <= hour <= 11:
                    hour += 12
                if ap == "am" and hour == 12:
                    hour = 0
                if ap is None and not late and not early and not part["h"].startswith("0"):
                    if hour == 0 and kind != "plain":  # a quarter to one
                        hour = 12
                    elif 1 <= hour <= 6:
                        hour += 12
            return f"{hour % 24:02d}:{minute:02d}"
    if NOON.search(said):
        return "12:00"
    if MIDNIGHT.search(said):
        return "00:00"
    found = find_time(said)
    return found if found and int(found[:2]) < 24 else None  # "um 25 Uhr" is no time
