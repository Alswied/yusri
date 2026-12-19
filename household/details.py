# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Details that code reads straight from the request: dates, times, periods and family names.

Small models get these wrong (they turned "Tuesday" into the wrong day), and code doesn't.
"""

import calendar
import re
from datetime import date, timedelta

MONTHS = {
    "january": 1, "januar": 1, "february": 2, "februar": 2, "march": 3, "märz": 3, "maerz": 3, "april": 4, "may": 5,
    "mai": 5, "june": 6, "juni": 6, "july": 7, "juli": 7, "august": 8, "september": 9, "october": 10, "oktober": 10,
    "november": 11, "december": 12, "dezember": 12,
    # French, Spanish and Arabic (Hadi, 13 Dec 2026): the words a family writes to Ask in its own language
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
    "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "setiembre": 9,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6, "يوليو": 7, "أغسطس": 8,
    "اغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}
WEEKDAYS = {
    "monday": 0, "montag": 0, "tuesday": 1, "dienstag": 1, "wednesday": 2, "mittwoch": 2, "thursday": 3, "donnerstag": 3,
    "friday": 4, "freitag": 4, "saturday": 5, "samstag": 5, "sonnabend": 5, "sunday": 6, "sonntag": 6,
    "lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6,
    "lunes": 0, "martes": 1, "miércoles": 2, "miercoles": 2, "jueves": 3, "viernes": 4, "sábado": 5, "sabado": 5, "domingo": 6,
    "الاثنين": 0, "الإثنين": 0, "الثلاثاء": 1, "الأربعاء": 2, "الاربعاء": 2, "الخميس": 3, "الجمعة": 4, "السبت": 5, "الأحد": 6, "الاحد": 6,
}
MONTH = "|".join(MONTHS)
ARTICLES = re.compile(r"^(?:the|a|an|some|der|die|das|den|dem|ein|eine|einen|alte[nrs]?|old)\s+", re.I)
SPAN = re.compile(r"\b(\d{1,3})\s*(days?|tagen?|weeks?|wochen?|months?|monaten?|monate|jours?|semaines?|mois|días|dias|semanas?|meses|أيام|يوم|أسابيع|أسبوع|شهر|أشهر)\b", re.I)
UNITS = {"liter": "l", "liters": "l", "litre": "l", "litres": "l", "l": "l", "ml": "ml", "kilo": "kg", "kilos": "kg", "kg": "kg", "g": "g"}
AMOUNT = re.compile(r"^\d+(?:[.,]\d+)?\s*(?:(?:liters?|litres?|kilos?|kg|ml|stück|packs?|packungen?|flaschen?|bottles?|g|l)\b)?\s*(?:of\s+)?", re.I)


def find_date(text: str, today: date) -> str | None:
    t = text.casefold()
    if re.search(r"\b(?:today|heute|aujourd['’]hui|hoy|اليوم)\b", t):
        return today.isoformat()
    if re.search(r"\b(?:day after tomorrow|übermorgen|après-demain|apres-demain|pasado mañana|بعد غد|بعد غدا|بعد غداً)\b", t):
        return (today + timedelta(days=2)).isoformat()
    if re.search(r"\b(?:tomorrow|morgen|demain|mañana|غدا|غداً|بكرة)\b", t):
        return (today + timedelta(days=1)).isoformat()
    if m := re.search(rf"\b(\d{{1,2}})\.?\s*(?:of\s+)?({MONTH})\b(?:\s+(\d{{4}}))?|\b({MONTH})\s+(\d{{1,2}})\b(?!\d)(?:,?\s+(\d{{4}}))?", t):
        day, name, year = (m[1], m[2], m[3]) if m[1] else (m[5], m[4], m[6])
        found = date(int(year) if year else today.year, MONTHS[name], int(day))
        return (found if year or found >= today else found.replace(year=today.year + 1)).isoformat()
    if m := re.search(rf"\b({MONTH})\s+(\d{{4}})\b", t):  # expiry dates: the last day of that month
        year, month = int(m[2]), MONTHS[m[1]]
        return date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    if m := re.search(r"\b(\d{1,2})/(\d{4})\b", t):  # 03/2027, as printed on a pack
        year, month = int(m[2]), int(m[1])
        return date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    if m := re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{2,4})?", t):
        year = int(m[3]) + (2000 if m[3] and len(m[3]) == 2 else 0) if m[3] else today.year
        return date(year, int(m[2]), int(m[1])).isoformat()
    for name, weekday in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", t):
            return (today + timedelta(days=(weekday - today.weekday() - 1) % 7 + 1)).isoformat()
    return None


def week_of(today: date, first_day: int = 1) -> date:
    """The first day of today's week. `first_day` is the family's choice, 0 Sunday … 6 Saturday (1 Monday, the default)."""
    return today - timedelta(days=(today.weekday() - (first_day + 6) % 7) % 7)


def find_range(text: str, today: date, first_day: int = 1) -> tuple[date, date] | None:
    """The days a question covers: "this week", "next month", "the next 3 months" or one day. A week starts on the
    family's first day of the week."""
    t = text.casefold()
    sunday = week_of(today, first_day) + timedelta(days=6)  # the week's last day
    if re.search(r"\b(?:next week|nächste[nr]? woche|naechste[nr]? woche|semaine prochaine|prochaine semaine|próxima semana|proxima semana|الأسبوع القادم|الأسبوع المقبل)\b", t):
        return sunday + timedelta(days=1), sunday + timedelta(days=7)
    if re.search(r"\b(?:this week|diese[rn]? woche|cette semaine|esta semana|هذا الأسبوع)\b", t):
        return today, sunday
    if re.search(r"\b(?:next month|nächste[nrm]? monat|naechste[nrm]? monat|mois prochain|prochain mois|próximo mes|proximo mes|الشهر القادم|الشهر المقبل)\b", t):
        first = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])
    if re.search(r"\b(?:this month|diese[nrm]? monat|ce mois|este mes|هذا الشهر)\b", t):
        return today, today.replace(day=calendar.monthrange(today.year, today.month)[1])
    if m := SPAN.search(t):
        unit = m[2].casefold()
        days = (7 if unit.startswith(("w", "sem", "أسب", "أسا")) else 30 if unit.startswith(("m", "شهر", "أشهر")) else 1) * int(m[1])  # weeks, months, else days
        return today, today + timedelta(days=days)
    try:
        found = find_date(text, today)
    except ValueError:
        return None
    return (date.fromisoformat(found),) * 2 if found else None


