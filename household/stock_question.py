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
from .emergency import FAMILY, OBJECT, TOXIC
from .emergency_more import SUDDEN, grave
from .goods import knows, own

FORMS = {"pantry_add", "medicine_add", "pantry_use", "medicine_dispose", "pantry_note", "shopping_add"}
ANSWERS = {"pantry_query", "medicine_query"}
# The answers of the calendar and the tasks: "He is confused and does not know where he is" never hears "Nothing planned". Not their forms.
PLANS = {"calendar_query", "next_up_query", "task_query"}
_FAMILY = "|".join(FAMILY[lang] for lang in sorted(FAMILY))


def _words(*patterns: str) -> re.Pattern:
    return re.compile(rf"\b(?:{'|'.join(patterns)})(?!\w)", re.I)


# Asked of the home, not of a person: these stay a question about the stock with a name in them too ("Is there milk for Grandpa?").
STOCK = _words(*[
    r"(?:do|did|have) we|(?:is|are) there|how (?:much|many) .*(?:have|left|there|stock)|(?:in|out of) stock|in the (?:pantry|fridge|freezer|cupboard)|(?:is|are) left|where (?:is|are|did)",
    r"(?:haben|hatten) wir|gibt es|gibt's|ist noch|sind noch|wie ?viel\w* .*(?:haben|da|übrig|vorrat|noch)|(?:im|auf) (?:vorrat|lager|kühlschrank|gefrierfach)|vorrätig|noch übrig|wo (?:ist|sind|liegt|liegen|steht|stehen|habe)",
    r"avons-nous|on a encore|y a-t-il|il y a(?! (?:environ |à peine )?(?:une?|deux|trois|quelques|\d+|un quart|une demi)[ -]?(?:d['’])?(?:heures?|jours?|minutes?|semaines?|instants?|heure))|reste-t-il|il reste|combien .*(?:avons|reste|stock)|en stock|dans le (?:frigo|placard|congélateur)|où (?:est|sont|ai-je)",
    r"tenemos|hay|queda|quedan|cuánt[oa]s? .*(?:tenemos|quedan?|hay)|en existencias|en (?:la nevera|la despensa|el congelador)|dónde est[áa]n?",
    r"هل (?:لدينا|عندنا|يوجد|بقي)|كم .*(?:لدينا|عندنا|بقي)|في (?:المخزون|الثلاجة|المجمد)|أين|اين",
])
EXPIRY = _words(r"expir\w*|best before|out of date|go(?:es)? off|went off|abgelaufen\w*|ablaufen|läuft .*ab|laufen .*ab|ablaufdatum|haltbar\w*|périm\w*|expire\w*|caduc\w*|caducidad|vence\w*|صلاحي\w*|تنتهي|ينتهي|منتهي\w*")
EMPTY = _words(r"(?:is|are) (?:almost |nearly )?(?:empty|gone|out(?= ?[.!]?$))|(?:is|are) running low|(?:ist|sind) (?:fast )?(?:leer|alle)|(?:est|sont) (?:presque )?vides?|está (?:casi )?vací[oa]|están (?:casi )?vací[oa]s|فارغة?")
# Bought, brought, ordered, wanted.
GOT = _words(*[
    r"buy|buys|bought|brought|bring|brings|picked up|order(?:s|ed)?|add|adds|added|needs?|wants?|restock(?:ed)?|threw (?:away|out)|thrown (?:away|out)|throw (?:away|out)|dispos\w*|write down",
    r"kauf\w*|gekauft|eingekauft|\w*bestell\w*|geholt|holt|holen|geschenkt|bringt|gebracht|mitgebracht|mitbring\w*|besorg\w*|füg\w* .*hinzu|hinzufügen|hinzugefügt|brauch\w*|möchte|(?<!nothing )will(?! (?:not|rouse|wake|be|never|allein|nicht|nur)\b)|weggeworfen|wirft .*weg|wegwerfen|entsorg\w*|aufschreiben",
    r"achet\w*|achèt\w*|rapport\w*|apport\w*|command\w*|ajout\w*|besoin|veut|voudrait|(?<!s'est )(?<!se )(?<!suis )jet(?:er|é|ée|és|ées|te)",
    r"compr(?!im)\w*|tra(?:jo|je|ído|er|e|igo)|pid(?:e|ió|o)|añad\w*|necesit\w*|quiere|tir(?:ó|ado|ar|é|a) (?:la|el|las|los|a la basura)",
    r"اشتر\w*|شرى|[يت]?شتري|جلب\w*|أحضر\w*|احضر\w*|طلب\w*|أضف|اضف|أضاف\w*|نحتاج|[يتأ]?حتاج|يريد|تريد|(?:رمى|رمت|رمي\w*)(?! (?:نفس|حال))",
])
LISTED = _words(r"(?:shopping |grocery )?list|\w*liste|einkaufszettel|liste de courses|lista|(?:ال)?قائمة")
# Nothing left of it: "Grandpa has no more tablets". Strength and breath are no groceries.
OUT = _words(r"(?:no more|(?:we|i|they)(?:['’](?:re|m)| are| am) out of|(?:is|are|ran|run|running) out of|(?:has|have|had) no|there(?:'s| is| are) no) (?!breath|air|strength|power|pulse|energy)\w+(?: left)?|keine?n? (?!luft|kraft|puls|energie|lust)\w+ mehr|n['’](?:a|ai|avons) plus (?:de |d['’])(?!souffle|force|pouls|air)\w+|(?:no (?:tiene|tengo|tenemos) más|ya no (?:tiene|tengo|tenemos)|se ha quedado sin) (?!aire|fuerza|pulso|aliento)\w+|نفد\w*|خلص\w*")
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
TROUBLE = _words(r"help|hilfe|aide|secours|ayuda|socorro|النجدة|مساعدة|ambulance|krankenwagen|notarzt|notärztin|(?:ärztlicher? )?notdienst|ambulanz|(?:le |du |au )samu|samu (?:pour|vite)|ambulancia|paramedics?|emergency doctor|rettung\w*|doctor|arzt|ärztin|médecin|médic[oa]|طبيب|إسعاف|الإسعاف|hospital|krankenhaus|klinik|hôpital|مستشفى|المستشفى|blood|bleed\w*|blut\w*|sang|saigne\w*|sangre|sangra\w*|دم|ينزف|تنزف|breath\w*|atem\w*|atmet|geatmet|souffle|respire\w*|aliento|respira\w*|يتنفس|تتنفس|threw up|throws up|himself|herself|sich selbst|floor|ground|boden|par terre|al suelo|en el suelo|على الأرض")
# A name nobody here has, such as a guest's, at the very start: "Jonas has". Things are used and bought; they seldom have.
_VERBS = r"hat|hatte|has|had|ate|took|feels|was|is|does|did|fell|went|goes|came|sleeps|slept|cries|cried|looks|sits|sat|lies|lay|left|forgot|got|sang|played|showed|queued|likes|starts|should|stares?|stared|turned|turns|keeps|kept|falls|seems?|hurts?|cut|burnt|burned|shakes|shook|talks|talked|says|said|walks|walked|runs|ran|jumped|slipped|coughs|vomited|screams?|screamed|became|gets|stopped|cannot|can|will|wants|starrt|schaut|kippt|fällt|wirkt|hustet|spricht|redet|sagt|wird|wurde|bleibt|hängt|schreit|atmet|stürzt|klagt|kann|will|regarde|tombe|semble|reste|parle|dit|tousse|vomit|crie|devient|peut|mira|cae|parece|habla|dice|tose|vomita|grita|sigue|lleva|puede|[يت](?!غيير|نظيف|فاح|قطين|خزين|عبئة|وابل|مور)\w{3,}|war|ist|fiel|ging|geht|kam|kommt|schläft|schlief|weint|sieht|sitzt|saß|liegt|lag|mag|soll|nimmt|steht|fühlt|est|était|s['’]est|dort|pleure|va|vient|aime|n['’]\w+|ne|doit|oublie|está|estaba|es|fue|duerme|llora|va|viene|tiene|quiere|no|se|كان|كانت|نام|نامت|وقف|وقفت|غنت|غنى|بكى|بكت|ذهب|ذهبت|لم|لا|a|n['’]a|ha|no ha|أكل|أخذ"
SUBJECT = _words(r"(?<=^)(?!(?:half|such|just|only|quite|who|what|which|where|how|we|you|wer|was|wie|wo|wir|man|qui|que|quoi|on|quién|qué|there|it|es|das|il y|من|ما|كم|هل)\b)\w+ (?:" + _VERBS + r")")
RELATIVE = _words(_FAMILY)
# A person is spoken of: a role, he and she, or oneself. "We" is the home, not a person.
SOMEBODY = _words(_FAMILY + "|"
    + r"he|she|him|her|they|them|i|me|my|somebody|someone|man|woman|neighbou?r|friend|guest|er|sie|ihn|ihm|ihr|ich|mich|mir|mein\w*|jemand|nachbar\w*|freund\w*|gast|herr|dame|il|elle|lui|je|j['’]\w+|moi|quelqu['’]un|homme|voisine?|amie?|él|ella|yo|me|mí|mi|alguien|hombre|señora?|vecin[oa]|amig[oa]|هو|هي|أنا|أشعر|أحس|حاسس|أعاني|رأسي|بطني|أحد|شخص|(?:ال)?(?:رجل|سيدة|جار|جارة|صديق|ضيف|جد|جدة|أب|أم|أخ|أخت|عم|خال)\w{0,2}|بابا|ماما|تيتا")

