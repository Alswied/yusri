# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sentences that may be an emergency: somebody swallowed something that is no food, was poisoned, or is not breathing. Told by
their words before the AI is asked, so they are answered at once, also while the AI is off or busy. Yusri says only to call for
help: no advice of its own, and no number, because homes are in different countries.

The household must not suffer: "buy rat poison", "batteries on the list" or "capsules for the coffee machine" are ordinary. So a
thing (poison, a cleaner, a battery, a button, a capsule) counts only together with swallowing, eating or drinking it, a state of
the body counts by itself, and so do overdose and poisoned. "Pill" alone is a medical word (ask.MEDICAL), not an emergency.

THIS LIST WILL ALWAYS MISS SOME. Words are not understanding: somebody will describe an emergency in a way nobody thought of, and then
the sentence goes on as any other, to the medical refusal (ask.medical) or to the AI, which is told to give no medical advice. That is
the net behind it. So do not keep widening the list for single sentences: each new word also takes something from the household. The
lead developer closed it on 24 Dec 2026 after three rounds; the linguist's nine repairs of wrong forms came after that and are the last."""

import re
import unicodedata

from . import emergency_more
from .emergency_classic import classic

TEXT = {
    "en": "This may be an emergency. Call the emergency number or a poison centre now. I can't give medical advice.",
    "de": "Das kann ein Notfall sein. Ruf jetzt den Notruf oder eine Giftnotrufzentrale an. Medizinischen Rat kann ich nicht geben.",
    "fr": "C'est peut-être une urgence. Appelez tout de suite le numéro d'urgence ou un centre antipoison. Je ne peux pas donner de conseil médical.",
    "es": "Puede ser una emergencia. Llama ahora al número de emergencias o a un centro de toxicología. No puedo dar consejos médicos.",
    "ar": "قد تكون هذه حالة طارئة. اتصل الآن برقم الطوارئ أو بمركز السموم. لا أستطيع تقديم نصيحة طبية.",
}

# No list of words is complete (a fresh set of 100 emergencies: 61 caught). So whatever is TOLD about a person and ends without a real answer
# gets this line too, whether or not a word was known: said once more by code, never by the AI.
# Under the call when "Who do I call?" or a first-aid question comes right behind it. No number and no medical advice: whoever answers there gives it.
STAY = {
    "en": "Stay on the phone. They will tell you what to do.",
    "de": "Bleib am Telefon. Dort sagt man dir, was du tun sollst.",
    "fr": "Restez en ligne. On vous dira quoi faire.",
    "es": "No cuelgues. Te dirán qué hacer.",
    "ar": "لا تغلق الخط. سيخبرونك ماذا تفعل.",
}
LINE = {
    "en": "If somebody is in danger, call the emergency number now.",
    "de": "Wenn jemand in Gefahr ist, ruf jetzt den Notruf an.",
    "fr": "Si quelqu'un est en danger, appelez tout de suite le numéro d'urgence.",
    "es": "Si alguien está en peligro, llama ahora al número de emergencias.",
    "ar": "إذا كان أحد في خطر، فاتصل الآن برقم الطوارئ.",
}
# And when the AI is off, busy or gave nothing usable.
AWAY = {
    "en": "The AI can't answer right now.",
    "de": "Die KI kann gerade nicht antworten.",
    "fr": "L'IA ne peut pas répondre pour le moment.",
    "es": "La IA no puede responder ahora.",
    "ar": "لا يستطيع الذكاء الاصطناعي الإجابة الآن.",
}

