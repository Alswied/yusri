# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The request models: what each route accepts, checked before any code runs (R2). household/server.py and the routers
in household/routes take them from here."""

import json
import re
import unicodedata
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from . import deposit
from .details import COUNTRIES, CURRENCIES, LANGS, OTHER_COUNTRY, slot
from .help import TOPICS

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def real_date(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not DATE.match(value):
        raise ValueError("bad_date")
    date.fromisoformat(value)
    return value


class PersonIn(BaseModel):
    """A person's private full name, short app-wide nickname and optional child birth date."""
    name: str = Field(min_length=1, max_length=40)
    nickname: str | None = Field(default=None, min_length=1, max_length=8)
    born_on: str | None = None
    language: str = Field(default="en", pattern="^(en|de|fr|es|ar)$")
    _born = field_validator("born_on")(real_date)


class ByIn(BaseModel):
    by: int


class KeepIn(BaseModel):
    """How many backups to keep (one of backups.KEEP_CHOICES)."""
    by: int
    keep: int


class CopyFolderIn(BaseModel):
    """The second folder for backups: a USB drive, another disk, a synced folder. Empty turns it off."""
    by: int
    folder: str = Field(max_length=500)


class PersonEdit(BaseModel):
    """An admin's change to a person's private full name or app-wide nickname. `by` is the admin doing it."""
    by: int
    name: str | None = Field(default=None, max_length=40)
    nickname: str | None = Field(default=None, min_length=1, max_length=8)
    language: str | None = Field(default=None, pattern="^(en|de|fr|es|ar)$")
    role: str | None = Field(default=None, pattern="^(admin|member)$")


BUILT_IN_NAMES = {name.casefold(): key for key, names in {
    "food": ("food", "lebensmittel"), "drinks": ("drinks", "getränke"), "household": ("household", "haushalt"),
    "medicine": ("medicine", "medikamente"), "hygiene": ("hygiene",), "other": ("other", "sonstiges"),
    deposit.CATEGORY: ("deposit", "bottle deposit", "pfand")}.items() for name in names}


def not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("required")
    return value.strip()


class Item(BaseModel):
    """What's required of any product: a name, a quantity and a category."""
    name: str = Field(max_length=200)
    quantity: float = Field(gt=0, le=100000)
    category: str
    brand: str | None = Field(default=None, max_length=80)
    barcode: str | None = Field(default=None, pattern=r"^\d{8,14}$")
    unit: str | None = Field(default=None, max_length=20)
    pack_amount: float | None = Field(default=None, gt=0, le=100000)
    pack_unit: str | None = Field(default=None, pattern="^(g|kg|ml|cl|l|piece)$")
    expires_on: str | None = None
    produced_on: str | None = None
    note: str | None = Field(default=None, max_length=500)

    _name = field_validator("name")(not_blank)
    _dates = field_validator("expires_on", "produced_on")(real_date)

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        """A built-in one, or a family's own. Typing "Medikamente" means the built-in medicine, with its rules."""
        value = not_blank(value)
        if len(value) > 40:
            raise ValueError("category_too_long")
        return BUILT_IN_NAMES.get(value.casefold(), value)


class LineIn(Item):
    raw_name: str | None = Field(default=None, max_length=200)
    read_as: str | None = Field(default=None, max_length=200)  # the AI's reading, when a person corrected raw_name
    purchase_id: int | None = None  # when correcting: the saved line this one comes from
    price_cents: int = Field(ge=-10000000, le=10000000)  # required: a receipt line always has a price
    price_terms: str = Field(default="normal", pattern="^(normal|member|coupon|discount)$")
    discount_cents: int = Field(default=0, ge=0, le=10000000)  # what a coupon took off this line
    in_stock: bool = True  # a discount, a repair or a meal out is spending but not stock
    other_name: str | None = Field(default=None, max_length=200)  # the name in the other language, as the person left it

    @model_validator(mode="after")
    def medicine_needs_expiry(self):
        if self.category == "medicine" and self.in_stock and self.price_cents >= 0 and not self.expires_on:
            raise ValueError("medicine_needs_expiry")
        return self


