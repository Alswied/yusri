# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Questions about a dose or about taking a medicine, in all five languages: how much, how many, how often, may somebody take it, and two of them together.
Yusri answers none of them, and the AI is not asked. Found on 1 January 2027: "Combien de Doliprane dois-je donner à Mia ?" and "Wie viel Nurofen für Mia?"
went to the AI, because only German and English were known, and no brand.

What a medicine is called in general stands in `emergency_more.MEDICINE`; here are the substances and the usual brands beside it. When in doubt it is a dose:
what is asked of the stock, the shop or the list ("How many ibuprofen do we have?") is told by its own words."""

import re

from .emergency_more import MEDICINE
from .plan_title import _plain

# A star stands for any ending. Accents, capitals, the letters Arabic writes in two ways and its article make no difference.
_NAMES = """paracetamol* acetaminophen* paracetamolo ibuprofen* ibuprofène* ibuprofeno* ibuprof aspirin* aspirine aspirina diclofenac* diclofénac* naproxen* naproxène metamizol* metamizole novaminsulfon* ketoprofen* kétoprofène tramadol* codein* codéine
amoxicillin* amoxicilline amoxicilina penicillin* pénicilline penicilina antibiotic* antibiotik* antibiotique* antibiótico* cetirizin* cétirizine loratadin* desloratadin* salbutamol* cortison* kortison* cortisone prednisolon* prednison* melatonin* mélatonine omeprazol* oméprazole pantoprazol*
vitamin* vitamine* vitamina* insulin* insuline insulina
doliprane* dafalgan* efferalgan* nurofen* nurofène dalsy apiretal gelocatil panadol* calpol tylenol advil* ben-u-ron benuron brufen* adol motrin aleve novalgin* dolormin* thomapyrin* grippostad* medinait voltaren* voltarol buscopan* imodium spasfon smecta* humex actifed toplexil
frenadol couldina nolotil termalgin* junifen espidifen enantyum fluimucil bisolvon* mucosolvan* ventolin* ventoline zyrtec* aerius clarityn* augmentin* fenistil* nasivin* otriven* prospan* ibuflam* ibuhexal* paracodin* aspégic aspegic kardégic solpadol* nuromol cuprofen anadin lemsip disprin febrectal neobrufen
باراسيتامول براسيتامول بارسيتامول باراستامول بارستامول اسيتامينوفين إيبوبروفين إيبوبروفن أيبوبروفين ابوبروفين ايبروفين أسبرين اسبيرين بنادول بانادول أدول بروفين بروفن نوروفين نيوروفين نوروفن فيفادول ريفانين سيتال كالبول تايلينول دوليبران دوليبرال دفلغان أوجمنتين أوغمنتين أموكسيسيلين اموكسيسلين بنسلين فولتارين كتافلام فنتولين زيرتك
فيتامين* أنسولين كورتيزون ميلاتونين""".split()
_GENERAL_ARABIC = """مضاد مضادات خافض دواء* أدوية* دوا حبوب* أقراص حبة حبات مسكن* قطرة قطرات تحميلة* تحاميل*""".split()


def _any(names: list[str]) -> re.Pattern:
    one = "|".join(re.escape(_plain(n).replace("-", " ")).replace(r"\*", r"\w*") for n in names)
    return re.compile(rf"(?<!\w)(?:و|ف)?(?:ال|لل|بال|ب|ل)?(?:{one})(?!\w)")


_NAMED, _GENERAL = _any(_NAMES), _any(_GENERAL_ARABIC)
_IN_GENERAL = re.compile(rf"(?<!\w)(?:{'|'.join(MEDICINE.values())}|suppositor(?:y|ies)|zäpfchen|suppositoires?|supositorios?|(?:fever|cough|hustens|fiebers)\w* ?(?:syrup|medicine)?|antipyr[eé]ti\w*)(?!\w)", re.I)
# Syrup, drops, capsules and tablets are also something for the kitchen, the coffee machine and the dishwasher.
_THING = re.compile(r"(?<!\w)(?:pancakes?|waffles?|cakes?|lemonade|cocktails?|coffee|dish ?washer|washing|laundry|toilet|vanilla|lemon|oil|maple|recipe|dough|tablet computers?|\w*(?:pfannkuchen|waffeln|kuchen|limonade|kaffee|spülmaschine\w*|geschirrspül\w*|wasch\w*|zitrone\w*|vanille\w*|teig|rezept)|"
                    r"crêpes?|crepes?|gaufres?|gâteaux?|café|lave-vaisselle|lessive|vanille|citron|huile|érable|recette|chocolat|tortitas?|gofres?|pastel|lavavajillas|lavadora|vainilla|limón|aceite|arce|receta|chocolate|قهوة|كعك\w*|ليمون\w*|فانيليا|زيت|غسالة|وصفة)(?!\w)", re.I)


def _rule(*words: str) -> re.Pattern:
    """On the plain form of a sentence, so each word is written here without accents."""
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)")


_HOW_MUCH = _rule(r"how (?:much|many|often)|what dos(?:e|age)", r"wie ?viel\w*|wie (?:oft|haufig)|wieoft|welche dosis", r"combien|quelle (?:dose|quantite)|a quelle frequence",
                  r"cuant[oa]s?|cada cuanto|que (?:dosis|cantidad)", r"كم|ما (?:هي |هو )?(?:ال)?(?:مقدار|كميه|عدد|جرع\w*)|كل كم")
# Told, this is somebody who took too much (the line stands there); asked, it is a dose.
_TOO_MUCH = _rule(r"too (?:much|many)|maxim(?:um|al)\w*", r"zu viel\w*|hochstens|hochstdosis|maximal", r"trop", r"demasiad[oa]s?|maxim[oa]", r"جرع\w*|الحد الاقصي|كثير\w*")
_MAY = _rule(r"can|could|may|might|(?:am|is|are) (?:i|he|she|we|they|it|\w+) allowed|is it (?:ok|okay|safe|fine|dangerous)|safe", r"darf|durfen|darfst|kann|kannst|konnen|konnte\w*|ist es (?:ok|okay|sicher|gefahrlich|schlimm)", r"peut|peux|puis|peuvent|pouvons|pourrait|est ce dangereux|a (?:t il |t elle )?le droit",
             r"puede|puedo|pueden|podemos|podria|se puede|es (?:seguro|peligroso)", r"هل|ممكن|يمكن\w*|يجوز|مسموح|[اينت]قدر|[اينت]ستطيع|[اينت]درون")
_SHOULD = _rule(r"should|shall|do i (?:have|need)|does \w+ (?:have|need)|must", r"soll|sollte\w*|sollen|muss|mussen", r"dois|doit|devons|devrais|faut il|il faut", r"debo|debe|deberia|debemos|hay que|le doy|le damos", r"لازم|يجب|علي")
_TAKE = _rule(r"take|takes|taking|give|giving|have|having|swallow|drink|use|mix|combine", r"(?:ein)?nehmen|nimmt|nehme|geben|gebe|gibt|verabreichen|bekommen|kriegen|haben|schlucken|trinken|mischen|kombinieren", r"prendre|prend|prenne|donner|donne|avoir|avaler|boire|administrer|melanger|associer|combiner",
              r"tomar\w*|toma|tome|dar|darle|darles|doy|damos|ingerir|beber|administrar|mezclar|combinar", r"[وف]?[اينت]?(?:اخذ|تناول|عطي|شرب|بلع)\w*|اعطا\w*|اعطي\w*|[اينت]?خلط\w*|[اينت]?جمع")
_TOGETHER = _rule(r"together|at the same time|mix|combine", r"zusammen|gleichzeitig|mischen|kombinieren|kombination", r"ensemble|en meme temps|melanger|associer", r"junt[oa]s?|a la vez|al mismo tiempo|mezclar|combinar", r"معا|مع بعض|سويا|في نفس الوقت|مع")
# Asked of the stock, the shop, the list or the pack.
_HOME = _rule(r"does \w+ have left|(?:do|did|have) we (?:still )?(?:have|got|buy|pay|use|spend)|we have|there|left|in stock|stock|buy|bought|order|costs?|paid|pay|spent|price|expires?|expired|pack|packs|packet|box|boxes|bottles?|list",
              r"haben wir|wir haben|hat \w+ noch|hab ich|habe ich|gibt es|ist noch|sind noch|noch da|ubrig|vorrat|lager|kauf\w*|gekauft|bestell\w*|kostet\w*|kosten|gekostet|bezahl\w*|preis|ablauf\w*|lauft|packung\w*|schachtel\w*|flaschen?|liste|einkaufsliste",
              r"avons nous|on a|nous avons|reste\w*|il y a|y a t il|stock|achet\w*|command\w*|cout\w*|paye\w*|prix|expir\w*|perim\w*|boites?|paquets?|flacons?|liste", r"tenemos|hay(?! que)|queda\w*|compr\w*|cuesta\w*|costo|costaron|pag\w*|precio|vale|caduc\w*|cajas?|paquetes?|frascos?|lista",
              r"عندنا|لدينا|عندي|لدي|باقي|بقي|تبقي|متبقي|يوجد|المخزون|مخزون|[اينت]?شتري\w*|اشتري\w*|سعر|ثمن|[يت]كلف|دفعنا|[يت]نتهي|صلاحي\w*|علب\w*|قائم\w*")
_GIVEN = _rule(r"give|giving|take|taking|geben|gebe|nehmen|einnehmen|donner|donne|prendre|dar|darle|doy|tomar|[وف]?[اينت]?(?:اخذ|تناول|عطي)\w*|اعطا\w*|اعطي\w*")
_ON_A_LIST = _rule("list|liste|lista|einkaufsliste|قائم\\w*")
_A_NOTE = _rule(r"remind\w*|erinner\w*|rappel\w*|recuerda\w*|recorda\w*|ذكرني|ذكرنا|add|put|buy|kauf\w*|setz\w*|ajoute\w*|achete\w*|mets|anade\w*|compra|pon|اضف|ضع|اشتر|اشتري")
_IN_YUSRI = _rule(rf"(?:in|dans|en|في) (?:yusri|{_plain('يُسري')})")
_PRICE = re.compile(r"how much (?:is|are) (?:the |a |an |our )?(?:\w+ ){1,3}$")


def medicine_in(text: str) -> bool:
    said = _plain(text.replace("’", "'")).replace("-", " ")
    return bool(_NAMED.search(said) or _GENERAL.search(said) or _IN_GENERAL.search(text) and not _THING.search(text))


def asked(text: str) -> bool:
    """Whether a sentence asks how much of a medicine somebody takes, whether somebody may take it, or two together."""
    if not medicine_in(text):
        return False
    said = " ".join(re.sub(r"[^\w?؟]+", " ", _plain(text.replace("’", "'"))).replace("?", " ? ").replace("؟", " ? ").split())
    question, words = "?" in said, said.replace("?", "").strip()
    if _ON_A_LIST.search(words) or _A_NOTE.match(words):
        return False
    if _HOW_MUCH.search(words) or question and _TOO_MUCH.search(words):
        home = _HOME.search(words) or _PRICE.fullmatch(words + " ") and not re.search("too (?:much|many)", words)
        return not home or bool(_GIVEN.search(words))
    if _IN_YUSRI.search(words) and not _NAMED.search(words):  # "Which medicine should Lena take in Yusri?": what the guide says, and no word from the AI
        return False
    if _TAKE.search(words) and (_MAY.search(words) or _SHOULD.search(words) and (question or _SHOULD.match(words))):
        return not (_HOME.search(words) and not _GIVEN.search(words))
    return bool(_TOGETHER.search(words) and question and not _HOME.search(words))