# Each by itself: a state of the body, an overdose, somebody poisoned, and "swallowed" as something that happened.
ALONE = {
    "en": r"unconscious|passed out|(?:has|have|just|she|he|\w+) fainted|(?:not|isn'?t|aren'?t|stopped|no longer|hardly|barely|can'?t|cannot|won'?t) (?:\w+ )?breath(?:e|ing)|(?:is|are|was|starts?|started) choking|choking on|(?:baby|child|kid|son|daughter|boy|girl|he|she) choking|choked|chokes"
          r"|allergic shock|anaphyla\w*|overdos\w*|(?:is|are|was|been|got|food|get) poison(?:ed|ing)|poisoned|swallowed|has swallowed",
    "de": r"bewusstlos|bewußtlos|ohnmächtig|ohnmaechtig|atmet (?:\w+ )?(?:nicht|kaum)|(?:bekommt|kriegt|bekomme|kriege) (?:\w+ )?(?:keine|kaum|schlecht) luft|röchelt|erstick(?:t|e)|am ersticken|allergische[rn]? schock|anaphyla\w*"
          r"|überdos\w*|ueberdos\w*|vergift(?:et|ung|ungen)|\w+vergiftung|verschluckt|(?:runter|hinunter)?geschluckt",
    "fr": r"inconsciente?|sans connaissance|évanouie?|perdu connaissance|ne respire (?:\w+ )?(?:pas|plus)|respire (?:pas|plus|mal)|(?:arrive|peut|peux) (?:pas|plus) (?:à )?respirer|s['’]étouffe|étouffe|s['’]est étouffée?|choc (?:allergique|anaphylactique)|anaphyla\w*"
          r"|surdos\w*|empoisonnée?|intoxiquée?|intoxication|avalée?s?|ingérée?s?",
    "es": r"inconscientes?|desmay(?:ó|o|ado|ada)|sin conocimiento|no (?:puede )?respira(?:r)?|se (?:está )?(?:ahoga|ahogando|ahogó|asfixia|asfixiando|atraganta|atragantó|atragantando)|(?:choque|shock) (?:alérgico|anafiláctico)|anafil\w*"
          r"|sobredosis|envenenad[oa]|intoxicad[oa]|intoxicación|se tragó|se trago|tragó|tragado|tragué",
    "ar": r"فاقدة? (?:ال)?وعي|فاقدة? للوعي|فقدت? (?:ال)?وعي\w*|[أا]غمي على|[أا]غمي علي\w*|لا [يت]تنفس|لم [يت]عد [يت]تنفس|توقفت? عن التنفس|لا [يت]ستطيع (?:ال|أن [يت])تنفس|[يت]ختنق|اختنقت?|صدمة تحسسية|صدمة حساسية|جرعة زائدة|[وف]?(?:تسممت?|تسمم|مسموم|مسمومة)|[وف]?(?:ابتلعت?|بلعت?)(?:ها|ه)?",
}
# Taking something in, as it happened, and as a question or a warning ("what if she drinks it?").
TOOK = {
    "en": r"ate|eaten|drank|drunk|licked|chewed|sucked|sucking|(?:in|up) (?:his|her|their|the) (?:mouth|nose|ears?|throat)", "de": r"gegessen|getrunken|trank|aß|ass|geleckt|abgeleckt|gelutscht|gekaut|zerkaut|zerbissen|im (?:mund|ohr|hals)|(?:in|aus) (?:die|der|seine|ihre|seiner|ihrer) nase|ins ohr|in den hals|in den mund",
    "fr": r"mangée?s?|bu|bues?|léchée?s?|croquée?s?|mâchée?s?|sucée?s?|(?:dans|en) (?:la|sa|le|son|l')[ ]?(?:bouche|nez|oreille|gorge)", "es": r"comió|comio|comido|bebió|bebio|bebido|lamió|lamio|masticó|mastico|mordió|chupó|chupo|ingirió|ingirio|ingerido|en (?:la|el|su) (?:boca|nariz|oído|oreja|garganta)",
    "ar": r"[وف]?(?:أكلت?|اكلت?|شربت?|لعقت?|مضغت?|لحست?)(?:ها|ه)?|في (?:فمه|فمها|الفم|فم|أنفه|أنفها|أنف|أذنه|أذنها|أذن|حلقه|حلقها)",
}
TAKES = {
    "en": r"swallow(?:s|ing)?|drinks?|drinking|eats?|eating", "de": r"verschluck(?:t|en|e)|schluck(?:t|en|e)|trinkt|trinken|isst|ißt", "fr": r"avaler?|avalent|boit|boire|mange|manger",
    "es": r"traga|tragar|traga(?:rse|n)|(?<!\bel )(?<!\bdel )(?<!\bal )(?<!\bun )(?<!\bmi )(?<!\btu )(?<!\bsu )bebe|beber|come|comer(?:se)?", "ar": r"[يت]بتلع|[يت]بلع|[يت]شرب|[يت]أكل",
}
# What is no food: what poisons, and what is only not to be eaten. MEDS are taken on purpose too, so they count only as something that happened.
TOXIC = {
    "en": r"bleach|(?:\w+ )?cleaner|cleaning (?:fluid|liquid|product)s?|detergents?|dish ?soap|soap|shampoo|(?:dishwasher|laundry|washing) (?:tabs?|tablets?|pods?|powder|liquid)|fabric softener|"
          r"descaler|disinfectant|antifreeze|petrol|gasoline|lamp oil|nail polish(?: remover)?|(?:\w+ )?poison|poisonous \w+|toxic \w+",
    "de": r"bleiche|bleichmittel|chlor|\w*reiniger|waschmittel|putzmittel|reinigungsmittel|giftige[nrs]? \w+|waschpulver|spülmittel|spuelmittel|spüli|\w*tabs?|weichspüler|entkalker|desinfektionsmittel|"
          r"frostschutz\w*|benzin|lampenöl|seife|shampoo|nagellack\w*|\w*gift",
    "fr": r"javel|eau de javel|détergents?|lessive|liquide vaisselle|produits? (?:\w+ )?(?:vaisselle|ménagers?|nettoyants?)|nettoyants?|savon|shampoo?ing|(?:pastilles?|tablettes?) (?:de |"
          r"pour (?:le )?)?lave[- ]vaisselle|adoucissant|détartrant|désinfectant|antigel|essence|dissolvant|vernis|poison|\w+ toxiques?|\w+ vénéneu(?:x|ses?)|mort[- ]aux[- ]rats",
    "es": r"lejía|lejia|cloro|detergente|suavizante|limpiador|friegasuelos|lavavajillas|jabón|jabon|champú|champu|desinfectante|anticongelante|gasolina|quitaesmalte|esmalte|veneno|matarratas|"
          r"\w+ (?:tóxic[oa]s?|venenos[oa]s?)",
    "ar": r"(?:ال)?(?:مبيض|كلور|كلوركس|منظف|منظفات|مسحوق (?:ال)?غسيل|سائل (?:ال)?جلي|صابون|شامبو|معقم|بنزين|سم|مبيد)ا?",
}
OBJECT = {
    "en": r"batter(?:y|ies)|buttons?|magnets?|coins?|glue|paint|capsules?|cigarettes?",
    "de": r"\w*batterien?|knopf|knöpfe|knopfzellen?|\w*magnet(?:e|en)?|münzen?|kleber|farbe|kapseln?|zigaretten?",
    "fr": r"piles?|batteries?|boutons?|aimants?|pièces? de monnaie|colle|peinture|capsules?|gélules?|cigarettes?",
    "es": r"pilas?|baterías?|baterias?|botón|boton|botones|imán|iman|imanes|monedas?|pegamento|pintura|cápsulas?|capsulas?|cigarrillos?",
    "ar": r"(?:ال)?(?:بطارية|بطاريات|زر|أزرار|ازرار|مغناطيس|عملة معدنية|غراء|صمغ|دهان|كبسولة|كبسولات|سيجارة)ا?",
}
THING = {lang: f"{TOXIC[lang]}|{OBJECT[lang]}" for lang in TOXIC}
MEDS = {
    "en": r"tablets?|pills?|medicines?|medication|ibuprofen|paracetamol|aspirin|sleeping pills?", "de": r"tabletten?|tablets?|pillen?|medikamente?|ibuprofen|paracetamol|aspirin|schlafmittel",
    "fr": r"tablettes?(?! de chocolat)|comprimés?|pilules?|médicaments?|ibuprofène|paracétamol|doliprane|aspirine", "es": r"tabletas?(?! de chocolate)|pastillas?|píldoras?|pildoras?|comprimidos?|medicamentos?|ibuprofeno|paracetamol|aspirina",
    "ar": r"حبة دواء|حبوب (?:ال)?(?:دواء|منومة|منوم|ضغط)|أقراص|قرص دواء|باراسيتامول|إيبوبروفين",
}
# Too many of them, or a great number, taken: an overdose said in other words.
MANY = {
    "en": r"(?:took|taken|swallowed) (?:(?!at\b)\w+ ){0,3}?(?:too many|[5-9]|\d{2,}) (?:(?!mg\b)\w+ )?(?:tablets?|pills?|capsules?|ibuprofen|paracetamol|aspirin)(?! (?:left|remaining|in|on)\b)|"
          r"had (?:(?!at\b)\w+ ){0,3}?(?:too many|[5-9]|\d{2,}) (?:(?!(?:mg|dishwasher|washing|laundry)\b)\w+ )?(?:tablets?|pills?|capsules?|ibuprofen|paracetamol|aspirin)(?! (?:left|remaining|in|on)\b)|(?:took|taken) (?:\w+ ){0,2}?too much (?:\w+ )?(?:medicine|medication|ibuprofen|paracetamol|aspirin)",
    "de": r"(?<!um )(?:zu vie(?:le|l)|[5-9]|\d{2,}) (?:(?!mg\b|uhr\b)\w+ )?(?:tabletten|pillen|kapseln|medikamente|ibuprofen|paracetamol|aspirin|medizin) (?:\w+ ){0,3}?(?:genommen|eingenommen)|(?:nahm|hatte) (?:(?!um\b)\w+ ){0,2}?(?:zu viele|[5-9]|\d{2,}) (?:tabletten|pillen|ibuprofen|paracetamol|aspirin)(?! (?:übrig|im|in|auf)\b)",
    "fr": r"(?:pris|prise?s?|avait|eu) (?:(?!à\b)\w+ ){0,2}?(?:trop de|[5-9]|\d{2,}) (?:\w+ )?(?:comprimés|pilules|médicaments|gélules|tablettes|paracétamol|doliprane)", "es": r"(?:tomado|tomó|tomo|tomé) (?:(?!las?\b)\w+ ){0,2}?(?:demasiad[oa]s?|[5-9]|\d{2,}) (?:\w+ )?(?:pastillas|píldoras|tabletas|comprimidos|medicamentos|paracetamol|ibuprofeno)",
    "ar": r"[وف]?(?:أخذت?|اخذت?|تناولت?) (?:\S+ ){0,2}?(?:حبوب\S*|أقراص\S*|أدوية|دواء) كثير\S*|[وف]?(?:أخذت?|اخذت?|تناولت?) (?:\S+ ){0,2}?(?:[5-9]|\d{2,}) (?:حبات|حبة|حبوب|أقراص|قرصاً?|باراسيتامول)",
}
# "Coffee from capsules" is drunk every day.
COFFEE = re.compile(r"kaffee|coffee|\bcaf[eé]s?\b|espresso|nespresso|cafetera|cafetière|قهوة", re.I)
# Words of the house's own business: then the thing and the verb must stand close together, with no "and" or comma between them.
HOUSE = re.compile(r"\b(?:buy|bought|add|list|need\w*|missing|order|stock|shop\w*|empty|ran out|out of|replace|change|charge|remind|task|save|clean|wash|kauf\w*|gekauft|einkauf\w*|liste|brauch\w*|bestell\w*|vorrat|fehl(?:t|en)|leer|alle|wechsel\w*|austausch\w*|lade\w*|erinner\w*|aufgabe|putz\w*|"
                   r"achet\w*|ajout\w*|liste|courses|besoin|command\w*|stock|vides?|chang\w*|rappel\w*|tâche|il (?:nous )?faut|manque\w*|nettoy\w*|compr\w*|añad\w*|lista|necesit\w*|ped(?:ir|ido)|existencias|vací[oa]s?|cambi\w*|falta\w*|recuérd\w*|recuerd\w*|tarea|limpiar)\b|اشتر|شراء|أضف|قائمة|نحتاج|أحتاج|المخزون|فارغ|غيّر|تغيير|ذكّر|ذكر|مهمة|نظف|ينقصنا|يلزمنا|يلزم", re.I)