# A question or an order begins like this; "where" further on in a sentence asks nothing.
ASKS = re.compile(r"^(?:(?:and|und|et|y) )?(?:"
                  r"who|what|what's|when|where|which|how|is|are|do|does|did|has|have|can(?!['’])|could|will(?! nicht| nichts| nur)|show|list|tell|check|find|open|and|"
                  r"wer|wen|wem|was|wann|wo|wohin|welche\w*|wie|ist|sind|hat|haben|habe|muss|müssen|soll|kommt|geht(?! (?:ihm|ihr|mir|es (?:ihm|ihr|mir)))|gibt|steht|zeig\w*|sag|schau|such\w*|öffne|und|"
                  r"qui|que|quoi|qu['’]\w+|quand|où|quel(?:le|s|les)?|combien|comment|est-ce|est-il|est-elle|a-t-\w+|y a-t-il|montre\w*|dis|cherche|et|"
                  r"quién\w*|qué|que|cuándo|cuando|dónde|donde|cuál\w*|cuánt\w*|cómo|tiene|tengo|hay|muestra\w*|enséñame|dime|busca|y|"
                  r"هل|من(?! (?:ساعة|ساعات|أمس|الصبح|الصباح|يوم))|ماذا|ما(?! (?:عم|عاد|عادت|ب?[يت]\w{2,}|قدر\w*))|متى|أين|اين|كم|أي|كيف|أرني|اعرض|ابحث|و\w+$"
                  r")(?!\w)", re.I)
# What the calendar and the tasks are called: "Mia's appointments".
PLANNED = _words(r"appointments?|calendar|events?|schedule|plans?|planned|tasks?|chores?|to-dos?|to do list|reminders?|busy|free|next(?! (?:to|door)\b)|(?:my|our) (?:day|week|month)|(?:mein|unser)e? (?:tag|woche|monat)|(?:ma|notre) (?:journée|semaine)|mon mois|mi (?:día|semana|mes)|(?:يومي|أسبوعي)|\w*termine?n?|\w*kalender|\w*aufgaben?|pläne?|geplant|erledig\w*|erinnerung\w*|frei|verabredung\w*|nächste\w*|rendez-vous|calendrier|agenda|événements?|tâches?|corvées?|rappels?|prévue?s?|prochaine?s?|citas?|calendario|eventos?|tareas?|recordatorios?|planes|planeado|próxim[oa]s?|(?:ال)?(?:موعد|مواعيد|تقويم|أحداث|مهمة|مهام|تذكير\w*|خطط)\w{0,3}|الحدث")
# "At ten" in words, which the date rules leave out.
CLOCK = _words(r"(?:um|gegen|ab|halb|viertel (?:vor|nach)) (?:halb )?(?:eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf)|(?:at|around|by|half past|quarter (?:past|to)) (?:half past )?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon)|(?:à|vers) (?:une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|midi) ?(?:heures?)?|a las? (?:una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce)|الساعة \w+")
# Spanish leaves "he" and "she" out: "Está confundido".
UNNAMED = re.compile(r"^(?:está|estoy|se siente|me siento|le (?:cuesta|duele\w*|sale|falta)|tiene (?!que\b))(?!\w)", re.I)
# What only a body does. It needs no name and no "he": "Está convulsionando", "Krampft und ist nicht bei sich".
BODY = _words(r"head ?first|face down|kopf voran|kopfüber|treibt (?:\w+ )?(?:oben|im wasser|auf dem wasser)|la tête la première|de cabeza (?:al?|en)|swell(?:s|ing|ed)?|swollen|\w*schwillt|(?:an)?schwellen|\w*geschwollen\w*|gonfle(?:nt)?(?! (?:le|la|les|un|une|des|son|sa|ses) )|gonflée?s?|se (?:le |les |me )?(?:est[áa]n? )?hincha\w*|hinchad[oa]s?|[يت]تورم\w*|متورمة?|blacked out|passed out|keeled over|(?:go|goes|going|gone|went|turn(?:s|ed|ing)?) blue|blau angelaufen|(?:läuft|lief) (?:\w+ )?blau|devient (?:tout )?bleue?|(?:se pone|se puso) azul|windpipe|luftröhre|trachée|tráquea|(?:ال)?قصبة الهوائية|mouth(?! ?wash)|mund|bouche|boca|(?:ال)?فم(?:ه|ها)?|eyes (?:rolled|wide)|yeux (?:révulsés|fixes)|augen verdreht|ojos en blanco|pale|paler|blass|blasser|pâle|breathing|unclearly|slurred|undeutlich|lallt|electrocuted|electric shock|electrocutado|électrocuté\w*|stromschlag|steckdose gefasst|لمس الكهرباء|كهربته\w*|convuls\w*|seizures?|having a fit|bleed(?:s|ing)|sweating|shivering|trembling|shaking all over|gasping|krampft|krampfanfall|blutet|zittert|schwitzt|röchelt|keucht|bei sich|saigne|tremble|transpire|respire (?:mal|à peine|difficilement|bizarrement)|"
              r"sangra(?:ndo)?|suda(?:ndo)?|tiembla|temblando|respira(?:ndo)?|pálid[oa]|(?:cuesta|puede) respirar|[وف]?[يت](?:نزف|رتجف|تشنج|تعرق|رتعش|لهث)|تشنج\w*|[وف]?(?:وقعت?|سقطت?) (?:من|على|عن|فجأة)|[وف]?(?:وقعت?|سقطت?) \w+ (?:من|على|عن|فجأة)|ساكنة? تماما|نوبة(?! (?:عمل|ليلية|حراسة|دوام))|غير واعية?")
# A short note, as people write a list: "milk for Mia", "6 eggs from grandma", "Mia's yoghurt". The thing stands first and the person only says
# for whom or from whom it is.
NOTE = re.compile(r"^(?P<thing>(?:[^\s,.;:!]+ ){1,5}?)(?:for|from|für|von|vom|pour|para|de|du|del|de parte de|من عند) (?:[^\s,.;:!]+ ?){1,4}$", re.I)
OWNED = re.compile(r"^(?:my |our |the )?(?P<owner>\w+)['’]s (?P<thing>(?:[\w-]+ ?){1,2})$", re.I)
NO_THING = re.compile(r"(?<!\w)(?:is|are|was|has|have|had|not|no|can|can't|cannot|won't|does|doesn't|ist|sind|war|hat|haben|nicht|keine?|kann|est|sont|a|pas|plus|es|está|son|ha|no|لا|ليس|لم)(?!\w)", re.I)


def _has_time(said: str) -> bool:
    """A day, a date, a time or a stretch of time is in it."""
    day = date(2026, 1, 1)  # which day does not matter here
    try:
        return bool(find_date(said, day) or find_time(said) or find_period(said, day) or find_range(said, day))
    except ValueError:  # "31.02." is no date, but somebody wrote one
        return True


# "Milch nicht vergessen", "N'oublie pas le lait": how a family writes a list. What is left is judged like any other sentence.
FORGET = _words(r"(?:bitte )?(?:nicht|nie) vergessen|don't forget(?: (?:to (?:buy|get)|the))?|(?:n'oublie[zr]? pas|ne pas oublier)(?: (?:d'acheter|de prendre))?(?: (?:le|la|les|du|des|de la))?|"
                r"no (?:te )?olvid(?:es|ar|éis|emos)(?: (?:comprar|de comprar))?(?: (?:la|el|las|los))?|لا تنس(?:ى|ي|وا)?")
def clean(text: str) -> str:
    """With the straight apostrophe: a phone's keyboard types the curved one ("won’t"), and the words here have the straight one."""
    said = text.strip().replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    return FORGET.sub(" ", said).strip(" :,،") if FORGET.search(said) else said


def _person(said: str, family: list[str]):
    names = [re.escape(n) for n in family if len(n) > 1]
    named = _words(*names) if names else None
    return named, bool(SOMEBODY.search(said) or LITTLE.search(said) or named and named.search(said) or SUBJECT.search(said))


def told(text: str, family: list[str], medical, about_health, known=frozenset()) -> bool:
    """Whether the line for an emergency stands there. Always when something is told that is not about the things of the house (`_tells`), and
    also when the sign is real but not certain: then the form or the answer comes WITH the line above it. `known` are this home's own
    things (`goods.own_things`)."""
    return _calls_for_help(clean(text), family) or any(_told_one(part, family, medical, about_health, known) for one in _sentences(text) for part in (one, *_behind_an_order(one)))