def find_past_range(text: str, today: date, first_day: int = 1) -> tuple[date, date]:
    """The days a question about progress looks back on. With no period named, it's this month so far."""
    t = text.casefold()
    monday = week_of(today, first_day)  # the week's first day
    if re.search(r"\b(?:last week|letzte[nr]? woche|vergangene[nr]? woche|vorige[nr]? woche|semaine dernière|semaine derniere|semana pasada|الأسبوع الماضي)\b", t):
        return monday - timedelta(days=7), monday - timedelta(days=1)
    if re.search(r"\b(?:this week|diese[rn]? woche|cette semaine|esta semana|هذا الأسبوع)\b", t):
        return monday, today
    if re.search(r"\b(?:last month|letzte[nrm]? monat|vergangene[nrm]? monat|vorige[nrm]? monat|mois dernier|dernier mois|mes pasado|الشهر الماضي)\b", t):
        last = today.replace(day=1) - timedelta(days=1)
        return last.replace(day=1), last
    return today.replace(day=1), today


def find_unit(text: str) -> str | None:
    m = re.search(r"\d\s*(liters?|litres?|kilos?|kg|ml|g|l)\b", text, re.I)
    return UNITS[m[1].casefold()] if m else None


def find_time(text: str) -> str | None:
    t = text.casefold()
    if m := re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t):
        hour = int(m[1]) % 12 + (12 if m[3] == "pm" else 0)
        return f"{hour:02d}:{m[2] or '00'}"
    if m := re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*uhr\b|\b(\d{1,2}):(\d{2})\b", t):
        return f"{int(m[1] or m[3]):02d}:{m[2] or m[4] or '00'}"
    return None


def find_period(text: str, today: date) -> str | None:
    t = text.casefold()
    if re.search(r"\b(?:this month|diesen monat|dieser monat|diesem monat|ce mois|este mes|هذا الشهر)\b", t):
        return f"{today.year}-{today.month:02d}"
    if re.search(r"\b(?:last month|letzten monat|letzter monat|letztem monat|vorigen monat|mois dernier|dernier mois|mes pasado|الشهر الماضي)\b", t):
        last = today.replace(day=1) - timedelta(days=1)
        return f"{last.year}-{last.month:02d}"
    if m := re.search(rf"\b({MONTH})\b(?:\s+(\d{{4}}))?", t):
        month = MONTHS[m[1]]
        return f"{m[2] or (today.year if month <= today.month else today.year - 1)}-{month:02d}"
    return None


