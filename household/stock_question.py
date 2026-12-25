# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The net behind the emergency words. No list of words is ever complete, and a small model files a sentence it does not understand under the
stock: "Grandpa is slumped in his chair" became a form "Add to stock", "Jonas took ten paracetamol" got "not in stock". So an answer or a form
about food and medicines comes only when the sentence is about them. What is told about a person is none of them.

It decides by what the sentence SAYS was done (bought, used up, opened, thrown away, put away), never by what it seems to be about. The words
and rules are the iPhone app's (StockQuestion.swift), so both apps answer alike: change them there and here."""

import re
from datetime import date

from .details import find_date, find_period, find_range, find_time
from .emergency import FAMILY

FORMS = {"pantry_add", "medicine_add", "pantry_use", "medicine_dispose", "pantry_note", "shopping_add"}
ANSWERS = {"pantry_query", "medicine_query"}
# The answers of the calendar and the tasks: "He is confused and does not know where he is" never hears "Nothing planned". Not their forms.
PLANS = {"calendar_query", "next_up_query", "task_query"}
_FAMILY = "|".join(FAMILY[lang] for lang in sorted(FAMILY))


def _words(*patterns: str) -> re.Pattern:
    return re.compile(rf"\b(?:{'|'.join(patterns)})(?!\w)", re.I)


