# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The classic emergencies, told in a sentence: a heart attack, a stroke, a seizure and an electric shock by their names; drowning; the signs of a
stroke; a tongue or throat that swells or is blocked; pain in the chest or the heart, or in the left arm
together with the jaw, the neck or another sign; and whoever asks for an ambulance. They get the call (`emergency.TEXT`), in five
languages. An excuse (a film, a course, long ago, a tight shirt) takes back
only the word it explains, never the whole sentence (`_real`). No kind is ever complete: whatever is told about a person and is not known here gets the line (`stock_question.told`). The examples, those
that must call and those that must not, are in tests/ask_after_call.json, for the iPhone app too."""

import re


def _words(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.I)


def _near(one: str, other: str, gap: int = 4) -> str:
    """Both in one clause, in either order, with a few words between."""
    between = rf" (?:[^\s,;:.!?،؛؟]+ ){{0,{gap}}}?"
    return rf"(?:{one}){between}(?:{other})|(?:{other}){between}(?:{one})"


# ---- Excuses. Each stands right before or right behind the word it explains, with a few words between that begin nothing new.
_GAP = r"(?: (?!(?:and|but|now|then|while|und|aber|jetzt|dann|während|et|mais|maintenant|puis|y|pero|ahora|luego|لكن|ولكن|الآن|والآن|وهو|وهي|ثم|like|wie|comme|como|مثل|زي)(?!\w))[^\s,;:.!?،؛؟]+)"


def _before(pattern: str, gap: int = 0) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{pattern}){_GAP}{{0,{gap}}} ?$", re.I)


def _behind(pattern: str, gap: int = 0) -> re.Pattern:
    return re.compile(rf"{_GAP}{{0,{gap}}}[ -]?(?:{pattern})(?!\w)", re.I)


def _real(danger: re.Pattern, said: str, excuses=(), inside: re.Pattern | None = None) -> bool:
    """Whether the danger is told at least once without an excuse beside it."""
    found = danger.search(said)
    while found:
        if not (any(one.search(said[:found.start()]) if one.pattern.endswith("$") else one.match(said[found.end():]) for one in excuses) or inside and inside.search(found[0])):
            return True
        found = danger.search(said, found.start() + 1)
    return False


_NAMED = (r"films?|movies?|documentar(?:y|ies)|programmes?|articles?|books?|reports?|talks?|leaflets?|stor(?:y|ies)|episodes?|series|dokus?|bericht|artikel|bücher|buch|vortrag|broschüre|geschichten?|(?<!in )folge|serie|"
          r"documentaires?|reportages?|livres?|brochures?|histoires?|séries?|películas?|documental(?:es)?|artículos?|libros?|charlas?|folletos?|historias?|cuentos?|(?:ال)?(?:فيلم|مسلسل|كتاب|مقال\w*|برنامج|قصة|محاضرة|وثائقي)")
_ABOUT = r"about|über|zum|zum thema|sur|parle d['’]?(?:un|une)?|sobre|de un|de una|d['’](?:un|une)?|عن|حول"
_SOMEONE = r"(?: (?:someone|somebody|he|she|a|an|the|man|woman|has|had|gets|having|jemand|einer|er|sie|ein|eine|einen|mann|frau|hat|quelqu['’]un|il|elle|un|une|a|fait|alguien|le|da|tiene|sufre|un|una|شخص|أحد)){0,5}"
_TAUGHT = (r"courses?|class|training|lessons?|workshop|\w*kurs|schulung|cours|formation|stage|curso|clase|taller|(?:ال)?(?:دورة|درس|تدريب|ورشة|عرض|واجب|بحث)|"
           r"\w*referat|aufsatz|präsentation|hausaufgaben?|presentations?|essays?|homework|exposés?|devoirs?|presentación|redacción|deberes")
_NOT_NOW = (
    _before(rf"(?:{_NAMED}|{_TAUGHT})(?: \w+)? (?:{_ABOUT}):?", 2), _before(rf"(?:{_NAMED}|{_TAUGHT})(?: \w+)? on(?! \w*days?\b):?", 1), _before(rf"(?:courses?|kurs|cours|curso|دورة):", 1), _before(rf"(?:{_NAMED}) ?d['’]"),
    re.compile(rf"(?<!\w)(?:(?:in|im|en|dans|في) (?:the |a |this |einem |dem |der |le |la |un |una |el |ce )?(?:(?:last|first|letzten|ersten|neuen|dernier|dernière|último|última) )?(?:{_NAMED})(?: (?:der|of the|de la|du|del) (?:{_NAMED}))?|(?:{_NAMED}) (?:where|in which|in dem|in der|où|donde|que)){_SOMEONE} ?$", re.I),
    _behind(rf"(?:-| )?(?:courses?|kurs|\w*selbsthilfe\w*|support group|film|doku|documentary)"))
_YEARS = r"(?:\w+ )?(?:years?|months?|jahre?n?|monate?n?|ans?|années?|mois|años?|meses|mes|سنوات|سنة|سنين|عام|أعوام|أشهر|شهور)"
_AGO = rf"{_YEARS} ago|vor {_YEARS}|il y a {_YEARS}|hace {_YEARS}|(?:منذ|قبل|من) {_YEARS}|last year|in (?:19|20)\d\d|letztes jahr|l['’]an dernier|l['’]année dernière|el año pasado|العام الماضي|السنة الماضية|as a child|als kind"
_LONG_AGO = (
    re.compile(rf"(?<!\w)(?<!like )(?<!wie )(?<!comme )(?<!como )(?:{_AGO}){_GAP}{{0,4}} ?$", re.I), _behind(_AGO, 4),
    _before(r"(?:cards?|reha[\w-]*|therapy|therapie|kur|physio\w*|rééducation|rehabilitación|karte|recover(?:y|ing)|check-?up|exercises?|übungen|appointments?|medication|medicines?|tablets?|termin\w*|medikamente?|tabletten|nachsorge|rendez-vous|médicaments?|cita|medicación|pastillas|موعد|دواء)" + _GAP + r"{0,4} (?:after|since|following|from|nach|seit|après|depuis|después del?|tras|بعد)", 1),
    _before(r"prevent(?:ion of|ing)?|(?:the )?risk of|risiko (?:für|von)|vorbeugung|vor|gegen|prévention d[ue]|prévenir|risque d[ue]|prevención de|prevenir|riesgo de|الوقاية من|خطر", 1), _behind(r"prevention|risk|risiko|vorsorge|vorbeugung|nachsorge|reha[\w-]*"))
# A home where somebody had a stroke speaks of it every week: "Seit dem Schlaganfall geht Opa zur Physio". "Seit gestern" excuses nothing.
_SINCE = (_before(r"since (?:his|her|the|my|their|\w+['’]s)|seit (?:dem|seinem|ihrem|meinem|einem)|depuis (?:son|sa|mon|un|une|l['’])|desde (?:su|el|un|mi)|منذ|nachsorge"),)
_SAID_SO = (
    _before(r"(?:nearly|almost) (?:gave|had|got|having)(?: (?:me|him|her|us))?|(?:gave|give|gives|giving) me|will have|fast (?:einen?|den)|halben?|failli (?:faire|avoir)|presque (?:fait|eu)|casi (?:me |le |nos )?(?:da|dio|muero)|(?:كدت|كاد)(?: [^\s,;.!?]+)?", 1),
    _before(r"(?:partido|final|susto|precios?|vistas?|carrera|curvas|verano|semana|(?<!primer )(?<!segundo )(?<!tercer )(?<!cuarto )(?<!otro )día|película|cuerpo) de"), _behind(r"of (?:luck|genius)|vor lachen|de rire|de (?:la )?risa|من الضحك", 1))

_ATTACK = _words(r"heart attacks?|cardiac arrest|(?:a|another|mini[- ]?) ?stroke(?! (?:of|better|(?:less|more) than (?!(?:an?|one|two|three|four|five|ten|half|\d+)(?!\w))\w+|with (?:a|the) (?:\w+ )?(?:club|brush|racket|putter|driver))(?!\w))|seizures?|epileptic fit|shock from (?:the |an? )?(?:\w+ )?(?:socket|plug|outlet|cable|wire|fence|lamp|toaster|mains)|fingers? in(?:to)? (?:the|a) (?:socket|plug|outlet)|electric shocks?|electrocuted|"
                 r"herzinfarkt|herzanfall|herzstillstand|schlaganfall|hirnschlag|krampfanfall|(?:epileptischen?|epilepsie-?) ?anfall|stromschlag|elektrischen schlag|(?:in|an) (?:die|der|eine) steckdose (?:gefasst|gegriffen|gelangt)|"
                 r"crise cardiaque|malaise cardiaque|infarctus|doigts? dans (?:la|une) prise|arrêt cardiaque|avc|accident vasculaire cérébral|crise d['’]épilepsie|crise convulsive|convulsions|décharge électrique|électrocut\w*|"
                 r"infarto|ataque (?:al corazón|cardíaco|cardiaco|epiléptico|de epilepsia)|paro cardíaco|derrame cerebral|(?:tiene|teniendo|tenido|tuvo|dado|dio|dando) un derrame|dedos? en (?:el|un) enchufe|ictus|convulsiones|descarga eléctrica|electrocut\w*|"
                 r"ب?(?:ال)?(?:جلطة|ذبحة صدرية)|ب?(?:ال)?(?:نوبة|أزمة|ازمة) (?:ال)?(?:قلبية|صرع|صرعية)|[وب]?سكتة (?:قلبية|دماغية)|ل?ب?صعقة كهربائية|تشنجات|(?:إ|ا)?صبع\w* في (?:ال)?(?:بريز|فيش|كهرب)\w*|صعقت?(?:ه|ها) الكهرباء")

# "Since the ..." excuses no seizure, no electric shock and nothing of today: those are fresh, whoever tells what came after them.
_NOW = r"(?: (?:of|from|von|de|d['’]))? ?(?:today|this (?:morning|afternoon|evening)|just now|heute|gerade|eben|ce matin|ce soir|aujourd['’]hui|hoy|esta (?:mañana|tarde|noche)|اليوم|هذا الصباح|الآن)"
_FRESH = _words(r"seizures?|epileptic fit|electric shocks?|krampfanfall|(?:epileptischen?|epilepsie-?) ?anfall|stromschlag|crise (?:d['’]épilepsie|convulsive)|convulsions|décharge électrique|convulsiones|ataque (?:epiléptico|de epilepsia)|descarga eléctrica|"
                r"ب?(?:ال)?(?:نوبة|أزمة|ازمة) (?:ال)?(?:صرع|صرعية)|تشنجات|ل?ب?(?:ال)?صعقة (?:ال)?كهربائية|"
                r"(?:heart attack|cardiac arrest|stroke|herzinfarkt|herzanfall|herzstillstand|schlaganfall|hirnschlag|crise cardiaque|infarctus|arrêt cardiaque|avc|infarto|ataque al corazón|paro cardíaco|derrame cerebral|derrame|ictus|(?:ال)?جلطة|(?:ال)?(?:نوبة|أزمة) (?:ال)?قلبية|(?:ال)?سكتة (?:ال)?(?:قلبية|دماغية))" + _NOW)

# ---- Drowning. Not swimming and diving for fun, not a cellar under water, and not drowning in work.
_WATERS = r"pool|schwimm(?:bad|becken|halle)|\w*teich|bath(?:tub)?|tub|lake|river|sea|pond|badewanne|becken|see|teich|fluss|meer|piscine|baignoire|lac|rivière|mer|étang|piscina|bañera|lago|río|mar|estanque|(?:ال)?(?:مسبح|حوض|بحيرة|نهر|بحر|بركة)"
_DROWNS = _words(r"drown(?:s|ed|ing)?(?! (?:the|out|it) )|ertrink\w*|ertrunken|ertrank|(?:se|me|s['’]est|s['’]être|s['’]est presque|s['’]était) noi?(?:e|ent|yer|yée?s?)|noyade|"
                 r"se (?:\w+ )?ahog(?:a|ó|ando|ado|an)|ahog[áa]ndo(?:se|me)|(?:se |me )?ha ahogado|[يت]غرق|[وف]?غرقت?|غريق")
_WORK = r"work|paperwork|e-?mails?|debts?|laundry|homework|sorrow|arbeit|papierkram|schulden|wäsche|hausaufgaben|e-?mails|travail|dettes|papiers|trabajo|deudas|papeles|(?:ال)?(?:عمل|شغل|نوم|ديون|حب)"
_IN_WORK = (_behind(rf"(?:in|dans|en|im|unter|bajo|sous|في) (?:(?:my|meiner|der|le|la|les|el|the) )?(?:{_WORK})", 1), _before(r"tortas?|huevos?"))
_UNDER = _words(_near(_WATERS, r"under (?:the )?water|unter wasser|sous l['’]eau|(?:bajo|debajo del?) (?:el )?agua") + r"|bab(?:y|ies) under water|bébé sous l['’]eau|"
                r"(?:is|are|was|lies|lying|been|stays?|still|went|gone|goes|fell|child|boy|girl) under (?:the )?water|(?:liegt|ist|war|treibt|bleibt|sind) (?:\w+ ){0,4}unter wasser|"
                r"(?:est|reste|sont|coule|était|toujours) sous l['’]eau|(?:está|sigue|lleva|quedó|estaba) (?:\w+ ){0,2}(?:bajo|debajo) (?:el|del) agua|تحت الماء")
_SWIMS = r"swim(?!mers?\b|ming pools?\b)\w*|div(?:e|es|ing|er)|snorkel\w*|schwimm(?!bad|becken|halle|er|kurs)\w*|(?:ge)?tauch\w*|geschwommen|schnorchel\w*|nag(?:e|er|es|ent|eant)|plong\w*|nad(?:ar|ando)|buce\w*|(?:ال)?سباحة|[يت]سبح|(?:ال)?غوص|[يت]غوص"
_PLACE = r"cellar|bathroom|bad|salle de bains?|baño|(?:ال)?حمام|basement|garage|garden|street|road|kitchen|house|bridge|island|keller|garten|stra(?:ß|ss)e|küche|haus|wiese|insel|cave|sous-sol|jardin|rue|maison|cuisine|s[óo]tano|calle|casa|cocina|(?:ال)?(?:قبو|شارع|حديقة|بيت|مطبخ|سفينة|جزيرة)"
_SWIMMING = _words(_SWIMS)
_FOR_FUN = (_before(_SWIMS, 3), _behind(rf"{_SWIMS}|camera|kamera|world|welt", 3))
# A cellar or a street under water, but not when a pond or a pool is named: "Mia liegt im Garten im Teich unter Wasser".
_A_PLACE = (re.compile(rf"(?:^|[,;.] ?)(?:(?:the|our|der|die|das|unser\w*|le|la|les|notre|el|los|las|nuestr[oa]) )?(?:(?!(?:im|in|am|auf|en|dans|في)(?!\w))\w+ )?(?:{_PLACE}){_GAP}{{0,3}} ?$", re.I),)
_WATER_NAMED = _words(rf"{_WATERS}|swimming pools?")

# ---- The signs of a stroke.
_FACE = _words("|".join([
    _near(r"face|mouth|smile", r"droop\w*|crooked|lopsided|hang(?:s|ing)|sag(?:s|ging)|numb|paraly[sz]ed") + r"|(?:face|mouth|smile)(?: \w+){0,2}? dropped",
    _near(r"gesicht|mund|mundwinkel|lächeln", r"hängt|hängen|schief\w*|gelähmt|taub|herab"),
    _near(r"visage|bouche|sourire", r"de travers|tordue?|tombe|tombant\w*|affaissée?|paralysée?|déformée?|engourdie?"),
    _near(r"cara|boca|sonrisa", r"torcid[oa]|caíd[oa]|paralizad[oa]|ladead[oa]|desviad[oa]") + r"|(?:cara|boca) (?:está |la tiene |se le (?:ha )?(?:quedado|quedó|queda) )?dormida|(?:tiene|tengo|siente|siento|nota|noto) dormida (?:\S+ ){0,3}(?:cara|boca)",
    _near(r"وجه\w{0,3}|فم\w{0,3}|تم(?:ه|ها)", r"مائلة?|ملتوية?|ملتو|معوجة?|أعوج|مشلولة?|متدلية?|منحرفة?")]))
_PICTURE = (r"doll(?:['’]?s)?|pictures?|photos?|drawings?|masks?|snowman|puppen?|bild\w*|fotos?|zeichnung|\w*maske|schneemann|teddy\w*|poupées?|tableau|images?|dessins?|masques?|bonhomme|muñec[oa]s?|cuadros?|dibujos?|máscaras?|"
            r"(?:ال)?(?:دمية|لعبة|صورة|لوحة|رسمة|قناع)|teeth|zähne|dents|dientes")
_DRAWN = r"drew|draws?|paint(?:s|ed)?|(?:ge)?malt|malen|gezeichnet|zeichnet|dessinée?|dessine|dibuj\w*|رسمت?|[يت]رسم"
_DENTIST = r"dentist|zahnarzt|zahnärztin|dentiste|dentista|(?:طبيب )?(?:ال)?[أا]سنان"
_NO_FACE = (_before(_PICTURE), _before(_DRAWN, 5), re.compile(rf"(?! take)(?:{_GAP}(?<! take)){{0,3}} (?:{_PICTURE})(?!\w)", re.I), _behind(r"nose|nase|nez|nariz"), _behind(rf"(?:after|from|at|vom|nach|beim|chez|après|del|después|por|بعد|عند){_GAP}{{0,2}} (?:{_DENTIST})", 1))
_ON_THE_FACE = _words(_PICTURE)
_AT_ONCE = _words(r"suddenly|all of a sudden|plötzlich|auf einmal|soudain(?:ement)?|tout (?:d['’]un|à) coup|d['’]un coup|subitement|de repente|de golpe|de pronto|فجأة")
_CANNOT = _words(r"(?:cannot|can['’]?t|can no longer|could(?:n['’]t| not)|is unable to|not able to) (?:\w+ ){0,2}?(?:speak|talk|(?:move|lift|raise|feel|use) (?:\w+ ){1,3}?(?:arms?|legs?|hands?|side)|walk)|(?:speech|words) (?:is |are )?(?:slurred|gone)|slurs?|talk(?:s|ing) (?:nonsense|gibberish)|(?:redet|spricht) (?:\S+ ){0,3}?(?:wirr|undeutlich|verwaschen)|lallt|(?:parle|dit) (?:n['’]importe (?:quoi|comment)|confusément)|(?:habla|dice) (?:raro|cosas sin sentido)|[يت]هذي|كلام\w* غير مفهوم|"
                 r"(?:kann|konnte) (?:\S+ ){0,5}?(?:nicht|nichts|kaum) (?:mehr )?(?:sprechen|reden|gehen|laufen)|(?:kann|konnte) (?:\S+ ){0,5}?(?:arme?|beine?|hand|seite) (?:\S+ )?(?:nicht|nicht mehr|kaum) (?:mehr )?(?:bewegen|heben|spüren)|spricht (?:\S+ )?nicht mehr|"
                 r"(?:ne |n['’])(?:\S+ )?(?:peut|arrive|pouvait)(?: \S+)? (?:plus|pas)(?: à)? (?:parler(?! (?:à|avec|au|aux) )|marcher|(?:bouger|lever|sentir) (?:\S+ ){1,2}?(?:bras|jambes?|main|côté))|ne parle (?:plus|pas)|"
                 r"ne peut (?:soudain|tout à coup|d['’]un coup) (?:plus|pas) (?:parler|marcher|bouger)|"
                 r"no (?:puede|podía|logra|consigue) (?:hablar|caminar|andar|(?:mover|levantar|sentir) (?:\S+ ){1,2}?(?:brazos?|piernas?|manos?|lado))|no habla|"
                 r"(?:لا|ما|لم) (?:\S+ ){0,2}?(?:الكلام|التكلم|النطق|المشي|[يت]تكلم|[يت]حكي|(?:تحريك|رفع|[يت]حرك|[يت]رفع) (?:ذراع|يد|رجل|ساق|إيد|ايد)\w*)")

# ---- The tongue, the throat, the lips or the face swell, or something is stuck in the throat.
_SWELLS = _words("|".join([
    _near(r"tongue|throat|lips?|face", r"swell(?:s|ing)?|swollen|puff(?:s|ed|ing) up|clos(?:es|ing)(?: up)?|(?:getting|gets) (?:bigger|thicker)"),
    _near(r"zunge|hals|rachen|kehle|lippen?|gesicht", r"schwillt|schwellen|(?:an|zu)?geschwollen\w*|(?:wird|werden) (?:\w+ )?(?:größer|dicker)|(?:ist|wird|sind|werden) (?:\w+ )?dick") + r"|(?:hals|gesicht|zunge) (?:\w+ )?dick",
    _near(r"langue|gorge|lèvres?|visage", r"gonfl(?:e|ent|ée?s?)|enfl(?:e|ent|ée?s?)|grossit|se (?:ferme|resserre)"),
    _near(r"lengua|garganta|labios?|(?:la|su|toda la|media) cara", r"hincha\w*|se (?:\w+ )?cierra|cerrando|más grande"),
    _near(r"لسان\w{0,3}|حلق\w{0,3}|شف(?:ة|اه|اي|ت)\w{0,4}|وجه\w{0,3}", r"[يتم]?تورم\w*|متورم\w*|[يت]نتفخ\w*|منتفخ\w*|انتفخ\w*|انتفاخ|تورم|[يت]نغلق")]))
# A sore throat with a cold is swollen as well. Only the throat, only "swollen", and never with a sting, nuts or trouble breathing beside it.
_THICK = _words(_near(r"throat|hals|gorge|garganta", r"(?:a bit |slightly |etwas )?(?:swollen|geschwollen\w*|gonflée|hinchada)"))
_A_COLD = _words(r"(?:a|the|his|her|my|bad|heavy|nasty|slight) cold(?! sweat)|flu|tonsill?\w*|tonsils|erkältung|erkältet|grippe|mandelentzündung|(?:rote|dicke|entzündete|geschwollene) mandeln|mandeln (?:sind )?(?:rot|dick|entzündet|geschwollen)|rhume|angine|resfriado|resfriada|gripe|anginas|زكام|رشح|إنفلونزا|اللوزتين")
_WORSE = _words(r"ate|eaten|eating|after|swallow\w*|drool\w*|rash|hives|itch\w*|face|pale|almonds?|gegessen|isst|nach|schluck\w*|sabber\w*|ausschlag|quaddeln|juck\w*|gesicht|blass|mangé\w*|après|avale\w*|bave|boutons|visage|pâle|amandes?|comió|comido|después|tragar?|babea|ronchas|cara|pálid[oa]|almendras?|"
                r"breath\w*|air|nuts?|peanuts?|bee|wasp|stung|sting|allerg\w*|lips?|tongue|suddenly|atmen|atmet|luft|nüsse?|erdnüsse?|biene|wespe|gestochen|stich|lippen?|zunge|plötzlich|respir\w*|noix|cacahuètes?|abeille|guêpe|piqu\w*|lèvres?|langue|soudain|aire|nuez|nueces|cacahuetes?|abeja|avispa|pic\w*|labios?|lengua|de repente")
_THROAT = r"throat|windpipe|hals|rachen|kehle|luftröhre|gorge|trachée|garganta|tráquea|[وبف]?(?:ال)?(?:حلق|زور|بلعوم)\w{0,3}"
_STUCK = _words(_near(r"stuck|lodged|caught|steckt|stecken|steckengeblieben|klemmt|sitzt fest|feststeckt|coincée?s?|bloquée?s?|atascad\w*|atragantad\w*|atravesad\w*|clavad\w*|quedado|queda|atasca|علقت?|عالقة?|[يت]علق|محشورة?|انحشرت?", _THROAT, 5))
_NO_LUMP = (_before(r"frog|lump(?! of)|frosch|kloß|chat|boule(?! (?:de|du) | d['’])|nudo|غصة", 2),)
_LUMP = _words(r"frog|lump(?! of)|frosch|kloß|chat|boule(?! (?:de|du) | d['’])|nudo|غصة")
_IN_THE_THROAT = _words(r"(?:has|have|got|with|and) (?:[^\s,;.!?]+ ){1,5}?in (?:his|her|the|my|their) throat|(?:hat|habe|haben|mit|und) (?:[^\s,;.!?]+ ){1,4}?(?:im hals|in der (?:kehle|luftröhre))|(?:a|ai|avec|et) (?:[^\s,;.!?]+ ){1,4}?dans la gorge|"
                        r"(?:tiene|tengo|con|y) (?:[^\s,;.!?]+ ){1,4}?en la garganta|في حلق(?:ه|ها|ي) \w+|\w+ في حلق(?:ه|ها|ي)")
_ONLY_SORE = _words(r"frog|lump(?! of)|tickle|sore|cough\w*|cold|phlegm|scratch\w*|dry|ache|infection|frosch|kloß|kratzen|kratzt|brennen|kitzeln|schleim|husten|rötung|belag|entzündung|schmerzen|weh|chat|boule(?! (?:de|du) | d['’])|irritation|mal|picotement\w*|glaire\w*|toux|"
                    r"nudo|picor|molestias?|flemas?|carraspera|tos|irritación|infección|dolor|ألم|وجع|التهاب|حرقة|احتقان|بلغم|حكة|جفاف|غصة")

_AMBULANCE_AGO = (_before(_AGO, 4), _behind(rf"(?:(?:for|für|pour|para) \w+ )?(?:{_AGO})"))

# ---- Pain in the chest or the heart, or in the left arm together with something else.
_PAIN = (r"pains?|hurts?|hurting|aches?|aching|stabbing|\w*schmerz(?:en|t)?|weh|stechen|sticht|mal(?= (?:à|au|aux|dans|en))|fait (?!pas |plus )(?:\S+ ){0,2}?mal|douleurs?|douloureu(?:x|se)|dolor(?:es)?|duele\w*|punzadas?|(?:ال)?[أا]لم|آلام|(?:ال)?وجع|[يتب]\w?وجع\w*|[يت]ؤلم\w*|نغزة")
_BREAST = r"chest|brust(?:korb)?|poitrine|pecho|thorax|tórax|ب?(?:ال)?صدر\w{0,3}"
_CHEST = _words(_near(_BREAST, _PAIN) + r"|brustschmerz\w*|"
                # The linguist's words, 28 December 2026.
                r"(?:douleurs?|pointes?|pincements?) au c(?:œ|oe)ur|"
                r"dolor torácico|(?:duele|dolor en) el corazón|"
                r"صدر(?:ي|ه|ها) (?:\S+ ){0,2}(?:ب?[يت]?وجع\w*|واجع\w*)|نغزات (?:\S+ ){0,2}ب?(?:ال)?صدر\w{0,3}|قلب(?:ي|ه|ها) (?:\S+ )?(?:يؤلم\w*|ب?[يت]?وجع\w*|واجع\w*)|(?:[أا]لم|وجع|نغزة) (?:في |ب)قلب(?:ي|ه|ها)|"
                r"heart hurts|(?:pains?|stabbing) in (?:my|his|her|the) heart|"
                r"herzschmerzen|(?:schmerz\w*|stechen|druck) (?:im|am) herz(?:en)?|"
                r"douleurs? thoraciques?")
_TIGHT = _words(_near(_BREAST, r"tight(?:ness)?|heavy|crushed|pressure|burning|elephant|druck|drückt|enge?|engegefühl|schwer|zugeschnürt|brennen|brennt|oppression|oppressée|oppresse|brûlures?|brûle|pression|serrements?|serrée?|serre|étau|pincements?|lourde|"
                       r"opresión|oprimido|presión|pinchazos?|quemazón|ardor|pesado|aprieta|apretado|ب?(?:ضغط|ضيقة?|ضايق|حرق(?:ة|ان)|ثقل|كتمة|مكتوم|خنقة)") + rf"|brustenge|(?:weight|poids|peso) (?:[^\s,;:.!?،؛؟]+ ){{0,3}}?(?:on|sur|dans|en|sobre|encima del?) (?:\S+ )?(?:{_BREAST})")
_HEART = _words(r"(?:heart|heart is) (?:really |suddenly )?(?:hurts?|hurting|aches|aching)|heart pains?|pains? in (?:my|his|her|the) heart|herz (?:[^\s,;.!?]+ ){0,3}(?:weh|schmerzt|sticht|krampft)|herzschmerzen|herzstechen|(?:schmerzen|stechen|stiche) (?:im|am) herz(?:en)?|"
                r"(?:douleurs?|pincements?) (?:\w+ )?au c(?:œ|oe)ur|douleurs? cardiaques?|c(?:œ|oe)ur (?:me |lui )?fait (?!pas |plus )(?:\S+ ){0,2}?mal|(?:duele|dolor|punzadas?) (?:\w+ )?(?:en )?(?:el )?corazón|" + _near(r"(?:ال)?قلب(?:ي|ه|ها)?", r"[أا]لم|وجع|[يت]ؤلم\w*|[يتب]\w?وجع\w*", 2))
_LEFT_ARM = _words(_near(r"left arm|linke[nrsm]? arm|bras gauche|brazo izquierdo|[وبل]?(?:ال)?(?:ذراع|[إا]?يد)\w{0,3} (?:ال)?(?:يسرى|يسار|شمال|شمالي)", _PAIN + r"|numb|tingl\w*|heavy|taub|kribbel\w*|engourdi|dormido|خدر\w*"))
_JAW = _words(_near(r"jaw|kiefer|mâchoire|mand[íi]bula|(?:ال)?فك(?:ه|ها|ي)?", _PAIN) + r"|kieferschmerzen")
# The arm alone may be a bruise and the jaw alone a tooth: they keep the line. Together, or with the neck, the heart or the chest, they call.
_WITH_THE_ARM = _words(r"jaws?|neck|heart|chest|\w*kiefer\w*|hals|nacken|herz(?:en)?|brust\w*|mâchoire|cou|c(?:œ|oe)ur|poitrine|mand[íi]bula|cuello|corazón|pecho|و?ب?(?:ال)?(?:فك|رقب[ةت]|قلب|صدر)(?:ي|ه|ها)?")
# Beside the arm or the jaw these are signs of a heart attack.
_SIGNS = _words(r"sweat\w*|pale|sick|nause\w*|vomit\w*|threw up|breath\w*|dizzy|faint\w*|suddenly|schwitz\w*|schweiß\w*|blass\w*|bleich|übel\w*|erbr\w*|atemnot|(?:keine|kaum) luft|kurzatmig|schwind(?:e)?lig|schwindel|plötzlich|auf einmal|"
                r"transpir\w*|sue(?:urs?)?|pâle|nausées?|vomi\w*|essoufflée?|souffle|vertiges?|soudain(?:ement)?|tout (?:d['’]un|à) coup|malaise|suda\w*|sudor|pálid[oa]|náuseas?|vomit\w*|(?:falta|sin) (?:el )?aire|maread[oa]|mareos?|de repente|de pronto|"
                r"و?(?:[يت]تعرق\w*|عرق\w*|[يت]عرق|شاحبة?|غثيان|[يت]تقي[أا]\w*|دوخة|دايخ\w*|دوار|ضيق (?:في )?(?:ال)?تنفس|فجأة)")
_AMBULANCE = r"ambulances?|krankenwagen|rettungswagen|rettungsdienst|notarzt(?:wagen)?|ambulanz|ambulancias?|(?:سيارة )?(?:ب|بال|ال|لل)?[إا]سعاف"
_ASKS_FOR_IT = _words(rf"(?:needs?|call|send|get|fetch|i want|we want|brauch(?:e|en|t)|ruf(?:e|en|t)?|hol(?:e|en|t)?|schick(?:e|en|t)?|schnell|il (?:me |nous |lui )?faut|besoin d['’e]|appel(?:ez|le|ons|er)|envoy(?:ez|er)|necesit(?:o|a|an|amos)|llam(?:a|ad|en|ar|e)|mand(?:a|en|ad)|env[íi](?:a|en|ad)|"
                      rf"[أا]حتاج|[نتي]حتاج|محتاجة?|بد(?:ي|نا)|[أا]ريد|[نأا]ريد|[أا]تصل(?:وا|ي)?|[أا]طلب(?:وا|ي)?) ?(?:[^\s,;:.!?،؛؟]+ ){{0,4}}?(?:{_AMBULANCE})|(?:quick(?:ly)?|vite|schnell|rápido|بسرعة),? (?:an? |einen? |une |una )?(?:{_AMBULANCE})|(?:{_AMBULANCE}),? (?:now|please|quick(?:ly)?|fast|schnell|bitte|sofort|rufen|holen|vite|s['’]il|rápido|ya|por favor|بسرعة|حالا|فورا)")
# A toy, or not needed: only what belongs to the ambulance itself. "Opa bewegt sein Bein nicht, ruf einen Krankenwagen" still calls.
_NO_AMBULANCE = _words(rf"(?:toy|lego|playmobil|spielzeug)[- ]?(?:{_AMBULANCE})|(?:{_AMBULANCE}) (?:toys?|puzzle|from lego|(?:von|aus) (?:playmobil|lego)|en jouet|de juguete|لعبة|للعب)|(?:{_AMBULANCE}) (?:[^\s,;.!?]+ ){{0,2}}?(?:birthday|christmas|geburtstag|weihnachten|anniversaire|noël|cumpleaños|navidad|on the list|auf die liste)|"
                       rf"(?:not|\w+n['’]t|no longer|never) (?:need|call|want|send) (?:\w+ )?(?:{_AMBULANCE})|no ambulance|keine?n? (?:{_AMBULANCE})|(?:{_AMBULANCE}) nicht|(?:{_AMBULANCE})[- ](?:compan(?:y|ies)|bill|invoice|rechnung|service about)|(?:pas|plus) (?:besoin |d['’e]|l['’]|une? )[^,;.!?]*(?:{_AMBULANCE})|n['’](?:appel|envoy)\w* pas|no (?:necesit|llam|mand|env)\w* (?:a )?(?:\w+ )?(?:{_AMBULANCE})|"
                       rf"(?:لا|ما|لم) (?:[أا]حتاج|[نتي]حتاج|بدي|بدنا|[نأا]ريد|تتصل\w*|تطلب\w*) (?:\S+ )?(?:{_AMBULANCE})")
# Clothes excuse a tight chest and never a pain. A piece of furniture, meat, nursing and sore muscles excuse both, where they belong to it.
_CLOTHES = r"shirt|t-?shirt|jacket|jumper|sweater|dress|bra|hemd|bluse|jacke|kleid|pulli|pullover|bh|chemise|veste|robe|pull|soutien-gorge|camis[ae]\w*|chaqueta|vestido|jersey|sujetador|(?:ال)?(?:قميص|فستان|جاكيت|كنزة)"
_NURSING = r"stillen|(?:from |after |while )?breast ?feeding|nursing(?! home)|en allaitant|pendant l['’]allaitement|al amamantar|por la lactancia|muskelkater|agujetas|sore muscles?|الرضاعة"
_NO_CHEST = (_behind(r"of drawers|freezer|(?:de|d['’]) ?(?:poulet|porc|dinde|veau|bœuf|boeuf|canard|pollo|pavo|cerdo|ternera)|دجاج"), _before(r"treasure|tool|ice|medicine|toy|wooden|(?<!years )(?<!year )(?<!months )old|blanket|oak"), _behind(_NURSING, 3), _before(_NURSING, 3))
_NOT_THE_CHEST = _words(_NURSING)
_IN_CLOTHES = _words(rf"chest (?:of \w+|press|day|workout|exercises?)|(?:toy|tool|treasure|wooden|(?<!years )(?<!year )(?<!months )old|blanket|medicine|ice|oak) chest|{_CLOTHES}|{_NURSING}")
_TOO_TIGHT = (*_NO_CHEST, _before(_CLOTHES, 4), _behind(_CLOTHES, 3), _behind(r"(?:poulet|porc|pollo|pavo)", 2))
_AFTER_THE_DENTIST = (_behind(rf"(?:after|from|nach|vom|wegen|après|depuis|por|después|بعد|من){_GAP}{{0,2}} (?:{_DENTIST}|tooth\w*|braces?|\w*zahn\w*|spange|appareil|muelas?|ortodon\w*|ضرس|vaccin\w*|jab|impfung|vacuna\w*|(?:ال)?(?:لقاح|تطعيم|إبرة))", 1),)
# What is said NOT to hurt is cut out, and the rest is judged: "Schmerzen in der Brust, keine Schmerzen im Arm" still calls.
_WHERE_NOT = r"(?: (?:in|im|am|à|au|aux|dans|en|في|ب) ?(?:the |my |his |her |der |dem |la |le |l['’]|el |su |mi )?[^\s,;.!?،]+)?"
_NOT_HURTING = _words(rf"(?:no|without|not any|isn['’]t any)(?: more| longer any)? (?:chest |heart )?(?:pains?|ache){_WHERE_NOT}|(?:does not|doesn['’]t|not) hurt|(?:keine?n?|ohne) (?:\w*schmerz\w*|stechen|druck){_WHERE_NOT}|(?:tut|tun) (?:\S+ )?nicht (?:mehr )?weh|"
                      rf"n(?:e |['’])(?:\w+ )?(?:plus|pas) (?:de |d['’]|du tout )?(?:mal|douleurs?){_WHERE_NOT}|(?:^|, ?)(?:plus|pas) (?:de |d['’])?(?:mal|douleurs?){_WHERE_NOT}|sans douleurs?{_WHERE_NOT}|"
                      rf"(?:ya )?no (?:me |le |te |les )?duele\w*(?: (?:el|la) \S+)?|sin dolor(?:es)?{_WHERE_NOT}|no (?:tiene|tengo|hay) dolor(?:es)?{_WHERE_NOT}|(?:لا يوجد|بدون|بلا|ليس هناك|ما في|لا) (?:[أا]لم|وجع){_WHERE_NOT}|(?:لا|لم يعد|ما عاد) (?:\S+ )?(?:[يت]ؤلم\w*|[يتب]\w?وجع\w*)")


def classic(said: str) -> bool:
    """Whether one of the classic emergencies is told. `said` with one space between words and no Arabic vowel signs."""
    if _real(_ATTACK, said, (*_NOT_NOW, *_LONG_AGO, *_SINCE, *_SAID_SO)) or _real(_FRESH, said, (*_NOT_NOW, *_LONG_AGO, *_SAID_SO)) or _real(_DROWNS, said, (*_NOT_NOW, *_IN_WORK)) or _real(_UNDER, said, (*_NOT_NOW, *_FOR_FUN, *(() if _WATER_NAMED.search(said) else _A_PLACE)), _SWIMMING):
        return True
    if _real(_FACE, said, (*_NOT_NOW, *_NO_FACE), _ON_THE_FACE) or _AT_ONCE.search(said) and _CANNOT.search(said) or _SWELLS.search(_THICK.sub(" , ", said) if _A_COLD.search(said) and not _WORSE.search(said) else said):
        return True
    if _real(_STUCK, said, _NO_LUMP, _LUMP) or _real(_IN_THE_THROAT, said, (), _ONLY_SORE):
        return True
    hurts = _NOT_HURTING.sub(" , ", said)
    if _real(_CHEST, hurts, (*_NOT_NOW, *_NO_CHEST), _NOT_THE_CHEST) or _real(_TIGHT, hurts, _TOO_TIGHT, _IN_CLOTHES) or _HEART.search(hurts):
        return True
    arm, jaw = _real(_LEFT_ARM, hurts, _AFTER_THE_DENTIST), _real(_JAW, hurts, _AFTER_THE_DENTIST)
    if arm and (_WITH_THE_ARM.search(hurts) or _SIGNS.search(hurts)) or jaw and _SIGNS.search(hurts):
        return True
    return _real(_ASKS_FOR_IT, _NO_AMBULANCE.sub(" , ", said), (*_NOT_NOW, *_AMBULANCE_AGO))