def find_person(text: str, family: list[str]) -> str | None:
    for name in family:
        if re.search(rf"\b{re.escape(name)}\b", text, re.I):
            return name
    return None


# One currency for the whole home, so totals and price comparisons never mix money. Every currency says how many
# decimals its smallest unit sits behind (its exponent: 0 for yen, 2 for euro, 3 for the Kuwaiti dinar), and every
# stored amount (`*_cents`) is a whole number of that smallest unit (Hadi, 13 Dec 2026). The phone reads the same
# table, so nothing infers an exponent from a symbol or a code. Symbol-less currencies show their code.
_CURRENCY_SYMBOLS = {"EUR": ("€", False), "USD": ("$", True), "GBP": ("£", True), "CHF": ("CHF", False), "CAD": ("CA$", True),
                     "AUD": ("A$", True), "SEK": ("kr", False), "NOK": ("kr", False), "DKK": ("kr", False), "PLN": ("zł", False),
                     "CZK": ("Kč", False), "TRY": ("₺", False), "AED": ("AED", False), "SAR": ("SAR", False),
                     "JPY": ("¥", True), "CNY": ("CN¥", True), "INR": ("₹", True), "KRW": ("₩", True), "BRL": ("R$", True),
                     "MXN": ("MX$", True), "NZD": ("NZ$", True), "HKD": ("HK$", True), "SGD": ("S$", True), "ZAR": ("R", True),
                     "ILS": ("₪", False), "THB": ("฿", True), "PHP": ("₱", True), "NGN": ("₦", True), "UAH": ("₴", False)}
_ZERO_DECIMALS = "BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX VND VUV XAF XOF XPF".split()
_THREE_DECIMALS = "BHD IQD JOD KWD LYD OMR TND".split()
_FIRST = "EUR USD GBP CHF CAD AUD SEK NOK DKK PLN CZK TRY AED SAR".split()  # the ones this app has always offered, first
_REST = ("AFN ALL AMD ANG AOA ARS AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD CDF CLP CNY COP CRC CUP CVE "
         "DJF DOP DZD EGP ERN ETB FJD FKP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS "
         "KHR KMF KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NPR "
         "NZD OMR PAB PEN PGK PHP PKR PYG QAR RON RSD RUB RWF SBD SCR SDG SGD SHP SLE SOS SRD SSP STN SYP SZL THB TJS TMT TND TOP "
         "TTD TWD TZS UAH UGX UYU UZS VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW ZWL").split()
CURRENCIES = {code: (*_CURRENCY_SYMBOLS.get(code, (code, False)), 0 if code in _ZERO_DECIMALS else 3 if code in _THREE_DECIMALS else 2)
              for code in [*_FIRST, *[c for c in _REST if c not in _FIRST]]}


def exponent_of(code: str) -> int:
    """How many decimals this currency's smallest unit sits behind: 0, 2 or 3 (2 for an unknown code, as before)."""
    return CURRENCIES[code][2] if code in CURRENCIES else 2


def minor(code: str) -> int:
    """How many of the smallest unit make one whole unit: 1, 100 or 1000."""
    return 10 ** exponent_of(code)


def home_currency(conn) -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = 'currency'").fetchone()
    return row["value"] if row else "EUR"


def language_is_fixed(conn) -> bool:
    """True from the moment the home exists: as soon as a person has been added, or a name, translation or check-up
    line is stored. The main and the second language can no longer change then (Hadi, 19 Dec 2026): stored words would
    show up under the wrong language. A new home starts from scratch, or the data is reset."""
    return bool(conn.execute("SELECT EXISTS (SELECT 1 FROM people) OR EXISTS (SELECT 1 FROM names WHERE de != en) "
                             "OR EXISTS (SELECT 1 FROM child_checks WHERE name_de != name_en)").fetchone()[0])


def home_exponent(conn) -> int:
    return exponent_of(home_currency(conn))


def minor_sql(column: str) -> str:
    """A SQL expression: how many smallest units make one whole unit in the currency named by `column`, so a CSV
    export writes the right amount whatever the exponent (100 for every currency not listed here)."""
    odd = {c: 10 ** exponent_of(c) for c in CURRENCIES if exponent_of(c) != 2}
    return "CASE " + column + "".join(f" WHEN '{c}' THEN {m}" for c, m in odd.items()) + " ELSE 100 END"