# Dictated questions come without their sign.
QUESTION = _words(*[
    r"(?:do|did|have|has) (?:we|i|you)|is there|are there|there is|how (?:much|many)|what(?:'s| is| do)|which|where|any|show|list|tell me|check",
    r"(?:haben|hab|habe|hat) (?:wir|ich)|gibt(?: es|'s)|ist (?:noch|da|genug)|sind (?:noch|genug)|wie ?viel\w*|was|welche\w*|wo|zeig\w*|sag mir|schau",
    r"(?:avons|avez)[- ](?:nous|vous)|on a|as-tu|y a-t-il|il y a|est-ce qu\w*|reste-t-il|il reste|combien|qu['’]\w+|quel\w*|où|montre\w*",
    r"tenemos|tengo|hay|queda|quedan|cuánt[oa]s?|cuant[oa]s?|qué|cuál\w*|dónde|muestra\w*|enséñame",
    r"هل|كم|ماذا|ما|أين|اين|أي|لدينا|عندنا|بقي|يوجد|أرني",
])
# Asked of the home, not of a person: these stay a question about the stock with a name in them too ("Is there milk for Grandpa?").
STOCK = _words(*[
    r"(?:do|did|have) we|(?:is|are) there|how (?:much|many) .*(?:have|left|there|stock)|(?:in|out of) stock|in the (?:pantry|fridge|freezer|cupboard)|(?:is|are) left|where (?:is|are|did)",
    r"(?:haben|hatten) wir|gibt es|gibt's|ist noch|sind noch|wie ?viel\w* .*(?:haben|da|übrig|vorrat|noch)|(?:im|auf) (?:vorrat|lager|kühlschrank|gefrierfach)|vorrätig|noch übrig|wo (?:ist|sind|liegt|liegen|steht|stehen|habe)",
    r"avons-nous|on a encore|y a-t-il|il y a|reste-t-il|il reste|combien .*(?:avons|reste|stock)|en stock|dans le (?:frigo|placard|congélateur)|où (?:est|sont|ai-je)",
    r"tenemos|hay|queda|quedan|cuánt[oa]s? .*(?:tenemos|quedan?|hay)|en existencias|en (?:la nevera|la despensa|el congelador)|dónde est[áa]n?",
    r"هل (?:لدينا|عندنا|يوجد|بقي)|كم .*(?:لدينا|عندنا|بقي)|في (?:المخزون|الثلاجة|المجمد)|أين|اين",
])
EXPIRY = _words(r"expir\w*|best before|out of date|go(?:es)? off|abgelaufen\w*|ablaufen|läuft .*ab|laufen .*ab|ablaufdatum|haltbar\w*|périm\w*|expire\w*|caduc\w*|caducidad|vence\w*|صلاحي\w*|تنتهي|ينتهي|منتهي\w*")
EMPTY = _words(r"(?:is|are) (?:almost |nearly )?(?:empty|gone)|(?:is|are) running low|(?:ist|sind) (?:fast )?(?:leer|alle)|(?:est|sont) vides?|está vací[oa]|están vací[oa]s|فارغة?")
# Bought, brought, ordered, wanted.
GOT = _words(*[
    r"buy|buys|bought|brought|bring|brings|picked up|order(?:s|ed)?|add|adds|added|needs?|wants?|restock(?:ed)?|threw (?:away|out)|thrown (?:away|out)|throw (?:away|out)|dispos\w*|write down",
    r"kauf\w*|gekauft|eingekauft|\w*bestell\w*|geholt|holt|holen|geschenkt|bringt|gebracht|mitgebracht|mitbring\w*|besorg\w*|füg\w* .*hinzu|hinzufügen|hinzugefügt|brauch\w*|möchte|(?<!nothing )will(?! (?:not|rouse|wake|be|never|allein|nicht|nur)\b)|weggeworfen|wirft .*weg|wegwerfen|entsorg\w*|aufschreiben",
    r"achet\w*|achèt\w*|rapport\w*|apport\w*|command\w*|ajout\w*|besoin|veut|voudrait|jet(?:er|é|ée|és|ées|te)",
    r"compr(?!im)\w*|tra(?:jo|je|ído|er|e|igo)|pid(?:e|ió|o)|añad\w*|necesit\w*|quiere|tir(?:ó|ado|ar|é|a) (?:la|el|las|los|a la basura)",
    r"اشتر\w*|شرى|[يت]?شتري|جلب\w*|أحضر\w*|احضر\w*|طلب\w*|أضف|اضف|أضاف\w*|نحتاج|[يتأ]?حتاج|يريد|تريد|رمى|رمت|رمي\w*",
])
LISTED = _words(r"(?:shopping |grocery )?list|\w*liste|einkaufszettel|liste de courses|lista|(?:ال)?قائمة")
# Nothing left of it: "Grandpa has no more tablets". Strength and breath are no groceries.
OUT = _words(r"(?:no more|out of|run out of|(?:has|have|had) no|there(?:'s| is| are) no) (?!breath|air|strength|power|pulse|energy)\w+(?: left)?|keine?n? (?!luft|kraft|puls|energie|lust)\w+ mehr|n['’](?:a|ai|avons) plus (?:de |d['’])(?!souffle|force|pouls|air)\w+|(?:no (?:tiene|tengo|tenemos) más|ya no (?:tiene|tengo|tenemos)|se ha quedado sin) (?!aire|fuerza|pulso|aliento)\w+|نفد\w*|خلص\w*")
# Put where the stock is.
PUT = _words(*[
    r"(?:put|puts|stored?|placed?) .*(?:stock|pantry|fridge|freezer|cupboard|cellar|list)|(?:to|into) (?:the |our )?(?:stock|pantry|fridge|freezer|cupboard|cellar)",
    r"(?:lege?n?|legt|gelegt|stell\w*|gestellt|pack\w*|gepackt|geräumt|tu|tun) .*(?:vorrat|kühlschrank|gefrier\w*|schrank|keller|liste)|(?:vorrat|kühlschrank|gefrier\w*|schrank|keller|liste) (?:gelegt|gestellt|gepackt|geräumt|legen|stellen|packen|setzen|schreiben|geschrieben)|(?:in den|in die|in unseren|zum) (?:vorrat|kühlschrank|gefrier\w*|schrank|keller)",
    r"(?:mets|met|mis|mise?s?|mettre|rang\w*) .*(?:stock|frigo|placard|congélateur|cave|liste)",
    r"(?:pon|puso|puse|puesto|poner|guard\w*|mete|metió|metido) .*(?:despensa|nevera|congelador|armario|existencias|lista)",
    r"(?:وضع\w*|ضع|يضع|تضع) .*(?:المخزون|الثلاجة|المجمد|الخزانة|القائمة)",
])
# Used up: eaten, drunk, opened, the last one.
USED = _words(*[
    r"used|using|use up|finished (?:the|all|off|our|a|my|his|her)|ate|eaten|eats|drank|drunk|drinks|opened|spilled|spilt|cooked|baked|(?:took|taken|had) (?:the|our) last|the last|used up|ran out",
    r"verbraucht|aufgebraucht|benutzt|verwendet|gegessen|aufgegessen|isst|getrunken|ausgetrunken|trinkt|geöffnet|aufgemacht|angebrochen|verschüttet|gekocht|gebacken|leer gemacht|letzte[nrs]?|fertig gemacht",
    r"utilis\w*|fini|finie?s?|terminé\w*|mang\w*|bue?s?|boit|ouvert\w*|renvers\w*|cuisin\w*|derni(?:er|ère)s?",
    r"us(?:ó|ado|é|amos)|gast\w*|termin\w*|acab(?:ó|ado|é|amos)|com(?:ió|ido|í|imos|e)|beb(?:ió|ido|í|imos|e)|abri(?:ó|mos)|abierto|derram\w*|cocin\w*|últim[oa]s?",
    r"استعمل\w*|استخدم\w*|استهلك\w*|أنه(?:ى|ت|ينا)|انه(?:ى|ت|ينا)|خلص\w*|أكل\w*|اكل\w*|شرب\w*|فتح\w*|طبخ\w*|آخر",
])
# "Something", "nothing": what was eaten is not said, or it was nothing.
VAGUE = _words(r"something|nothing|anything|etwas|irgendwas|irgendetwas|nichts|kaum|quelque chose|rien|algo|nada|شيئا|شيء|أي شيء")
# Words with which nobody means the stock, once a person is there.
TROUBLE = _words(r"help|hilfe|aide|secours|ayuda|socorro|النجدة|مساعدة|ambulance|krankenwagen|notarzt|rettung\w*|doctor|arzt|ärztin|médecin|médico|طبيب|إسعاف|الإسعاف|hospital|krankenhaus|klinik|hôpital|مستشفى|المستشفى|blood|bleed\w*|blut\w*|sang|saigne\w*|sangre|sangra\w*|دم|ينزف|تنزف|breath\w*|atem\w*|atmet|geatmet|souffle|respire\w*|aliento|respira\w*|يتنفس|تتنفس|threw up|throws up|himself|herself|sich selbst|floor|ground|boden|par terre|al suelo|en el suelo|على الأرض")
# A name nobody here has, such as a guest's, at the very start: "Jonas has". Things are used and bought; they seldom have.
SUBJECT = _words(r"(?<=^)(?!(?:who|what|which|where|how|we|you|wer|was|wie|wo|wir|man|qui|que|quoi|on|quién|qué|there|it|es|das|il y|من|ما|كم|هل)\b)\w+ (?:hat|hatte|has|had|ate|took|feels|fühlt|a|n['’]a|ha|no ha|أكل|أخذ)")
RELATIVE = _words(_FAMILY)
# A person is spoken of: a role, he and she, or oneself. "We" is the home, not a person.
SOMEBODY = _words(_FAMILY + "|"
    + r"he|she|him|her|they|them|i|me|my|somebody|someone|man|woman|neighbou?r|friend|guest|er|sie|ihn|ihm|ihr|ich|mich|mir|mein\w*|jemand|nachbar\w*|freund\w*|gast|herr|dame|il|elle|lui|je|j['’]\w+|moi|quelqu['’]un|homme|voisine?|amie?|él|ella|yo|me|mí|mi|alguien|hombre|señora?|vecin[oa]|amig[oa]|هو|هي|أنا|أشعر|أحس|حاسس|أعاني|رأسي|بطني|أحد|شخص|(?:ال)?(?:رجل|سيدة|جار|جارة|صديق|ضيف|جد|جدة|أب|أم|أخ|أخت|عم|خال)\w{0,2}|بابا|ماما|تيتا")