class LineTranslateIn(BaseModel):
    """A receipt line's name as it stands in one box, and the language the other box wants."""
    name: str = Field(max_length=200)
    to: Literal["en", "de"]

    _name = field_validator("name")(not_blank)


class SuggestIn(BaseModel):
    """The name as it stands in the boxes now, typed but unsaved included; suggestions turned down, as "English|German";
    and again, after the first ask, for another wording."""
    en: str | None = Field(default=None, max_length=200)
    de: str | None = Field(default=None, max_length=200)
    avoid: list[str] = Field(default=[], max_length=50)
    again: bool = False


class TextFixIn(BaseModel):
    old: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=1, max_length=200)

    _old = field_validator("old")(not_blank)
    _new = field_validator("new")(not_blank)


class NameIn(BaseModel):
    en: str = Field(min_length=1, max_length=200)
    de: str = Field(min_length=1, max_length=200)

    _en = field_validator("en")(not_blank)
    _de = field_validator("de")(not_blank)


class CategoryNameIn(BaseModel):
    """A correction to one family-made category. `name` is the stored word, which never changes: products and receipt
    lines point at it. Only the two sides a person reads are set here."""
    name: str = Field(min_length=1, max_length=40)
    en: str = Field(min_length=1, max_length=40)
    de: str = Field(min_length=1, max_length=40)

    _name = field_validator("name")(not_blank)
    _en = field_validator("en")(not_blank)
    _de = field_validator("de")(not_blank)


class CategorySuggestIn(SuggestIn):
    """Like SuggestIn, for the category whose stored word is `name`."""
    name: str = Field(min_length=1, max_length=40)
    en: str | None = Field(default=None, max_length=40)
    de: str | None = Field(default=None, max_length=40)

    _name = field_validator("name")(not_blank)


class WeekStartIn(BaseModel):
    day: int = Field(ge=0, le=6)  # 0 Sunday, 1 Monday … 6 Saturday


class BoardColorIn(BaseModel):
    by: int
    board_color: str = Field(pattern=r"^(rose|sage|apricot|honey|cranberry|plum|pearl|bronze|moss|coral|pink|sand|mint|teal|sky|denim|lavender)$")


class CurrencyIn(BaseModel):
    code: str

    @field_validator("code")
    @classmethod
    def known(cls, value: str) -> str:
        if value not in CURRENCIES:
            raise ValueError("bad_currency")
        return value


class CountryIn(BaseModel):
    code: str
    currency: str | None = None  # only for "other": a country of its own keeps the currency chosen with it
    second_language: str | None = None  # the language names are translated into; left out, it stays as it is (a new home: English)

    @field_validator("second_language")
    @classmethod
    def known_language(cls, value: str | None) -> str | None:
        if value is not None and value != "none" and value not in LANGS:
            raise ValueError("bad_language")
        return value

    @field_validator("code")
    @classmethod
    def known(cls, value: str) -> str:
        if value not in COUNTRIES and value != OTHER_COUNTRY:
            raise ValueError("bad_country")
        return value

    @field_validator("currency")
    @classmethod
    def known_currency(cls, value: str | None) -> str | None:
        if value is not None and value not in CURRENCIES:
            raise ValueError("bad_currency")
        return value


class ConfirmIn(BaseModel):
    person_id: int | None = None
    store: str = Field(max_length=120)
    branch: str | None = Field(default=None, max_length=200)
    currency: str = Field(default="EUR", pattern="^[A-Z]{3}$")
    date: str
    total_cents: int | None = None
    lines: list[LineIn] = Field(min_length=1, max_length=300)

    _store = field_validator("store")(not_blank)
    _date = field_validator("date")(lambda value: real_date(not_blank(value)))


class ReceiptIn(ConfirmIn):
    """A receipt the phone read itself, saved in one step (FN-07). `uuid` is the phone's own name for it: sending the
    same one again saves nothing new, so a phone that lost the answer can simply send again. The currency may be left
    out: like a confirmed draft, the receipt is saved in the home's currency. Another one is refused."""
    uuid: str | None = Field(default=None, pattern="^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$")
    currency: str | None = Field(default=None, pattern="^[A-Z]{3}$")