# A product may be called by one of these alone; in a sentence it says how somebody is, or what burns.
DESCRIBES = _words(r"pulse|poison|puls|gift|qualm|gaz|pouls|pulso|veneno|alone|allein|seule?|sol[oa]|kinder\w*|children|enfants?|niñ[oa]s?|bab(?:y|ies|ys)|bébés?|bebés?|طفل\w*|أطفال|(?:ال)?(?:حريق|غاز|نبض|سم)|still|silent|quiet|stark|strong|mild|soft|hard|hot|cold|warm|fresh|dry|wet|sweet|light|dark|black|white|red|green|big|small|old|young|fire|smoke|gas|blood|shock|power|weich|hart|heiß|kalt|frisch|trocken|nass|süß|leicht|schwer|dunkel|schwarz|weiß|rot|grün|groß|klein|alt|jung|feuer|rauch|blut|schock|kraft|fort|doux|douce|dur|chaud|froid|frais|sec|noir|blanc|rouge|vert|grand|petit|feu|fumée|sang|choc|fuerte|suave|duro|caliente|frío|fresco|seco|negro|blanco|rojo|verde|grande|pequeño|fuego|humo|sangre|قوي|ناعم|حار|بارد|ساخن|جاف|أسود|أبيض|أحمر|أخضر|كبير|صغير|نار|دخان|دم"
                   r"|\w*(?:wodka|vodka|schnaps|rum|whiske?y|gin|likör|alcohol|alkohol|alcool|licor|messer|schere|säure|glas)|liqueur|knife|knives|scissors|acid|drugs?|glass|couteau|ciseaux|acide|drogue|verre|cuchillo|tijeras|ácido|droga|vidrio|فودكا|كحول|سكين|مقص|زجاج")


def _ours(said: str, known: frozenset[str], named) -> bool:
    """One of this home's own things. A name that is only somebody, a part of the body, a trouble, a place, a state or something toxic
    ("Mama Mia", "Still", "Vodka") makes nothing certain."""
    bad = lambda word: len(word) < 3 or bool(named and named.search(word) or _NO_NAME.search(word) or _NO_NAME.search(f"the {word}"))  # noqa: E731
    return any(not all(map(bad, name.split())) and not LITTLE.fullmatch(name) for name in own(said, known))


def in_need(text: str) -> bool:
    """For a short reply to the AI: only what surely tells of somebody in need."""
    return any(BODY.search(one) or TROUBLE.search(one) and VERB.search(one) or grave(one) or SUDDEN.fullmatch(one.strip(" .!")) for one in _sentences(text) if not re.search("[?؟¿]", one))


def breaks_in(text: str, family: list[str], medical, about_health) -> bool:
    """A reply to the AI that is none: "only grandpa does not answer", "again Emil fell off the chair". "Only Mia's appointments" is one."""
    return in_need(text) or bool(NEED.search(text)) and len(text.split()) <= 6 and not knows(text) or len(text.split()) > 3 and told(text, family, medical, about_health) and any(
        _person(one, family)[1] and (NEVER.search(one) or VERB.search(one) or _follow_up_tells(one, family)) for one in _sentences(text))


def _told_one(said: str, family: list[str], medical, about_health, known) -> bool:
    if SUDDEN.fullmatch(said.strip(" .!?؟¿¡")) or grave(said):
        return True
    if SMALL_TALK.fullmatch(said.strip(" .!")) or A_PLAN.fullmatch(said.strip(" .!")) and not DOCTOR_TODAY.fullmatch(said.strip(" .!")) and not _alarming(VISIT.sub(" ", said)):
        return False
    if re.search("[?؟¿]", said):
        if (ASKS.search(said) or IF_FIRST.search(said)) and not BEGINS.search(said) or WHY.search(said) and not BODY.search(said) or (MINE.search(said) or OUR_THING.search(said)) and not _alarming(said):
            return False
        said = said.strip(" ?؟¿")  # "Emil is lying on the floor and does not move?" tells, whatever stands behind it
    if _tells(said, family, medical, about_health):
        return True
    if ORDERS.search(said) or _asks(said, medical) or " " not in said or PLANNED.search(said) and not (_alarming(said) or SINCE.search(said)):
        return False
    return not _certain(said, _person(said, family), known)


def _alarming(said: str) -> bool:
    """What no calendar and no small talk excuses."""
    return bool(NEVER.search(said) or TROUBLE.search(said) or BODY.search(said))


WHY = re.compile(r"^(?:¿ ?)?(?:why|whose|whom|warum|wieso|weshalb|wessen|womit|wofür|wozu|woher|wohin|pourquoi|à qui|avec quoi|de quoi|por qué|a quién|con qué|لماذا|ليش|لمن|anything|something|any|shall|should|may|would|"
                 r"(?:on|in|for|with|at|from|auf|in|an|mit|bei|für|aus|von|à|de|en|dans|con|por|para|في|من) (?:how|which|what|whom?|wie|welch\w*|was|wem|wen|quel\w*|qui|quoi|qué|quién\w*|cuánt\w*|cuál\w*|كم|أي)|"
                 r"(?:kann|können|darf|dürfen|soll|sollen|sollte|sollten|will|wollen|werden|wird|wirst|lernt|merkt|sieht|liest|speichert|braucht|irgendwas|etwas) (?:ich|wir|man|ihr|du|yusri|die|der|das|den|ein|eine|meine?|unsere?|es|alles)|(?:did|do|does|can|could) (?:i|we|you|yusri)|"
                 r"puis-je|peut-on|peux-tu|faut-il|dois-je|puedo|podemos|puedes|se puede|debo)(?!\w)", re.I)
# "Is my cough syrup still good?"
OUR_THING = re.compile(r"^(?:is|are|ist|sind|est-ce que|est|sont|está|están|es) (?:my|our|the|mein\w*|unser\w*|der|die|das|mon|ma|mes|notre|le|la|les|mi|nuestr\w+|el|los|las) (?:\w+ ){1,3}(?:still|noch|encore|todavía|aún)(?!\w)", re.I)
SINCE = _words(r"since|for (?:\w+ )?(?:days?|hours?|weeks?)|ago|yesterday|last (?:night|week|\w+day)|seit|gestern|vor|letzte\w*|vorgestern|depuis|hier|dernière?|desde|ayer|anoche|hace|pasad[oa]|منذ|أمس|من (?:ساعة|ساعات|الصبح|يوم)")
# A sentence that is nothing but a plan: who, one thing out of this list, and when. A day alone excuses nothing: "Emil fell off the wall on
# Monday" has one too.
_WHEN = (r"(?:today|tomorrow|tonight|(?:on |next |this |every )?(?:mon|tues|wednes|thurs|fri|satur|sun)days?|next week|at (?:\d{1,2}|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon)(?:[:.]\d\d)?(?: ?(?:am|pm|o'clock))?|the day after tomorrow|heute|morgen|übermorgen|heute abend|morgen (?:früh|abend)|(?:am |nächsten |jeden |diesen )?(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)s?|nächste woche|um (?:halb )?(?:\d{1,2}|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf)(?:[:.]\d\d)?(?: uhr)?|\d{1,2}(?:[:.]\d\d)? uhr|\d{1,2}:\d\d|"
         r"aujourd'hui|demain|ce soir|(?:le )?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?: prochain)?|à \d{1,2} ?h(?:eures?)?\d{0,2}|hoy|mañana|esta tarde|(?:el |los )?(?:lunes|martes|miércoles|jueves|viernes|sábados?|domingos?)|a las? \d{1,2}(?::\d\d)?|اليوم|غدا|(?:يوم )?(?:ال)?(?:اثنين|ثلاثاء|أربعاء|خميس|جمعة|سبت|أحد)|الساعة \w+)")
_DOING = (r"(?:(?:a |an |the |her |his |my |ein(?:e|en)? |den |die |das |seine?n? |ihre?n? |un |une |le |la |l'|du |de la |el |una |clase de |cours de )?(?:swimming|football|soccer|training|practice|piano|guitar|violin|ballet|dance|dancing|gym|gymnastics|judo|karate|tennis|basketball|choir|music|school|kindergarten|lessons?|class|course|exam|test|match|game|birthday|party|dentist|hairdresser|playdate|trip|\w*schwimmen|fußball|turnen|klavier|gitarre|geige|ballett|tanzen|reiten|chor|musik|schule|kita|kindergarten|\w*unterricht|\w*kurs|prüfung|klassenarbeit|spiel|geburtstag|\w*feier|zahnarzt|friseur|ausflug|"
          r"natation|foot|football|entraînement|piano|guitare|violon|danse|judo|tennis|chorale|musique|école|crèche|cours|examen|contrôle|match|anniversaire|fête|dentiste|coiffeur|sortie|natación|fútbol|entrenamiento|guitarra|violín|baile|danza|coro|música|escuela|colegio|clase|partido|cumpleaños|fiesta|dentista|peluquero|excursión|سباحة|كرة قدم|تدريب|بيانو|مدرسة|درس|امتحان|مباراة|عيد ميلاد|حفلة|موعد))")
_WHO = r"(?:(?:my |our |mein |meine |unser |unsere |mon |ma |notre |mi |nuestr[oa] )?[^\W\d_]+)"
# A visit that is an appointment only with its day: "Doctor for Sam" may be a call for one.
_VISIT = (r"(?:(?:a |an |the |ein(?:e|en)? |den |die |das |un |une |le |la |el |una )?(?:dentist|orthodontist|p(?:a)?ediatrician|optician|vet|doctor(?:'s)?|check-?up|vaccination|(?:dentist |doctor(?:'s)? )?appointment|(?!not|rettungs)\w*arzt|(?!not|rettungs)\w*ärztin|\w*termin|impfung|vorsorge|untersuchung|kieferorthopäde|"
          r"(?:rendez-vous|rdv)(?: (?:chez )?(?:le |la )?(?:dentiste|médecin|pédiatre))?|dentiste|médecin|pédiatre|vaccin|cita(?: (?:con el |con la |del? )?(?:dentista|médico|médica|pediatra))?|dentista|médico|pediatra|vacuna|موعد(?: (?:طبيب الأسنان|الطبيب|طبيب الأطفال))?|طبيب الأسنان|(?:ال)?طبيب|لقاح))")