# A question or an order begins like this; "where" further on in a sentence asks nothing.
ASKS = re.compile(r"^(?:(?:and|und|et|y) )?(?:"
                  r"who|what|what's|when|where|which|how|is|are|do|does|did|has|have|can|could|will|show|list|tell|check|find|open|and|"
                  r"wer|wen|wem|was|wann|wo|wohin|welche\w*|wie|ist|sind|hat|haben|habe|muss|müssen|soll|kommt|geht|gibt|steht|zeig\w*|sag|schau|such\w*|öffne|und|"
                  r"qui|que|quoi|qu['’]\w+|quand|où|quel\w*|combien|comment|est-ce|est-il|est-elle|a-t-\w+|y a-t-il|montre\w*|dis|cherche|et|"
                  r"quién\w*|qué|que|cuándo|cuando|dónde|donde|cuál\w*|cuánt\w*|cómo|tiene|tengo|hay|muestra\w*|enséñame|dime|busca|y|"
                  r"هل|من|ماذا|ما|متى|أين|اين|كم|أي|كيف|أرني|اعرض|ابحث|و\w+"
                  r")(?!\w)", re.I)
# What the calendar and the tasks are called: "Mia's appointments".
PLANNED = _words(r"appointments?|calendar|events?|schedule|plans?|planned|tasks?|chores?|to-?dos?|reminders?|busy|free|next|\w*termine?n?|\w*kalender|\w*aufgaben?|pläne?|geplant|erledig\w*|erinnerung\w*|frei|verabredung\w*|nächste\w*|rendez-vous|calendrier|agenda|événements?|tâches?|corvées?|rappels?|prévue?s?|prochaine?s?|citas?|calendario|eventos?|tareas?|recordatorios?|planes|planeado|próxim[oa]s?|(?:ال)?(?:موعد|مواعيد|تقويم|حدث|أحداث|مهمة|مهام|تذكير\w*|خطط)\w{0,3}")
# "At ten" in words, which the date rules leave out.
CLOCK = _words(r"(?:um|gegen|ab|halb|viertel (?:vor|nach)) (?:halb )?(?:eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf)|(?:at|around|by|half past|quarter (?:past|to)) (?:half past )?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon)|(?:à|vers) (?:une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|midi) ?(?:heures?)?|a las? (?:una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)|الساعة \w+")
# Spanish leaves "he" and "she" out: "Está confundido".
UNNAMED = re.compile(r"^(?:está|estoy|se siente|me siento)(?!\w)", re.I)
# A short note, as people write a list: "milk for Mia", "6 eggs from grandma", "Mia's yoghurt". The thing stands first and the person only says
# for whom or from whom it is.
NOTE = re.compile(r"^(?P<thing>(?:[^\s,.;:!]+ ){1,5}?)(?:for|from|für|von|vom|pour|para|de parte de|من عند) (?:[^\s,.;:!]+ ?){1,4}$", re.I)
OWNED = re.compile(r"^(?:my |our |the )?(?P<owner>\w+)['’]s (?P<thing>(?:[\w-]+ ?){1,2})$", re.I)
NO_THING = re.compile(r"(?<!\w)(?:is|are|was|has|have|had|not|no|can|can't|cannot|won't|does|doesn't|ist|sind|war|hat|haben|nicht|keine?|kann|est|sont|a|pas|plus|es|está|son|ha|no|لا|ليس|لم)(?!\w)", re.I)