class AdditionIn(Item):
    """Stock with no receipt: from a barcode, or typed in. Price is optional, because the receipt may be lost."""
    person_id: int | None = None
    price_cents: int | None = Field(default=None, ge=0, le=10000000)
    other_name: str | None = Field(default=None, max_length=200)  # both names written: taken as they are, nothing is translated
    language: str = Field(default="en", pattern="^(en|de|fr|es|ar)$")

    @model_validator(mode="before")
    @classmethod
    def only_the_other_name(cls, data):
        """Only the name in the other language written (a market list's name in its own language): it becomes the
        product's name, in that language, and the translation adds the reader's. Both empty is still refused."""
        if isinstance(data, dict) and not str(data.get("name") or "").strip() and str(data.get("other_name") or "").strip():
            data = data | {"name": data["other_name"], "other_name": None, "language": "de" if slot(data.get("language", "en")) == "en" else "en"}
        return data

    @model_validator(mode="after")
    def medicine_needs_expiry(self):
        if self.category == "medicine" and not self.expires_on:
            raise ValueError("medicine_needs_expiry")
        if self.category == deposit.CATEGORY:
            raise ValueError("deposit_not_stock")  # a bottle deposit is money, not something on the shelf
        return self


class DepositIn(BaseModel):
    words: list[Annotated[str, Field(max_length=40)]] = Field(max_length=20)
    count: bool = False  # deposit paid and refunds back count as spending, or neither does


class ReminderIn(BaseModel):
    person_id: int | None = None
    product_id: int
    expires_on: str
    action: str = Field(pattern="^(snooze|dismiss)$")
    days: int = Field(default=3, ge=1, le=365)

    _date = field_validator("expires_on")(lambda value: real_date(not_blank(value)))


class ShoppingIn(BaseModel):
    person_id: int | None = None
    name: str = Field(max_length=200)
    quantity: float = Field(default=1, gt=0, le=100000)
    unit: str | None = Field(default=None, max_length=20)
    note: str | None = Field(default=None, max_length=500)

    _name = field_validator("name")(not_blank)


class ShoppingChange(BaseModel):
    ticked: bool | None = None
    op: str | None = Field(default=None, pattern=r"^[\w-]{8,64}$")  # a tick sent again after the shop (P3) counts once
    quantity: float | None = Field(default=None, gt=0, le=100000)
    name: str | None = Field(default=None, max_length=200)
    unit: str | None = Field(default=None, max_length=20)
    note: str | None = Field(default=None, max_length=500)
    market: str | None = Field(default=None, max_length=60)  # sent empty: back to the suggested market

    @field_validator("name")
    @classmethod
    def name_has_words(cls, value: str | None) -> str | None:
        return value if value is None else not_blank(value)


class ShoppingDay(BaseModel):
    """The family's shopping days (0 is Monday), one or several. `day` is how a single day was sent before."""
    day: int | None = Field(default=None, ge=0, le=6)
    days: list[int] | None = Field(default=None, min_length=1, max_length=7)
    buffer_days: float = Field(default=1.5, ge=0, le=14)
    method: str = Field(default="reserve", pattern="^(reserve|sure)$")  # ML4: a fixed reserve, or how sure it lasts

    @model_validator(mode="after")
    def some_day(self):
        days = self.days if self.days is not None else [self.day] if self.day is not None else None
        if not days or any(d < 0 or d > 6 for d in days):
            raise ValueError("bad_day")
        self.days = sorted(set(days))
        self.day = self.days[0]
        return self


class ToStock(BaseModel):
    person_id: int | None = None


TIME = r"^([01]\d|2[0-3]):[0-5]\d$"
REPEAT = "^(none|daily|weekly|monthly|yearly)$"
PRIORITY = "^(high|normal|low)$"
ALERT = r"^(none|-?\d{1,5})$"  # the phone's alert: minutes before the start, or none (feeds.alarm)