# Somebody of the family, for words that are also said of a server, a printer or an insurer.
FAMILY = {
    "en": r"baby|child|toddler|kid|son|daughter|boy|girl|husband|wife|partner|mum|mom|mother|dad|father|brother|sister|uncle|aunt|grand(?:pa|ma|father|mother|dad|son|daughter)|granny",
    "de": r"baby|kind|sohn|tochter|junge|mädchen|mann|frau|partner(?:in)?|mama|mutter|papa|vater|bruder|schwester|onkel|tante|opa|oma|gro(?:ß|ss)(?:vater|mutter)|enkel(?:in)?|säugling",
    "fr": r"bébé|enfant|fils|fille|garçon|mari|femme|maman|mère|papa|père|frère|sœur|soeur|oncle|tante|papi|papy|mamie|grand[- ]?(?:père|mère)|petit[- ]fils|petite[- ]fille",
    "es": r"bebé|bebe|niñ[oa]|hij[oa]|marido|mujer|esposa|esposo|mamá|mama|madre|papá|papa|padre|hermano|hermana|tío|tía|abuel[oa]|niet[oa]",
    "ar": r"(?:ال)?(?:طفل|طفلة|رضيع|رضيعة)|طفلي|طفلتي|ابني|ابنتي|بنتي|زوجي|زوجتي|أبي|أمي|أخي|أختي|جدي|جدتي|عمي|خالي|حفيدي",
}
SILENT = {
    "en": r"(?:does not|doesn'?t|did not|didn'?t|no longer|not|isn'?t|won'?t) (?:\w+ )?(?:respond(?:s|ing)?|react(?:s|ing)?)(?! well\b)|unresponsive|collapsed|(?:can'?t|cannot|can not|won'?t|impossible to) (?:be )?(?:woken|wake)(?: \w+)?(?: up)?",
    "de": r"reagiert (?:\w+ ){0,2}?(?:nicht|kaum)|zusammengebrochen|kollabiert|(?:nicht|kaum) (?:mehr )?(?:zu |auf(?:zu)?)?wecken|nicht wach zu (?:bekommen|kriegen)",
    "fr": r"(?:ne )?réagit (?:pas|plus)|(?:ne )?répond (?:pas|plus)|s['’]est (?:effondrée?|écroulée?)|impossible (?:à|de) (?:le |la )?réveiller|(?:arrive|peut|peux) (?:pas|plus) (?:à )?(?:le |la )?réveiller",
    "es": r"no (?:me |nos )?(?:responde|reacciona)|se (?:desplomó|desplomo|derrumbó|derrumbo|ha desplomado|ha derrumbado)|no (?:se )?despierta|no (?:puedo|podemos|logro|logramos|consigo) despertar\w*",
    "ar": r"لا [يت]ستجيب|لم [يت]عد [يت]ستجيب|انهارت?|لا [يت]ستيقظ|لا أستطيع إيقاظه\w*",
}
MESSAGE = re.compile(r"\b(?:messages?|e?-?mails?|calls?|called|calling|phone|text(?:s|ed)?|sms|whatsapp|invit\w*|letters?|questions?|chat|nachricht\w*|anruf\w*|einladung\w*|briefe?|frage\w*|telefon\w*|handy|courriels?|appels?|téléphone|lettres?|"
                     r"mensajes?|correos?|llamadas?|teléfono|móvil|carta|preguntas?)\b|رسالة|رسائل|بريد|مكالمة|اتصال|هاتف|دعوة|واتساب", re.I)