def _has_time(said: str) -> bool:
    """A day, a date, a time or a stretch of time is in it."""
    day = date(2026, 1, 1)  # which day does not matter here
    try:
        return bool(find_date(said, day) or find_time(said) or find_period(said, day) or find_range(said, day))
    except ValueError:  # "31.02." is no date, but somebody wrote one
        return True


def _person(said: str, family: list[str]):
    names = [re.escape(n) for n in family if len(n) > 1]
    named = _words(*names) if names else None
    return named, bool(SOMEBODY.search(said) or LITTLE.search(said) or named and named.search(said) or SUBJECT.search(said))


def told(text: str, family: list[str], medical, about_health) -> bool:
    """A sentence that tells something about a person: no question, no order, no short note, and nothing done with the things of the house.
    Without a real answer it gets emergency.LINE."""
    said = text.strip()
    if re.search("[?؟¿]", said) or ASKS.search(said) or ORDERS.search(said):
        return False
    if " " not in said or PLANNED.search(said):
        return False
    _, person = _person(said, family)
    if not (person or NO_SUBJECT.search(said) or TROUBLE.search(said)):
        return False
    # "Wants to be alone" is no wish for a thing, and somebody who is left out of the sentence is a person all the same.
    deed = lambda x: fits(re.sub(r"\bwill\b", " ", x), "pantry_add", None, family, medical, about_health)  # noqa: E731
    # "Does not", "has not", or a medicine taken: told, whatever deed stands beside it ("drank all the syrup").
    return bool(NEVER.search(said) or TAKES.search(said) and (medical(said) or REMEDY.search(said))) or not deed(said if person else f"she {said}")