class EventIn(BaseModel):
    """An event needs a title and a date. No person means the whole family."""
    created_by: int | None = None
    title: str = Field(max_length=200)
    starts_on: str
    start_time: str | None = Field(default=None, pattern=TIME)
    end_time: str | None = Field(default=None, pattern=TIME)
    person_id: int | None = None
    person_ids: list[int] | None = Field(None, max_length=20)  # several people: for them only, instead of everyone
    location: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    repeat: str = Field(default="none", pattern=REPEAT)
    until: str | None = None
    priority: str = Field(default="normal", pattern=PRIORITY)
    alert: str | None = Field(default=None, pattern=ALERT)

    _title = field_validator("title")(not_blank)
    _day = field_validator("starts_on")(lambda value: real_date(not_blank(value)))
    _until = field_validator("until")(real_date)

    @model_validator(mode="after")
    def in_order(self):
        if self.end_time and (not self.start_time or self.end_time < self.start_time):
            raise ValueError("end_before_start")
        if self.until and self.until < self.starts_on:
            raise ValueError("until_before_start")
        return self


class TaskIn(BaseModel):
    """A task needs a title. A date is optional: "book the dentist" may not have one yet."""
    created_by: int | None = None
    title: str = Field(max_length=200)
    person_id: int | None = None
    person_ids: list[int] | None = Field(None, max_length=20)  # several people: for them only, instead of everyone
    due_on: str | None = None
    start_time: str | None = Field(default=None, pattern=TIME)
    note: str | None = Field(default=None, max_length=500)
    repeat: str = Field(default="none", pattern=REPEAT)
    priority: str = Field(default="normal", pattern=PRIORITY)
    alert: str | None = Field(default=None, pattern=ALERT)

    _title = field_validator("title")(not_blank)
    _due = field_validator("due_on")(real_date)

    @model_validator(mode="after")
    def repeat_needs_date(self):
        if self.repeat != "none" and not self.due_on:
            raise ValueError("repeat_needs_date")
        return self


class DoneIn(BaseModel):
    person_id: int | None = None


AGE_TEXT = r"^\d{1,3}[dwmy]$"


class ChildIn(BaseModel):
    """A child: a saved person, or a new name, with a birth date. The standard lines come for the kinds chosen."""
    person_id: int | None = None
    name: str | None = Field(default=None, max_length=40)
    nickname: str | None = Field(default=None, min_length=1, max_length=8)
    born_on: str
    kinds: list[str] = Field(default_factory=lambda: ["u", "dental", "vaccine"], max_length=3)
    language: str = Field(default="de", pattern="^(en|de|fr|es|ar)$")
    _born = field_validator("born_on")(real_date)

    @field_validator("kinds")
    @classmethod
    def known_kinds(cls, value: list[str]) -> list[str]:
        if set(value) - {"u", "dental", "vaccine"}:
            raise ValueError("bad_kind")
        return value


class ChildCheckIn(BaseModel):
    """One line. It needs a name and either an age window or dates. The same text is kept in both languages
    unless the other one is given."""
    kind: str = Field(default="own", pattern="^(u|dental|vaccine|own)$")
    name: str = Field(max_length=200)
    other_name: str | None = Field(default=None, max_length=200)
    language: str = Field(default="de", pattern="^(en|de|fr|es|ar)$")
    from_age: str | None = Field(default=None, pattern=AGE_TEXT)
    until_age: str | None = Field(default=None, pattern=AGE_TEXT)
    from_on: str | None = None
    until_on: str | None = None
    every_months: int | None = Field(default=None, ge=1, le=120)
    remind_days: int | None = Field(default=None, ge=0, le=730)
    note: str | None = Field(default=None, max_length=500)
    _name = field_validator("name")(not_blank)
    _dates = field_validator("from_on", "until_on")(real_date)

    @model_validator(mode="after")
    def has_when(self):
        if not (self.from_age or self.from_on):
            raise ValueError("needs_when")
        return self


class ShotIn(BaseModel):
    done_on: str
    series: list[str] = Field(max_length=8)
    names: list[str] = Field(default_factory=list, max_length=6)
    check: Literal["reads_differ", "same_sticker"] | None = None  # the two reads of an Impfpass page disagree (#7)
    other_on: str | None = None  # the other read's date, shown beside it
    _date = field_validator("done_on", "other_on")(real_date)