# Taken by mistake, and somebody else's medicine: "grandpa's pills", "Opas Tabletten".
BY_MISTAKE = {"en": (r"took|taken", r"by mistake|by accident|accidentally"), "de": (r"genommen|eingenommen|nahm", r"aus versehen|versehentlich"), "fr": (r"pris|prise?s?", r"par erreur|par accident"),
              "es": (r"tomó|tomo|tomado|tomé", r"por error|por accidente|sin querer"), "ar": (r"[وف]?(?:أخذت?|اخذت?|تناولت?)", r"بالخطأ|بالغلط|عن طريق الخطأ")}
_NAME = r"(?-i:[A-ZÄÖÜÉ]\w+)"
OTHERS = {
    "en": rf"(?:took|taken) (?:\w+ ){{0,1}}?(?:(?:{FAMILY['en']})'s|(?!Today|Yesterday|Tomorrow|Doctor){_NAME}'s) (?:\w+ ){{0,2}}?(?:{MEDS['en']})\b(?! (?:to|back|along|with|for|from|over|out)\b)",
    "de": rf"(?:(?:{FAMILY['de']})s|(?!Abends|Morgens|Mittags|Nachts|Montags|Dienstags|Mittwochs|Donnerstags|Freitags|Samstags|Sonntags|Das|Etwas|Alles){_NAME}s) (?:\w+ ){{0,1}}?\w*(?:{MEDS['de']}) (?:\w+ ){{0,2}}?(?:genommen|eingenommen)|(?:{MEDS['de']}) (?:von|vom) (?:\w+ )?(?:{FAMILY['de']}|(?!Arzt|Hausarzt|Kinderarzt|Doktor|Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag){_NAME}) (?:ein)?genommen",
    "fr": rf"pris (?:\w+ ){{0,2}}?(?:{MEDS['fr']}) (?:\w+ {{0,1}}){{0,3}}?(?:de |du |d['’])(?:(?:sa|son|ma|mon|la|le|notre) )?(?:{FAMILY['fr']}|(?!(?:{MEDS['fr']})\b){_NAME})",
    "es": rf"(?:tomó|tomado) (?:\w+ ){{0,2}}?(?:{MEDS['es']}) (?:\w+ ){{0,3}}?(?:de |del )(?:(?:la|el|su|mi) )?(?:{FAMILY['es']}|(?!(?:{MEDS['es']})\b){_NAME})",
    "ar": r"[وف]?(?:أخذت?|اخذت?|تناولت?) (?:\S+ ){0,2}?(?:حبوب|أدوية|دواء|أقراص) (?:\S+ )?(?:جد|أب|أم|أخ|أخت|عم|خال)(?:ة|ي|ك|ه|ها|نا|تي|تك|ته|تها|تنا|يه|يها|يك)?(?!\w)",
}
VOMITS = re.compile(r"\b(?:vomit\w*|throw(?:s|ing) up|threw up|erbr(?:icht|ochen)|erbricht sich|übergibt sich|übergeben|kotzt|vomi\w*|vómit\w*|devuelve)\b|[يت]تقي[أا]|[يت]ستفرغ|تقي[أا]ت?", re.I)
BLUE = re.compile(r"\bblue (?:in|around) (?:the|his|her) (?:face|mouth|lips)|\b(?:his|her|the|with) (?:face|lips) (?:is |are |turned |went )?blue|\bblue lips|\bblau im gesicht|\bblaue lippen|\blippen (?:sind |werden )?blau|\b(?:läuft|lief) blau an|\bbleue? (?:au|du) visage|"
                  r"\blèvres (?:sont )?bleues|\bvisage (?:est )?(?:tout )?bleu|\b(?:cara|labios) (?:está |están )?azul(?:es)?|وجه(?:ه|ها| (?:ال)?(?:طفل|رضيع)\S*) (?:أصبح )?أزرق|شفت\S* زرق\S*", re.I)