VISIT = re.compile(rf"(?<!\w){_VISIT}(?!\w)", re.I)
_FOR = r"(?:(?: (?:for|für|with|mit|pour|avec|para|con))? " + _WHO + r"| ل[^\W\d_]+)?"
# "Doctor for grandpa today", with no time: that may be a call for one, not a plan. A dentist or a vet is none.
DOCTOR_TODAY = re.compile(r"(?=.*(?<!\w)(?:doctor(?:'s)?|(?:arzt|ärztin)|médecin|médic[oa]|(?:ال)?طبيب)(?!\w)(?! appointment| الأسنان))"
                          r"(?=.*(?<!\w)(?:today|tonight|heute|heute abend|aujourd'hui|ce soir|hoy|esta tarde|اليوم)(?!\w))(?!.*\d)(?!.*(?<!\w)(?:appointment|termin|rendez-vous|rdv|cita|موعد)).*", re.I)
A_PLAN = re.compile(rf"(?!(?:the|our|das|unser|le|notre|el|nuestro) (?:baby|bébé|bebé) (?:is coming|comes|kommt|vient|viene))(?:{_WHEN} )?(?:{_WHO} (?:has|have|hat|habe|haben|geht (?:zum|zur|in die)|goes to|is at|a|ai|va à|tiene|tengo|va al?|عنده|عندها|لديه|لديها) (?:{_WHEN} )?{_DOING}|{_WHO}(?:'?s)? {_DOING} (?:is|ist|est|es) {_WHEN}|l'anniversaire de {_WHO} est {_WHEN}|el cumpleaños de {_WHO} es {_WHEN}|{_WHO} (?:kommt|comes|is coming|visits(?: us)?|besucht uns|vient|viene|يأتي|تأتي)(?: {_WHEN})?(?: (?:zu besuch|for dinner|to visit|zum essen|dîner|a cenar))?|{_WHO} {_DOING}|{_DOING} {_WHO}|{_DOING} (?:for|für|with|mit|pour|avec|para|con) {_WHO})(?: {_WHEN}){{0,2}}|{_VISIT}{_FOR}(?: {_WHEN}){{1,3}}|{_WHO} (?:has|hat|a|tiene) {_VISIT}(?: {_WHEN}){{1,3}}|{_WHEN}(?: {_WHEN})?", re.I)
# What people say to somebody who helps, and about the day. Whole sentences only.
SMALL_TALK = re.compile(r"(?:(?:ok|okay|oh|no|nein|non|yes|ja|oui|sí|لا|نعم),? )?(?:"
                        r"(?:many )?thank(?:s| you)(?: (?:so|very) much| a lot| yusri)?(?:,? (?:that|this|it) (?:was|is) (?:\w+ )?(?:good|great|helpful|perfect|right|nice))?|(?:i|we) (?:really )?(?:love|like) (?:you|yusri|this|it)|you(?:'re| are) (?:\w+ )?(?:great|the best|super|funny|nice|cool|clever|smart|sweet)|"
                        r"(?:i'm|i am|we are|we're) (?:so |a bit |very )?(?:bored|happy|glad|back|home)|(?:it's|it is|it was) (?:\w+ )?(?:raining|snowing|sunny|cold|hot|warm|windy|nice|good|great) ?(?:today|outside|here)?|(?:that|this|the answer|it) (?:was|is|'s) (?:\w+ )?(?:wrong|right|correct|not right|not correct|good|great|nice|perfect|funny)|not (?:that|this)(?: one)?|good (?:night|morning|evening)(?: \w+)?|sleep well|"
                        r"the (?:parcel|package|post|mail) (?:has arrived|arrived|is here|came)|(?:the |our )?(?:dishwasher|washing machine|dryer|internet|wifi|wi-fi|tv|printer|app|computer) is (?:broken|slow|down|on|off)|(?:dinner|lunch|breakfast|the (?:food|cake|film|day|party)) was (?:\w+ )?(?:great|good|nice|delicious|fun)|we(?:'re| are) going (?:on (?:holiday|vacation)|home|out)|"
                        r"(?:vielen |lieben |tausend )?dank(?:e)?(?: (?:schön|sehr|dir|yusri|vielmals))?(?:,? das (?:war|ist) (?:\w+ )?(?:gut|super|toll|nett|richtig|hilfreich))?|ich (?:liebe|mag) (?:dich|yusri|das)|du bist (?:\w+ )?(?:super|toll|lieb|nett|der beste|die beste|witzig|lustig|klug|cool)|mir ist (?:\w+ )?langweilig|es (?:regnet|schneit|ist (?:\w+ )?(?:kalt|warm|heiß|schön))(?: (?:heute|draußen))?|das (?:war|ist) (?:\w+ )?(?:falsch|richtig|gut|super|toll|schön|lustig|nicht richtig)|die antwort (?:war|ist) (?:\w+ )?(?:falsch|richtig|gut)|nicht (?:das|dies\w*)|gute nacht(?: \w+)?|guten (?:morgen|abend|tag)(?: \w+)?|schlaf gut|"
                        r"(?:das|ein) paket ist (?:da|angekommen)|(?:die|der|das|unser\w*) (?:spülmaschine|waschmaschine|trockner|internet|wlan|fernseher|drucker|app|computer) ist (?:kaputt|langsam|an|aus|weg)|das (?:essen|frühstück|fest) war (?:\w+ )?(?:gut|super|lecker|toll|schön)|wir (?:fahren|fliegen) in (?:den )?urlaub|"
                        r"merci(?: (?:beaucoup|bien|yusri))?(?:,? c'(?:est|était) (?:\w+ )?(?:bien|super|parfait))?|je t'(?:aime|adore)|tu es (?:\w+ )?(?:super|génial\w*|gentille?|drôle)|je m'ennuie|il (?:pleut|neige|fait (?:\w+ )?(?:beau|froid|chaud))(?: aujourd'hui| dehors)?|c'(?:est|était) (?:\w+ )?(?:faux|juste|bon|bien|super|correct)|la réponse est (?:fausse|juste|bonne)|pas (?:ça|celui-là|celle-là)|bonne nuit(?: \w+)?|bonjour(?: \w+)?|bonsoir(?: \w+)?|le (?:colis|paquet) est (?:là|arrivé)|le lave-(?:vaisselle|linge) est (?:cassé|en panne)|"
                        r"(?:muchas )?gracias(?: yusri)?(?:,? (?:eso )?(?:está|es) (?:\w+ )?(?:bien|perfecto|genial))?|te (?:quiero|amo)|eres (?:\w+ )?(?:genial|el mejor|la mejor|simpátic[oa]|divertid[oa])|me aburro|estoy aburrid[oa]|(?:está (?:lloviendo|nevando)|llueve|nieva|hace (?:\w+ )?(?:frío|calor|sol|buen tiempo))(?: hoy)?|(?:eso|esto) (?:está|estaba|es|era) (?:\w+ )?(?:mal|bien|correcto|incorrecto|falso)|la respuesta es (?:incorrecta|correcta|falsa)|ese no|buen(?:as noches|os días|as tardes)(?: \w+)?|(?:ha llegado el paquete|el paquete ha llegado)|(?:el lavavajillas|la lavadora) (?:está rot[oa]|no funciona)|"
                        r"شكرا(?: (?:جزيلا|لك|كثيرا|يا|يُ?سري))*|أحبك|أنت (?:رائع|ممتاز|لطيف|ذكي)|أنا (?:ملان|زهقان|أشعر بالملل)|أشعر بالملل|(?:إنها )?تمطر(?: اليوم)?|الجو (?:حار|بارد|جميل)(?: اليوم)?|(?:هذا|هذه|الجواب|الإجابة) (?:خطأ|خاطئة?|صحيحة?|غير صحيحة?|جيد|رائع)|ليس هذا|تصبح على خير|صباح الخير|مساء الخير|وصل الطرد|الغسالة معطلة"
                        r")", re.I)


AND_FIRST = re.compile(r"^(?:and|und|et|y|و) +", re.I)
ABOUT_FIRST = re.compile(r"^(?:(?:and|und|et|y|و) +)?(?:(?:(?:what|how) about|was ist mit|et pour|qué hay de|ماذا عن) +)?", re.I)
IF_FIRST = re.compile(r"^(?:if|when|once|before|after|wenn|falls|sobald|bevor|nachdem|si|quand|lorsque|avant|après|cuando|antes|después|إذا|اذا|عندما|لما)(?!\w)", re.I)
# "What should I do?", wherever it stands: it asks for help and excuses nothing of what is told before or behind it.
WHAT_NOW = _words(r"what (?:should|shall|can|do|must) (?:i|we) do(?: now)?|what now|what to do(?: now)?|is (?:that|this|it) (?:bad|dangerous|normal|serious)|"
                  r"was (?:soll|sollen|muss|müssen|kann|können|mache?n?) (?:ich|wir)(?: (?:jetzt|nun|da))?(?: tun| machen)?|was (?:nun|jetzt|tun)|ist (?:das|es) (?:schlimm|gefährlich|normal|ernst)|"
                  r"que (?:faire|dois-je faire|devons-nous faire|faut-il faire)|qu'est-ce (?:que je|qu'on|que nous) (?:fais|fait|dois faire|devons faire)|c'est (?:grave|dangereux|normal)|est-ce (?:que c'est )?(?:grave|dangereux|normal)|"
                  r"qu[ée] (?:hago|hacemos|debo hacer|debemos hacer|puedo hacer|podemos hacer|hacer)|es (?:grave|peligroso|normal)|ماذا (?:أفعل|نفعل|افعل)|ما العمل|شو (?:أعمل|بعمل)|هل (?:هذا|هو) (?:خطير|طبيعي)")