# Spanish and Arabic leave "he" and "she" out: "No abre los ojos", "وقع ولا يتحرك".
NO_SUBJECT = re.compile(r"^(?:(?:ya )?no (?:me |se |le |nos )?\w+|se (?:ha )?\w+|h[ae]n? \w+|está|estoy|me siento|le \w+|tomó|bebió|tragó|cayó|[وف]?(?:لا|لم|ما|لن) \S+|[وف]?(?:وقع|سقط|أخذ|اخذ|تناول|شرب|حقن|بلع|ابتلع|فقد)(?:ت|نا|وا)?|غائبة? \S+|فاقدة? \S+)(?!\w)", re.I)
NEVER = _words(r"not|never|no longer|isn't|doesn't|won't|can't|cannot|didn't|hasn't|nicht|nie|nichts|ne|n['’]\w+|pas|plus rien|nunca|[وف]?(?:لا|لم|ما|لن|ليس\w?)|no (?:abre|responde|reacciona|respira|despierta|se \w+|puede|habla|come|bebe)")
TAKES = _words(r"took|taken|takes|had|injected|swallowed|drank|drunk|sucked|ate|eaten|genommen|eingenommen|nimmt|nahm|gespritzt|geschluckt|\w*getrunken|gelutscht|genuckelt|gesaugt|gekaut|gegessen|pris|sucée?s?|chup(?:ó|ado)|prise?s?|prend|injecté\w*|avalé\w*|bue?|mangé\w*|tom[óoa]\w*|inyect\w*|beb(?:ió|ido)|comi(?:ó|do)"
               r"|[وف]?(?:أخذ|اخذ|تناول|حقن|شرب|ابتلع|بلع|أكل|اكل)\w*")
# Medicine beside the words of Ask's own medical rule.
REMEDY = _words(r"insulin\w*|\w*(?:hustensaft|fiebersaft|zäpfchen|dragees?|arznei\w*|tropfen)|syrup|drops|pain ?killers?|sedatives?|meds|dos(?:e|es|is|en|age)|sirop|cachets?|gélules?|gouttes|jarabe|cápsulas?|gotas|insulina|insuline|codein\w*|codéine|paracetamol\w*|paracétamol|ibuprof\w*|\w*schlafmittel|\w*schmerzmittel|fiebermittel|somnif\w*|somníf\w*|codeína|(?:ال)?(?:أنسولين|انسولين|شراب|حبوب|أقراص|حبة|حبات|جرعة|كودايين|كوديين|باراسيتامول|إيبوبروفين|منوم\w*|حبوب\w*|أدوية|دواء|قطرات)")


CHOCOLATE = re.compile(r"\b(?:tablettes? de chocolat|tabletas? de chocolate)\b", re.I)
# The small ones: "Der Kleine hat ...", "Le petit a ...".
LITTLE = _words(r"(?:der|die|das|den|dem|unser\w*|mein\w*) kleine?[nr]?|(?:le|la|notre) petite?|(?:el|la|mi) pequeñ[oa]|(?:ال)?صغيرة?|ابن(?:نا|ي|ه|ها)|بنت(?:نا|ي|ه|ها)|ابنت(?:نا|ي|ه|ها)|the little one")
# What nobody worries about, when the AI answers it in its own words.
GLAD = _words(r"happy|glad|loves?|likes?|enjoy\w*|laugh\w*|proud|birthday|won|funny|fun|great|well|better|fröhlich|glücklich|freut|lieb\w*|mag|lacht|stolz|geburtstag|gewonnen|lustig|toll|super|gut|besser|content\w*|heureu\w*|adore|aime|rit|fier|fière|anniversaire|gagné|drôle|bien|mieux|feliz|contento|contenta|encanta|gusta|ríe|orgullos[oa]|cumpleaños|ganó|ganado|divertid[oa]|mejor|سعيدة?|يحب|تحب|يضحك|تضحك|فخورة?|عيد ميلاد|فاز|فازت|بخير|أفضل")