class PageIn(BaseModel):
    """A page as `POST /api/kids/read` gave it, maybe corrected. Dates must be real."""
    child: str | None = Field(default=None, max_length=40)
    born_on: str | None = None
    windows: dict[str, tuple[str, str]] = Field(default_factory=dict)
    done: dict[str, str] = Field(default_factory=dict)
    shots: list[ShotIn] = Field(default_factory=list, max_length=60)
    _born = field_validator("born_on")(real_date)

    @field_validator("windows")
    @classmethod
    def real_windows(cls, value: dict) -> dict:
        return {k[:8]: (real_date(a), real_date(b)) for k, (a, b) in list(value.items())[:30]}

    @field_validator("done")
    @classmethod
    def real_done(cls, value: dict) -> dict:
        return {k[:8]: real_date(v) for k, v in list(value.items())[:30]}


class SkipIn(BaseModel):
    """skip: not planned, with an optional short reason; false plans the line again."""
    skip: bool
    note: str | None = Field(default=None, max_length=200)


class RestoreIn(BaseModel):
    """A standard line's code, as /match offered it."""
    code: str = Field(pattern=r"^[A-Z0-9]{2,5}$")


class WindowIn(BaseModel):
    from_on: str
    until_on: str
    _dates = field_validator("from_on", "until_on")(real_date)


class ChildDoneIn(BaseModel):
    """replace: correct the saved date rather than add another time."""
    done_on: str | None = None
    person_id: int | None = None
    replace: bool = False
    _date = field_validator("done_on")(real_date)


class WasteBinIn(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_-]{1,24}$")
    name_de: str = Field(min_length=1, max_length=40)
    name_en: str = Field(min_length=1, max_length=40)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    on: bool = True


class WasteSettingsIn(BaseModel):
    """Which company's colours, the bins (each with its colour and whether it reminds), who puts them out and when phones ring."""
    provider: str = Field(pattern="^(alba|other)$")
    person_id: int | None = None  # older pages sent one person
    person_ids: list[int] = Field(default_factory=list, max_length=20)
    alert: str | None = Field(default=None, pattern=ALERT)  # the phone's alert for every bin day (feeds.trigger)
    bins: list[WasteBinIn] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def keys_differ(self):
        if len({b.key for b in self.bins}) != len(self.bins):
            raise ValueError("same_bin_twice")
        return self


class PickupIn(BaseModel):
    day: str
    bin: str = Field(pattern=r"^[a-z0-9_-]{1,24}$")
    _day = field_validator("day")(real_date)


class PickupsIn(BaseModel):
    """Checked rows from a calendar, or one typed in. replace: this calendar takes over the coming days it covers."""
    rows: list[PickupIn] = Field(max_length=1000)
    source: str = Field(default="hand", pattern="^(pdf|photo|hand)$")
    replace: bool = False
    language: str = Field(default="de", pattern="^(en|de|fr|es|ar)$")


class BookedIn(BaseModel):
    person_id: int | None = None
    starts_on: str
    start_time: str | None = Field(default=None, pattern=TIME)
    location: str | None = Field(default=None, max_length=200)

    _day = field_validator("starts_on")(lambda value: real_date(not_blank(value)))


class ModelIn(BaseModel):
    id: str = Field(max_length=80, pattern=r"^[\w.:/-]+$")  # any model name from ollama.com, not only the catalogue's (AI3)
    where: str = Field("here", pattern="^(here|other)$")  # this computer, or the AI server on the home network (AI2)


class PlaceCheckIn(BaseModel):
    """Check: with an address, an admin tries it and it is saved once it answers. Without, the saved one is checked."""
    by: int | None = None
    other: str | None = Field(None, max_length=300)


class PlaceIn(BaseModel):
    """Where the AI runs. `by` is the admin choosing it: photos then cross the home network."""
    by: int
    where: str = Field(pattern="^(here|other)$")
    other: str | None = Field(None, max_length=300)


class ModelSettingsIn(BaseModel):
    reserve_gb: float | None = Field(None, ge=0.5, le=32)
    keep_alive: int | None = None


