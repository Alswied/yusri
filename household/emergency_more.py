# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""General cases beside the list in emergency.py, whoever it is about: somebody does not wake up or cannot be woken; somebody took too much
of a medicine (too many, the whole pack, all at once, a double dose, twice instead of once); somebody does not react, move or open the
eyes, or collapsed. The words and rules are the iPhone app's (EmergencyMore.swift), so both apps answer alike: change them there and here.

Sleeping through an alarm clock, tablets that were bought, "three times a day" and a server or a door that does not react are none."""

import re
from types import SimpleNamespace


def _words(pattern: str, end: str = r"(?!\w)") -> re.Pattern:
    return re.compile(rf"\b(?:{pattern}){end}", re.I)


# ---- Somebody does not wake up.
ASLEEP = [_words(p) for p in [
    r"(?<!\bi )(?<!\bwe )(?<!\byou )(?:does not|doesn'?t|won'?t|will not) wake(?! (?:up\b|him|her|me|us|the|my|our|until|before|early|at|in\b|on\b))",
    r"(?:lässt|laesst|lassen) sich (?:\w+ ){0,2}?(?:nicht|kaum) (?:mehr )?wach (?:machen|kriegen|bekommen|rütteln)",
    # en: "Grandpa won't wake up", not "I can't wake up in the morning" and not "did not wake up the baby".
    r"(?<!\bi )(?<!\bwe )(?<!\byou )(?:does not|doesn'?t|did not|didn'?t|won'?t|will not|would not|wouldn'?t|is not|isn'?t|['’]s not|no longer|can'?t|cannot|can not) (?:even )?(?:wak(?:e|es|ing)|waking) up(?! (?:the|my|our|his|her|me|us)\b)",
    r"(?:can'?t|cannot|can not|could not|couldn'?t|unable to|not able to|impossible to|won'?t|nobody can|no one can) (?:be (?:woken|roused|awakened)|(?:wake|rouse)(?: up)? (?!up\b|me\b|us\b|early\b|at\b|in\b|on\b|before\b|without\b|for\b|because\b|so\b|and\b|until\b)\w+|get (?!me\b|us\b)\w+ (?:to wake up|awake))",
    r"(?<!\bi )(?<!\bwe )(?:never|has not|hasn'?t|have not|haven'?t|had not|hadn'?t) (?:woke|woken|awoke|waked)(?: up)?(?! (?:the|my|our|his|her|me|us|before|until|till|early|at)\b)",
    # de
    r"(?<!\bich )(?<!\bwir )wacht (?:\w+ ){0,3}?(?:nicht|kaum|nimmer) (?:\w+ ){0,2}?auf",
    r"(?<!\bich )(?<!\bwir )(?:wird|wurde|werden) (?:\w+ ){0,3}?(?:nicht|kaum) (?:mehr )?wach",
    r"(?:ist|sind) (?:\w+ ){0,3}?(?:nicht|noch nicht) (?:mehr )?aufgewacht",
    r"(?:will|wollte|möchte) (?:\w+ )?(?:nicht|nie) (?:mehr )?aufwachen",
    r"(?:kann|können|konnte|konnten|lässt|laesst) (?:(?!mich\b|uns\b)\w+ ){1,3}?(?:nicht|kaum) (?:mehr )?(?:auf)?wecken",
    r"(?:bekomm|krieg)\w* (?:(?!mich\b|uns\b)\w+ ){1,3}?(?:nicht|kaum) (?:mehr )?wach",
    # fr
    r"se réveill(?:e|ait|ent) (?:toujours )?(?:pas|plus)|s['’](?:est|était) (?:toujours )?(?:pas|plus) réveillée?|se sont (?:toujours )?pas réveillée?s|ne (?:veut|veulent) (?:pas|plus) se réveiller|impossible (?:à|de) (?:le |la |les |l['’])?réveiller",
    r"(?:arrive|arrivons|arrivent|peux|peut|pouvons|parviens|parvient|parvenons) (?:pas|plus) (?:à )?(?:le |la |les |l['’])?réveiller",
    # es
    r"no se (?:despierta|despiertan|despertó|desperto|ha despertado|quiere despertar)|no (?:puedo|podemos|logro|logramos|consigo|conseguimos|hay (?:manera|forma) de) despertar(?:l[oae]s?| a \w+)",
    # ar, as written and as spoken
    r"[وف]?(?:لا|لم|ما|مش|لن)(?: يعد| تعد| عم| عاد)? (?:[بع]?[يت](?:ستيقظ|صحو|صحى|صح|فيق|فق)|صحيت?|فاقت?|استيقظت?)",
    r"[وف]?(?:لا|لم|ما|مش|لن) (?:عم )?(?:أستطيع|استطيع|نستطيع|أستطع|استطع|نستطع|أقدر|اقدر|نقدر|قادر|قادرة|قادرين|يمكنني|يمكننا|أتمكن|نتمكن)(?: من| على| أن)? ?(?:إيقاظ|ايقاظ|أوقظ|نوقظ|أصحي|نصحي|إفاقة)\w*",
]]
FELL = _words(r"fell|fallen|fainted|collapsed|tipped over|umgekippt|umgefallen|gestürzt|hingefallen|gefallen|zusammengebrochen|tombée?|chute|malaise|effondrée?|(?:se )?(?:cayó|caído|caida|caída)|desplomó|desplomado|[وف]?(?:سقطت?|وقعت?|انهارت?|تعثرت?)")
# Through an alarm clock, in time, at night, by itself: how somebody sleeps, not what happened.
HABIT = _words("|".join([
    r"(?:when|if|unless|even if|although) .*(?:alarm|clock|rings?|bell|noise|music|loud|phone)|(?:by|with|from|to|through) (?:the|his|her|their|an?) (?:\w+ )?alarm|on time|in time|by (?:him|her|it|them)sel(?:f|ves)|at night|during the night|(?:in the|every) mornings?|for (?:school|work|breakfast|lunch|dinner)|early|earlier|easily|well|until (?!now\b)|till (?!now\b)|before|without (?:the|an?|his|her) \w+|on (?:\w+ days|weekends|sundays|saturdays)|tired|sleepy|again (?:at|before|until)",
    r"(?:wenn|sobald|falls|obwohl|weil) .*(?:wecker|alarm|klingel\w*|läute\w*|musik|laut|lärm|handy)|(?:vom|von (?:sein|ihr|d)em|durch den|bei dem|beim|mit dem|ohne) wecker|pünktlich|rechtzeitig|von (?:selbst|allein\w*)|für die (?:schule|arbeit)|zur (?:schule|arbeit)|nachts|morgens|(?:nicht|nie) (?:so |immer |sehr )?(?:früh|gern\w*|gut|leicht)|zu spät|vor (?:\w+ uhr|\d|sieben|acht|neun|zehn)|bis (?!jetzt\b|heute\b)|erst|ohne (?:sein|ihr|den|die|das|mein)\w* \w+|am wochenende|sonntags|samstags|müde|um (?:\d+|sechs|sieben|acht|neun|zehn)",
    r"(?:quand|si|lorsque|même si|dès que) .*(?:réveil|alarme|sonne|sonnerie|bruit|musique)|avec (?:le|son|un) réveil|à l['’]heure|à temps|la nuit|les? matins?|pour (?:l['’]école|le travail)|(?:si |très |trop )?tôt|facilement|tout seul|toute seule|avant|sans (?:le|la|son|sa|un|une) \w+|jusqu['’]à (?!maintenant\b|présent\b)|le (?:week-end|dimanche|samedi)",
    r"(?:cuando|si|aunque|en cuanto) .*(?:despertador|alarma|suena|ruido|música|timbre)|con (?:el|la|su) (?:despertador|alarma)|a tiempo|(?:por|de) la noche|de noche|por las mañanas|para (?:ir )?(?:a |al )?(?:la )?(?:escuela|cole|colegio|trabajo)|temprano|pronto|fácilmente|bien|sol[oa]|antes|sin (?:el|la|su|un|una) \w+|hasta (?!ahora\b)|los (?:domingos|sábados|fines)",
    r"(?:عندما|إذا|اذا|حين|لما|كلما|مهما|رغم) .*(?:منبه|المنبه|يرن|رن|الجرس|جرس|الموسيقى|صوت)|(?:على|من|مع|بـ?)(?: ?صوت)? ?(?:ال)?منبه|(?:في|على) الوقت|في الموعد|مبكرا|باكرا|بكير|ليلا|في الليل|بالليل|صباحا كل يوم|كل صباح|للمدرسة|للعمل|بسهولة|وحدها?|لوحدها?|قبل|بدون|حتى (?!الآن|الان|اللحظة)",
]))
DEVICE = _words(r"computer|laptop|notebook|pc|mac|macbook|ipad|iphone|phone|tablet|screen|monitor|display|tv|console|printer|server|app|robot|camera|watch|rechner|handy|bildschirm|fernseher|drucker|konsole|kamera|uhr|roboter|staubsauger|ordinateur|téléphone|écran|télé|télévision|imprimante|serveur|montre|console|ordenador|portátil|móvil|pantalla|televisor|tele|impresora|servidor|reloj|consola|(?:ال)?(?:حاسوب|كمبيوتر|لابتوب|هاتف|شاشة|تلفاز|تلفزيون|طابعة|خادم|ساعة|جهاز)")

# ---- Too much medicine.
def _too_much() -> list[str]:
    many = r"(?:[5-9]|\d{2,}) "
    en = r"(?:\w+ )?(?:tablets?|pills?|capsules?|medicines?|medications?|meds|painkillers?|sedatives?|antidepressants?|(?:cough )?syrup|insulin|ibuprofen|paracetamol|aspirin|opioids?)(?! (?:left|remaining|in|on|out|home|back|to|with)\b)"
    de = r"\w*(?:tabletten?|pillen?|kapseln?|medikamente?n?|medizin|arznei\w*|schlafmittel|schmerzmittel|beruhigungsmittel|(?:husten|fieber)saft|insulin|ibuprofen|paracetamol|aspirin|tropfen(?! (?!genommen|eingenommen)\w))"
    fr = r"(?:comprimés?|cachets?|somnifères?|pilules?|gélules?|médicaments?|calmants?|anxiolytiques?|antidouleurs?|sirop(?! (?:de (?:fraise|menthe|grenadine|citron|cassis|pêche|framboise|sucre)|d['’]érable))|insuline|ibuprofène|paracétamol|doliprane|aspirine)"
    es = r"(?:pastillas?|píldoras?|pildoras?|comprimidos?|tabletas?|cápsulas?|somníferos?|medicamentos?|medicinas?|medicación|analgésicos?|calmantes?|tranquilizantes?|jarabe|insulina|ibuprofeno|paracetamol|aspirinas?)"
    ar = r"(?:ال)?(?:حبوب|حبات|أقراص|اقراص|أدوية|ادوية|دواء|مسكنات|منومات|مهدئات|أنسولين|انسولين|باراسيتامول)\w*"
    tookAr = r"[وف]?(?:أخذ|اخذ|تناول|شرب)(?:ت|وا|نا)? "
    # The tablets of a dishwasher and the drops of the rain are no medicine.
    noMachine = r"(?!(?:spül|geschirr|wasch|reinig|regen|wasser|wc|entkalk)\w*)"
    return [
        r"(?:took|taken|had|injected) (?:\w+ ){0,3}?(?:too many|too much) (?:of )?(?:(?:his|her|their|the|my|those|these) )?" + en,
        r"(?:took|taken) (?:(?!at\b)\w+ ){0,2}?" + many + en,
        r"(?:too many|too much) (?:of (?:his|her|their|the|my) )?" + en + r" (?:\w+ ){0,3}?(?:taken|took)",
        r"(?<!um )(?:zu ?viele?n?|" + many.strip() + r") (?:(?:von )?(?:seinen|ihren|den|meinen|seiner|ihrer|der|seine|ihre|starke|verschiedene) )?" + noMachine + de + r" (?:\w+ ){0,3}?(?:genommen|eingenommen|gespritzt|intus|getrunken)",
        r"(?:nahm|nahmen) (?:\w+ ){0,3}?zu ?viele?n? " + noMachine + de,
        r"(?:pris|prise?s?|bu|avait|injecté) (?:\w+ ){0,3}?(?:trop (?:de |d['’])|" + many + r")(?:(?:ses|ces|mes|son|sa) )?" + fr,
        r"trop pris (?:de |d['’])(?:(?:ses|ces|mes|son|sa) )?" + fr,
        r"(?:tomado|tomó|tomo|tomé|ingerido|bebido|inyectado) (?:(?!las?\b)\w+ ){0,3}?(?:demasiad[oa]s? |" + many + r")(?:(?:de )?(?:sus|mis|las|los|su) )?" + es,
        r"(?:tomado|tomó|tomé) (?:\w+ ){0,2}?" + es + r" (?:de más|en exceso)|(?:tomado|tomó|tomé) más " + es + r" de (?:la cuenta|lo debido)",
        tookAr + r"(?:\w+ ){0,2}?(?:(?:الكثير|كثيرا|العديد|(?:عددا? |كمية )(?:كبيرا?|كبيرة|زائدا?|زائدة)) من |" + many + r")" + ar,
        tookAr + r"(?:\w+ ){0,2}?" + ar + r" (?:\w+ ){0,2}?(?:كثيرا?|كثيرة|زيادة|بكثرة|أكثر من (?:اللازم|المسموح))",
        tookAr + r"(?:\w+ ){0,2}?أكثر من اللازم من " + ar,
    ]


TOO_MUCH = [_words(p) for p in _too_much()]
# What a person takes, whatever it is called: also "Blutdrucktabletten" and "blood pressure tablets".
MEDICINE = {
    "en": r"tablets?|pills?|capsules?|medicines?|medications?|meds|painkillers?|sedatives?|sleeping aids?|antidepressants?|syrup|insulin|ibuprofens?|paracetamols?|tylenol|aspirins?|opioids?|(?:eye |cough |nose )?drops",
    "de": r"(?!(?:spül|geschirr|wasch|reinig|regen|wasser|wc|entkalk|schmutz)\w*)\w*(?:tabletten?|pillen?|kapseln?|medikamente?n?|medizin|arznei\w*|schlafmittel|schmerzmittel|beruhigungsmittel|(?:husten|fieber)saft|insulin|ibuprofen|paracetamol|aspirin|tropfen(?! (?:\w*öl|wasser|milch|honig|zitrone\w*|essig|sahne|soße|sauce|parfüm|blut|farbe)\b))",
    "fr": r"comprimés?|cachets?|somnifères?|pilules?|gélules?|médicaments?|calmants?|anxiolytiques?|antidouleurs?|sirop(?! (?:de (?:fraise|menthe|grenadine|citron|cassis|pêche|framboise|sucre)|d['’]érable))|insuline|ibuprofènes?|paracétamols?|dolipranes?|aspirines?|gouttes",
    "es": r"pastillas?|píldoras?|pildoras?|comprimidos?|tabletas?|cápsulas?|somníferos?|medicamentos?|medicinas?|medicación|analgésicos?|calmantes?|tranquilizantes?|jarabe|insulina|ibuprofenos?|paracetamol(?:es)?|aspirinas?|gotas",
    "ar": r"(?:ال)?(?:حبوب|حبات|حبة|أقراص|اقراص|أدوية|ادوية|دواء|مسكنات|مسكن|منومات|مهدئات|شراب (?:ال)?(?:سعال|كحة|سخونة|حرارة|دواء)|أنسولين|انسولين|إنسولين|باراسيتامول|بنادول|قطرات)\w*",
}
# Taken, swallowed, drunk, injected or given, as it happened.
TOOK = {
    "en": r"took|taken|swallowed|had(?!.*\b(?:left|remaining|more|buy|need|at home|in the|on the|last week)\b)|drank|drunk|injected|gave|given",
    "de": r"genommen|eingenommen|nahm|nahmen|geschluckt|verschluckt|getrunken|\w*getrunken|trank|gespritzt|injiziert|gegeben|verabreicht|intus",
    "fr": r"pris|prise?s?|avalée?s?|bu|bue|injectée?s?|donnée?s?",
    "es": r"tomado|tomó|tomo|tomé|tragado|tragó|bebido|bebió|ingerido|inyectado|inyectó|inyecté|dado|dio|di",
    "ar": r"[وف]?(?:أخذ|اخذ|تناول|شرب|بلع|ابتلع|حقن|أعطي|اعطي|أعطى|اعطى)(?:ت|نا|وا|ته|تها|تك)?(?:ه|ها)?",
}
# Five and more, in digits and in words; an hour, a day or a weight is no number of tablets.
MANY = {
    "en": r"(?<!\bat )(?<!\bby )(?<!\bfor )(?:[5-9]|\d{2,}|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|eighteen|twenty|thirty|forty|fifty|a dozen|dozens of|a handful of|a fistful of)(?: of (?:his|her|their|the|my))? (?:(?!mg\b|g\b|ml\b|drops\b|o'clock|am\b|pm\b|minutes?\b|hours?\b|days?\b|weeks?\b|months?\b|years?\b|units?\b)\w+ ){0,3}?",
    "de": r"(?<!\bum )(?<!\bgegen )(?<!\bab )(?<!\bbis )(?<!\bseit )(?:[5-9]|\d{2,}|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|dreizehn|vierzehn|fünfzehn|sechzehn|zwanzig|dreißig|dreissig|vierzig|fünfzig|ein dutzend|dutzende|eine handvoll|eine hand voll) (?:(?!mg\b|g\b|ml\b|uhr\b|minuten?\b|stunden?\b|tagen?\b|tage\b|wochen?\b|monaten?\b|jahren?\b|einheiten\b)\w+ ){0,3}?",
    "fr": r"(?<!\bà )(?<!\bdepuis )(?<!\bvers )(?:[5-9]|\d{2,}|cinq|six|sept|huit|neuf|dix|onze|douze|quinze|vingt|trente|une poignée de|une dizaine de|une douzaine de|une vingtaine de) (?:de (?:ses|mes|ces) )?(?:(?!mg\b|g\b|ml\b|heures?\b|h\b|minutes?\b|jours?\b|semaines?\b|mois\b|ans\b|unités\b)\w+ )?",
    "es": r"(?<!\blas )(?<!\bhace )(?<!\bdesde )(?:[5-9]|\d{2,}|cinco|seis|siete|ocho|nueve|diez|once|doce|quince|veinte|treinta|un puñado de|una decena de|una docena de) (?:de (?:sus|mis|las|los) )?(?:(?!mg\b|g\b|ml\b|horas?\b|minutos?\b|días?\b|semanas?\b|meses\b|años\b|unidades\b)\w+ )?",
    "ar": r"(?<!الساعة )(?<!منذ )(?:[5-9]|\d{2,}|خمس|خمسة|ست|ستة|سبع|سبعة|ثماني|ثمانية|ثمان|تسع|تسعة|عشر|عشرة|عشرين|عشرون|عشرات|ثلاثين|حفنة من|حفنة) (?:(?!مجم|ملغ|مل\b|ساعات|دقائق|أيام|أسابيع|أشهر|سنوات|وحدات)\w+ )?",
}
# One or two at once is a dose.
FEW = _words(r"(?:one|two|1|2|a|half an?|eine?n?|zwei|une?|deux|una?|dos) (?:\w+ ){0,2}?(?:tablets?|pills?|capsules?|\w*tabletten?|\w*pillen?|\w*kapseln?|paracetamol|ibuprofen|aspirin\w*|comprimés?|cachets?|pilules?|gélules?|pastillas?|comprimidos?|cápsulas?)|حبتين|قرصين|حبة واحدة|قرص واحد")
AT_ONCE = _words(r"at once|in one go|all together|auf einmal|auf einen schlag|alle zusammen|d['’]un (?:seul )?coup|en une (?:seule )?fois|de golpe|de una (?:sola )?vez|دفعة واحدة|مرة وحدة")
# The whole bottle or pack, or drunk to the bottom.
WHOLE = _words("|".join([
    r"(?:whole|entire|full|complete) (?:\w+ )?(?:bottles?|packs?|packets?|box|boxes|blisters?|strips?|sheets?|jar|tube)|(?:bottle|pack|packet|box|blister|strip) (?:of (?:\w+ ){1,3})?empty|emptied (?:the|a|his|her) (?:\w+ )?(?:bottle|pack|packet|box)|drank (?:up )?(?:all|the whole) (?:of )?(?:the )?(?:\w+ ){0,2}?(?:medicine|medication|syrup|drops)|all of them|them all|all (?:of )?(?:the|those|these) (?:\w+ ){0,2}?(?:tablets?|pills?|capsules?|medicines?|medications?|meds)",
    r"(?:ganze[nrs]?|komplette[nrs]?|volle[nrs]?|gesamte[nrs]?) (?:\w+ )?(?:flasche|packung|schachtel|dose|blister|tablettendose|röhrchen|glas|fläschchen|streifen)|(?:flasche|packung|schachtel|fläschchen|glas|dose|\w*saft) (?:\w+ ){0,3}?(?:leer ?gemacht|leer ?genommen)|leer ?getrunken|ausgetrunken|alle (?!seine|ihre|meine|unsere|zwei|drei|tage|paar)(?:\w+ )?(?:\w*tabletten|\w*pillen|\w*kapseln|medikamente)",
    r"(?:toute (?:la|une)|tout (?:le|un)) (?:\w+ )?(?:bouteille|boîte|boite|flacon|plaquette|tube|sachet)|(?:bouteille|boîte|boite|flacon|plaquette|tube) (?:(?:de|d['’]|du) ?(?:\w+ ){1,3})?(?:entière?|en entier|complète?)|bue? toute?|vidé (?:la|le|une?|sa|son) (?:bouteille|boîte|boite|flacon|plaquette)|tous les (?:comprimés|cachets|somnifères|médicaments)|toutes les (?:pilules|gélules)",
    r"(?:tod[oa] (?:el|la|un|una)) (?:\w+ )?(?:frasco|botella|caja|bote|blíster|blister|paquete|tubo)|(?:frasco|botella|caja|bote|blíster|blister|paquete) (?:(?:de|del) (?:\w+ ){1,3})?(?:enter[oa]|complet[oa])|(?:bebió|bebido) tod[oa]|vaciado (?:el|la|un|una) (?:frasco|botella|caja|bote)|todas las (?:pastillas|píldoras|cápsulas)|todos los (?:comprimidos|somníferos|medicamentos)",
    r"(?:كل|كامل|جميع) (?:ال)?(?:علبة|زجاجة|قنينة|شريط|عبوة|حبوب|أقراص|أدوية)|(?:ال)?(?:علبة|زجاجة|قنينة|شريط|عبوة) (?:\w+ ){0,3}?(?:كاملة|كاملا|كامل|كلها|كله|بالكامل)|(?:ال)?(?:حبوب|أقراص|أدوية) كلها",
]))
ANTIBIOTIC = _words(r"\w*antibioti\w*|(?:ال)?مضاد حيوي|(?:ال)?مضادات حيوية")   # the pack is finished, as the doctor says
DOSE = {
    "en": r"(?:double|doubled|triple|twice|two times|three times|far too high a|too high a) (?:the |his |her |my |their )?(?:usual |normal |daily )?(?:dose|dosage|doses)",
    "de": r"(?:doppelte[nrs]?|dreifache[nrs]?|vierfache[nrs]?|viel zu hohe[nrs]?|zu hohe[nrs]?|zweifache[nrs]?) (?:\w+ )?(?:dosis|dosierung|insulindosis|tagesdosis|menge (?:\w+ )?(?:insulin|\w*saft|\w*tabletten|medizin))",
    "fr": r"(?:double|triple) (?:\w+ )?dose|dose (?:double|triple|trop forte)|(?:deux|trois) fois (?:la|sa) dose|(?:le )?(?:double|triple) de (?:la|sa) dose",
    "es": r"(?:doble|triple) dosis|dosis (?:doble|triple|demasiado alta)|(?:el )?(?:doble|triple) de (?:la|su) dosis",
    "ar": r"(?:ال)?جرعة (?:ال)?(?:مضاعفة|مزدوجة|ثلاثية)|ضعف (?:ال)?جرعة\w*|ضعفي (?:ال)?جرعة\w*|ثلاثة أضعاف (?:ال)?جرعة\w*|جرعتين (?:معا|بالغلط|بالخطأ)",
}
# Taken twice or more often than it should be. What somebody takes in a day, or has taken today, is no mistake.
TIMES = _words(r"twice|two times|three times|four times|five times|[2-9] times|zweimal|dreimal|viermal|fünfmal|sechsmal|[2-9] ?mal|doppelt|(?:deux|trois|quatre|cinq|[2-9]) fois|(?:dos|tres|cuatro|cinco|[2-9]) veces|مرتين|(?:ثلاث|أربع|اربع|خمس|[3-9]) مرات")
OFTEN = _words(r"(?:a|per|each|every) (?:day|week|month|year)|daily|weekly|today|yesterday|this (?:week|month|morning)|so far|since|as (?:the doctor|prescribed)|täglich|am tag|pro (?:tag|woche)|in der woche|die woche|heute|gestern|bisher|seit|jeden|diese woche|wie (?:der arzt|verordnet)|par (?:jour|semaine)|aujourd['’]hui|hier|cette semaine|chaque|depuis|al día|por (?:día|semana)|cada|hoy|ayer|esta semana|desde|يوميا|في اليوم|اليوم|أمس|في الأسبوع|هذا الأسبوع|كل يوم|منذ")
INSTEAD = _words(r"instead of|by mistake|by accident|accidentally|statt|anstatt|aus versehen|versehentlich|au lieu d['’e]|par erreur|en vez de|en lugar de|por error|بدلا من|بدل|بالخطأ|بالغلط")
# "Three instead of one."
INSTEAD_OF_ONE = _words(r"(?:instead of|statt|anstatt|au lieu d['’]|au lieu de |en vez de|en lugar de|بدلا من|بدل) ?(?:just |only |nur |solo |sólo )?(?:one|two|1|2|½|half|eine[rnms]?|zwei|einmal|once|une?|deux|una?|uno|dos|واحدة?|حبة|حبتين|نصف|مرة)")

# ---- Somebody does not react.
# Who it can be, besides a name of the family: he and she, a role, somebody.
OTHERS = {
    "en": r"he|she|they|him|her|them|somebody|someone|man|woman|lady|neighbou?r|friend|guest|teacher|nanny|colleague|patient|person|newborn|twins?|boyfriend|girlfriend|little one",
    "de": r"er|sie|ihn|jemand|mann|frau|dame|herr|nachbar(?:in)?|freund(?:in)?|gast|lehrer(?:in)?|kollege|kollegin|patient(?:in)?|person|mensch|neugeborene[sr]?|zwilling|kleine[rn]?|säugling|schwager|schwägerin|cousin|cousine|neffe|nichte",
    "fr": r"il|elle|le|la|quelqu['’]un|homme|dame|monsieur|voisine?|amie?|invitée?|personne|patiente?|nourrisson|nouveau-né|petite?|cousine?|neveu|nièce",
    "es": r"él|ella|alguien|hombre|señora?|vecin[oa]|amig[oa]|invitad[oa]|persona|paciente|recién nacido|pequeñ[oa]|prim[oa]|sobrin[oa]",
    "ar": r"هو|هي|أحد|شخص|(?:ال)?(?:رجل|سيدة|امرأة|مرأة|جار|جارة|صديق|ضيف|مريض|مولود|ولد|بنت|جد|جدة|أب|أم|أخ|أخت|عم|عمة|خال|خالة)\w{0,2}|بابا|ماما|تيتا|جدو",
}
# Not moving, not reacting, limp, slumped, eyes that stay shut, collapsed.
_NO = r"(?:does not|doesn'?t|did not|didn'?t|do not|don'?t|is not|isn'?t|are not|aren'?t|no longer|not|won'?t|will not|cannot|can'?t|can not|stopped|barely|hardly)"
STATE = {
        "en": r"unresponsive|lifeless|motionless|out cold|black(?:ed|ing|s) out|react(?:s|ed|ing)? to nothing|collapse[sd]|collapsing|slumped|slumps|(?:limp|floppy)(?=$|[,.;!?]| (?:in|and|on|there|again|now|with|like|when)\b)|" + _NO
            + r" (?:even )?(?:mov(?:e|es|ing)|stir(?:ring)?|react(?:s|ing)?|respond(?:s|ing)?)(?! (?:well|badly|differently|to (?!us\b|me\b|anything|my voice|our|pain|touch|being|his name|her name)|in\b|into|out\b|house|away|from|up\b|the|his|her|their|my|our|it\b|over|with|until|for|before|very|much|quickly|again until))|" + _NO
            + r" (?:even )?open(?:s|ing)? (?:his|her|their|the) eyes|(?:can'?t|cannot|can not|couldn'?t|unable to|not) (?:get|make) (?:\w+ ){1,3}?(?:to )?(?:wake|respond|react|open|move)(?: up)?|" + _NO + r" answer(?:s|ing)? (?:any ?more|at all|when (?:i|we) (?:talk|speak|shake|call))",
        "de": r"zusammengebrochen|zusammengesackt|zusammengesunken|zusammengeklappt|bricht (?:\w+ ){0,3}?zusammen|bricht zusammen|sackt (?:\w+ ){0,2}?zusammen|leblos|reglos|weggetreten|umgekippt|kippt (?:\w+ ){0,3}?(?:weg|um)|reagiert (?:\w+ ){0,2}?auf nichts|regungslos|bewegungslos|(?:ist|sind|war|wirkt|liegt|hängt|wird|wurde|und|so|ganz|völlig|total) schlaff|(?:rührt|bewegt|regt) sich (?:\w+ ){0,2}?(?:nicht|kaum)(?: mehr)?(?! (?:gern\w*|genug|viel|oft|gut|auf|bei|wegen|zu|vom|aus|so))|sich (?:\w+ ){0,2}?(?:nicht|kaum) (?:mehr )?(?:rührt|bewegt|regt)|reagiert (?:\w+ ){0,3}?(?:nicht|kaum)(?: mehr)?(?! (?:gut|allergisch|so|auf (?!uns\b|mich\b|ansprache|nichts|rufen?|schmerz|berührung|ihren namen|seinen namen)))|(?:nicht|kaum) (?:mehr )?(?:reagiert|ansprechbar)|(?:öffnet|macht|kriegt|bekommt) (?:\w+ ){0,3}?(?:die|seine|ihre) augen (?:\w+ )?(?:nicht|kaum)(?: mehr)?(?: auf| offen)?|augen (?:gar )?(?:nicht|kaum) (?:mehr )?(?:auf|öffne\w*|aufmach\w*)|antwortet (?:\w+ ){0,2}?nicht mehr",
        "fr": r"s['’](?:est|était) (?:\w+ )?(?:effondrée?|écroulée?|affaissée?)|s['’](?:effondre|écroule)|affalée?|affaissée?|inerte|inanimée?|sans vie|réagi[ts] à rien|(?:tout|très|complètement|est) (?:mou|molle)|toute molle|(?:bouge|réagit|réagis) (?:pas|plus|presque plus|à peine)(?! (?:à|aux?|bien|mal|beaucoup|assez|de|d['’]|la|le|les|sur|en|chez))|ouvre (?:pas|plus) (?:les|ses) yeux|répond plus",
        "es": r"se (?:ha )?(?:desplomó|desplomo|desplomado|derrumbó|derrumbado|desvaneció|desvanecido)|desplomad[oa]|inerte|inmóvil|sin vida|reacciona a nada|está bland[oa]|fl[aá]cid[oa]|no (?:se )?(?:mueve|reacciona)(?! (?:a (?!mí|nosotros|nada)|al|bien|mucho|la|el|de|del|los|las|sus?|en))|no (?:me |nos )?responde(?: (?:ya|más|nada))?(?! (?:a|al|el|la|los|las|mis?|sus?|tus?))|ya no (?:me |nos |se )?(?:mueve|reacciona|responde|contesta)(?! (?:al|el|a los))|no (?:puede )?abr(?:e|ir) los ojos",
        "ar": r"[وف]?(?:لا|لم|ما|مش|لن)(?: عم| يعد| تعد| عاد| عادت)? ب?[يت](?:تحرك|ستجيب|تجاوب|تفاعل)(?! (?:إلى|الى|من|مع|في))|[وف]?(?:لا|لم|ما|مش)(?: عم)? ب?[يت]فتح (?:عيني\w*|عيون\w*|عينه\w*)|[وف]?(?:لم يعد|لم تعد|ما عاد|ما عادت) [يت]رد|[وف]?انهارت?|بلا حراك|بدون حراك|بلا حركة|مرتخي\w*|رخوة?|هامدة?",
    }
# What also does not react or collapses. It counts when it stands nearer to the words than a person does.
_THING = "|".join([
    r"computer|laptop|notebook|pc|mac|macbook|ipad|iphone|phone|tablet|screen|monitor|display|tv|television|console|printer|server|app|apps|page|website|site|link|router|wi-?fi|wifi|internet|network|connection|system|yusri|siri|alexa|netflix|robot|camera|watch|clock|car|van|bus|train|bike|engine|motor|lift|elevator|door|gate|window|drawer|blinds?|shutters?|curtain|heating|boiler|radiator|machine|washing machine|dishwasher|oven|fridge|freezer|hoover|vacuum|mower|toy|remote|button|switch|shelf|shelves|cupboard|wardrobe|tent|roof|ceiling|bridge|tower|wall|snowman|cake|project|plan|company|business|market|bed|sofa|table|chair|swing|goldfish",
    r"\w*computer|rechner|laptop|pc|mac|ipad|iphone|handy|telefon|tablet|bildschirm|fernseher|konsole|drucker|server|app|seite|webseite|router|wlan|internet|netz|verbindung|system|yusri|siri|alexa|netflix|roboter|kamera|uhr|auto|wagen|bus|zug|fahrrad|motor|aufzug|tür|tor|fenster|schublade|rollladen|rollo|jalousie|vorhang|heizung|\w*maschine|ofen|herd|kühlschrank|staubsauger|\w*mäher|spielzeug|fernbedienung|knopf|schalter|regal|schrank|zelt|dach|decke|brücke|turm|mauer|schneemann|kuchen|projekt|plan|firma|markt|bett|sofa|tisch|stuhl|schaukel|kinderwagen|zeiger",
    r"ordinateur|portable|téléphone|tablette|écran|télé|télévision|console|imprimante|serveur|appli|application|page|site|routeur|wifi|internet|réseau|connexion|système|robot|caméra|montre|horloge|voiture|bus|train|vélo|moteur|ascenseur|porte|portail|fenêtre|tiroir|volet|rideau|chauffage|chaudière|machine|lave-\w+|four|frigo|aspirateur|tondeuse|jouet|télécommande|bouton|étagère|armoire|tente|toit|plafond|pont|tour|mur|gâteau|projet|plan|entreprise|marché|lit|canapé|table|chaise|poussette",
    r"ordenador|portátil|móvil|teléfono|tableta|pantalla|tele|televisor|consola|impresora|servidor|app|aplicación|página|sitio|router|wifi|internet|red|conexión|sistema|robot|cámara|reloj|coche|autobús|tren|bici|bicicleta|motor|ascensor|puerta|ventana|cajón|persiana|cortina|calefacción|caldera|lavadora|lavavajillas|máquina|horno|nevera|aspiradora|juguete|mando|botón|estante|estantería|armario|tienda|tejado|techo|puente|torre|muro|pastel|proyecto|plan|empresa|mercado|cama|sofá|mesa|silla|carrito",
    r"(?:ال)?(?:حاسوب|كمبيوتر|لابتوب|هاتف|موبايل|جوال|شاشة|تلفاز|تلفزيون|طابعة|خادم|سيرفر|تطبيق|صفحة|موقع|راوتر|إنترنت|انترنت|شبكة|اتصال|نظام|روبوت|كاميرا|ساعة|سيارة|باص|قطار|دراجة|محرك|مصعد|باب|بوابة|نافذة|شباك|درج|ستارة|تدفئة|سخان|غسالة|جلاية|فرن|ثلاجة|مكنسة|لعبة|زر|رف|خزانة|خيمة|سقف|جسر|برج|جدار|كعكة|مشروع|خطة|شركة|سوق|سرير|كنبة|طاولة|كرسي|عربة|جهاز)",
])
THINGS = _words(_THING)
# "the garden wall has", "ihr Turm ist": a noun of its own right before the words, and nobody's name or role.
_ARTICLE = r"(?:(?:the|a|an|this|that|these|his|her|my|our|their|your|\w+'s|der|die|das|den|dem|ein|eine|einen|sein|seine|ihr|ihre|mein|meine|unser|unsere|le|la|les|un|une|son|sa|mon|ma|notre|el|los|las|una|su|mi|nuestr[oa]) |l['’])"
# Where it happened, or whose it is: "from the chair", "vor dem Haus", "de Mia" name neither who nor what it is about.
_PLACE = r"(?:in|on|at|by|from|off|under|behind|near|outside|after|before|beside|over|vor|auf|im|am|an|neben|hinter|unter|von|vom|aus|bei|beim|nach|zum|zur|ins|über|devant|dans|sur|sous|derrière|de|du|des|en|sobre|bajo|tras|del|al|of|على|في|من|عن|تحت|فوق|أمام|بعد)"
_JOINING = r"(?:and|or|but|und|oder|aber|et|ou|mais|y|e|o|pero|و)"
_HELPING = r"(?:has|have|had|is|was|are|were|be|been|just|suddenly|now|still|all|simply|again|then|completely|almost|nearly|ist|sind|war|hat|plötzlich|gerade|eben|jetzt|heute|gestern|einfach|wieder|noch|fast|ganz|völlig|auf|einmal|est|sont|a|vient|soudain|tout|coup|ne|n['’]|se|ha|está|estaba|de|repente|ya)"
LAUGHING = _words(r"laugh\w*|giggl\w*|lachen|gelächter|rire|risa|الضحك")
WRITTEN = _words(r"messages?|e?-?mails?|calls?|called|phone|text(?:s|ed)?|sms|whatsapp|letters?|chat|nachricht\w*|anruf\w*|angerufen|briefe?|telefon\w*|handy|courriels?|appels?|téléphone|lettres?|mensajes?|correos?|llamadas?|teléfono|\w*رسال\w*|\w*رسائل\w*|\w*مكالم\w*|\w*اتصال\w*|\w*هاتف\w*|\w*واتساب")
# A name nobody here has, right at the start: "Jonas collapsed". Not a thing, and not "it", "who" or "nothing".
GUEST = _words(r"(?<=^)(?!(?:i|we|you|it|this|that|these|those|who|what|why|when|which|if|nothing|nobody|everything|all|ich|wir|du|ihr|es|das|dies|wer|was|warum|wann|wenn|falls|nichts|niemand|alles|je|nous|tu|vous|on|ça|ce|cela|qui|que|quoi|pourquoi|quand|si|rien|personne|tout|the|an?|his|her|my|our|their|your|some|der|die|den|dem|eine?n?|seine?|ihre?|meine?|unsere?|deine?|le|la|les|une?|son|sa|mon|ma|notre|el|los|las|su|mi)\b)\w{2,} (?:\w+ ){0,5}", end="$")
PLACED = _words(_PLACE + " (?:" + _ARTICLE + ")?", end="$")
STARTS = _words(_PLACE + " ", end="")
# "Se ha desplomado la estantería": what fell stands right behind.
FOLLOWS = _words(r"(?:el |la |los |las |un |una )?(?:" + _THING + ")")
# Somebody fell or lies on the floor, and does not answer.
DOWN = _words(r"fell|fallen|on the (?:floor|ground)|lies there|umgefallen|hingefallen|gestürzt|gefallen|(?:am|auf dem) boden|liegt (?:nur )?da|tombée?|par terre|au sol|cayó|caído|caída|en el suelo|[وف]?وقعت?|[وف]?سقطت?|على الأرض")
SILENT = _words(r"(?:is not|isn'?t|does not|doesn'?t|won'?t|not|no longer) (?:answer\w*|speak\w*|talk\w*|respond\w*)|(?:says|does) nothing|(?:antwortet|spricht) (?:\w+ ){0,2}?nicht|(?:sagt|macht) (?:\w+ )?nichts(?: mehr)?|(?:répond|parle) (?:pas|plus)|(?:dit|fait) plus rien|no (?:contesta|responde|habla)|no dice nada|[وف]?(?:لا|ما|لم) (?:ب?[يت]رد|ب?[يت]تكلم|ب?[يت]جيب)")
FIRST_PERSON = _words(r"yo|nosotr[oa]s|أنا|نحن")
# "Sits there and says nothing any more", not "says nothing more about it".
MUTE = _words(r"(?:sits|is sitting|sitting|just sits) (?:\w+ ){1,6}?(?:says nothing|doesn'?t say anything|does not say anything|not saying anything) any ?more(?! (?:about|on|to))|sitzt (?:\w+ ){1,6}?sagt (?:gar |überhaupt )?nichts mehr(?! (?:dazu|zu|davon|über|darüber))|(?:est assise?|reste assise?) (?:[\w']+ ){1,6}?dit plus rien(?! (?:sur|à|de))|está sentad[oa] (?:\w+ ){1,6}?no dice nada(?! (?:sobre|de|del))|جالسة? (?:\w+ ){0,5}?ولا ي?ت?قول شيئا(?! عن)")
# Carried, bought or brought back, not swallowed.
ELSEWHERE = _words(r"to the (?:pharmacy|chemist|doctor|recycling)|from the (?:pharmacy|shelf|cupboard)|on (?:the trip|holiday|vacation)|aus (?:dem|der) (?:schrank|apotheke|regal|schublade)|in den urlaub|mit in|à la pharmacie|en vacances|dans (?:le|la|ma|sa) (?:valise|sac)|de la farmacia|a la farmacia|del armario|[^ ]*من الصيدلية|إلى الصيدلية|معي|معنا|معه|معها|في الحقيبة")


def _tables(family: dict[str, str]) -> list:
    rows = []
    for lang in sorted(family):
        people = family[lang] + "|" + OTHERS[lang]
        rows.append(SimpleNamespace(took=_words(TOOK[lang]), medicine=_words(MEDICINE[lang]), many=_words(f"(?:{MANY[lang]})(?:{MEDICINE[lang]})"), dose=_words(DOSE[lang]),
                                    state=_words(STATE[lang]), person=_words(people), people=people, silent_subject=lang in ("es", "ar")))  # these leave "he" and "she" out
    return rows


def overdose(said: str, tables: list) -> bool:
    """Somebody took too much: too many, a number of them, the whole pack, all at once, a double dose, twice instead of once."""
    for row in tables:
        if not row.took.search(said):
            continue
        if row.dose.search(said):
            return True
        if not row.medicine.search(said):
            continue
        instead_of_one = INSTEAD_OF_ONE.search(said)
        if row.many.search(said) or instead_of_one:
            return True
        if WHOLE.search(said) and (not ANTIBIOTIC.search(said) or AT_ONCE.search(said)):  # that pack is finished, as the doctor says
            return True
        if AT_ONCE.search(said) and not FEW.search(said):
            return True
        if TIMES.search(said) and (not OFTEN.search(said) or INSTEAD.search(said)):
            return True
    return False


def motionless(said: str, names: list[str], tables: list) -> bool:
    """Somebody does not react. The nearest subject decides: a server, a door or a shelf is left alone."""
    if LAUGHING.search(said) or WRITTEN.search(said):
        return False
    known = "|".join(re.escape(n) for n in names if len(n) > 1)
    named = _words(known) if known else None
    for row in tables:
        for one in row.state.finditer(said):
            before, after = said[:one.start()], said[one.end():one.end() + 30]

            def last(pattern: re.Pattern) -> int:
                """The last one that is not only a place or an owner."""
                ends = [m.end() for m in pattern.finditer(before) if not before[m.end():].startswith("'s ") and not PLACED.search(before[:m.start()])]
                return ends[-1] if ends else -1

            if row.person.search(one[0]) or named and named.search(one[0]):
                who = len(before)
            else:
                who = max(last(row.person), last(named) if named else -1)
            thing, behind = last(THINGS), FOLLOWS.search(after)
            if thing > who or who < 0 and behind and behind.start() <= 1:
                continue
            # Nobody named or meant, and a thing of its own right before it.
            role = "(?:" + row.people + ("|" + known if known else "") + ")"
            no = "(?!(?:" + role + "|" + _HELPING + "|" + _JOINING + r")\b)"
            own = list(_words("(?:" + _PLACE + " )?" + _ARTICLE + "(?:" + no + r"\w+ )?" + no + r"\w+ (?:" + _HELPING + " ){0,4}$", end="").finditer(before))
            if own and not STARTS.search(own[-1][0]):
                continue
            if who >= 0 or row.silent_subject and not FIRST_PERSON.search(before) or thing < 0 and GUEST.search(before):
                return True
    return False


def rules(family: dict[str, str]):
    """`urgent(said, names)` for these words of the family. `said` as emergency.urgent has it: one space between words, no Arabic vowel
    signs, no figures of speech. `names` are the people of this home."""
    tables = _tables(family)

    def urgent(said: str, names: list[str]) -> bool:
        if any(p.search(said) for p in TOO_MUCH) or overdose(said, tables):
            return not ELSEWHERE.search(said)
        if motionless(said, names, tables) or DOWN.search(said) and SILENT.search(said) and not WRITTEN.search(said) or MUTE.search(said):
            return True
        if not any(p.search(said) for p in ASLEEP):
            return False
        return bool(FELL.search(said)) or not HABIT.search(said) and not DEVICE.search(said)  # whoever fell and does not wake up is no late sleeper
    return urgent