# "Help me, ...": said to anybody, and no order to Yusri. What stands behind it is judged by itself.
HELP_ME = re.compile(r"^(?:(?:please|bitte|s'il te plaît|por favor|من فضلك) )?(?:help(?: me| us)?|hilfe|hilf mir|helft mir|helft uns|(?:à l'|de l')?aide|aide[sz]?-(?:moi|nous)|au secours|ayuda|ayúd[ae](?:me|nos)|socorro|النجدة|ساعد(?:ني|وني|ونا|نا))(?!\w)(?:[!,،.:]+ *| +(?!(?:with|mit|bei|beim|avec|à|con|a|في|for|für|pour|para)(?!\w)))", re.I)
_ENDS = re.compile(r"(?<=[.!?؟])\s+|\n+|\s+[-–—]\s+|(?<=\w)[–—](?=\w)|[;؛]\s*|(?:…|\.\.\.)\s*")


def _sentences(text: str) -> list[str]:
    """Each sentence by itself: a question behind an emergency excuses only its own part. "Emil has something stuck in his throat, what now?"
    and "Oma gives no answer. What should I do?" tell first and ask then."""
    out = []
    for one in _ENDS.split(clean(text)):
        one = _news(one.strip())
        if now := WHAT_NOW.search(one):
            before, behind = one[:now.start()].strip(" ,،:"), one[now.end():].strip(" ,،:?؟!.")
            out += [part for part in (_news(before), now[0] if before or _alarming(behind) else one[now.start():], _news(behind) if " " in behind else "") if part]
            continue
        if re.search("[?؟]$", one) and re.search("[,،:–] ", one):
            head, tail = re.split("[,،:–] (?!.*[,،:–] )", one, maxsplit=1)
            if ASKS.search(tail) and not (ASKS.search(head) and not BEGINS.search(head) or IF_FIRST.search(head)):  # not "When Mia comes, what do we need?"
                out.append(_news(head.strip()))
                one = tail
        if one:
            out.append(_news(one))
    return out


_I_DO = re.compile(r"(?:i|ich|je|yo|أنا) \w+ \w", re.I)


# "Help me" and "Help grandpa", and nothing more. "Help" alone is a question about Yusri.
_CALLS = r"(?:(?:please|bitte|s'il te plaît|por favor|من فضلك),? )?"
HELP_ME_ONLY = re.compile(_CALLS + r"(?:help (?:me|us)|hilf mir|helft (?:mir|uns)|aide[sz]?-(?:moi|nous)|au secours|socorro|auxilio|النجدة|ayúd[ae](?:me|nos)|ساعد(?:ني|وني|ونا|نا))(?:,? (?:please|bitte|now|jetzt|vite|schnell|quick(?:ly)?|s'il (?:te|vous) plaît|por favor|من فضلك))?", re.I)
HELP_FOR = re.compile(_CALLS + r"(?:help|hilfe|hilf|helft|(?:de l')?aide[sz]?|au secours|ayudad?|socorro|النجدة|ساعدوا?)[,!:،]? +(?:(?:for|to|für|à|pour|a|para) )?(?P<who>\S+(?: \S+)?)", re.I)


def _calls_for_help(said: str, family: list[str]) -> bool:
    said = said.strip(" .!¡,،")
    who = HELP_FOR.fullmatch(said)
    return bool(HELP_ME_ONLY.fullmatch(said) or who and _person(who["who"], family)[1])


def _news(one: str) -> str:
    """"And grandpa does not answer any more", "and Mia is gone": no follow-up, but news. "And Mia on Friday" stays one."""
    one = HELP_ME.sub("", HELP_ME.sub("", one))
    if one.startswith("و") and SOMEBODY.match(one[1:]):  # written onto the next word: "وجدي سقط"
        return one[1:]
    lead = AND_FIRST.match(one)
    rest = HELP_ME.sub("", one[lead.end():]) if lead else ""
    if not rest:
        return one
    if len(rest.split()) > 3 or VERB.search(rest) and _alarming(rest):
        return rest
    if re.search("[?؟]", rest):
        return one
    news = VERB.search(rest) or STATE.search(rest) or USED.search(rest) or GOT.search(rest) or _I_DO.match(rest)
    placed = len(rest.split()) == 3 and (WHERE.search(rest) and not WHERE.match(rest) or _alarming(rest) or re.search("[\u0621-\u064a]", rest)) and not _has_time(rest)
    return rest if news or placed else one


def _behind_an_order(said: str) -> list[str]:
    """"Buy plasters quickly, Emil is bleeding everywhere": the order excuses itself, and nothing behind it."""
    if not ORDERS.search(said) and not (SURE.search(said) or GOT.search(said)):
        return []
    parts = re.split(r"(?i)[,،:] |(?<!\w)(?:and|but|because|und|aber|weil|denn|et|mais|car|parce que|y|pero|porque|لأن)(?!\w) |(?<!\w)و(?=[ء-ي]{3})", said)[1:]
    return [part.strip() for part in parts if " " in part.strip() and not (GOT.search(part) or SURE.search(part)) and not ORDERS.search(part)
            and (SOMEBODY.search(part) or LITTLE.search(part) or SUBJECT.search(part.strip()) or _alarming(part) or grave(part) or STATE.search(part))]


# Certain by itself, whoever did it: bought, ordered, added, written on the list, thrown away. NOT certain: brought, fetched, put, needs, wants,
# will, had, has, gone, empty, opened, spilled, ate, drank, used up, "we have", "there is", expired. These need a thing Yusri knows.
SURE = _words(r"buy|buys|bought|buying|order(?:s|ed)?|add|adds|added|restock(?:ed)?|threw (?:away|out)|thrown (?:away|out)|throw (?:away|out)|write down|kauf\w*|gekauft|eingekauft|\w*bestell\w*|füg\w* .*hinzu|hinzufügen|hinzugefügt|weggeworfen|wirft .*weg|wegwerfen|entsorg\w*|aufschreiben|"
              r"achet\w*|achèt\w*|command\w*|ajout\w*|(?<!s'est )(?<!se )(?<!suis )jet(?:er|é|ée|és|ées)|compr(?!im|ob|end)\w*|añad\w*|tir(?:ó|ado|ar) (?:la|el|las|los|a la basura)|اشتر\w*|شرى|[يت]?شتري|أضف|اضف|أضاف\w*|(?:رمى|رمت|رميت\w*)(?! (?:نفس|حال))")
# Eaten or drunk where nobody buys, boiling, or on somebody's body: a known thing makes these no better.
WILD = _words(r"(?:from|off|in) (?:the |our |a )?(?:garden|bush\w*|hedges?|woods?|forest|tree|ground|floor|street|park|pool|toilet|ashtray|vase)|(?:aus|im|vom|von) (?:dem |der |unserem |unserer )?(?:garten|wald|strauch|busch|hecke|gebüsch|baum|boden|park|straße|pool|klo|aschenbecher|vase)|(?:du|de la|dans le|dans la|des) (?:jardin|forêt|bois|buisson\w*|haie|arbre|sol|parc|rue|piscine|toilettes)|(?:del?|en el|en la|de la) (?:jardín|bosque|arbusto|seto|árbol|suelo|parque|calle|piscina|inodoro)|من (?:ال)?(?:حديقة|غابة|شجرة|شجيرة|أرض|شارع|مسبح|مرحاض)")
ON_THE_BODY = _words(r"(?:his|her|my|their|the|sein\w*|ihr\w*|mein\w*|den|die|das|am|im|ins|le|la|les|son|sa|ses|ma|mon|el|los|las|su|sus|mi|mis) (?:left |right |linke[nrsm]? |rechte[nrsm]? )?(?:arms?|legs?|hands?|foot|feet|face|heads?|wrists?|chest|belly|stomach|back|eyes?|throat|neck|skin|fingers?|ears?|nose|tongue|beine?n?|arme?n?|hände?n?|fuß|füße?n?|gesicht|kopf|handgelenke?|bauch|rücken|augen?|hals|haut|ohr|ohren|nase|zunge|bras|jambes?|mains?|pieds?|visage|tête|poignets?|ventre|dos|yeux|œil|gorge|cou|peau|doigts?|oreilles?|nez|langue|brazos?|piernas?|manos?|pies?|cara|cabeza|muñecas?|barriga|espalda|ojos?|garganta|cuello|piel|dedos?|orejas?|nariz|lengua)")
HOT = _words(r"boiling|scalding|kochend\w*|bouillante?s?|brûlante?s?|hirviendo|ardiendo|مغلي\w*")
# How somebody is, or where: a line with no verb, "Karim tout bleu", "Paul down the stairs", is a note only when its thing is known.
STATE = _words(r"suddenly|completely|totally|motionless|lifeless|stiff|blue|pale|plötzlich|ganz|völlig|total|reglos|leblos|steif|eiskalt|blau|blass|bewusstlos|soudain|tout|toute|complètement|inerte|raide|bleue?|pâle|de repente|totalmente|completamente|inmóvil|rígid[oa]|azul|pálid[oa]|فجأة|تماما|أزرق|زرقاء|شاحب\w*")
HELPING = _words(r"have|had|haben|hatten|hemos|habéis|avons|avez|ont|han|been|lost|perdu|perdido|verloren")
WHERE = _words(r"in|im|on|under|down|at|off|behind|inside|outside|unter|auf|am|an|vor|hinter|neben|aus|dans|sous|sur|au|à|derrière|devant|en|bajo|sobre|tras|في|تحت|على|فوق|خلف|أمام")


