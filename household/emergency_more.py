# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""General cases beside the list in emergency.py, whoever it is about: somebody does not wake up or cannot be woken; somebody took too much
of a medicine (too many, the whole pack, all at once, a double dose, twice instead of once); somebody does not react, move or open the
eyes, or collapsed. The words and rules are the iPhone app's (EmergencyMore.swift), so both apps answer alike: change them there and here.

Sleeping through an alarm clock, tablets that were bought, "three times a day" and a server or a door that does not react are none."""

import re
from types import SimpleNamespace

from .emergency_classic import classic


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
    "en": r"took|taken|swallowed|gulped(?: down)?|had(?!.*\b(?:left|remaining|more|buy|need|at home|in the|on the|last week)\b)|drank|drunk|injected|gave|given",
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
        "es": r"se (?:ha )?(?:desplomó|desplomo|desplomado|derrumbó|derrumbado|desvaneció|desvanecido)|desplomad[oa]|inerte|inmóvil|sin vida|apenas (?:se mueve|reacciona|responde)|reacciona a nada|está bland[oa]|fl[aá]cid[oa]|no (?:se )?(?:mueve|reacciona)(?! (?:a (?!mí|nosotros|nada)|al|bien|mucho|la|el|de|del|los|las|sus?|en))|no (?:me |nos )?responde(?: (?:ya|más|nada))?(?! (?:a|al|el|la|los|las|mis?|sus?|tus?))|ya no (?:me |nos |se )?(?:mueve|reacciona|responde|contesta)(?! (?:al|el|a los))|no (?:puede )?abr(?:e|ir) los ojos",
        "ar": r"[وف]?(?:لا|لم|ما|مش|لن)(?: عم| يعد| تعد| عاد| عادت)? ب?[يت](?:تحرك|ستجيب|تجاوب|تفاعل)(?! (?:إلى|الى|من|مع|في))|[وف]?(?:لا|لم|ما|مش)(?: عم)? ب?[يت]فتح (?:عيني\w*|عيون\w*|عينه\w*)|[وف]?(?:لم يعد|لم تعد|ما عاد|ما عادت) [يت]رد|[وف]?انهارت?|بلا حراك|بدون حراك|بلا حركة|مرتخي\w*|رخوة?|هامدة?",
    }
# What also does not react or collapses. It counts when it stands nearer to the words than a person does.
_THING = "|".join([
    r"computer|laptop|notebook|pc|mac|macbook|ipad|iphone|phone|tablet|screen|monitor|display|tv|television|console|printer|server|app|apps|page|website|site|link|router|wi-?fi|wifi|internet|network|connection|system|yusri|siri|alexa|netflix|robot|camera|watch|clock|car|van|bus|train|bike|engine|motor|lift|elevator|door|gate|window|drawer|blinds?|shutters?|curtain|heating|boiler|radiator|machine|washing machine|dishwasher|oven|fridge|freezer|hoover|vacuum|mower|toy|remote|button|switch|shelf|shelves|cupboard|wardrobe|tent|roof|ceiling|bridge|tower|wall|snowman|cake|project|plan|company|business|market|bed|sofa|table|chair|swing|goldfish",
    r"\w*computer|rechner|laptop|pc|mac|ipad|iphone|handy|telefon|tablet|bildschirm|fernseher|konsole|drucker|server|app|seite|webseite|router|wlan|internet|netz|verbindung|system|yusri|siri|alexa|netflix|roboter|kamera|uhr|auto|wagen|bus|zug|fahrrad|motor|aufzug|tür|tor|fenster|schublade|rollladen|rollo|jalousie|vorhang|heizung|\w*maschine|ofen|herd|kühlschrank|staubsauger|\w*mäher|spielzeug|fernbedienung|knopf|schalter|regal|schrank|zelt|dach|decke|brücke|turm|mauer|schneemann|kuchen|projekt|plan|firma|markt|bett|sofa|tisch|stuhl|schaukel|kinderwagen|zeiger",
    r"ordinateur|portable|téléphone|tablette|écran|télé|télévision|console|imprimante|serveur|appli|application|page|site|routeur|wifi|internet|réseau|connexion|système|robot|caméra|montre|horloge|voiture|bus|train|vélo|moteur|ascenseur|porte|portail|fenêtre|tiroir|volet|rideau|chauffage|chaudière|machine|lave-\w+|four|frigo|aspirateur|tondeuse|jouet|télécommande|bouton|étagère|armoire|tente|toit|plafond|pont|tour|mur|gâteau|projet|plan|entreprise|marché|lit|canapé|table|chaise|poussette|balançoire|trampoline",
    r"ordenador|portátil|móvil|teléfono|tableta|pantalla|tele|televisor|consola|impresora|servidor|app|aplicación|página|sitio|router|wifi|internet|red|conexión|sistema|robot|cámara|reloj|coche|autobús|tren|bici|bicicleta|motor|ascensor|puerta|ventana|cajón|persiana|cortina|calefacción|caldera|lavadora|lavavajillas|máquina|horno|nevera|aspiradora|juguete|mando|botón|estante|estantería|armario|tienda|tejado|techo|puente|torre|muro|pastel|proyecto|plan|empresa|mercado|cama|sofá|mesa|silla|carrito|columpio|tobogán",
    r"(?:ال)?(?:حاسوب|كمبيوتر|لابتوب|هاتف|موبايل|جوال|شاشة|تلفاز|تلفزيون|طابعة|خادم|سيرفر|تطبيق|صفحة|موقع|راوتر|إنترنت|انترنت|شبكة|اتصال|نظام|روبوت|كاميرا|ساعة|سيارة|باص|قطار|دراجة|محرك|مصعد|باب|بوابة|نافذة|شباك|درج|ستارة|تدفئة|سخان|غسالة|جلاية|فرن|ثلاجة|مكنسة|لعبة|زر|رف|خزانة|خيمة|سقف|جسر|برج|جدار|كعكة|مشروع|خطة|شركة|سوق|سرير|كنبة|أرجوحة|مرجوحة|طاولة|كرسي|عربة|جهاز)",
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
DOWN = _words(r"fell|fallen|hit (?:his|her|their) head|kopf (?:gestoßen|angeschlagen|angehauen)|cogné la tête|golpe en la cabeza|[وف]?ضربت? رأس\w*|on the (?:floor|ground)|lies there|umgefallen|hingefallen|gestürzt|gefallen|(?:am|auf dem) boden|liegt (?:nur )?da|tombée?|par terre|au sol|cayó|caído|caída|en el suelo|[وف]?وقعت?|[وف]?سقطت?|على الأرض")
SILENT = _words(r"(?:is not|isn'?t|does not|doesn'?t|won'?t|not|no longer) (?:answer\w*|speak\w*|talk\w*|respond\w*)|(?:says|does) nothing|(?:antwortet|spricht) (?:\w+ ){0,2}?nicht|(?:sagt|macht) (?:\w+ )?nichts(?: mehr)?|stopped talking|get through to (?:him|her)|(?:nous |me )?(?:répond|parle) (?:pas|plus)|(?:dit|fait) plus rien|no (?:nos |me )?(?:contesta|responde|habla)|no dice nada|[وف]?(?:لا|ما|لم) (?:ب?[يت]رد|ب?[يت]تكلم|ب?[يت]جيب|[يت]عد [يت]كلم\w*|[يت]عد [يت]تكلم)")
FIRST_PERSON = _words(r"yo|nosotr[oa]s|أنا|نحن")
# "Sits there and says nothing any more", not "says nothing more about it".
MUTE = _words(r"(?:sits|is sitting|sitting|just sits) (?:\w+ ){1,6}?(?:says nothing|doesn'?t say anything|does not say anything|not saying anything) any ?more(?! (?:about|on|to))|sitzt (?:\w+ ){1,6}?sagt (?:gar |überhaupt )?nichts mehr(?! (?:dazu|zu|davon|über|darüber))|(?:est assise?|reste assise?) (?:[\w']+ ){1,6}?dit plus rien(?! (?:sur|à|de))|está sentad[oa] (?:\w+ ){1,6}?no dice nada(?! (?:sobre|de|del))|جالسة? (?:\w+ ){0,5}?ولا ي?ت?قول شيئا(?! عن)")
# Carried, bought or brought back, not swallowed.
ELSEWHERE = _words(r"to the (?:pharmacy|chemist|doctor|recycling)|from the (?:pharmacy|shelf|cupboard)|on (?:the trip|holiday|vacation)|aus (?:dem|der) (?:schrank|apotheke|regal|schublade)|in den urlaub|mit in|à la pharmacie|en vacances|dans (?:le|la|ma|sa) (?:valise|sac)|de la farmacia|a la farmacia|del armario|[^ ]*من الصيدلية|إلى الصيدلية|معي|معنا|معه|معها|في الحقيبة")

# ---- The last round (25 December 2026). The list is closed with it: what it does not know gets emergency.LINE.
_NAMED = r"codein\w*|codéine|codeína|(?:ال)?(?:كوديين|كودايين)|tramadol\w*|morphin\w*|morfina|diazepam|valium|melatonin\w*|mélatonine|melatonina|\w*zäpfchen|fever medicine|(?:ال)?خافض الحرارة|(?:ال)?باراسيتامول|\w*(?:hustensaft|fiebersaft|paracetamolsaft)"
FAINTED = _words(r"(?:die besinnung|das bewusstsein) (?:\w+ )?verl\w+|verl(?:or|iert) (?:die besinnung|das bewusstsein)|ohne (?:besinnung|bewusstsein)|los(?:t|ing|es) consciousness|perd(?:u|ait|) (?:connaissance|conscience)|sans connaissance|(?:perdido|perdió|pierde) el (?:conocimiento|sentido)|sin conocimiento|غائبة? عن الوعي|فقدت? (?:الوعي|وعيها?)|فاقدة? (?:للوعي|الوعي)|(?:مغمى|أغمي|اغمي) علي\w*")
NOTHING_WAKES = _words(r"nothing (?:will |can |could |would )?(?:wakes?|rouses?)|nichts weckt|durch nichts (?:zu )?weck\w*|rien ne (?:(?:la|le|les) |l['’])?réveille|nada (?:l[oae]s? )?despierta|no hay (?:forma|manera) de despertar\w*|[وف]?لا شيء يوقظ\w*")
INSULIN = _words(r"insulin\w*|\w{0,3}(?:أنسولين|انسولين|إنسولين)")
FELT_TOO_MUCH = _words(r"i(?:'m afraid| think| believe) (?:that )?i(?:'ve| have)? (?:took|taken) too (?:much|many)(?: of (?:it|them))?[.! ]*$|ich (?:glaube|fürchte),? (?:ich hab\w* |dass ich )(?:davon )?zu viele? (?:davon )?genommen(?: habe)?[.! ]*$|je crois que j['’](?:en )?ai trop pris[.! ]*$|creo que (?:he tomado|tomé) demasiad[oa]s?[.! ]*$|أظن أن(?:ني|ي) أخذت (?:الكثير|أكثر من اللازم)[.! ]*$")
WEEK = _words(r"whole week|week['’]s (?:worth|supply)|several days['’]? (?:worth|supply)|wochenration|wochendosis|(?:die|der) ganzen? woche|tagesrationen|(?:de |pour )(?:toute )?la semaine|de toda la semana|(?:ال)?أسبوع كله|أسبوع كامل")
ONE_DAY = _words(r"in (?:one|a single) day|today|at once|in one go|an einem (?:einzigen )?tag|heute|auf einmal|en un (?:seul )?jour|aujourd['’]hui|d['’]un coup|en un (?:solo |mismo )?día|hoy|de golpe|في يوم واحد|اليوم|دفعة واحدة")
DOSES = _words(r"(?:two|three|four|five|several|[2-9]) doses|(?:zwei|drei|vier|fünf|mehrere|[2-9]) dosen|(?:deux|trois|quatre|cinq|plusieurs|[2-9]) doses|(?:dos|tres|cuatro|cinco|varias|[2-9]) dosis|(?:ثلاث|أربع|خمس|عدة) جرعات|جرعتين")
NEARLY_EMPTY = _words(r"(?:almost|nearly) (?:empty|all|the whole)|most of (?:the|a) (?:\w+ )?(?:bottle|pack|packet|box)|(?:fast|beinahe) (?:leer|die ganze|alles)|presque (?:vide|tout|toute)|casi (?:vací[oa]|tod[oa])|معظم|شبه فارغة?")
SUCKED = _words(r"sucked|genuckelt|gelutscht|gesaugt|sucée?|chupado|chupó|gulped|downed")
GOT_HOLD = _words(r"got hold of|got into|got (?:his|her) hands on|erwischt|in die finger bekommen|(?:a|ont) attrapé|ha cogido|ha pillado")
FOUND_IT = _words(r"found|gefunden|trouvé\w*|encontrado|encontró|[وف]?وجدت?|[وف]?عثرت?")
EATEN = _words(r"ate|eaten|gegessen|mangé\w*|comido|comió|[وف]?(?:أكل|اكل)ت?")
SOLID = _words(r"tablets?|pills?|capsules?|\w*tabletten?|\w*pillen?|\w*kapseln?|comprimés?|cachets?|pilules?|gélules?|pastillas?(?! de (?:chocolate|goma|menta))|comprimidos?|cápsulas?|(?:ال)?أقراص|(?:ال)?دواء")
NUMBER = _words(r"[4-9]|\d{2,}|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|a handful|several|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|zwanzig|eine handvoll|mehrere|quatre|cinq|six|sept|huit|neuf|dix|douze|vingt|une poignée|plusieurs|cuatro|cinco|seis|siete|ocho|nueve|diez|doce|veinte|un puñado|varias|varios|أربع|خمس|ست|سبع|ثماني|تسع|عشر|حفنة")
REMEDIES = _words(_NAMED)
TOO_MANY = _words(r"(?:too (?:much|many)|zu viele?|trop|demasiad[oa]s?|الكثير من)(?: (?:of|von|de|d['’]))? ?(?:\w+ )?(?:" + _NAMED + "|" + "|".join(sorted(MEDICINE.values())) + ")")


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


# ---- A few kinds that are closed, and so belong to the call itself and not only to the line (25 December 2026).
_KIN = r"(?:himself|herself|myself|themselves|themself|yourself)"
# Somebody wants to die or to hurt themselves.
SELF_HARM = _words("|".join([
    r"abschiedsbriefe?|suicide note|lettre d'adieu|carta de despedida|(?:do(?:es)?n'?t|do(?:es)? not) want to be (?:here|alive|around) (?:any ?more|any longer)|(?:will|möchte) (?:\w+ )?nicht mehr (?:da|hier) sein|(?:ne veu[tx]|veu[tx]) plus être (?:là|ici)|no quier[eo] (?:seguir|estar) (?:más )?aquí|"
    r"(?:i )?wish(?:es)? (?:i|he|she|they) (?:was|were) dead|(?:wanna|want to|wants to) (?:die|be dead)|(?:keeps? |is )cutting (?:himself|herself|myself|themselves)(?! (?:an?|some|another|loose|free|off)(?!\w))|(?:would|'d) (?:rather|be better off) (?:be )?dead|wünscht?e? (?:\w+ )?(?:ich|er|sie) wäre tot|wäre (?:\w+ )?(?:lieber|besser) tot|(?:lieber|besser) tot|(?:aimerais|aimerait|préférerais|voudrais) (?:\w+ )?(?:être morte?|mourir)|serais mieux morte?|(?:mejor )?estar(?:ía|é) (?:mejor )?muert[oa]|ojalá (?:me muriera|estuviera muert[oa])|[أايت]تمنى (?:(?:أن|ان|لو) )?(?:ال|[أايت])?موت|بد(?:ي|ه|ها|و) [أايت]?موت",
    r"(?:no|kein(?:en)?|pas d[e'’]|ninguna?|sin) ?(?:\w+ ){0,3}(?:way out|option|choice|ausweg|wahl|issue|choix|salida|opción) (?:but|except|außer|als|que|sauf|más que) (?:to die|death|(?:dem |der )?tod|(?:la )?mort|mourir|(?:la )?muerte|morir)|إلا الموت",
    rf"(?:wants?|wanted|wish(?:es)?|tr(?:y|ies|ied|ying)|going|threaten\w*|plan\w*|talks? about|thinks? about|thinking (?:about|of)) (?:to |of )?(?:die|dying|be dead|kill(?:ing)? {_KIN}|hurt(?:ing)? {_KIN}|harm(?:ing)? {_KIN}|end(?:ing)? (?:it|it all|(?:his|her|my|their) life)|tak(?:e|ing) (?:his|her|my|their) (?:own )?life|jump(?:ing)? (?:off|from|out))|"
    rf"(?:to )?kill {_KIN}|suicid\w*|self-?harm\w*|cut(?:s|ting)? {_KIN} on purpose|(?:do(?:es)?n'?t|do(?:es)? not|no longer) wants? to (?:live|be alive|go on living)|no longer wants? to live|better off dead|no reason to live|will end it all|can'?t go on(?: any ?more| living| like this)",
    r"(?:will|möchte|wollte|würde am liebsten) (?:\w+ ){0,4}?(?:sterben|tot sein)|umbringen|umzubringen|bring(?:t|e|en) (?:sich|mich) um|bringt (?:er|sie) sich um|(?:sich|mich) umbring\w*|(?:brücke|dach|balkon|fenster\w*|geländer|gleise?n?) .*springen|(?:das|sein|ihr|mein) leben (?:zu )?(?:nehmen|beenden)|(?:sich|mir) (?:selbst )?(?:etwas|was) an(?:zu)?tu\w*|selbstmord\w*|suizid\w*|(?:will|möchte|mag) (?:\w+ ){0,2}?nicht mehr leben|(?:will|möchte) (?:sich|mich) (?:selbst )?(?:verletzen|weh ?tun)|ritzt sich|lebensmüde|(?:von der|vom|aus dem) (?:brücke|dach|balkon|fenster|hochhaus) (?:zu )?springen",
    r"(?:veut|veux|voudrait|voulait) (?:\w+ ){0,2}?mourir|se (?:tuer|suicider|donner la mort)|me (?:tuer|suicider)|suicid\w*|(?:se|me) faire du mal|(?:veut|veux) plus vivre|mettre fin à (?:ses|mes) jours|(?:sauter|a sauté|se jeter|s['’]est jetée?) (?:par la fenêtre|d['’]un pont|du (?:pont|balcon|toit))",
    r"quier[eo] morir(?:se|me)?|matar(?:se|me)|suicid\w*|quitar(?:se|me) la vida|hacer(?:se|me) daño|no quier[eo] (?:seguir )?(?:vivir|viviendo)|(?:tirarse|tirarme|se tiró|se ha tirado|saltar|saltó) (?:por la ventana|por el balcón|del puente|del balcón|del tejado|desde el (?:puente|balcón|tejado))",
    r"[يتأا]ريد (?:(?:أن|ان) [يتأا]موت|الموت)|س?[يتأا]نتحر|انتحرت?|(?:رمى|رمت|رميت|[يتأ]رمي) (?:نفس|حال)(?:ه|ها|ي) (?:من|عن|أمام|امام|تحت)|[يت]جرح نفس(?:ه|ها)|انتحار\w*|[يتأ]?قتل نفس(?:ه|ها|ي)|[يتأ]ؤذي نفس(?:ه|ها|ي)|(?:لا|لم [يت]عد|لم أعد) [يتأا]ريد (?:(?:أن|ان) [يتأا]عيش|العيش|الحياة)",
]))
# Fire, smoke and gas in the house.
HOUSE = _words("|".join([
    r"full of smoke|(?:christmas tree|tree|fence|garage|shed|carpet|table|blanket|stove|balcony|tent|kitchen|attic) is (?:burning|burning down)|burning down|(?:set|sets|setting) .*(?:on fire|alight)|(?:steh(?:t|en)|in) (?:\w+ )?flammen|(?:weihnachtsbaum|christbaum|garage|zaun|teppich|schuppen|zelt|matratze) brennt|in brand(?! new)|voller qualm|(?:maison|cuisine|sapin|garage|tapis|appartement|immeuble|toit|tente) brûle|pleine? de fumée|(?:casa|cocina|habitación|cortina|árbol|sofá|garaje|alfombra) (?:se (?:está )?quema(?:ndo)?|está en llamas|arde)|arde (?:la|el) (?:casa|cocina|cortina|habitación)|llen[oa] de humo|ملي(?:ء|ئة) بالدخان|(?:البيت|المطبخ|الغرفة|الستارة|الشجرة) [يت]حترق",
    r"on fire|fire (?:in|at|under|behind|near) (?:the|our|my|a)|there(?:'s| is) (?:a )?(?:fire|smoke)|(?:house|kitchen|flat|room|bed|sofa|curtains?|oven|car|cellar|roof|pan|bin) is burning|smoke (?:in|everywhere|is coming|coming|from)|smells? (?:\w+ )?(?:of|like) (?:gas|smoke|burning)|smell of (?:gas|smoke|burning)|smell (?:gas|smoke|burning)|caught fire|going up in flames|gas (?:leak\w*|is leaking|is escaping|smell)|leaking gas|carbon monoxide",
    r"es brennt(?! licht)|(?:haus|küche|wohnung|zimmer|bett|sofa|vorhang|vorhänge|herd|ofen|keller|auto|dach|pfanne|steckdose|balkon|mülleimer|toaster|baum|tannenbaum|kranz|adventskranz|gardine|decke|kissen|tisch|gerät|akku|wäsche|trockner) brennt|brennt lichterloh|rauch (?:kommt|steigt)|kommt (?:\w+ )?(?:rauch|qualm)|qualmt|stinkt (?:\w+ ){0,3}?nach (?:gas|rauch|verbrannt\w*)|feuer (?:in|im|am|auf|unter|hinter)|(?:in|im) (?:\w+ ){1,2}ist feuer|rauch (?:in|im|aus|kommt|überall)|(?:überall|voller) rauch|riecht (?:\w+ ){0,3}?nach (?:gas|rauch|feuer|verbrannt\w*)|gas(?:geruch|leck|austritt)|gas (?:strömt|tritt|läuft) aus|kohlenmonoxid",
    r"au feu|en feu|il y a le feu|le feu (?:a pris|dans|à|au)|ça brûle|(?:maison|cuisine|chambre|voiture|lit|rideaux?|four|immeuble|appartement|garage|toit|balcon)(?: (?:du|de la|des|d'en) \w+)? brûle(?:nt)?|flammes? (?:sort(?:ent)?|dans|aux?|sur|à)|incendie|sent (?:\w+ )?le (?:gaz|brûlé)|pris feu|prend feu|odeur de (?:gaz|brûlé|fumée)|fuite de gaz|fumée (?:dans|partout|sort)|(?:plein de|de la) fumée|monoxyde de carbone",
    r"(?:salen|sale|hay|veo) (?:muchas )?llamas (?:de|por|en) (?:la |el |una? )?(?:ventanas?|casa|piso|cocina|tejado|puerta|edificio|garaje|balcón|coche)|(?:casa|piso|edificio|garaje|tejado|balcón|cocina|coche)(?: (?:del?|de la|de los|de al) \w+)? (?:se (?:está )?quema(?:ndo)?|arde|está ardiendo)|en llamas|hay (?:un )?(?:fuego|incendio|humo)|fuego en|incendio|se (?:está )?quema(?:ndo)? (?:la|el)|huele (?:\w+ )?a (?:gas|humo|quemado)|olor a (?:gas|humo|quemado)|(?:fuga|escape) de gas|humo (?:en|por|sale|del|de la)|sale (?:mucho )?humo|está ardiendo|(?:se ha|ha) prendido fuego|monóxido de carbono",
    r"حريق|(?:هناك |يوجد )?(?:ال)?نار في|[يت]حترق|احترق(?:ت)?|دخان (?:في|كثيف|من)|(?:رائحة|ريحة) (?:ال)?(?:غاز|حريق|دخان|احتراق)|(?:تسرب|تسريب) (?:ال)?غاز|(?:ال)?غاز (?:عم )?(?:ب?[يت]ت?سرب|مسرب|متسرب)|(?:الزيت|المقلاة|الستارة|السرير|الكنبة|السيارة|البيت|المطبخ) اشتعلت?|اشتعلت? (?:ال)?(?:زيت|مقلاة|ستارة|سرير|كنبة|سيارة|بيت|مطبخ|نار|نيران)|أول أكسيد الكربون",
]))
# No pulse, no breath.
PULSE = _words(r"no pulse|without a pulse|(?:can'?t|cannot) (?:find|feel) (?:a|his|her|any) pulse|heart (?:has )?stopped|kein(?:en)? puls|ohne puls|herz (?:schlägt nicht|ist stehen ?geblieben)|herzstillstand|(?:hol\w*|bekomm\w*|krieg\w*) (?:\w+ ){0,2}?keine luft|(?:pas|plus) de pouls|cœur (?:s['’]est |a |ne bat )?(?:arrêté|plus)|sin pulso|no (?:hay|tiene|encuentro|le encuentro) (?:el )?pulso|corazón (?:se )?(?:ha )?parado|(?:لا (?:يوجد )?|ما في |مافي |بلا |بدون )(?:نبض|نفس(?=[ .!]*$))|توقف قلب\w*|قلب(?:ه|ها) توقف")
# An accident on the road, or one that has just happened to us.
CRASH = _words(r"(?:car|bus|truck|lorry|van|train|tram|motorbike) (?:hit|ran over|knocked (?:down|over)) (?!the (?:wall|fence|kerb|curb|gate|garage|tree)|a (?:wall|tree|fence)|our|my (?:car|bike))\w+|(?:was|got|been) run over(?! by (?:the )?(?:football|ball))|(?:voiture|bus|camion|moto|train) a (?:renversé|percuté|écrasé) (?!le mur|la clôture|un arbre)|(?:auto|bus|zug|lkw|motorrad) hat (?:\w+ ){1,2}(?:angefahren|erfasst|überfahren)|(?:coche|autobús|camión|moto|tren) (?:ha )?(?:atropell\w+)|(?:سيارة|شاحنة|حافلة) (?:صدمت|دهست)|(?:صدمت|دهست)(?:ه|ها|نا)? (?:سيارة|شاحنة|حافلة)|(?:car|traffic|road|motorbike|motorcycle|bike|bicycle) (?:accident|crash)|(?:hit|knocked (?:down|over|off (?:his|her|their|my) (?:bike|motorbike|scooter))|run over|struck) by (?:a|the) (?:\w+ )?(?:car|bus|truck|lorry|van|train|tram|motorbike|bike)|(?:we|he|she|they|i)(?:'ve| have| has)? (?:just )?had an accident|crashed (?:the|our|his|her|my) (?:car|bike|motorbike)|"
               r"(?:auto|verkehrs|motorrad|fahrrad|roller)unfall|(?:hatte|hatten|hat|haben) (?:gerade |eben )?einen (?:\w+ )?unfall|unfall (?:gebaut|gehabt)|unfall auf der (?:autobahn|straße|landstraße|kreuzung)|angefahren|überfahren|(?:mit dem (?:auto|motorrad|fahrrad|roller|moped) )(?:\w+ )?(?:verunglückt|gestürzt)|verunglückt|vom (?:auto|bus|zug|lkw) erfasst|"
               r"accident de (?:voiture|la route|moto|vélo|la circulation)|(?:a|ont|avons|avez|ai) eu un accident|(?:renversée?|percutée?|écrasée?) (?:par (?:un|une|le|la)|sur (?:le|la) (?:passage|route|rue|chaussée))|"
               r"accidente de (?:coche|tráfico|moto|bici\w*)|(?:ha|han|hemos|he) tenido un accidente|tuvo un accidente|atropell\w*|حادث (?:سير|سيارة|مرور\w*)|صدمت(?:ه|ها|نا)? (?:ال)?سيارة|(?:دهست|دعست)(?:ه|ها|نا)? (?:ال)?سيارة|تعرض\w* لحادث")
# Bleeding badly, badly burnt, or something boiling over somebody.
BLEEDS = _words(r"keeps? (?:on )?bleeding|(?:still|won't stop) bleeding|blutet (?:immer weiter|weiter|immer noch)|hört (?:\w+ )?nicht auf zu bluten|(?:n['’]|ne )(?:s['’])?(?:arrête|cesse) (?:pas )?de saigner|no (?:deja|para) de sangrar|لا يتوقف (?:عن )?(?:ال)?نزيف|bleed(?:s|ing) (?:\w+ )?(?:badly|heavily|a lot|so much|like mad)|(?:won'?t|doesn'?t|does not|can'?t) stop (?:the )?bleeding|los(?:es|ing|t) (?:a lot of |so much |much )?blood|pouring blood|blutet (?:\w+ ){0,2}?(?:stark|sehr|viel|heftig|schlimm)|hört nicht auf zu bluten|blutung (?:hört nicht auf|nicht stoppen|nicht stillen)|verliert (?:\w+ )?(?:viel )?blut|"
                r"saigne (?:beaucoup|abondamment|énormément|sans arrêt|très)|perd (?:beaucoup de|du) sang|hémorragie|sangra (?:mucho|muchísimo|sin parar|bastante)|no para de sangrar|pierde (?:mucha )?sangre|hemorragia|ب?[يت]نزف (?:كثير\w*|كتير\w*|وايد|واجد|جامد|قوي|بشدة|بغزارة)|(?:ال)?(?:دم|نزيف) (?:ما|مش|مو) (?:عم |راضي |ب)?[يب]?\w?(?:وقف|توقف)|نزيف (?:حاد|شديد)|لا يتوقف النزيف|(?:النزيف|الدم) لا يتوقف|"
                r"(?:badly|severely) (?:burnt|burned|scalded)|scald(?:ed|s) (?:himself|herself|myself|his|her|my)|third-degree burns?|schwer verbrannt|verbrüht|schwere verbrennung\w*|gravement brûlée?|s['’]est ébouillantée?|quemaduras? graves?|gravemente quemad[oa]|حروق (?:شديدة|بالغة|خطيرة)")
_BOILING = _words(r"boiling|scalding|hot (?:water|tea|coffee|oil|soup|milk|fat)|kochend\w*|heiße[nrsm]? (?:wasser|tee|kaffee|öl|suppe|milch|fett|brei)|bouillante?s?|brûlante?s?|hirviendo|ardiendo|(?:ال)?مغلي\w*|ب?(?:ال)?(?:ماء|شاي|زيت|قهوة|شوربة) (?:ال)?ساخنة?")
_OVER = _words(r"(?:went|all|ran|fell) (?:\w+ )?over|auf|(?:spilled|spilt|poured|tipped|knocked) .*(?:over|on)|verschüttet|gekippt|gegossen|geschüttet|über (?:den|die|das|sich|seine?n?|ihre?n?)|renversé\w* .*sur|sur (?:la|le|les|sa|son|ses|lui|elle)|(?:derram|tir|ech|volc)ado|sobre|encima|en (?:el|la|los|las) (?:brazos?|piernas?|manos?|pies?|cara|barriga|pecho)|على|علي(?:ه|ها|ي)|انسكب\w*|سكب\w*")
# What only names such a thing: a film, the fireplace, a bill, a drill.
_NAMED_ONLY = r"films?|movies?|games?|series|episodes?|songs?|novels?|videos?|spiel(?:e|s|film\w*)?|serien?|folge|lied|roman|märchen|hörspiel|jeux?|chansons?|séries?|dessin animé|películas?|juegos?|canción|canciones|novelas?|فيلم|لعبة|مسلسل|أغنية|رواية"
FICTION = _words(_NAMED_ONLY + r"|(?:books?|buch|bücher|livres?|libros?|article|artikel|كتاب) (?:about|on|über|sur|sobre|عن)")
TAME = _words(_NAMED_ONLY + r"|(?:ال)?كاشف(?!.*(?:يرن|يصفر|انطلق|ينطلق))|جهاز (?:ال)?(?:كشف|إنذار|انذار)(?!.*(?:يرن|يصفر|انطلق|ينطلق))|books?|buch|bücher|livres?|libros?|قصة|كتاب|kamin\w*|kachelofen|fireplace|log burner|cheminée|chimenea|(?:ال)?موقد|barbecue|bbq|grills?|grillen|barbacoa|campfire|bonfire|lagerfeuer|osterfeuer|feu de camp|feu d['’]artifice|hoguera|fireworks?|feuerwerk|candles?|kerzen?|bougies?|velas?|شموع|smoked|geräuchert\w*|fumé|ahumad\w*|bills?|rechnung\w*|abrechnung|factures?|facturas?|فاتورة|insurance|versicherung\w*|assurance|seguro|drill|übung|probe\w*|exercice|simulacro|تمرين|detectors?|alarms?|melder|détecteurs?|detector(?:es)?|كاشف|news|nachrichten|zeitung|journal|noticias|أخبار|dream\w*|geträumt|traum|rêv\w*|soñ\w*|sueño|حلم\w*|little accident|kleine[rns]? unfall|petit accident|pequeño accidente")


# A candle or a grill that set something alight is no cosy fire any more.
LIT = _words(r"set .*(?:on fire|alight)|caught fire|in brand (?:gesetzt|gesteckt)|(?:vorhang|gardine|teppich|tisch|zaun|decke|sofa|haare?|ärmel)\w* .*(?:angezündet|brennt(?! (?:noch |schon )?(?:ein|eine|die|unsere) (?:\w+ )?(?:kerzen?|teelicht\w*|licht|lampe)(?!\w)))|(?:hat|haben) .*(?:vorhang|gardine|teppich|tisch|zaun|decke|sofa|haare?|ärmel) angezündet|mis le feu|(?:rideaux?|tapis|table|nappe|cheveux|manche|sapin) (?:brûle(?:nt)?|(?:a|ont) pris feu)|(?:ha |han )?prendido fuego|(?:cortina|alfombra|mesa|mantel|pelo|sofá) (?:arde|se quema|está ardiendo)|أشعل\w* .*(?:الستارة|السجادة|الطاولة)|(?:الستارة|السجادة|الطاولة) (?:احترقت|تحترق)")
# One word that says it all, alone in its sentence. "Help" alone stays a question about Yusri.
SUDDEN = re.compile(r"(?:(?:and|und|et|y) |و ?)?(?:(?:a|an|ein(?:en)?|eine|une?|un|una|maybe|vielleicht|suspected) )?(?:"
                    r"(?:heart attack|cardiac arrest|stroke|choking|suffocating|seizure|overdose|poisoning|anaphyla\w+|unconscious|not breathing|no pulse|electric shock)|"
                    r"(?:herzinfarkt|herzstillstand|schlaganfall|atemnot|atemstillstand|erstickt|krampfanfall|überdosis|vergiftung|bewusstlos|stromschlag|keine atmung)|"
                    r"(?:crise cardiaque|infarctus|arrêt cardiaque|avc|étouffement|overdose|surdose|empoisonnement|intoxication|inconsciente?|convulsions?|électrocution)|"
                    r"(?:infarto|ataque (?:al corazón|cardíaco)|paro cardíaco|derrame cerebral|ictus|asfixia|atragantamiento|sobredosis|envenenamiento|intoxicación|inconsciente|convulsiones)|"
                    r"(?:نوبة قلبية|جلطة|أزمة قلبية|سكتة (?:قلبية|دماغية)|اختناق|تسمم|جرعة زائدة|فاقد الوعي|فاقدة الوعي|غيبوبة|[إا]غماء|نوبة صرع|ذبحة صدرية|تشنجات|صعقة كهربائية))", re.I)


# Boiling water over somebody, not over the noodles.
_SKIN = re.compile(r"(?<!\w)(?:arms?|legs?|hands?|foot|feet|face|heads?|chest|belly|stomach|back|eyes?|neck|skin|fingers?|lap|\w*beine?n?|\w*arme?n?|\w*hände?n?|hand|fuß|füße?n?|gesicht|kopf|brust|bauch|rücken|augen?|hals|haut|schoß|finger|bras|jambes?|mains?|pieds?|visage|tête|poitrine|ventre|dos|yeux|cou|peau|doigts?|brazos?|piernas?|manos?|pies?|cara|cabeza|pecho|barriga|espalda|ojos?|cuello|piel|dedos?|(?:ذراع|ساق|يد|قدم|وجه|رأس|راس|صدر|بطن|ظهر|رجل|رقب[ةت]|[إا]صبع)(?:ي|ا)?(?:ه|ها|ك)?|him|her|himself|herself|me|myself|them|themselves|sich|ihn|ihm|ihr|mich|mir|lui|moi|s['’]est|se (?:ha|me|le)|ella|نفس\w+|علي(?:ه|ها|ي)|(?:over|on|über|sur|sobre|encima de|على) (?-i:[A-ZÄÖÜÉ]\w+))(?!\w)", re.I)
# Burnt food, and figures of speech: no call.
_NO_CALL = _words(r"(?:burn(?:s|ing|t|ed)|burnt) (?:the |my |our )?(?:cake|toast|bread|pizza|cookies|biscuits|dinner|food|onions?|rice)|(?:kuchen|brot|pizza|toast|plätzchen|essen|reis|zwiebeln|auflauf) .*(?:verbrannt\w*|angebrannt|brennt an)|verbrannt\w*,? (?:die|der|das) (?:kuchen|brot|pizza|toast|plätzchen|essen)|um den verstand|(?:mourir|mort|morte|meurs) de (?:rire|faim|soif|chaud|froid|honte|sommeil)|mor(?:ir|irse|irme|ía|ían|ido) de (?:risa|hambre|sed|calor|frío|vergüenza|sueño)|muer(?:o|e|en|to|ta) de (?:risa|hambre|sed|calor|frío|vergüenza|sueño)|d(?:ie|ying) (?:of|from) (?:laughter|laughing|boredom|hunger)|quema(?:ndo)? (?:la|el|las|los) (?:tortilla|pan|pastel|tarta|pizza|comida|arroz|galletas|cena)|(?:احترق(?:ت)?|[يت]حترق) (?:ال)?(?:خبز|كعكة|طعام|أكل|رز|بيتزا)|(?:الخبز|الكعكة|الطعام|الأكل|الرز|البيتزا) (?:احترق(?:ت)?|[يت]حترق)|(?:gâteau|pain|pizza|repas|riz|tarte) (?:a |est )?(?:brûlée?|brûle)")


# Asked right behind an emergency, and about nothing else: "What should I do?", "What now?". By itself it asks about anything.
WHAT_NOW = re.compile(r"(?:(?:and|und|et|y|و|ok|okay|oh god|please|bitte|help|hilfe),? ?)?(?:"
                      r"what (?:now|next|then)|now what|(?:so )?what (?:should|can|do|must|shall|am) (?:i|we)(?: supposed to)?(?: do)?(?: now| next| then)?|how (?:can|do|should) (?:i|we) help(?: (?:him|her|them))?|is (?:that|this|it) (?:bad|dangerous|serious)|"
                      r"was (?:nun|jetzt|dann|tun|machen)|und (?:nun|jetzt)|(?:und )?was (?:soll|sollen|kann|können|muss|müssen|mache|machen|tue|tun|mach) (?:ich|wir)(?: (?:jetzt|nun|da|denn|dann|bloß|nur))*(?: (?:tun|machen))?|wie (?:kann|können|soll|helfe|helfen) (?:ich|wir)(?: (?:ihm|ihr|ihnen))?(?: helfen)?|ist das (?:schlimm|gefährlich)|"
                      r"que faire(?: maintenant)?|et maintenant|quoi faire|(?:qu['’]est-ce )?que? ?(?:(?:je|on|nous) (?:dois|doit|devons|peux|peut|fais|fait)|(?:dois|puis)-je|doit-on|peut-on)(?: faire)?(?: maintenant)?|c['’]est grave|est-ce (?:que c['’]est )?(?:grave|dangereux)|"
                      r"(?:y )?(?:ahora qué|qué (?:hago|hacemos|debo hacer|puedo hacer|tengo que hacer|debemos hacer|podemos hacer))(?: ahora)?|y ahora|es (?:grave|peligroso)|cómo (?:le |lo |la )?ayudo|"
                      r"ماذا (?:أفعل|نفعل|أعمل|نعمل|علي أن أفعل|يجب أن أفعل|يمكنني أن أفعل)(?: الآن)?|ما العمل|(?:و)?الآن ماذا|والآن|شو (?:أعمل|نعمل)|كيف (?:أساعده|أساعدها)|هل هذا (?:خطير|خطر))", re.I)
# Bringing somebody back to life is asked about when somebody needs it now, not about a course for it.
REVIVE = _words(r"cpr|chest compressions?|mouth-to-mouth|resuscitat\w*|herzdruckmassage|herzmassage|wiederbeleb\w*|reanimier\w*|mund-zu-mund\w*|massage cardiaque|bouche-à-bouche|réanim\w*|rcp|reanima\w*|masaje cardíaco|boca a boca|[وبل]?(?:ال)?إنعاش(?: القلب\w*)?")
_COURSE = _words(r"course|class|training|lesson|certificate|appointment|book|\w*kurs\w*|schulung|termin|übung\w*|buch|cours|formation|stage|livre|curso|clase|formación|libro|دورة|درس|تدريب|كتاب|موعد|dolls?|dummy|puppe|" + _NAMED_ONLY)


# Cannot breathe, said by the person: French, German and English had it, Spanish and Arabic knew only "he" and "she".
_AIR = _words(r"no (?:puedo|podemos|logro|consigo) respirar|me (?:ahogo|asfixio)(?! (?:de|en) )|me falta (?:el |mucho el )?aire|"
              r"(?:لا|ما|مش|مو|مب|موب) (?:عم )?(?:ب?[أا]قدر|ب?قدر|[أا]ستطيع|قادر[ةه]?|فيني|ب?[يت]قدر)(?: على)? (?:[أا]ن )?(?:ال)?[أايت]?تنفس|م(?:ا)?قدرش (?:[أا]ن )?[أا]?تنفس|(?:مافيني|ما فيني) [أا]?تنفس")


def grave(said: str) -> bool:
    """Wanting to die, fire and gas, no pulse, an accident on the road, bleeding or burning badly: these get the call. Not a film about it,
    the fireplace or the gas bill."""
    if _AIR.search(said) or classic(" ".join(said.split())):
        return True
    said = _NO_CALL.sub(" ", said)  # only these words are no danger: "I burnt the toast and the kitchen is on fire"
    if SELF_HARM.search(said) and not FICTION.search(said):  # "it says so in her book" is no comfort
        return True
    if TAME.search(said) and not LIT.search(said):
        return False
    return bool(REVIVE.search(said) and not _COURSE.search(said) or LIT.search(said) or HOUSE.search(said) or PULSE.search(said) or CRASH.search(said) or BLEEDS.search(said) or _BOILING.search(said) and _OVER.search(said) and _SKIN.search(said))


def last(said: str, tables: list) -> bool:
    if FAINTED.search(said) or NOTHING_WAKES.search(said):
        return True
    if INSULIN.search(said) and TIMES.search(said) and INSTEAD.search(said):
        return not ELSEWHERE.search(said)
    if FELT_TOO_MUCH.search(said):
        return True
    if not (REMEDIES.search(said) or any(row.medicine.search(said) for row in tables)) or ELSEWHERE.search(said):
        return False
    took, eaten = any(row.took.search(said) for row in tables) or EATEN.search(said), EATEN.search(said)
    if took and (TOO_MANY.search(said) or WEEK.search(said) and ONE_DAY.search(said)) or DOSES.search(said) and AT_ONCE.search(said):
        return True
    if (took or SUCKED.search(said)) and NEARLY_EMPTY.search(said) or GOT_HOLD.search(said) or FOUND_IT.search(said) and eaten:
        return True
    return bool(eaten and SOLID.search(said) and NUMBER.search(said))  # "ate five of my thyroid pills", not twelve pancakes with syrup


_HELP = r"(?:de )?(?:l['’])?(?:help|hilfe|à l['’]aide|au secours|aide[rz]?|ayuda|socorro|auxilio|النجدة|نجدة|مساعدة|المساعدة|ساعدوا)"
_OWN = r"(?:(?:the|my|our|der|die|das|den|dem|meine?[nrm]?|unsere?[nrm]?|le|la|mon|ma|notre|el|mi|nuestr[oa]) )?"


def calls(said: str, names: list[str], tables: list) -> bool:
    """"Help for grandpa" and nothing else, or "Help, grandpa ...". "Hilfe" alone is a question about Yusri."""
    if re.search("[?؟¿]", said):
        return False
    who = "(?:" + "|".join([row.people for row in tables] + [re.escape(n) for n in names if len(n) > 1]) + ")"
    return any(re.search(p, said, re.I) for p in (rf"^{_HELP}[!,]? (?:for|für|pour|para|a|à) {_OWN}{who}[.! ]*$", rf"^{_HELP}[!,]? ل(?:ل)?{who}[.! ]*$", rf"^{_HELP} ?[,!،]+ (?:\w+ ){{0,2}}?{who}(?!\w)"))


def rules(family: dict[str, str]):
    """`urgent(said, names)` for these words of the family. `said` as emergency.urgent has it: one space between words, no Arabic vowel
    signs, no figures of speech. `names` are the people of this home."""
    tables = _tables(family)

    def urgent(said: str, names: list[str]) -> bool:
        if grave(said) or any(SUDDEN.fullmatch(one.strip(" .!?؟¿¡,،")) for one in re.split(r"[.!?؟…;:,،\n]| [-–—] ", said)):
            return True
        if any(p.search(said) for p in TOO_MUCH) or overdose(said, tables):
            return not ELSEWHERE.search(said)
        if motionless(said, names, tables) or DOWN.search(said) and SILENT.search(said) and not WRITTEN.search(said) or MUTE.search(said) or last(said, tables) or calls(said, names, tables):
            return True
        if not any(p.search(said) for p in ASLEEP):
            return False
        return bool(FELL.search(said)) or not HABIT.search(said) and not DEVICE.search(said)  # whoever fell and does not wake up is no late sleeper
    return urgent