def worry(text: str) -> bool:
    """Under the AI's own words to something told about a person the line stands too, unless it is plainly good news. "Not well" is none."""
    return bool(not GLAD.search(text) or NEVER.search(text) or TROUBLE.search(text) or REMEDY.search(text))


# An order to Yusri: "remind Mia", "trag für Opa ein".
ORDERS = re.compile(r"^(?:(?:please|bitte|s'il te plaît|por favor|من فضلك) )?(?:add|put|buy|remind|delete|remove|cancel|book|move|plan|write|sing|make|give me|explain|translate|calculate|play|send|turn|start|read|let me|help me|sing\w*|mach\w*|gib mir|erzähl\w*|tell me|erklär\w*|übersetz\w*|rechne|spiel\w*|schick\w*|lies|lass uns|hilf mir|kauf\w*|setz\w*|lösch\w*|entfern\w*|erinner\w*|trag|schreib\w*|buch\w*|kündig\w*|plan\w*|verschieb\w*|"
                    r"chante\w*|raconte\w*|explique\w*|traduis|envoie|aide-moi|canta\w*|cuéntame|explica\w*|traduce|envía|ayúdame|غن\w*|اشرح|ترجم|أرسل|ساعدني|ajoute\w*|achète\w*|rappelle\w*|supprime\w*|annule\w*|note\w*|añade|compra|recuérda\w*|borra|cancela|anota|apunta|أضف|اضف|اشتر|اشتري|ذكر\w*|ذكّر\w*|احذف|ألغ\w*|سجل)(?!\w)", re.I)


def fits(text: str, action: str, product: str | None, family: list[str], medical, about_health) -> bool:
    """Whether this action's answer or form suits the sentence. `medical` and `about_health` are Ask's own rules."""
    if action not in FORMS | ANSWERS | PLANS:
        return True
    said = text.strip()
    named, person = _person(said, family)
    if action in PLANS:
        if person and NEVER.search(said) and not (re.search("[?؟¿]", said) or ASKS.search(said) or PLANNED.search(said)):
            return False  # "asleep since noon and does not wake": the time in it makes it no question about the day
        return bool(not person and not UNNAMED.search(said) or re.search("[?؟¿]", said) or ASKS.search(said) or PLANNED.search(said) or " " not in said
                    or CLOCK.search(said) or _has_time(said))
    if product and len(product.split()) <= 2 and (RELATIVE.search(product) or named and named.search(product)):
        return False  # nobody is put into the stock
    if person and TROUBLE.search(said):
        return False
    if person and action in FORMS and TAKES.search(said) and (medical(said) or REMEDY.search(said)) and not CHOCOLATE.search(said) and not (GOT.search(said) or PUT.search(said) or LISTED.search(said) or EXPIRY.search(said)):
        return False  # a medicine somebody ate, drank or sucked is not the stock's, however empty the bottle is
    if person and action not in ANSWERS and len(said.split()) <= 8 and (note := NOTE.match(said) or OWNED.match(said)):
        thing = note["thing"]
        if not (SOMEBODY.search(thing) or named and named.search(thing) or NO_THING.search(thing)):
            return True
    if action in ANSWERS:
        if STOCK.search(said) or EXPIRY.search(said):
            return True
        if person:
            return False
        # "Milk", "still milk there": only the thing itself, or two words with it.
        return bool(re.search("[?؟¿]", said) or QUESTION.search(said)) or len(said.split()) <= (len(product.split()) if product else 1) + 2
    got, put = GOT.search(said), PUT.search(said)
    if not person:
        return not about_health(said) or bool(got or put or LISTED.search(said))
    if action == "shopping_add" and (LISTED.search(said) or OUT.search(said)) or EXPIRY.search(said) or EMPTY.search(said):
        return True
    if VAGUE.search(said):  # somebody who eats "something", or nothing at all, is no entry of the stock
        return bool(got)
    food = CHOCOLATE.sub(" ", said)  # a bar of chocolate is no tablet
    return bool(got or put or not medical(food) and USED.search(said))