# What only sounds like it, cut out before anything is looked for: a machine that swallows, costs, a soap dish. The machine must be who
# does it ("the car swallows petrol"), not the place ("in the car she swallowed a button").
_MACHINE = (r"app|apps|server|computer|printer|car|engine|mower|lawn ?mower|(?:washing |coffee |vending )?machine|toy|remote|script|rasenmäher|auto|wagen|motor|drucker|rechner|\w*maschine|automat|spielzeug|fernbedienung|appli|application|serveur|ordinateur|imprimante|voiture|"
            r"moteur|tondeuse|jouet|télécommande|aplicación|servidor|ordenador|impresora|coche|motor|cortacésped|máquina|juguete|mando")
FIGURE = re.compile(
    rf"(?:^|(?<!\bin )(?<!\bim )(?<!\bon )(?<!\bat )(?<!\bby )(?<!\bof )(?<!\bauf )(?<!\baus )(?<!\bmit )(?<!\ban )(?<!\bbei )(?<!\bdans )(?<!\bde )(?<!\ben )(?<!\bcon )\b(?:the|our|my|this|that|der|die|das|unser|unsere|mein|meine|la|le|notre|ma|mon|cette|el|mi|nuestro|nuestra|esta) )"
    rf"(?:\w+ )?(?:{_MACHINE}) (?:\w+ ){{0,1}}?(?:swallow\w*|drinks?|drank|eats?|ate|is choking|chokes|choked|schluckt|verschluckt|frisst|trinkt|avale|a avalé|boit|mange|s['’]étouffe|traga|se trag[oó]|bebe|come|se ahoga)\b(?: on)?"
    r"|\bswallow(?:s|ed|ing)? (?:\w+ ){0,3}?(?:costs?|price|fees?|pride|loss(?:es)?|words?)\b|\b(?:kosten|gebühren|stolz|verlust\w*|ärger) (?:\w+ ){0,3}?(?:ge|ver|runterge|hinunterge)schluckt\b|\b(?:ge|ver)schluckt (?:\w+ ){0,2}?(?:kosten|gebühren)\b"
    r"|\bavalée?s? (?:\w+ ){0,2}?(?:coûts?|frais|pertes?|fierté|orgueil)\b|\b(?:se )?trag(?:ó|o|ado) (?:\w+ ){0,2}?(?:costes?|gastos|costos|orgullo|pérdidas)\b|[وف]?(?:ابتلعت?|بلعت?) (?:\S+ )?(?:ال)?(?:تكاليف|تكلفة|خسائر|كبرياء\S*)"
    r"|\b(?:soap|shampoo) (?:dish|dispenser|holder)|\bporte-savon", re.I)
