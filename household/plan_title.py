# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The title of an appointment or a task is made of the person's own words. The real model wrote "Dental Appointment for Mia on Friday at 10 AM" for
"Zahnarzt für Mia am Freitag um 10" and "Aspirin Reminder Report" for "Don't forget the aspirin" (1 January 2027, the proof test)."""

import re
import unicodedata
from datetime import date

from .details import MONTH, WEEKDAYS, find_date
from .plan_time import EARLY, LATE, MIDNIGHT, NIGHT, NOON, RULES, plan_time

# Words that carry nothing by themselves: a title of these alone is none.
_SMALL = set("""a an the my our your his her their its to of for with at on in by from and or is are be it this that i we you me us am pm have has do please
der die das den dem des ein eine einen einem einer mein meine meinen meiner unser unsere unseren dein deine sein seine ihr ihre zu zum zur von vom für mit am an im in um auf bei und oder ist sind es ich wir du mir uns uhr bitte
le la les un une des du de d l au aux à a en et ou mon ma mes notre nos ton ta son sa ses pour avec chez par est sont je nous tu me que qu h heures heure
el los las uno una unos unas del al y o mi mis nuestro nuestra tu su sus para con por es son yo nosotros me nos que horas hora
في من على إلى الى مع و أو عند يوم الساعة أن ان هذا هذه لي لنا""".split())
# The model's own words for the kind of entry. "Remind me" in the sentence is no "reminder".
_KIND = re.compile(r"(?:reminders?|erinnerung(?:en)?|rappels?|recordatorios?|تذكير)$")
_ASK_ME = (r"(?:(?:can|could|will|would) you (?:please )?remind (?:me|us)|(?:please )?remind (?:me|us)|(?:kannst|könntest) du (?:mich|uns) (?:bitte )?(?:daran )?erinnern|erinnere? (?:mich|uns)(?: bitte)?(?: daran)?|"
           r"(?:peux-tu|tu peux|pouvez-vous|vous pouvez) (?:me|nous) rappeler|rappel(?:le|ez)-(?:moi|nous)|(?:puedes|podrías) recordar(?:me|nos)|recu[ée]rda(?:me|nos)|(?:هل يمكنك |ممكن )?(?:تذكيري|ذكر(?:ني|نا|يني)))")
_LEAD = re.compile(r"^(?:(?:please|bitte|s'il (?:te|vous) pla[iî]t|por favor|من فضلك|لو سمحت)(?!\w),? ?)?(?:"
                   r"(?:don't|do not|never) forget(?: about)?|remember|(?:vergiss|vergesst)(?: bitte)?(?: nicht)?|(?:n'oublie[zr]?|n'oublions|oubliez?|(?:il )?(?:ne )?faut) pas(?: oublier)?|"
                   r"no (?:te |os |se )?olvid(?:es|en|ar|éis|emos)|que no se (?:me|nos) olvide|acuérdate|acordaos|(?:لا|ما) [تن]نس(?:ى|ي|وا)?|ما ?تنس(?:ا|ي|و)ش|متنس(?:ا|ي|و)ش|" + _ASK_ME + r")(?!\w)[,:]? ?(?:please |bitte )?"
                   r"(?:(?:that|dass|أن|ان|بأن) ?|(?:que |de |qu'|d')+)?(?:(?:we|i) (?:have|need) to |(?:we|i) must |(?:ich|wir|man) (?=.* (?:muss|müssen|soll|sollen)[ .!?]*$)|(?:on|nous|je) (?:doit|devons|dois) |(?:tenemos|tengo|hay) que |(?:يجب|علينا|لازم) (?:أن )?)?(?:to )?"
                   r"(?:(?:the|le|la|les|el|los|las) |l')?", re.I)
_TAIL = re.compile(r",? ?(?:(?:bitte )?nicht(?: zu)? vergessen|(?<=\w )(?:muss|müssen|soll|sollen)|,? ?please|,? ?bitte)[ .!?]*$", re.I)
# What may stand before a day that goes with it. Before another word ("before Friday", "bis Freitag") the day is part of what is meant, and stays.
_DAY = re.compile(rf"(?<!\w)(?:(?:on|this|next|am|diesen|nächsten|le|ce|el|este|في|يوم|هذا) )*(?:the day after tomorrow|day after tomorrow|today|tomorrow|übermorgen|heute|morgen|après-demain|apres-demain|aujourd'hui|demain|pasado mañana|"
                  rf"hoy|mañana|بعد غد[اً]*|غد[اً]+|اليوم|بكرة|(?:{'|'.join(WEEKDAYS)})(?: (?:prochain|próximo|القادم|المقبل))?|\d{{1,2}}\.?(?: (?:of|de))? ?(?:{MONTH})(?: \d{{4}})?|(?:{MONTH}) \d{{1,2}}(?:,? \d{{4}})?|\d{{1,2}}\.\d{{1,2}}\.(?:\d{{2,4}})?)(?!\w)", re.I)
_BOUND = re.compile(r"(?<!\w)(?:before|until|till|by|after|since|from|to|every|vor|bis|nach|ab|seit|von|jeden|avant|jusqu'(?:à|au)|après|depuis|du|au|chaque|antes(?: de| del)?|hasta|después(?: de| del)?|desde|cada|قبل|حتى|بعد|منذ|من|إلى|كل)(?: (?:the|el|le|يوم))? $", re.I)
# "Saturday evening at 7": the evening goes with the day once the time has its field.
_PART = re.compile(r" (?:morning|afternoon|evening|night|früh|vormittag|nachmittag|abend|matin|après-midi|soir|(?:por|en|de) la (?:mañana|tarde|noche)|صباحا|مساء|ليلا|ظهرا)(?!\w)", re.I)
_LOOSE = re.compile(r"^(?:[\s,;:.!?،؟-]|(?:at|on|am|um|à|a las?|في|يوم)(?= |$))+|(?:[\s,;:.!?،؟-]|(?<= )(?:at|on|am|um|in|à|le|el|a las?|a|في|يوم|الساعة|is|ist|est|es)(?=\W*$))+$", re.I)


def _plain(word: str) -> str:
    """Without accents, vowel marks and the letters Arabic writes in two ways."""
    said = "".join(c for c in unicodedata.normalize("NFKD", word.casefold()) if not unicodedata.combining(c))
    return said.translate(str.maketrans("ىة", "يه"))


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[^\W_]+", _plain(text.replace("’", "'")))]


_SMALL = {_plain(w) for w in _SMALL}


def _bare(word: str) -> str:
    return next((word[len(p):] for p in ("وال", "بال", "لل", "ال", "و", "ب", "ل") if word.startswith(p) and len(word) - len(p) >= 3), word)


def _same(one: str, other: str) -> bool:
    """The same word, also with another ending: "Blume", "Blumen"."""
    if one == other:
        return True
    if _KIND.match(one) or one.isdigit() or other.isdigit():
        return False
    if re.match("[؀-ۿ]", one):
        return _bare(one) == _bare(other)
    short, long = sorted((one, other), key=len)
    if len(short) >= 3 and long.startswith(short) and len(long) - len(short) <= 3:
        return True
    shared = next((n for n, (a, b) in enumerate(zip(one, other)) if a != b), len(short))
    return shared >= max(4, len(long) * .7)


def taken(title: str, said: str) -> bool:
    """Whether every word of the title stands in the sentence, and one of them carries something. The small ones count too: "Dentist for Mia" is no title
    for "Dentiste pour Mia"."""
    own, written = _words(said), [w for w in _words(title) if len(w) > 1 or w.isdigit()]
    return any(w not in _SMALL for w in written) and all(any(_same(w, o) for o in own) or w == "00" for w in written)


def _without_day(said: str, day: str | None, time: str | None, today: date) -> str:
    def date_in(text):
        try:
            return find_date(text, today)
        except ValueError:
            return None
    for found in _DAY.finditer(said) if day else ():
        part = _PART.match(said, found.end())
        if part and not time:  # "Tuesday afternoon" says more than the field for the day
            return said
        rest = f"{said[:found.start()]} {said[(part or found).end():]}"
        if date_in(found[0]) == day and not date_in(rest) and not _BOUND.search(said[:found.start()]):
            return rest
    return said


def _without_time(said: str, time: str | None) -> str:
    if not time:
        return said
    for part in (LATE, EARLY, NIGHT):  # "in the evening", "abends": a single "early" or "soir" may be part of the thing itself
        found = part.search(said)
        if found and (" " in found[0].strip() or re.fullmatch(r"tonight|(?:abend|nachmittag|vormittag|morgen|nacht)s|مساء|صباحا|ليلا", found[0], re.I)) and plan_time(rest := f"{said[:found.start()]} {said[found.end():]}"):
            said = rest
    for pattern in [p for p, _ in RULES] + [NOON, MIDNIGHT]:
        for found in pattern.finditer(said):
            rest = f"{said[:found.start()]} {said[found.end():]}"
            if plan_time(found[0]) and not plan_time(rest) and not _BOUND.search(said[:found.start()]):
                return rest
    return said


def from_sentence(text: str, day: str | None, time: str | None, today: date) -> str:
    """The sentence itself, without "don't forget" and without the day and the time that have fields of their own. Never empty."""
    said = " ".join(unicodedata.normalize("NFC", text).replace("’", "'").split())
    short = re.sub("[ً-ْ]", "", said) if re.search("[؀-ۿ]", said) else said
    lead = _LEAD.match(short)
    short = short[lead.end():] if lead else short
    tail = _TAIL.search(short)
    short = short[:tail.start()] if tail else short
    if lead and re.match(r"(?:bitte )?(?:vergiss|vergesst)", said, re.I):  # "Vergiss nicht, die Blumen zu gießen", "Vergiss die Blumen nicht"
        short = re.sub(r" nicht[ .!]*$", "", re.sub(r" zu (?=\w+n[ .!]*$)", " ", short))
    short = _without_day(short, day, time, today)
    short = _without_time(short, time)
    short = " ".join(_LOOSE.sub("", " ".join(short.split())).split())
    if not [w for w in _words(short) if w not in _SMALL]:
        short = said
    return short[:1].upper() + short[1:]


def own(title: str | None, text: str, day: str | None, time: str | None, today: date) -> str:
    """The model's title when it is made of the sentence's words, else the sentence."""
    return title.strip() if title and taken(title, text) else from_sentence(text, day, time, today)


def only_when(text: str, today: date) -> tuple[str | None, str | None, str] | None:
    """The day, the time and the words of a follow-up that names nothing else: "et samedi ?", "¿y el sábado a las 11?", "ويوم السبت؟"."""
    said = re.sub("[\u064b-\u0652]", "", " ".join(text.replace("\u2019", "'").split())).strip(" ?!.,¿¡؟،")
    said = re.sub(r"^(?:(?:and|und|et|y)(?!\w),? ?|و(?= |يوم|ال|غد|بكرة|في))", "", said, flags=re.I)
    try:
        day = find_date(said, today)
    except ValueError:
        return None
    time = plan_time(said)
    left = _without_time(_without_day(said, day, time, today), time)
    return (day, time, said) if (day or time) and left != said and not [w for w in _words(left) if w not in _SMALL] else None
