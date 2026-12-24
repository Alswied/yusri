# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Is a product on our receipts the same as an entry of a price list? By their names, for Price check (P2).

A till shortens and misspells ("Kaesaufs.", "Clarkys"), a list writes names out ("Käseaufschnitt", "Clarky's"). This
only finds what to ask about: a person says same or not the same, and nothing counts before that. Plain Python, no AI,
and no table of its own, so the iPhone gives the same answers from the same rules (tests/pricecheck_names.json).

Two names are held side by side word by word. What makes them different things wins over what they share: "Apfel" is no
"Apfelsaft" (a longer word is another word unless the receipt marks a cut with a dot), 1,5 % is not 3,5 %, flour 405 is not
550, zero is not classic, and when each name has a word the other lacks ("Orange", "Zitrone"), they are two things."""

import re
import unicodedata

from .similar import SIZE, SOLD_AS

ENOUGH = 0.8  # letters the two names share, as a part of both
MOST = 3  # asked at most, per product

# What a name adds without naming another thing. It counts a little, so "Hummus" meets "Hummus Natur" first.
QUIET = """natur nature classic klassisch klassik original frisch frische frischer frisches deutsche deutscher deutsches feine feiner fein feines echt
echte echter spezial premium extra nativ haltbare haltbar zart lagig type typ fett in und mit von vom aus der die das im ohne scheiben scheibe
bodenhaltung freilandhaltung stufe magerstufe groesse sorte qualitaet kl klasse and with of the frais fresco fresca clasico"""
# On one side only, these make it another product.
APART = """zero light laktosefrei laktosefreie laktosefreier laktosefreies glutenfrei glutenfreie vegan vegane veganer vegetarisch vegetarische
alkoholfrei alkoholfreies zuckerfrei zuckerfreie koffeinfrei entkoffeiniert ziege ziegen schaf soja lactose decaf sugarfree
drink saft sirup likoer likör sauce sosse soße dressing dip creme aufstrich mus pueree püree salat suppe sorbet eis pudding kuchen keks kekse riegel chips
cracker waffel waffeln sticks shampoo seife juice syrup soup cream salad cookies spread jus crème soupe zumo sopa salsa"""
# Whole words, so a dot after one is only a dot: "Milch." is milk, not the start of Milchreis. The list's own words count too.
WHOLE = """apfel birne banane orange zitrone tomate kartoffel zwiebel paprika gurke salat karotte moehre erdbeer erdbeere kirsch kirsche trauben melone
milch butter kaese quark joghurt sahne eier brot toast mehl zucker salz reis nudel nudeln oel essig senf honig marmelade kaffee tee kakao wasser saft
bier wein cola limo fleisch wurst schinken speck huhn haehnchen pute rind schwein fisch lachs thunfisch pizza suppe sosse schokolade keks kekse eis
chips nuss nuesse mandel hafer weizen roggen vollkorn papier seife shampoo zahn spuel wasch hand kinder hund katze apple milk cheese bread rice"""


def letters(text: str) -> str:
    """Small letters with one spelling for sounds written several ways: ä and ae, joghurt and yogurt, one or two of a letter."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("ß", "ss"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"['’`´]", "", text)
    for written, sound in (("ae", "a"), ("oe", "o"), ("ue", "u"), ("gh", "g"), ("ph", "f"), ("th", "t")):
        text = text.replace(written, sound)
    text = re.sub(r"\by(?=[aeou])", "j", text).replace("y", "i")
    return re.sub(r"([a-z])\1+", r"\1", text)


def _set(words: str) -> frozenset:
    return frozenset(letters(words).split())


QUIET, APART, WHOLE = _set(QUIET), _set(APART), _set(WHOLE)
SOLD = _set(" ".join(SOLD_AS))
PERCENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
TYPE = re.compile(r"(?<![\d.,])(\d{3,4})(?![\d.,]|\s*(?:%|kg|g|ml|cl|l|x|st|stk)\b)", re.I)  # flour type 405 or 550, not a size


class Name:
    """A name taken apart once, so holding it against many others is cheap."""
    __slots__ = ("words", "cut", "joined", "percent", "type", "weight", "starts", "pattern")

    def __init__(self, name: str):
        self.percent = {float(p.replace(",", ".")) for p in PERCENT.findall(name)}
        self.type = set(TYPE.findall(name))
        self.words, self.cut = [], set()
        for word in re.findall(r"[a-z]+\.?", SIZE.sub(" ", letters(PERCENT.sub(" ", name)))):
            bare = word.rstrip(".")
            if bare in SOLD:
                continue
            if len(bare) == 1:
                if self.words:  # "Clarky s"
                    self.words[-1] += bare
                continue
            if bare not in self.words:
                self.words.append(bare)
                if word != bare and bare not in WHOLE:
                    self.cut.add(bare)
        self.joined = "".join(self.words)
        self.weight = sum(map(weight, self.words))
        self.starts = {w[:3] for w in self.words} | {self.joined[:3]}
        # "Sonnenbl.öl" as one word: anything may stand where the dot is.
        self.pattern = re.compile("".join(re.escape(w) + ("[a-z]*" if w in self.cut else "") for w in self.words)) if self.cut and len(self.words) > 1 else None


def weight(word: str) -> float:
    return len(word) * (0.35 if word in QUIET else 1)


def off_by(a: str, b: str, most: int) -> bool:
    """Whether at most `most` letters differ, are missing or are too many."""
    if abs(len(a) - len(b)) > most:
        return False
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
        if min(row) > most:
            return False
    return row[-1] <= most


def _spelling(a: str, b: str) -> float:
    """The same word, an ending aside or with a letter wrong; 0 if not."""
    if a == b:
        return 1
    short, long = sorted((a, b), key=len)
    if len(short) >= 4 and long.startswith(short) and long[len(short):] in ("e", "n", "en", "s", "es"):
        return 0.95
    if len(short) >= 6 and a[0] == b[0] and (off_by(a, b, 1) or len(short) >= 10 and a[-3:] == b[-3:] and off_by(a, b, 2)):
        return 0.9  # two letters wrong only in a long word that ends the same: Karottensaft is no Karottensalat
    return 0


def _word(a: str, b: str, cut: bool, alone: bool, known) -> float:
    """How well the receipt's word `a` is the list's word `b`. `cut`: a dot stands after it. `alone`: no other word helps."""
    same = _spelling(a, b)
    if same or not cut or len(b) <= len(a) or a in known:
        return same
    if b.startswith(a):
        return 0.9 if not alone or len(a) >= 7 and len(a) >= 0.64 * len(b) else 0
    if len(a) >= 5 and b.startswith(a[:3]) and len(a) >= 0.45 * len(b):  # letters left out inside: Kaesaufs. for Käseaufschnitt
        rest = iter(b)
        return 0.85 if all(ch in rest for ch in a) else 0
    return 0


def closeness(ours: Name, theirs: Name, brand: frozenset = frozenset(), known=frozenset()) -> float:
    """0 when they are not the same thing, else how much of both names is shared (at least ENOUGH)."""
    if not ours.words or not theirs.words:
        return 0
    if ours.percent and theirs.percent and not ours.percent & theirs.percent or ours.type and theirs.type and not ours.type & theirs.type:
        return 0
    mine = [w for w in ours.words if w not in brand or w in theirs.words]  # the receipt names the brand, the list has it beside
    if not mine:
        return 0
    whole = _spelling("".join(mine), theirs.joined)
    if not whole and ours.pattern and len(mine) == len(ours.words) and ours.pattern.fullmatch(theirs.joined):
        whole = 0.9
    if whole:
        return whole  # written as one word or as several: "Vanille Eis", "Apfel Saft"
    if (APART & set(mine)) != (APART & set(theirs.words)):
        return 0
    left, missing, shared, total = list(theirs.words), [], 0.0, 0.0
    for a in mine:
        fits = [(_word(a, b, a in ours.cut, len(mine) == 1, known), -n, b) for n, b in enumerate(left)]
        best, _, met = max(fits, default=(0, 0, None))
        if not best:
            missing.append(a)
            total += weight(a)
            continue
        left.remove(met)
        both = weight(met) + (weight(met) if a in ours.cut else weight(a))  # a cut word stands for the whole one
        shared += best * both
        total += both
    if any(w not in QUIET for w in missing) and any(w not in QUIET for w in left):
        return 0  # each has a word of its own: orange and lemon
    score = shared / (total + sum(map(weight, left)))
    return score if score >= ENOUGH else 0