# "The kid's tablet does not respond": a device of somebody in the family. Only for not responding; who collapsed beside one still counts.
DEVICE = re.compile(rf"\b(?:{_MACHINE}|tablets?|tablettes?|tabletas?|laptop|pc|tv|fernseher|télé|tele|controller|router|internet|wlan|wi-?fi)\b|حاسوب|جهاز|تطبيق|خادم|طابعة|تلفاز", re.I)
ANSWERS = re.compile(r"respon|react|reagier|répon|réagi|reaccion|ستجيب", re.I)
# An appointment or a task: a day or a time together with a word such as course. Not for something swallowed.
COURSE = re.compile(r"\b(?:\w*kurs|course|class|training|workshop|lesson|appointment|task|termin|aufgabe|übung|üben|schulung|(?<!au )cours de|formation|stage|rendez-vous|tâche|atelier|curso|formación|taller|clase|cita|tarea)\b|دورة|تدريب|موعد|مهمة|ورشة", re.I)
WHEN = re.compile(r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\b(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|lunes|martes|miércoles|jueves|viernes|sábado|domingo)s?\b|"
                  r"\b\d{1,2}(?:[:.]\d{2}| ?(?:uhr|h|am|pm|o'clock))\b|\b(?:tomorrow|übermorgen|demain|mañana)\b|يوم (?:ال)?(?:أحد|اثنين|ثلاثاء|أربعاء|خميس|جمعة|سبت)|الساعة|غدا", re.I)