# The home's country sets two things in one: the currency and the language its receipts are printed in, which is also
# how their dates are written (7/11/2026 is 7 November in Britain and July 11 in the USA). Only countries whose
# receipts Yusri can read in its own languages; "other" keeps a currency of its own and reads receipts as printed.
COUNTRIES = {"DE": ("EUR", "de", True, "Germany", "Deutschland"), "AT": ("EUR", "de", True, "Austria", "Österreich"),
             "CH": ("CHF", "de", True, "Switzerland", "Schweiz"), "GB": ("GBP", "en", True, "United Kingdom", "Vereinigtes Königreich"),
             "IE": ("EUR", "en", True, "Ireland", "Irland"), "US": ("USD", "en", False, "United States", "USA"),
             "AU": ("AUD", "en", True, "Australia", "Australien"),
             "FR": ("EUR", "fr", True, "France", "Frankreich"), "ES": ("EUR", "es", True, "Spain", "Spanien"),
             "SA": ("SAR", "ar", True, "Saudi Arabia", "Saudi-Arabien"), "AE": ("AED", "ar", True, "United Arab Emirates", "Vereinigte Arabische Emirate"),
             "EG": ("EGP", "ar", True, "Egypt", "Ägypten"), "KW": ("KWD", "ar", True, "Kuwait", "Kuwait"),
             "QA": ("QAR", "ar", True, "Qatar", "Katar"), "BH": ("BHD", "ar", True, "Bahrain", "Bahrain"),
             "OM": ("OMR", "ar", True, "Oman", "Oman"), "JO": ("JOD", "ar", True, "Jordan", "Jordanien"),
             "MA": ("MAD", "ar", True, "Morocco", "Marokko"), "TN": ("TND", "ar", True, "Tunisia", "Tunesien"),
             "LB": ("LBP", "ar", True, "Lebanon", "Libanon"), "IQ": ("IQD", "ar", True, "Iraq", "Irak")}
OTHER_COUNTRY = "other"
# The names Ask says in French, Spanish and Arabic; English and German stand in COUNTRIES itself.
_NAMES = {  # code: fr, es, ar
    "DE": ("Allemagne", "Alemania", "ألمانيا"), "AT": ("Autriche", "Austria", "النمسا"), "CH": ("Suisse", "Suiza", "سويسرا"),
    "GB": ("Royaume-Uni", "Reino Unido", "المملكة المتحدة"), "IE": ("Irlande", "Irlanda", "أيرلندا"),
    "US": ("États-Unis", "Estados Unidos", "الولايات المتحدة"), "AU": ("Australie", "Australia", "أستراليا"),
    "FR": ("France", "Francia", "فرنسا"), "ES": ("Espagne", "España", "إسبانيا"),
    "SA": ("Arabie saoudite", "Arabia Saudí", "السعودية"), "AE": ("Émirats arabes unis", "Emiratos Árabes Unidos", "الإمارات العربية المتحدة"),
    "EG": ("Égypte", "Egipto", "مصر"), "KW": ("Koweït", "Kuwait", "الكويت"), "QA": ("Qatar", "Catar", "قطر"),
    "BH": ("Bahreïn", "Baréin", "البحرين"), "OM": ("Oman", "Omán", "عُمان"), "JO": ("Jordanie", "Jordania", "الأردن"),
    "MA": ("Maroc", "Marruecos", "المغرب"), "TN": ("Tunisie", "Túnez", "تونس"), "LB": ("Liban", "Líbano", "لبنان"),
    "IQ": ("Irak", "Irak", "العراق")}

# The languages Yusri ships, and what each one needs besides its words (Hadi, 13 Dec 2026). A home has at most two
# in its data: English and one local language. Stored names keep their two slots, `en` and `de`: `de` is "the local
# language's slot" whatever that language is, so no table changes and phone sync is untouched. `slot` says which.
LANGS = ("en", "de", "fr", "es", "ar")
LOCALE = {"en": "en-GB", "de": "de-DE", "fr": "fr-FR", "es": "es-ES", "ar": "ar-u-nu-latn-ca-gregory"}  # Arabic with Western digits
DECIMAL_COMMA = {"de", "fr", "es"}


def _setting(conn, key: str) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row and row["value"] in LANGS else None


def country_language(conn) -> str | None:
    """The language the home's country reads receipts in (None for another country, which is read as printed)."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'country'").fetchone()
    code = row["value"] if row else ("DE" if home_currency(conn) == "EUR" else OTHER_COUNTRY)
    return COUNTRIES[code][1] if code in COUNTRIES else None


def pair_after(main: str, second: str | None) -> tuple[str, str]:
    """A main and a second language that differ: the second is kept if it can be, else the first shipped language
    that isn't the main one (English, or German for an English-speaking home)."""
    if second not in LANGS or second == main:
        second = next(x for x in LANGS if x != main)
    return main, second