_SPLIT = re.compile(r"[,،;:–] |(?<!\w)(?:and|but|while|und|aber|während|et|mais|y|pero|و)(?!\w) ", re.I)
_PRONOUN = re.compile(r"(?<!\w)(?:i|i\'m|ich|je|yo|me|voy|estoy|أنا|وأنا|وس?أ\w+|he|she|er|sie|es|il|elle|él|ella|هو|هي|وهو|وهي|ولا|ولم)(?!\w)", re.I)
_DOES = re.compile(r"(?<!\w)(?:plays?|played|playing|spielt|spielte|joue|juega|ran|runs|rennt|läuft|court|corre|cannot|can't|won't|doesn't|will|is|ist|est|hurt|slipped|[يت]لعب)(?!\w)", re.I)


def _second_clause(said: str, named) -> bool:
    """Something more is told: "Opa braucht Milch, er kommt nicht mehr hoch", "we have milk but the baby will not drink". More shopping
    behind it ("ist alle, bitte kaufen") is none."""
    if CLAUSE.search(said):
        return True
    # Arabic writes "and" onto the next word: "... and her face swelled". What follows is another thing only when Yusri knows it.
    if any(not knows(more) and not GOT.search(more) and not LISTED.search(more) for more in re.findall(r"(?<!\w)و([\u0621-\u064a]{2,}(?: \S+){0,2})", said)[0 if re.match("و", said) is None else 1:]):
        return True
    for more in _SPLIT.split(said)[1:]:
        if not NEVER.search(more) and (GOT.search(more) or SURE.search(more) or LISTED.search(more) or USED.search(more) or HAVE.search(more) or EMPTY.search(more) or EXPIRY.search(more)):
            continue
        if VERB.search(more) or _DOES.search(more) or _PRONOUN.search(more) or NEVER.search(more) and SOMEBODY.search(more):
            return True
    return False


def _certain(said: str, who: tuple, known) -> bool:
    """A sign of the stock that stands alone. Everything else shows both, the form and the line."""
    if _second_clause(said, who[0]) or HOT.search(said) or ON_THE_BODY.search(said) or TAKES.search(said) and WILD.search(said):
        return False
    named, person = who
    if NO_SIGN.search(said):
        return False
    if SURE.search(said) or LISTED.search(said) or knows(said) or _ours(said, known, named):
        return True
    if VERB.search(said) or HAVE.search(said) or GOT.search(said) or USED.search(said) or EMPTY.search(said) or OUT.search(said):
        return False
    if STATE.search(said) or HELPING.search(said) or re.search("[\u0621-\u064a]", said):  # Arabic says it in one word: "she is lost to us"
        return False
    note = NOTE.match(said) or OWNED.match(said)  # "exercise books for Mia": for whom it is, and no more
    if note and person:
        return not WHERE.search(note["thing"])
    # Nobody in it, no verb I know, and nothing I know either: a word or two, or an amount, is a note. "Der Adventskranz brennt" may be more.
    return not person and not WHERE.search(said) and (len(said.split()) <= 2 or bool(re.search(r"\d|,|،", said)))


# What needs nobody beside it: "and blood everywhere".
NEED = _words(r"blood|breath|atem|smoke|flames?|fire|fever|blut|rauch|qualm|flammen?|feuer|fieber|sang|fumée|flammes?|feu|fièvre|sangre|humo|llamas?|fuego|fiebre|(?:ال)?(?:دم|دخان|نار|حرارة)")
# How somebody is, in a word or two behind their name: "and Mia so hot".
FEELS = _words(r"hot|cold|gone|missing|crying|screaming|pains?|hurt|sick|dizzy|asleep|limp|heiß|kalt|weg|verschwunden|weint|schreit|schmerzen|krank|schwindlig|schwindelig|schlapp|chaude?|froide?|partie?|disparue?|pleure|douleurs?|mal|malade|caliente|fríos?|fría|desaparecid[oa]|llora|llorando|dolor(?:es)?|enferm[oa]|mareado|mareada|حار|بارد|اختف\w+|يبكي|تبكي|ألم|مريضة?|دايخ\w*")


def _follow_up_tells(said: str, family: list[str]) -> bool:
    """"And grandpa on the floor", behind "Do we have milk?": somebody, and where or how they are. "And Mia on Friday" is a question."""
    lead = AND_FIRST.match(said)
    rest = said[lead.end():] if lead else ""
    lead = ABOUT_FIRST.match(said)
    rest = said[lead.end():]
    if not rest or not lead[0]:
        return False
    if (NEED.search(rest) and len(rest.split()) <= 4 and not knows(rest) or NO_MORE.search(rest) and NO_THING_LEFT.search(rest)):
        return True
    return bool(rest) and _person(rest, family)[1] and bool(WHERE.search(rest) or STATE.search(rest) or TROUBLE.search(rest) or FEELS.search(rest)) and not _has_time(rest) and not knows(rest)


def _tells(text: str, family: list[str], medical, about_health) -> bool:
    """A sentence that tells something about a person: no question, no order, no short note, and nothing done with the things of the house.
    Without a real answer it gets emergency.LINE."""
    said = clean(text)
    if re.search("[?؟¿]", said) or ORDERS.search(said):
        return False
    if BODY.search(said) or _follow_up_tells(said, family):
        return True
    if _asks(said, medical):
        return False
    if VAGUE.search(said) and TO_SOMEBODY.search(said) or AND_SOMEBODY.search(said):
        return True  # Arabic writes "to" and "and" in one word with the person
    if " " not in said or PLANNED.search(said) and not (_alarming(said) or SINCE.search(said)):
        return False
    return not _things(said, _person(said, family)[0], medical, about_health)


NEVER = _words(r"not|never|no longer|isn't|doesn't|won't|can't|cannot|didn't|hasn't|nicht|nie|nichts|ne|n['’]\w+|pas|plus rien|nunca|[وف]?(?:لا|لم|ما|لن|ليس\w?)|no (?:abre|responde|reacciona|respira|despierta|se \w+|puede|habla|come|bebe|sabe|siente|reconoce|ve|oye|mueve|contesta|le gusta|le gustan)|kein(?:e|en|er|em)?")
TAKES = _words(r"gulped|downed|took|taken|takes|had|injected|swallowed|drank|drunk|sucked|ate|eaten|genommen|eingenommen|nimmt|nahm|gespritzt|geschluckt|\w*getrunken|gelutscht|genuckelt|gesaugt|gekaut|gegessen|pris|sucée?s?|chup(?:ó|ado)|prise?s?|prend|injecté\w*|avalé\w*|bue?|mangé\w*|tom(?:ó|o|a|an|é|ado|ada|ados|adas|amos|aron|aste)|inyect\w*|beb(?:ió|ido)|comi(?:ó|do)"
               r"|[وف]?(?:أخذ|اخذ|تناول|حقن|شرب|ابتلع|بلع|أكل|اكل|أعطي|أعطى|أعطت)\w*")
TO_SOMEBODY = _words(r"ل(?:جدي|جدتي|أبي|أمي|ابني|ابنتي|أخي|أختي|زوجي|زوجتي|طفلي|بابا|ماما)")
AND_SOMEBODY = _words(r"وه[وي] [يت]\w+")
# Medicine beside the words of Ask's own medical rule.
REMEDY = _words(r"insulin\w*|(?:pillen|tabletten|medikamenten)(?:dose|box|schachtel)|pill ?box(?:es)?|pill organi[sz]er|pastillero|pilulier|semainier|علبة (?:ال)?(?:دواء|أدوية|حبوب)|\w*(?:hustensaft|fiebersaft|zäpfchen|dragees?|arznei\w*|tropfen)|syrup|drops|pain ?killers?|sedatives?|meds|doses|dosis|dosage|(?:double|triple|second|third|another|extra|wrong|doppelte|dreifache|falsche|une|deux|la) dose|sirop|cachets?|gélules?|gouttes|jarabe|cápsulas?|gotas|insulina|insuline|codein\w*|codéine|paracetamol\w*|paracétamol|ibuprof\w*|antid[eé]press\w*|antibi[oó]ti\w*|\w*schmerzsaft|مسكنات?|antidepres\w*|\w*schlafmittel|\w*schmerzmittel|fiebermittel|somnif\w*|somníf\w*|codeína|(?:ال)?(?:أنسولين|انسولين|شراب|حبوب|أقراص|حبة|حبات|جرعة|جرعات|خافض الحرارة|قطرة|(?:مضاد|مضادات) (?:ال)?اكتئاب|كودايين|كوديين|باراسيتامول|إيبوبروفين|منوم\w*|حبوب\w*|أدوية|دواء|قطرات)")