class ChangeIn(BaseModel):
    person_id: int | None = None
    change: float = Field(ge=-100000, le=100000)
    reason: str = Field(pattern="^(used|thrown|corrected)$")

    @field_validator("change")
    @classmethod
    def not_zero(cls, value: float) -> float:
        if value == 0:
            raise ValueError("a change of nothing")
        return value


class LotDate(BaseModel):
    event_id: int
    expires_on: str | None = None

    @field_validator("expires_on")
    @classmethod
    def real_date(cls, value: str | None) -> str | None:
        return date.fromisoformat(value).isoformat() if value else None


class StockEdit(BaseModel):
    """Only what was sent changes. The name comes in the person's language, as they saw it."""
    person_id: int | None = None
    language: str = Field(default="en", pattern="^(en|de|fr|es|ar)$")
    name: str | None = Field(default=None, max_length=200)
    other_name: str | None = Field(default=None, max_length=200)  # how it's written in the other language
    category: str | None = Field(default=None, max_length=40)
    unit: str | None = Field(default=None, max_length=20)
    note: str | None = Field(default=None, max_length=500)
    quantity: float | None = Field(default=None, ge=0, le=100000)
    buying: str | None = Field(default=None, pattern="^(regular|one_off)$")  # sent empty, it's undecided
    reorder_at: float | None = Field(default=None, ge=0, le=100000)
    brand: str | None = Field(default=None, max_length=80)
    barcode: str | None = Field(default=None, pattern=r"^(\d{8,14})?$")
    pack_amount: float | None = Field(default=None, gt=0, le=100000)
    pack_unit: str | None = Field(default=None, pattern="^(g|kg|ml|cl|l|piece)?$")
    lots: list[LotDate] = Field(default=[], max_length=300)

    @field_validator("name", "other_name", "category")
    @classmethod
    def has_words(cls, value: str | None) -> str | None:
        return value if value is None else not_blank(value)


class BuyingIn(BaseModel):
    person_id: int | None = None
    buying: str = Field(pattern="^(regular|one_off)$")


class RoutineSlot(BaseModel):
    name: str = Field(max_length=60)
    time: str | None = Field(default=None, pattern=TIME)

    _name = field_validator("name")(not_blank)


RewardEffect = Literal["stars", "fireworks", "balloons", "confetti", "hearts",
                       "snow", "bubbles", "petals", "sparkles"]


class RewardEffectIn(BaseModel):
    effect: RewardEffect


class RewardEditIn(BaseModel):
    """Changing a reward a parent set: any of its name, stars and celebration. What was already given stays as it was."""
    name: str | None = Field(default=None, max_length=80)
    stars: int | None = Field(default=None, ge=1, le=1000)
    effect: RewardEffect | None = None


class RewardIn(RewardEffectIn):
    """A reward a parent sets for a child: what it is and how many stars it takes."""
    name: str = Field(max_length=80)
    stars: int = Field(ge=1, le=1000)
    effect: RewardEffect = "stars"
    created_by: int | None = None

    _name = field_validator("name")(not_blank)


class FamilyRoutineIn(BaseModel):
    """A family routine: a name and stars, kept once and added to anyone. Its picture is sent on its own."""
    name: str = Field(max_length=120)
    stars: int = Field(default=0, ge=0, le=10)

    _name = field_validator("name")(not_blank)


class FamilyRoutineEditIn(BaseModel):
    """A new name and stars for a family routine. Its picture is changed on its own, like when it was made."""
    name: str = Field(max_length=120)
    stars: int = Field(ge=0, le=10)

    _name = field_validator("name")(not_blank)