SWALLOWED = re.compile(r"swallow|schluckt|aval|trag|بلع|ابتلع", re.I)
_GAP = r"(?:[ ]+(?!(?:and|or|because|after|before|when|then|und|oder|weil|nachdem|bevor|wenn|dann|et|ou|parce|après|avant|quand|puis|y|o|porque|después|antes|cuando|luego)\b)[^\s,;.:!?،؛؟]+){0,5}[ ]+"


def _near(verbs: str, things: str) -> re.Pattern:
    """The verb and the thing in one phrase, in either order."""
    return re.compile(rf"\b(?:{verbs})\b{_GAP}(?:{things})\b|\b(?:{things})\b{_GAP}(?:{verbs})\b", re.I)


_RULES = {lang: {
    "alone": re.compile(rf"\b(?:{ALONE[lang]})\b", re.I),
    "many": re.compile(rf"\b(?:{MANY[lang]})\b", re.I),
    "silent": re.compile(rf"\b(?:{SILENT[lang]})\b", re.I),
    "family": re.compile(rf"\b(?:{FAMILY[lang]})\b", re.I),
    "others": re.compile(rf"\b(?:{OTHERS[lang]})", re.I),
    "mistake": (re.compile(rf"\b(?:{BY_MISTAKE[lang][0]})\b", re.I), re.compile(rf"\b(?:{TOXIC[lang]})\b", re.I), re.compile(BY_MISTAKE[lang][1], re.I)),
    "took": re.compile(rf"\b(?:{TOOK[lang]})\b", re.I),
    "stuff": re.compile(rf"\b(?:{THING[lang]}|{MEDS[lang]})\b", re.I),
    "took_near": _near(TOOK[lang], f"{THING[lang]}|{MEDS[lang]}"),
    "takes_near": _near(TAKES[lang], THING[lang]),
} for lang in TEXT}