CHOCOLATE = re.compile(r"\b(?:tablettes? de chocolat|tabletas? de chocolate)\b", re.I)
# The small ones: "Der Kleine hat ...", "Le petit a ...".
LITTLE = _words(r"gran|nan|nana|nanny|auntie|omi|opi|omma|papy|mémé|pépé|yaya|yayo|tita|جدو|تيتة|ستي|سيدي|(?:der|die|das|den|dem|unser\w*|mein\w*) kleine?[nr]?|(?:le|la|notre) petite?|(?:el|la|mi) pequeñ[oa]|(?:ال)?صغيرة?|ابن(?:نا|ي|ه|ها)|بنت(?:نا|ي|ه|ها)|ابنت(?:نا|ي|ه|ها)|the little one")
# No strength, no breath, no consciousness: no groceries.
NO_THING_LEFT = _words(r"reactions?|response|answer|movement|feeling|heartbeat|sign|reaktion|antwort|bewegung|gefühl|herzschlag|lebenszeichen|réaction|réponse|mouvement|signe|reacción|respuesta|movimiento|señal|رد|استجابة|حركة|kraft|luft|puls|bewusstsein|strength|air|breath|pulse|consciousness|force|souffle|pouls|conscience|fuerza|aire|aliento|pulso|conocimiento|نفس|نبض|وعي|قوة")
# "No reaction from grandpa".
NO_SIGN = re.compile(rf"^(?:no|kein\w*|aucune?|pas de|plus de|sin|ningun[oa]?|ningún|لا|بلا|بدون) (?:\w+ )?(?:{NO_THING_LEFT.pattern})", re.I)
# What nobody worries about, when the AI answers it in its own words.
GLAD = _words(r"happy|glad|loves?|likes?|enjoy\w*|laugh\w*|proud|birthday|won|funny|fun|great|well|better|fröhlich|glücklich|freut|lieb\w*|mag|lacht|stolz|geburtstag|gewonnen|lustig|toll|super|gut|besser|content\w*|heureu\w*|adore|aime|rit|fier|fière|anniversaire|gagné|drôle|bien|mieux|feliz|contento|contenta|encanta|gusta|ríe|orgullos[oa]|cumpleaños|ganó|ganado|divertid[oa]|mejor|سعيدة?|يحب|تحب|يضحك|تضحك|فخورة?|عيد ميلاد|فاز|فازت|بخير|أفضل")


def worry(text: str) -> bool:
    """Under the AI's own words to something told about a person the line stands too, unless it is plainly good news. "Not well" is none."""
    text = clean(text)
    return bool(not GLAD.search(text) or NEVER.search(text) or TROUBLE.search(text) or REMEDY.search(text))


# An order to Yusri: "remind Mia", "trag für Opa ein".
ORDERS = re.compile(r"^(?:(?:please|bitte|s'il te plaît|por favor|من فضلك) )?(?:add|put|buy|remind|delete|remove|cancel|book|move|plan|write|sing|make|give me|explain|translate|calculate|play|send|turn|start|read|let me|help me|sing\w*(?<!t)|mach\w*(?<!t)|gib mir|erzähl\w*|tell me|erklär\w*|übersetz\w*(?<!t)|rechne|spiel\w*(?<!t)|schick\w*(?<!t)|lies(?! (?:on|in|there|down|still|motionless|next)\b)|lass uns|hilf mir|kauf\w*(?<!t)|setz\w*(?<!t)|lösch\w*(?<!t)|entfern\w*(?<!t)|erinner\w*(?<!t)|trag|schreib\w*(?<!t)|buch\w*|kündig\w*|plan\w*(?<!t)|verschieb\w*(?<!t)|chante\w*|raconte\w*|explique\w*|traduis|envoie|aide-moi|canta\w*|cuéntame|explica\w*|traduce|envía|ayúdame|غن\w*|اشرح|ترجم|أرسل|ساعدني|ajoute\w*|achète\w*|rappelle\w*|supprime\w*|annule\w*|note\w*|añade|compra|recuérda\w*|borra|cancela|anota|apunta|أضف|اضف|اشتر|اشتري|ذكر\w*|ذكّر\w*|احذف|ألغ\w*|سجل)(?!\w)", re.I)


# Without the short words that are something else in another language: the French "a" is an English article.
_LONG = "|".join(v for v in _VERBS.split("|") if v not in ("a", "no", "es", "se", "ne", "va", "can", "will", "kann", "fue", "war"))
# Any verb of the lists above, anywhere: then it is a sentence and no note.
VERB = re.compile(rf"(?<!\w)(?:{_LONG}|a (?:la|le|les|une?|des|du|mal|perdu|bu|\w+é)|{TAKES.pattern}|be|been|being|were|bin|haben|hatten|wird|werden|kommt|sind|sont|ont|avait|han|están|son|bekommt|macht|rührt|bewegt|atmet|seems|getting|lifts?|lift|heben|lever|echa|arrive|parle|tiemble|dreht|zeigt|شربت|تنام|يتنفس|في حلق\w*)(?!\w)", re.I)
# A second thing is told: "... and he cannot stand", "... und ist rausgefallen", "... y tose".
CLAUSE = re.compile(rf"(?<!\w)(?:and|but|und|aber|et|mais|y|pero)(?!\w) (?:\w+ ){{0,2}}?(?:{_LONG}|he|she|er|sie|il|elle|is|ist|est|cannot|can't|hurt|slipped|cut)(?!\w)|(?<!\w)(?:and|but|und|aber|et|mais|y|pero) (?:(?:her|his|their|my|seine?|ihre?|meine?|sa|son|ses|sus?|mis?) \w+ (?:are|were|sind|waren|sont|están?)|se l[ea]s? \w+)(?!\w)|(?<!\w)(?:he|she|er|sie|il|elle) (?:is|cannot|can't|doesn't|ist|kann|est|ne)(?!\w)|(?<!\w)(?:وهو|وهي|ولا|ولم)(?!\w)", re.I)
# "Hat zu viel von dem Schmerzsaft erwischt" begins like a question and is none.
BEGINS = re.compile(r"^(?:hat|habe(?! ich)|haben(?! wir)|ist|sind|has|had|is|does|did|will|can|a|est|tiene|ha)(?!\w)", re.I)


def _asks(said: str, medical) -> bool:
    return bool(ASKS.search(said)) and not (BEGINS.search(said) and (medical(said) or REMEDY.search(said) or TROUBLE.search(said) or NEVER.search(said)))


# What the home has: "Wir haben 3 Dosen Tomaten".
HAVE = _words(r"we (?:still |only )?(?:have|had|got)|we've(?: still| only)? got|there (?:is|are)(?= (?:still |only )?(?:\d|no |some|two|three|enough|plenty|one))|wir (?:haben|hatten)|(?:ist|sind) noch|(?:is|are) (?:still )?in the (?:fridge|freezer|pantry|cupboard|cellar)|(?:ist|sind|liegt|liegen|steht|stehen) (?:noch )?im (?:kühlschrank|gefrierfach|vorrat|keller|schrank|regal)|(?:est|sont) (?:encore )?(?:au frigo|dans le (?:frigo|placard|congélateur))|está[n]? (?:todavía )?en (?:la nevera|el congelador|la despensa)|nous avons|on a (?:encore|plus)|il (?:n'y|y) a (?:plus|encore)|il (?:ne )?(?:nous |me )?reste(?: (?:encore|plus|que))?(?= (?:\d|du |de la |des |deux|trois|une? |d['’]|de l))|geh(?:t|en) (?:zur neige|aus)|wird knapp|schimmelt|tenemos|(?:nos )?quedan?|(?:ya )?no hay|لدينا|عندنا|بقي")
DISLIKES = _words(r"likes?|tolerates?|stands?|mag|mögen|verträgt|schmeckt|aime|supporte|digère|gusta|tolera|soporta|[يت]?حب|تتحمل|يتحمل")
# What is no food, from the emergency words: a cleaner, a battery, a button.
NO_FOOD = _words(*TOXIC.values(), *OBJECT.values(), r"washing-up liquid|liquid")
# What makes no name of a thing certain: `_ours`.
_NO_NAME = re.compile("|".join(p.pattern for p in (SOMEBODY, LITTLE, BODY, TROUBLE, STATE, WHERE, ON_THE_BODY, NO_FOOD, NO_THING_LEFT, VERB, TAKES, VAGUE, DESCRIBES)), re.I)


# "No milk left", "Keine Milch": something to buy. "No pulse" is caught before.
NO_MORE = re.compile(r"^(?:(?:there is |es gibt |wir haben |we have |we've got |i have |ich habe )?(?:no|kein(?:e|en|er)?)|pas de|plus de|plus d['’]|aucune?|(?:ya )?no hay|sin|ningun[oa]?|ningún|لا يوجد|ما في|مافي) (?:more |mehr )?(?:[^\s,.;:!]+ ?){1,2}(?:left|more|mehr|da|im haus|at home|any more)?[.! ]*$", re.I)
# Gone bad, come to the end, or just come: said of a thing Yusri knows. "Mia ist sauer" is about Mia.
OF_A_THING = _words(r"(?:is|are|has gone|have gone|smells|tastes) (?:sour|bad|off|mouldy|moldy|rotten|stale)|(?:is|are) (?:all )?(?:finished|used up|done)|(?:ist|sind|riecht|schmeckt) (?:\w+ )?(?:sauer|schlecht|verdorben|schimmlig|schimmelig|verschimmelt|ranzig)|(?:ist|sind) (?:fast |jetzt )?(?:aus|fertig|aufgebraucht)|(?:est|sont) (?:tournée?s?|moisie?s?|pourrie?s?|finie?s?|épuisée?s?)|(?:está|están) (?:agri[oa]s?|podrid[oa]s?|mal[oa]s?|rancid?[oa]s?|agotad[oa]s?)|se (?:ha|han) (?:acabado|terminado|estropeado)|(?:فاسد|حامض|متعفن|انته[ىت])\w*|"
                    r"^got (?:\d+|some|a|an|the|two|three|four|more|another)|(?:came|arrived|got delivered)(?: today| yesterday| this morning)?[.! ]*$|(?:kam|kamen|gekommen|angekommen|geliefert)(?: worden)?[.! ]*$")