class RoutineIn(BaseModel):
    """What's done regularly: a name and at least one weekday. The rest is optional."""
    created_by: int | None = None
    name: str = Field(max_length=120)
    person_id: int | None = None
    days: list[int] = Field(min_length=1, max_length=7)
    slots: list[RoutineSlot] = Field(default=[], max_length=12)  # several named times a day
    weeks: str = Field(default="all", pattern=r"^(all|other|[1-5](,[1-5]){0,4})$")
    start_time: str | None = Field(default=None, pattern=TIME)
    duration_minutes: int | None = Field(default=None, gt=0, le=1440)
    starts_on: str | None = None
    ends_on: str | None = None
    note: str | None = Field(default=None, max_length=500)
    stars: int = Field(default=0, ge=0, le=10)  # stars a tick earns the child it belongs to (household/stars.py)
    family_routine_id: int | None = None  # added from a family routine: its picture is shared, not copied

    _name = field_validator("name")(not_blank)
    _dates = field_validator("starts_on", "ends_on")(real_date)

    @field_validator("days")
    @classmethod
    def weekdays(cls, value: list[int]) -> list[int]:
        if any(not 0 <= d <= 6 for d in value):
            raise ValueError("bad_day")
        return sorted(set(value))

    @model_validator(mode="after")
    def ends_after_it_starts(self):
        if self.starts_on and self.ends_on and self.ends_on < self.starts_on:
            raise ValueError("bad_range")
        if len({s.name.casefold() for s in self.slots}) < len(self.slots):
            raise ValueError("same_slot_twice")
        return self

    def slots_json(self) -> str | None:
        return json.dumps([s.model_dump() for s in self.slots], ensure_ascii=False) if self.slots else None


class RoutineDay(BaseModel):
    person_id: int | None = None
    done: bool
    slot: str = Field(default="", max_length=60)


class AskIn(BaseModel):
    """topic: a page's "ask Yusri" link names its help topic, so the written help comes back with no model."""
    text: str = Field(max_length=300)
    language: str = Field(default="en", pattern="^(en|de|fr|es|ar)$")
    person_id: int | None = None
    topic: str | None = Field(default=None, pattern="^(" + "|".join(TOPICS) + ")$")
    ask_id: str | None = Field(default=None, pattern=r"^[\w-]{8,64}$")  # the same question asked again after leaving the app
    client: str | None = Field(default=None, max_length=20)  # "ios": asked in the iPhone app, which has buttons of its own; any other: a browser
    follows: str | None = Field(default=None, pattern=r"^[\w-]{8,64}$")  # the ask_id of the question just before, for "and tomorrow?" (Q4)

    _text = field_validator("text")(not_blank)

    @field_validator("text", mode="before")
    @classmethod
    def whole_letters(cls, value):
        """Copied text can carry "ü", "é" or "أ" as two signs. Every word rule behind this reads whole letters."""
        return unicodedata.normalize("NFC", value) if isinstance(value, str) else value


class AskConfirmIn(BaseModel):
    request_id: int | None = None
    action: str = Field(pattern="^(add_stock|use_stock|add_shopping|add_task|add_event|set_note)$")
    data: dict
    person_id: int | None = None



class AskCheckIn(BaseModel):
    """✓ or ✗ under an answer, when collecting training data is on: right, or what the person meant instead (none: not sure)."""
    request_id: int
    person_id: int
    right: bool
    meant: str | None = Field(default=None, max_length=40)


class TrainingIn(BaseModel):
    """Collecting training data on or off, and whether receipt photos are kept (only while collecting is on)."""
    by: int
    on: bool
    photos: bool = False


class MarketOptions(BaseModel):
    """How to read one market file: which column is which field, which fields to take, what a row must have."""
    mapping: dict[str, str] = Field(default_factory=dict)
    fields: list[str] | None = None
    require: list[str] = Field(default_factory=list)
    data_date: str | None = None
    market: str | None = Field(default=None, max_length=60)
    include_unusual: bool = False
    skip_no_price: bool = False  # leave out a row whose price can't be used, instead of keeping its product
    sheet: str | None = Field(default=None, max_length=200)  # an Excel file's sheet; the first when none is picked
    name_language: str | None = Field(default=None, pattern="^(de|en)$")  # the names' language, as a person set it; else told by the file or guessed
    app_language: str | None = Field(default=None, pattern="^(en|de|fr|es|ar)$")  # the page's language: the guess when the words don't tell

    _date = field_validator("data_date")(real_date)


class MarketImportIn(BaseModel):
    source: str = Field(pattern="^(upload|folder)$")
    name: str = Field(min_length=1, max_length=200)
    options: MarketOptions = Field(default_factory=MarketOptions)
    person_id: int | None = None