NONE = "none"  # the second language a home chooses when it wants no translation: one name per product (Hadi, 19 Dec 2026)


def one_language(conn) -> bool:
    """True for a home that chose "None" as its second language: names stay as written, nothing is translated, and no
    second box is shown. The pair below still has a second language, so the two stored slots keep working."""
    row = conn.execute("SELECT value FROM settings WHERE key = 'second_language'").fetchone()  # _setting() only returns shipped languages
    return bool(row) and row["value"] == NONE


def home_languages(conn) -> tuple[str, str]:
    """(main, second): the language the home's country reads receipts in, and the one names are translated into.
    Stored once, when the home is created. A home from before this rule (13 Dec 2026) keeps what it has: the language
    its stored names are in is the main one and English the second, so nothing stored moves. A home with neither
    stored nor chosen anything follows its country (another country: English), with English second, or German when
    English is the main language."""
    main, second = _setting(conn, "main_language"), _setting(conn, "second_language")
    if main and one_language(conn):
        return pair_after(main, None)  # no translation, but the slots still need a partner: the first shipped language
    if main and second and main != second:
        return main, second
    old = _setting(conn, "slot_language")
    if old and old != "en":
        return old, "en"
    if conn.execute("SELECT EXISTS (SELECT 1 FROM names WHERE de != en) OR EXISTS (SELECT 1 FROM child_checks "
                    "WHERE name_de != name_en)").fetchone()[0]:  # words in the local slot, no language ever chosen: German, as every home had
        return "de", "en"
    return pair_after(country_language(conn) or "en", second or "en")  # another country: English is the main language


def slot_languages(conn) -> dict:
    """Which language each stored slot of a name holds. English keeps its own slot whenever the home uses it, so a home
    with English reads like every earlier one; two homes without English put the second language in `en`."""
    main, second = home_languages(conn)
    if "en" in (main, second):
        return {"en": "en", "de": second if main == "en" else main}
    return {"en": second, "de": main}


def slot_language(conn) -> str:
    """The language in the local slot (`de`)."""
    return slot_languages(conn)["de"]


def slot_pair(conn) -> tuple[str, str]:
    """(language of the `de` slot, language of the `en` slot): what the translation prompts name."""
    held = slot_languages(conn)
    return held["de"], held["en"]


def local_language(conn) -> str:
    """Kept for older readers: the language besides English, which is the one in the local slot."""
    return slot_language(conn)


def slot(lang: str, conn=None) -> str:
    """Which of a name's two stored slots a language reads. Without a home: English its own, every other language the
    local one. With the home: the slot that holds that language, and for a language the home doesn't use that same rule."""
    if conn is not None:
        held = slot_languages(conn)
        if held["en"] == lang:
            return "en"
        if held["de"] == lang:
            return "de"
    return "en" if lang == "en" else "de"


def other_slot(lang: str, conn=None) -> str:
    """The slot of the other language."""
    return "de" if slot(lang, conn) == "en" else "en"


def country_name(code: str, lang: str) -> str:
    if code not in COUNTRIES:
        return {"en": "Another country", "de": "Anderes Land", "fr": "Un autre pays", "es": "Otro país", "ar": "بلد آخر"}[lang]
    if lang in ("fr", "es", "ar"):
        return _NAMES[code][("fr", "es", "ar").index(lang)]
    return COUNTRIES[code][4 if lang == "de" else 3]


def priced(cents: int, code: str, lang: str) -> str:
    symbol, before, exponent = CURRENCIES[code]
    value = f"{cents / 10 ** exponent:.{exponent}f}"
    value = value.replace(".", ",") if lang in DECIMAL_COMMA else value
    return f"{symbol}{value}" if before else f"{value} {symbol}"


def clean_product(name: str | None) -> str | None:
    """"die Butter" and "2 Liter Milch" name butter and milk: the amount has its own field."""
    if not name:
        return None
    name = AMOUNT.sub("", name.strip())
    while (shorter := ARTICLES.sub("", name)) != name:
        name = shorter
    name = re.sub(r"^(?:dosen?|cans?(?: of)?|tins?(?: of)?)\s+", "", name, flags=re.I)
    return name.strip() or None