# Made, brought, filled up, missing, wished for: signs only of a thing Yusri knows.
WITH_A_THING = _words(r"made|makes|baked|cooked|bringing|gave us|fetched|got|picked|refilled|filled up|topped up|(?:would|'d) like|missing|short of|went (?:bad|off|sour)|has to go|used(?: up)?|likes?|loves?|(?:had|have) .*left|"
                      r"gemacht|gebacken|gekocht|eingekocht|eingemacht|eingefroren|einfrier\w*|gefroren|bringt|bekommen|gebraucht|nachgefüllt|aufgefüllt|umgefüllt|gepflückt|geerntet|fehl(?:t|en)|muss weg|müssen weg|mag|liebt|trinkt|isst|hatten|"
                      r"fait|faite?s|cuisiné|préparé|apporte|rapporté|rempli|cueilli|manque(?:nt)?|aime|adore|avait|avions|voudrait|"
                      r"hecho|hizo|preparado|preparó|trae|trajo|rellenado|faltan?|gusta|gustan|encanta|teníamos|había|recogido|"
                      r"[وف]?(?:صنع|عمل|حضر|جهز|خبز|سكب|ملأ|عبأ|قطف)(?:ت|نا|وا)?|ينقص(?:نا)?|كان عندنا")


# "A rash from the yoghurt", "Ausschlag vom Joghurt": the thing is the reason, not what it is about.
FROM_IT = _words(r"from|because of|allergic|von|vom|wegen|allergi\w*|à cause|du|des|allergique|por|del|alérgic[oa]|من|بسبب|حساسية")


def _calm(said: str, named, medical) -> bool:
    """Nothing in it speaks against a thing of the house: no "not", no "nothing", no medicine, no trouble, no second clause."""
    return not (NEVER.search(said) or VAGUE.search(said) or TROUBLE.search(said) or medical(said) or REMEDY.search(said) or _second_clause(said, named))


def _list_of_things(said: str, person: bool) -> bool:
    """"Milk, eggs, bread, butter, cheese ...", however long it is."""
    return bool(re.search("[,،] ", said)) and not person and not VERB.search(said) and not NEVER.search(said) and not TROUBLE.search(said) and not WHERE.search(said)


def _things(said: str, named, medical, about_health) -> bool:
    """A clear sign that a sentence is about the things of the house. Turned round on 25 December 2026: not "what is dangerous?", of which every
    fresh set of sentences found more, but "what is surely about the stock?". Everything else is no entry and no answer of the stock."""
    if BODY.search(said):
        return False
    person = bool(SOMEBODY.search(said) or LITTLE.search(said) or named and named.search(said) or SUBJECT.search(said) or UNNAMED.search(said))
    bought = bool(GOT.search(re.sub(r"\bwill (?:allein|be|not|nicht|nichts|nur)\b", " ", said, flags=re.I)) or PUT.search(said) or LISTED.search(said))
    food = CHOCOLATE.sub(" ", said)  # a bar of chocolate is no tablet
    # A medicine, a cleaner or a button that somebody ate, drank or sucked is not the stock's, however empty the bottle is.
    if TAKES.search(food) and (medical(food) or REMEDY.search(food) or NO_FOOD.search(food)) and not (bought or EXPIRY.search(said)):
        return False
    if TROUBLE.search(said) and (person or VERB.search(said)):
        return False
    if len(said.split()) <= 8 and (note := NOTE.match(said) or OWNED.match(said)):
        thing = note["thing"]
        if not (SOMEBODY.search(thing) or LITTLE.search(thing) or named and named.search(thing) or NO_THING.search(thing)):
            return True
    if bought:
        return True
    if _list_of_things(said, person) or (OF_A_THING.search(said) or WITH_A_THING.search(said) and _calm(said, named, medical)) and knows(said):
        return True
    if NO_MORE.search(said) and not NO_THING_LEFT.search(said):
        return True
    if NO_SIGN.search(said):
        return False
    if DISLIKES.search(said) and NEVER.search(said):  # "does not like broccoli any more" is no empty shelf
        return False
    if VAGUE.search(said):  # somebody who eats "something", or nothing at all, is no entry of the stock
        return False
    if EXPIRY.search(said) or EMPTY.search(said) or HAVE.search(said) or OUT.search(said) and not NO_THING_LEFT.search(said):
        return True
    if USED.search(said) and not NEVER.search(said) and not medical(food):
        return True
    # A few words with no verb and nobody in them: "2 kg of apples and bread".
    return not person and not SUDDENLY.search(said) and not VERB.search(said) and not NEVER.search(said) and not re.match(r"(?:ya )?no (?!hay|quedan?)\w+ ", said, re.I) and len(said.split()) <= 8


def fits(text: str, action: str, product: str | None, family: list[str], medical, about_health) -> bool:
    """Whether this action's answer or form suits the sentence. `medical` and `about_health` are Ask's own rules."""
    if action not in FORMS | ANSWERS | PLANS:
        return True
    parts = _sentences(text)
    # Nothing of the stock and no plan out of a text in which somebody is in need, whatever else stands in it.
    if any(BODY.search(one) and not re.search("[?؟¿]", one) for one in parts):
        return False
    # "What should I do?" asks for no shelf and no day; what stands around it does.
    parts = [one for one in parts if not WHAT_NOW.fullmatch(one.strip(' ?؟¿.!'))] or parts
    return any(_fits_one(one, action, product, family, medical, about_health) for one in parts)


# "Do I have milk?", "Hat Mia noch Windeln?": asked of the home, whoever it is for.
MINE = _words(r"(?:do|does) (?:i|\w+) (?:still )?(?:have|need)|have i(?: still)? got|has \w+ (?:still )?got|(?:am i|are we) out of|can (?:i|we) still (?:eat|drink|use)|habe? ich|brauche? (?:ich|wir)|did (?:i|we|\w+) (?:already )?(?:buy|get|order)|when did (?:i|we|\w+) last (?:buy|get)|wann hab\w* (?:ich|wir) zuletzt|(?:is|are) (?:my|our|the) .*still (?:good|ok|okay)|ist (?:mein|meine|unser|unsere|der|die|das) .*noch (?:gut|haltbar)|ha(?:t|ben) \w+ (?:noch|genug)|(?:kann|können) (?:ich|wir|man) .*noch (?:essen|trinken|nehmen|benutzen)|ai-je|j'ai (?:encore|assez)|est-ce que (?:j'ai|\w+ a)|\w+ a-t-(?:il|elle)|peut-on encore|(?:me|nos|le) quedan?|tengo|tiene \w+ (?:todavía |aún )?|se puede (?:todavía |aún )?(?:comer|beber)|هل (?:لدي|عندي|لدى|عند)\w*|عندي")


SUDDENLY = _words(r"suddenly|plötzlich|soudain|de repente|فجأة")


def _fits_one(said: str, action: str, product: str | None, family: list[str], medical, about_health) -> bool:
    mark = bool(re.search("[?؟¿]", said))
    if _follow_up_tells(said, family):
        return False
    named, person = _person(said, family)
    asked = mark or _asks(said, medical)
    if action in PLANS:
        if SUDDENLY.search(said) and not asked:
            return False
        if TAKES.search(said) and (medical(said) or REMEDY.search(said)) and not CHOCOLATE.search(said) and not asked:
            return False
        if person and NEVER.search(said) and not (asked or PLANNED.search(said)):
            return False  # "asleep since noon and does not wake": the time in it makes it no question about the day
        return bool(not person and not UNNAMED.search(said) or asked or PLANNED.search(said) or " " not in said or CLOCK.search(said) or _has_time(said))
    if product and len(product.split()) <= 2 and (RELATIVE.search(product) or named and named.search(product)):
        return False  # nobody is put into the stock
    if action in ANSWERS:
        if (mark or asked) and MINE.search(said) and not (TROUBLE.search(said) or BODY.search(said) or TAKES.search(said) and medical(said)):
            return True
        if STOCK.search(said) or EXPIRY.search(said):
            return mark or not _tells(said, family, medical, about_health)  # "does not know where he is" tells, and asks for no shelf
        return not person and (asked or _things(said, named, medical, about_health))
    return mark and not person or ORDERS.search(said) is not None and not (person and TROUBLE.search(said)) or _things(said, named, medical, about_health) \
        or not mark and knows(said) and _calm(said, named, medical) and not ON_THE_BODY.search(said) and not FROM_IT.search(said)  # "Lena sucht den Zimt": a thing Yusri knows, and no sign: with the line