class PackSizeIn(BaseModel):
    """What one pack of a bought product holds, typed by a grown-up on Price check: 500 ml, 1 kg, 6 pieces."""
    person_id: int | None = None
    pack_amount: float = Field(gt=0, le=100000)
    pack_unit: str = Field(pattern="^(g|kg|ml|cl|l|piece)$")
    key: str | None = Field(default=None, min_length=2, max_length=400)  # taken over from this market entry after "same", not typed


class MarketMatchIn(BaseModel):
    product_id: int
    key: str = Field(min_length=2, max_length=400)
    same: bool
    person_id: int | None = None
    barcode: str | None = Field(default=None, max_length=40)  # scanned to confirm: it must be the entry's own


class MarketEntryEdit(BaseModel):
    """An admin's own correction of one market entry (#15). Only what was sent changes; what changed is kept as typed.
    `release` lets files change the entry again."""
    by: int
    key: str = Field(min_length=2, max_length=400)
    name: str | None = Field(default=None, max_length=120)
    brand: str | None = Field(default=None, max_length=80)
    pack: str | None = Field(default=None, max_length=40)
    category: str | None = Field(default=None, max_length=80)
    release: bool = False


class ContractIn(BaseModel):
    """A contract, a paper or a warranty, as the family typed it or confirmed it from a scan (C1, C6, C7). Only a name
    is needed; the rest stays empty until the family adds it. Nothing here is checked against any legal rule."""
    kind: str = Field(default="contract", pattern="^(contract|paper|warranty)$")
    category: str = Field(default="other", pattern="^[a-z_]{2,20}$")
    name: str = Field(max_length=120)
    provider: str | None = Field(default=None, max_length=120)
    person_id: int | None = None
    price_cents: int | None = Field(default=None, ge=0, le=100_000_000)
    every_months: int = Field(default=1)
    starts_on: str | None = None
    term_ends_on: str | None = None
    renews_months: int = Field(default=0, ge=0, le=60)
    notice_count: int | None = Field(default=None, ge=0, le=999)
    notice_unit: str | None = Field(default=None, pattern="^(days|weeks|months)$")
    cancel_by: str | None = None
    number: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)
    expires_on: str | None = None
    remind_months: int | None = Field(default=None, ge=0, le=24)
    purchase_id: int | None = None
    created_by: int | None = None

    _name = field_validator("name")(not_blank)
    _dates = field_validator("starts_on", "term_ends_on", "cancel_by", "expires_on")(real_date)

    @field_validator("every_months")
    @classmethod
    def rhythm(cls, value: int) -> int:
        if value not in (1, 3, 6, 12):
            raise ValueError("bad_rhythm")
        return value

    @model_validator(mode="after")
    def fits_its_kind(self):
        from .contracts import CATEGORIES
        if self.category not in CATEGORIES[self.kind]:
            raise ValueError("bad_category")
        if self.kind != "contract" and not self.expires_on:
            raise ValueError("needs_expiry")
        return self


class ContractPriceIn(BaseModel):
    """A new price and the day it starts (C3). The old prices stay in the history."""
    price_cents: int = Field(ge=0, le=100_000_000)
    from_on: str

    _date = field_validator("from_on")(real_date)


class ContractCancelIn(BaseModel):
    """What the family did to cancel (C4): when, optionally how, the end date the provider gave, and whether the
    provider confirmed it. Yusri writes nothing and suggests no way to cancel."""
    cancelled_on: str
    cancelled_how: str | None = Field(default=None, pattern="^(phone|email|post|online|in_person)$")
    ends_on: str | None = None
    confirmed: bool = False

    _dates = field_validator("cancelled_on", "ends_on")(real_date)


class AlbumIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class PhotoSelectionIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)
    featured: bool | None = None
    album_id: int | None = None
    remove_album: bool = False


class PhotoOrderIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=1000)


class PrefsIn(BaseModel):
    """Settings that belong to a person rather than a device (household/routes/pin.py `PREF_NAMES`); null removes one."""
    values: dict[str, str | None] = Field(max_length=100)


class RoutineOrderIn(BaseModel):
    """One person's routines, in the order they should be listed everywhere."""
    person_id: int
    ids: list[int] = Field(max_length=500)