_more = emergency_more.rules(FAMILY)


def _alone(words: str) -> re.Pattern:
    return re.compile(rf"[\s¡!.,،]*(?:{words})(?:[\s¡!.,،]+(?:{words}))*[\s!.,،]*", re.I)


# One word and nothing else is mostly a product: "Milch". These are not: fire gets the call, blood and gas the line.
_FIRE_ALONE = _alone("feuer|fire|(?:au )?feu|fuego|incendio|حريق")
_BLOOD_ALONE = _alone("blut|blood|sang|sangre|دم|gas|gaz|غاز")


def one_word(text: str) -> str | None:
    """"call" or "line" for a cry of one word. The caller leaves it out when this home has a thing by that name."""
    said = re.sub("[\u064b-\u0652\u0640]", "", unicodedata.normalize("NFC", text))
    return "call" if _FIRE_ALONE.fullmatch(said) else "line" if _BLOOD_ALONE.fullmatch(said) else None


def urgent(text: str, names=()) -> bool:
    """Whether a sentence may be an emergency, in any of the five languages, whichever one the person reads Yusri in. `names`: the people
    of this home, so "Jonas does not move" is about a person."""
    if one_word(text) == "call":
        return True
    text = unicodedata.normalize("NFC", text)  # copied text can carry "ü", "é" or "أ" as two signs, a letter and its mark
    said = " ".join(re.sub(r"[\u064b-\u0652\u0640]", "", text.replace("’", "'")).split())  # no Arabic vowel signs
    said = " ".join(FIGURE.sub(" ", said).split())
    house, coffee, message = bool(HOUSE.search(said)), bool(COFFEE.search(said)), bool(MESSAGE.search(said))
    if classic(said):  # with its own excuses: an appointment at ten excuses no heart attack
        return True
    course = bool(COURSE.search(said) and WHEN.search(said))
    if BLUE.search(said) and not course:
        return True
    if not course and _more(said, list(names)):
        return True
    for rule in _RULES.values():
        took = rule["took"].search(said)
        alone = rule["alone"].search(said)
        if alone and not (course and not took and not SWALLOWED.search(alone[0])) or rule["many"].search(said) or rule["others"].search(said):
            return True
        silent = rule["silent"].search(said)
        if silent and rule["family"].search(said) and not message and not course and not (ANSWERS.search(silent[0]) and DEVICE.search(said)):
            return True
        if all(part.search(said) for part in rule["mistake"]) or took and VOMITS.search(said):
            return True
        if coffee:
            continue
        # Told in several sentences ("Emil found a battery on the floor. He ate it", "Has she drunk it? Is that bleach?") they need not stand
        # together. So "Who drank the milk? Where is the soap?" is a false alarm, and stays one: telling the two apart by code missed real ones.
        if rule["took_near"].search(said) or not house and took and rule["stuff"].search(said):
            return True
        if not house and rule["takes_near"].search(said):
            return True
    return False
