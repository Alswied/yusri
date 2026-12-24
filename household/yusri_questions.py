# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Questions about Yusri itself, told by their words and answered by code, with no AI: is the server connected, how do I
connect, how does it work without a server, where do I change the model, why is the page slow, what will the weather be.
The small model took them for medical requests or handed back a guide that shared one word with them. Every answer is
written out in all five languages (there is no English fall-back here: tests/test_yusri_questions.py), and names pages
and buttons by the words the page shows. The iPhone app answers the same questions itself, about its own screens."""

import re
import unicodedata


def plain(text: str) -> str:
    """Small letters with no accents, umlaut dots or Arabic vowel signs, so météo and meteo, or يُسري with and without its
    damma, are the same word. The patterns below are written in this form."""
    loose = unicodedata.normalize("NFKD", text.casefold().replace("’", "'"))
    return "".join(ch for ch in loose if not unicodedata.combining(ch))


def _words(*parts: str) -> re.Pattern:
    return re.compile("|".join(parts))


SERVER = _words(r"\bserver\b", r"\bserveur\b", r"\bservidor\b", r"خادم", r"سيرفر")
AI_SERVER = _words(r"\b(?:ai|ki)[ -]?server", r"\bserveur (?:d'|de l')?ia\b", r"\bservidor (?:de )?(?:la )?ia\b", r"(?:خادم|سيرفر) (?:ال)?ذكاء")
AI = _words(r"\bai\b", r"\bki\b", r"\bia\b", r"\bllm\b", r"ذكاء")
YUSRI = _words(r"\byusri\b", plain("يُسري"))
CONNECT = _words(r"\bconnect\b", r"\bconnecting\b", r"\bget connected\b", r"\breach\b", r"\bverbinden?\b", r"\berreichen?\b", r"\bconnecter\b",
                 r"\bconnexion\b", r"\bjoindre\b", r"\bconect(?:o|ar|arme|arnos)\b", r"اتصل", r"اتصال", r"اربط", r"\bربط")
CONNECTED = _words(r"\bconnected\b", r"\bonline\b", r"\boffline\b", r"\brunning\b", r"\breachable\b", r"\bdown\b", r"\bverbunden\b", r"\berreichbar\b",
                   r"\blauft\b", r"\bconnectee?\b", r"\bjoignable\b", r"\ben ligne\b", r"\bconectad[oa]\b", r"\ben linea\b", r"متصل", r"\bيعمل\b")
ADDRESS = _words(r"\baddress\b", r"\badresse\b", r"\bdireccion\b", r"عنوان")
EITHER = _words(r"\bor\b", r"\boder\b", r"\bou\b", r"\bo\b", r"\bvs\b", r"\bversus\b", r"\bdifference\b", r"\bunterschied\b", r"\bdiferencia\b", r"\bاو\b", r"\bام\b", r"فرق")
HOW = _words(r"\bhow\b", r"\bwie\b", r"\bcomment\b", r"\bcomo\b", r"كيف")
WHY = _words(r"\bwhy\b", r"\bwarum\b", r"\bwieso\b", r"\bpourquoi\b", r"\bpor que\b", r"لماذا")
QUESTION = _words(HOW.pattern, WHY.pattern, r"[?؟]", r"^(?:is|are|am|can|does|ist|bin|sind|kann|est|esta|estoy|puedo|هل)\b")
NO_SERVER = _words(r"\bwith(?:out| no) (?:a |any |the |our )?server\b", r"\bno server\b", r"\bohne (?:einen |den )?server\b", r"\bkein(?:en)? server\b",
                   r"\bsans (?:le |un )?serveur\b", r"\bsin (?:el |un |ningun )?servidor\b", r"(?:بدون|دون|بلا|من غير) (?:اي )?(?:ال)?(?:خادم|سيرفر)")
MOVE = _words(r"\bswitch\b", r"\bmove\b", r"\bmoving\b", r"\bchange\b", r"\bwechs\w*", r"\bumziehen\b", r"\bpasser\b", r"\bpas(?:o|ar|arme)\b",
              r"\bcambi(?:o|ar|arme)\b", r"انتقل", r"انتقال", r"انقل", r"\bنقل")
TAKE = _words(r"\btake\b", r"\bbring\b", r"\btransfer\w*", r"\bnehme\b.*\bmit\b", r"\bmitnehmen\b", r"\bubertrag\w*", r"\bemporter\b", r"\btransferer\b",
              r"\btransferant\b", r"\bllev(?:o|ar|arme)\b", r"\btransfier\w*", r"اخذ", r"\bنقل", r"انقل")
DATA = _words(r"\bdata\b", r"\bdaten\b", r"\bdonnees\b", r"\bdatos\b", r"بيانات")
IPHONE = _words(r"\biphones?\b", r"\bipads?\b", r"ايفون", r"ايباد")
TO_IPHONE = _words(r"\b(?:to|zum|aufs|al)(?: (?:the|my|an))? ip(?:hone|ad)\b", r"\bauf (?:das|ein|mein) ip(?:hone|ad)\b", r"\ba l'ip(?:hone|ad)\b", r"\bال[ىي] ال(?:ايفون|ايباد)")
NEW_PHONE = _words(r"\b(?:new|second|another|neue[nsrm]?|zweite[nsrm]?|nouvel|deuxieme|nuevo|segundo) ip(?:hone|ad)\b", r"(?:ايفون|ايباد) (?:ال)?(?:جديد|ثان)")
PHONE = _words(r"\b(?:phones?|handys?|telephones?|telefono|movil)\b", r"هاتف", IPHONE.pattern)
MODEL = _words(r"\bmodel\b", r"modell\b", r"\bmodele\b", r"\bmodelo\b", r"نموذج", r"موديل")
CHANGE = _words(r"\bchang(?:e|ing)\b", r"\bswitch\b", r"\bchoose\b", r"\bselect\b", r"\banderen?\b", r"\bandern\b", r"\bwechs\w*", r"\bauswahlen\b", r"\bwahlen?\b",
                r"\bchanger\b", r"\bchoisir\b", r"\bcambi(?:o|ar)\b", r"\beleg?ir\b", r"\belijo\b", r"تغيير", r"اغير", r"اختيار", r"اختار")
HERE = _words(r"\bhere\b", r"\bscreen\b", r"\bui\b", r"\bhier\b", r"\bbildschirm\b", r"\bici\b", r"\becran\b", r"\baqui\b", r"\bpantalla\b", r"\bهنا\b", r"شاش")
SLOW = _words(r"\bslow(?:ly)?\b", r"\blangsam\b", r"\blent(?:e|o|a|ement)?\b", r"\bdespacio\b", r"\btardas?\b", r"\b(?:too|so|very) long\b",
              r"\b(?:zu|so|sehr) lange\b", r"\b(?:trop|si) (?:de temps|longtemps)\b", r"بطي")
YOU_SLOW = _words(r"\byou(?:'re| are) (?:\w+ )?slow\b", r"\bdu bist (?:\w+ )?langsam\b", r"\b(?:tu es|vous etes) (?:\w+ )?lent", r"\beres (?:\w+ )?lent",
                  r"\bانت (?:\w+ )?بطي")
PAGE = _words(r"\bpages?\b", r"\bscreen\b", r"\bapp\b", r"\bseiten?\b", r"\bbildschirm\b", r"\becran\b", r"\bpagina\b", r"\bpantalla\b", r"صفح", r"شاش", r"تطبيق")
WEATHER = _words(r"\bweather\b", r"\bwetter(?:bericht|vorhersage)?\b", r"\bmeteo\b", r"\bquel temps (?:fait|fera|va)\b", r"\bque tiempo (?:hace|hara|va)\b",
                 r"\bel tiempo\b", r"\bel clima\b", r"\bpronostico\b", r"\bwill it (?:rain|snow)\b", r"\b(?:regnet|schneit) es\b", r"\bva t il (?:pleuvoir|neiger)\b",
                 r"\bva-t-il (?:pleuvoir|neiger)\b", r"\bva a (?:llover|nevar)\b", r"طقس", r"ستمطر")
BOX = _words(r"\btext ?(?:box|field)\b", r"\btextfeld\b", r"\beingabefeld\b", r"\bchamp\b", r"\bzone de texte\b", r"\bcuadro\b", r"\bcampo\b", r"حقل")
LINES = _words(r"\blines?\b", r"\bzeilen?\b", r"\blignes?\b", r"\blineas?\b", r"سطر")
LOST = _words(r"\bdeleted?\b", r"\bremoved?\b", r"\bgone\b", r"\blost\b", r"\bgeloscht\b", r"\bverschwindet\b", r"\bweg\b", r"\befface\b", r"\bborra\b", r"حذف", r"يختفي")
SPOKEN = _words(r"\bsilent\b", r"\bpause\b", r"\bspeak(?:ing)?\b", r"\bdictat\w*", r"\bstill\b", r"\bspreche\b", r"\bdiktiere\b", r"\btais\b", r"\bparle\b",
                r"\bcallo\b", r"\bhablo\b", r"اسكت", r"اتكلم")
ASK = _words(r"\bask\b", r"\banswers?\b", YUSRI.pattern, r"\bfrag(?:en)?\b", r"\bantworten\b", r"\bdemander\b", r"\breponses\b", r"\bpreguntar\b",
             r"\brespuestas\b", r"السوال", r"اسال", r"اجابات")
NO_MATCH = _words(r"\bnot match\b", r"\bn't match\b", r"\bpass(?:t|en) nicht\b", r"\bne correspond(?:ent)? pas\b", r"\bno coinciden?\b", r"لا (?:ي|ت)طابق")
OTHER_APP = _words(r"\biphone\b", r"\bios\b", r"\bweb\b", r"ايفون", r"الويب")

# The second half of every rule: a sentence is about Yusri only when it holds no other word at all. A car, a contract, a
# name, a weekday or a number is a word these lists don't have, so a sentence about the family's own life goes the
# normal way, to the AI. An appointment that is not saved is worse than a question the AI answers, so when in doubt a
# word stays out of these lists. Each list holds all five languages, in any spelling `plain` makes the same.
LITTLE = """
a an the this that these it its is are was be been am i me my we us our you your do does did can could should will would how what why which when since to from on in
at of for with and or not no cannot cant doesn isn won there here so too very really all any have has had get if please thanks tell t s m re about just by
der die das den dem des ein eine einen einem einer ist sind bin bist du ich mich mir mein meine meinen meinem wir uns unser unsere unseren man es sich kann kannst können
soll wie was wo warum wieso welche welches zu zum zur von vom auf aufs aus im an bei beim und oder nicht kein keine hier da so sehr denn eigentlich bitte hat habe
haben wird werden gibt als nur auch schon seit wann für dieser diese dieses diesen diesem mit wenn
le la les l un une des du de d au aux ce cet cette ces c est es et ou sont suis je j tu vous nous on me te se s mon ma mes votre vos notre nos ne n pas ni peux peut puis il
elle que qu qui quoi quel quelle comment pourquoi quand depuis avec sur dans a y en pour si trop très ici être ai etes fait
el los las del al y o esta está estoy mi mis yo se lo su nuestro nuestra con sin por para que como cuando desde cual no si puedo puede podemos muy más demasiado aquí hay este esto eres
هل كيف لماذا ما ماذا متى من إلى على في عن مع هذا هذه ذلك أنا أنت نحن هو هي لا لم أن يمكن يمكنني أستطيع نستطيع أكثر جدا كل عندما و أو منذ ألا معي هنا"""
PHONES = """phone phones mobile iphone iphones ipad ipads tablet computer device browser handy handys telefon gerät téléphone téléphones appareil tablette ordinateur navigateur
teléfono móvil dispositivo tableta ordenador navegador هاتف هاتفي جهاز جهازي حاسوب آيفون آيباد متصفح"""
WORDS = {
    "slow": """yusri app page pages screen slow slowly slower load loads loading open opens opening show showing long take takes seite seiten bildschirm langsam langsamer laden lädt
        öffnen öffnet anzeigen dauert lange écran application lent lente lentement charger charge ouvrir afficher temps longtemps pagina pantalla lento lenta despacio
        cargar carga abrir abre mostrar tardas tarda va يُسري صفحة صفحات شاشة تطبيق بطيء بطيئة عرض فتح تحميل
        today heute aujourd hui hoy tan اليوم""",
    "weather": """weather forecast like today tomorrow tonight week weekend next monday tuesday wednesday thursday friday saturday sunday rain snow outside wetter wetterbericht
        wettervorhersage heute morgen übermorgen woche wochenende nächste nächsten montag dienstag mittwoch donnerstag freitag samstag sonntag am regnet schneit draußen
        météo temps fera aujourd hui demain semaine week end va pleuvoir neiger lundi mardi mercredi jeudi vendredi samedi dimanche tiempo hace hará hoy mañana clima
        pronóstico va llover nevar semana lunes martes miércoles jueves viernes sábado domingo طقس حالة سيكون ستمطر اليوم غدا يوم الأسبوع القادم الأحد الاثنين الثلاثاء الأربعاء
        الخميس الجمعة السبت""",
    "connected": PHONES + """ yusri server ai ki ia llm connected online offline running reachable down verbunden erreichbar läuft serveur intelligence connecté connectée joignable
        ligne servidor conectado conectada línea address adresse adresses dirección hat lautet عنوان يُسري خادم سيرفر الذكاء الاصطناعي متصل يعمل""",
    "connect": PHONES + """ yusri server connect connecting connected reach another other second new data transfer move bring take verbinden verbinde erreichen erreiche weiteres
        anderes zweites neues neue neuen daten übertragen übertrage serveur connecter connexion joindre autre nouveau nouvel deuxième données transférer servidor conectar
        conecto conectarme conectarnos otro nuevo segundo datos transferir transfiero يُسري خادم سيرفر أتصل اتصال أربط ربط آخر جديد بياناتي بيانات أنقل نقل""",
    "noserver": PHONES + """ yusri server app without work works run runs use only alone ohne funktioniert geht läuft laufen nutzen allein sans serveur fonctionne marche fonctionner t
        seulement seul servidor funciona funcionar usar solo better best should choose difference between versus vs besser unterschied zwischen sollen sollten nehmen mieux différence entre devons choisir faut
        mejor diferencia entre deberíamos elegir يُسري أفضل الفرق فرق بين أم أيهما نختار خادم سيرفر تطبيق بدون دون بلا غير يعمل يستخدم وحده فقط""",
    "model": """yusri ai ki ia llm app ios ui screen model change changing switch choose select use another other different ändern ändere wechseln wechsle wählen wähle auswählen
        anderes modell bildschirm depuis changer choisir autre modèle écran cambiar cambio elegir elijo otro modelo pantalla يُسري شاشة نموذج موديل تغيير أغير اختيار أختار آخر
        الذكاء الاصطناعي""",
    "ai_data": """yusri ai ki ia server connect connecting take bring transfer data along verbinden verbinde nehme mitnehmen übertragen daten serveur connecter emporter transférer
        données servidor conectar conecto conectarme llevo llevar llevarme datos يُسري خادم سيرفر الذكاء الاصطناعي أتصل اتصال أربط ربط آخذ أنقل نقل بياناتي بيانات""",
    "textbox": """yusri text box textbox field take more than one line lines several multiple write type deleted delete removed gone lost silent pause speak speaking dictate dictation
        everything words textfeld eingabefeld feld mehr zeile zeilen mehrere schreiben gelöscht verschwindet weg still spreche diktiere alles worte champ zone texte plusieurs
        ligne lignes avoir efface tais parle tout cuadro campo texto admite línea líneas una varias escribir borra callo hablo todo حقل نص يقبل سطر أسطر عدة يحذف حذف يختفي أسكت أتكلم""",
    "to_iphone": """yusri app home server iphone ipad switch move moving change data transfer transferred transferring take bring everything along wechseln wechsle umziehen nehme mitnehmen
        übertragen daten alles passer transférer transférant emporter données tout serveur foyer paso pasar pasarme cambiar cambio cambiarme transferir transfiero llevar llevo datos
        servidor todo يُسري خادم آيفون آيباد أنتقل الانتقال أنقل نقل بياناتي بيانات""",
    "mismatch": """yusri ask answers answer match matches app apps iphone ios web new implementation version along fragen frag antworten passt passen neue neuen app demander réponses
        correspond correspondent nouvelle version preguntar respuestas coincide coinciden nueva versión يُسري سؤال اسأل إجابات يطابق تطابق تطبيق آيفون ويب جديد""",
}
WORDS = {topic: frozenset(plain(LITTLE + " " + words).split()) for topic, words in WORDS.items()}
PREFIX = re.compile(r"^و?[بلك]?(?:ال|ل)?(?=\w{2})")  # "and", "with", "to", "the", written onto an Arabic word


def only_about(topic: str, q: str) -> bool:
    """Whether every word of the sentence belongs to this topic: one word about anything else, and it is not Yusri's."""
    known = WORDS[topic]
    return all(w in known or PREFIX.sub("", w) in known for w in re.findall(r"\w+", q))


def _topics(q: str):
    """The topics whose words the sentence has, the more particular ones first."""
    has = lambda pattern: bool(pattern.search(q))  # noqa: E731
    question = has(QUESTION)
    if has(NO_SERVER) and question or has(SERVER) and has(IPHONE) and has(EITHER):  # and "server or iPhones?" (FN-16)
        yield "noserver"
    if has(ASK) and has(NO_MATCH) and has(OTHER_APP):
        yield "mismatch"
    if question and (has(BOX) and has(LINES) or has(LOST) and has(SPOKEN)):
        yield "textbox"
    if has(AI_SERVER) and (has(CONNECT) and question or has(TAKE) and has(DATA)):
        yield "ai_data"
    if has(NEW_PHONE) and has(DATA) and (has(MOVE) or has(TAKE)) and has(HOW):
        yield "connect"  # another iPhone in this home: it opens the same server, so nothing is moved
    elif has(IPHONE) and question and (has(DATA) and (has(MOVE) or has(TAKE)) or has(MOVE) and (has(SERVER) or has(YUSRI) or has(HOW) and has(TO_IPHONE))):
        yield "to_iphone"
    if has(MODEL) and has(CHANGE) and (has(AI) or has(YUSRI) or has(HERE)):
        yield "model"
    if has(SERVER) and question:
        if has(CONNECTED) and not has(HOW) or has(ADDRESS):
            yield "connected"
        if has(CONNECT):
            yield "connect"
    if has(YOU_SLOW) or has(SLOW) and (has(PAGE) or has(YUSRI)):
        yield "slow"
    if has(WEATHER):
        yield "weather"


def about(text: str) -> str | None:
    """Which question about Yusri this is, by its words alone, or None: then it goes the normal way, to the AI."""
    q = plain(text)
    return next((topic for topic in _topics(q) if only_about(topic, q)), None)


def asks_ai_server(text: str) -> bool:
    return bool(AI_SERVER.search(plain(text)))


# The page an answer's button opens, for an admin: only admins have these pages under More.
OPENS = {"connect": "phone", "model": "models", "ai_data": "models", "to_iphone": "data"}

# {host}: the address this device uses. {url}: the one for other devices. {since}: when the server started.
# Buttons of the iPhone app are named as that app names them.
TEXT = {
    "en": {
        "slow": "Sorry that was slow. Load the page again, and check that this device is on your home Wi-Fi. Pages come from the computer Yusri runs on, so they also wait while it is busy, for example reading a receipt.",
        "weather": "Yusri has no weather forecast. It works without the internet and knows only what your family saved. I can tell you what is planned for a day, though.",
        "connected": "Yes, this device is connected to your family's Yusri server at {host}. The server has been running since {since}.",
        "ai_ok": "The AI server at {a} answers too.",
        "ai_away": "The AI server at {a} is not answering right now.",
        "ai_here": "The AI runs on the same computer as Yusri, with no AI server of its own.",
        "connect": "This device is already connected to your family's Yusri server. For another phone, tablet or computer:",
        "connect_1": "Join the same home Wi-Fi, open {url} in the browser and tap your name.",
        "connect_2": "In the Yusri iPhone app, tap Connect to our server and type the same address.",
        "connect_3": "An admin finds every address under More, Settings, Where your data lives.",
        "noserver": "Yusri can also run on iPhones and iPads alone, with the Yusri app. Everything is then kept on the device and works without the internet, and more devices join from the first one on the same Wi-Fi. A home works one way, chosen at the start, and yours uses a server.",
        "model": "The AI model is changed under More, Settings, AI model, by an admin. Tap Use beside a model in the list. Install downloads another one first.",
        "ai_data": "Your data stays where it is, on the computer Yusri runs on, so there is nothing to take along. An admin connects the AI server like this:",
        "ai_data_1": "Open More, Settings, AI model. Under Where the AI runs, choose AI server on your network.",
        "ai_data_2": "Tap Find AI servers, or type the address and tap Check.",
        "ai_data_3": "The AI server gets only the photo or question it works on, with the saved facts it needs for the answer. Yusri saves nothing there.",
        "textbox": "Yes, the box takes several lines and grows with your text, up to 300 characters. On a computer Shift+Enter starts a new line, on a phone Return does. Yusri deletes nothing when you are silent: what you typed or dictated stays in the box. Dictation is part of your device's keyboard, so after a pause tap its microphone again and go on.",
        "to_iphone": "A home works one way, on a server or on iPhones, and no button turns one into the other. You move by starting on the iPhone with a backup:",
        "to_iphone_1": "An admin opens More, Settings, Data and backup, taps Download latest backup and brings the file to the iPhone. Yusri makes a new backup for it first.",
        "to_iphone_2": "If the Yusri app on the iPhone already uses this home, tap Leave this home in its settings.",
        "to_iphone_3": "On the app's first page tap Restore a backup and choose the file. From then on use only the iPhone, because the two copies no longer match.",
        "mismatch": "Ask Yusri here explains the app you have open, the web app. The iPhone app has some other buttons and names, so its answers differ. Tell me which page or button you mean, and I explain it as it is here. If an answer is wrong, you can report it: More, Settings, About Yusri, Open the source code leads to the project's page.",
        "outside": "I can't help with that. I can help with your calendar, tasks, stock, shopping and receipts, and with how Yusri works.",
    },
    "de": {
        "slow": "Tut mir leid, dass das so lange gedauert hat. Lade die Seite neu und prüfe, ob dieses Gerät im WLAN zu Hause ist. Die Seiten kommen vom Computer, auf dem Yusri läuft. Ist er beschäftigt, etwa mit einem Kassenbon, dauern sie auch länger.",
        "weather": "Yusri hat keinen Wetterbericht. Es arbeitet ohne Internet und kennt nur, was eure Familie gespeichert hat. Was an einem Tag geplant ist, kann ich dir aber sagen.",
        "connected": "Ja, dieses Gerät ist mit dem Yusri-Server eurer Familie unter {host} verbunden. Der Server läuft seit dem {since} Uhr.",
        "ai_ok": "Der KI-Server unter {a} antwortet auch.",
        "ai_away": "Der KI-Server unter {a} antwortet gerade nicht.",
        "ai_here": "Die KI läuft auf demselben Computer wie Yusri, ohne eigenen KI-Server.",
        "connect": "Dieses Gerät ist schon mit dem Yusri-Server eurer Familie verbunden. Für ein weiteres Handy, Tablet oder einen Computer:",
        "connect_1": "Geh ins selbe WLAN zu Hause, öffne {url} im Browser und tippe auf deinen Namen.",
        "connect_2": "In der Yusri-App auf dem iPhone tippst du auf Mit unserem Server verbinden und gibst dieselbe Adresse ein.",
        "connect_3": "Alle Adressen findet ein Admin unter Mehr, Einstellungen, Wo deine Daten liegen.",
        "noserver": "Yusri läuft auch nur auf iPhones und iPads, mit der Yusri-App. Dann liegt alles auf dem Gerät und funktioniert ohne Internet, und weitere Geräte kommen vom ersten aus im selben WLAN dazu. Ein Zuhause läuft auf eine Art, am Anfang gewählt, und eures nutzt einen Server.",
        "model": "Das KI-Modell ändert ein Admin unter Mehr, Einstellungen, KI-Modell. Tippe in der Liste neben einem Modell auf Nutzen. Installieren lädt vorher ein anderes herunter.",
        "ai_data": "Deine Daten bleiben, wo sie sind, auf dem Computer, auf dem Yusri läuft. Du musst also nichts mitnehmen. So verbindet ein Admin den KI-Server:",
        "ai_data_1": "Öffne Mehr, Einstellungen, KI-Modell. Wähle unter Wo die KI läuft den Punkt KI-Server im Netzwerk.",
        "ai_data_2": "Tippe auf KI-Server suchen, oder gib die Adresse ein und tippe auf Prüfen.",
        "ai_data_3": "Der KI-Server bekommt nur das Foto oder die Frage, an der er arbeitet, mit den gespeicherten Angaben, die er für die Antwort braucht. Yusri speichert dort nichts.",
        "textbox": "Ja, das Feld nimmt mehrere Zeilen und wächst mit dem Text, bis 300 Zeichen. Am Computer beginnt Umschalt+Enter eine neue Zeile, am Handy die Eingabetaste. Yusri löscht nichts, wenn du still bist: Was du getippt oder diktiert hast, bleibt im Feld. Das Diktieren gehört zur Tastatur deines Geräts. Tippe nach einer Pause wieder auf ihr Mikrofon und sprich weiter.",
        "to_iphone": "Ein Zuhause läuft auf eine Art, auf einem Server oder auf iPhones, und keine Taste macht aus dem einen das andere. Du ziehst um, indem du auf dem iPhone mit einem Backup beginnst:",
        "to_iphone_1": "Ein Admin öffnet Mehr, Einstellungen, Daten und Backup, tippt auf Letztes Backup herunterladen und bringt die Datei auf das iPhone. Yusri erstellt dafür zuerst ein neues Backup.",
        "to_iphone_2": "Nutzt die Yusri-App auf dem iPhone schon dieses Zuhause, tippe in ihren Einstellungen auf Dieses Zuhause verlassen.",
        "to_iphone_3": "Tippe auf der ersten Seite der App auf Backup wiederherstellen und wähle die Datei. Nutze ab dann nur noch das iPhone, denn die beiden Kopien stimmen nicht mehr überein.",
        "mismatch": "Frag Yusri erklärt hier die App, die du offen hast, also die Web-App. Die iPhone-App hat einige andere Tasten und Namen, deshalb unterscheiden sich ihre Antworten. Sag mir, welche Seite oder Taste du meinst, und ich erkläre sie so, wie sie hier ist. Ist eine Antwort falsch, kannst du es melden: Mehr, Einstellungen, Über Yusri, Quellcode öffnen führt zur Seite des Projekts.",
        "outside": "Dabei kann ich nicht helfen. Ich helfe dir bei Kalender, Aufgaben, Vorrat, Einkauf und Kassenbons und erkläre, wie Yusri funktioniert.",
    },
    "fr": {
        "slow": "Désolé pour cette lenteur. Rechargez la page et vérifiez que cet appareil est sur le Wi-Fi de la maison. Les pages viennent de l'ordinateur où tourne Yusri : quand il est occupé, par exemple à lire un ticket, elles attendent aussi.",
        "weather": "Yusri n'a pas de météo. Il fonctionne sans internet et ne connaît que ce que votre famille a enregistré. Je peux en revanche vous dire ce qui est prévu un jour donné.",
        "connected": "Oui, cet appareil est connecté au serveur Yusri de votre famille, à l'adresse {host}. Le serveur tourne depuis le {since}.",
        "ai_ok": "Le serveur IA à l'adresse {a} répond aussi.",
        "ai_away": "Le serveur IA à l'adresse {a} ne répond pas en ce moment.",
        "ai_here": "L'IA tourne sur le même ordinateur que Yusri, sans serveur IA séparé.",
        "connect": "Cet appareil est déjà connecté au serveur Yusri de votre famille. Pour un autre téléphone, une tablette ou un ordinateur :",
        "connect_1": "Rejoignez le même Wi-Fi à la maison, ouvrez {url} dans le navigateur et touchez votre nom.",
        "connect_2": "Dans l'app Yusri pour iPhone, touchez Se connecter à notre serveur et saisissez la même adresse.",
        "connect_3": "Un administrateur trouve toutes les adresses sous Plus, Réglages, Où vivent vos données.",
        "noserver": "Yusri peut aussi fonctionner uniquement sur des iPhone et iPad, avec l'app Yusri. Tout est alors gardé sur l'appareil et marche sans internet, et d'autres appareils se joignent au premier sur le même Wi-Fi. Un foyer fonctionne d'une seule façon, choisie au début, et le vôtre utilise un serveur.",
        "model": "Le modèle IA se change sous Plus, Réglages, Modèle IA, par un administrateur. Touchez Utiliser à côté d'un modèle de la liste. Installer en télécharge d'abord un autre.",
        "ai_data": "Vos données restent où elles sont, sur l'ordinateur où tourne Yusri : il n'y a rien à emporter. Un administrateur connecte le serveur IA ainsi :",
        "ai_data_1": "Ouvrez Plus, Réglages, Modèle IA. Sous Où l'IA tourne, choisissez Serveur IA sur votre réseau.",
        "ai_data_2": "Touchez Trouver des serveurs IA, ou saisissez l'adresse et touchez Vérifier.",
        "ai_data_3": "Le serveur IA ne reçoit que la photo ou la question qu'il traite, avec les informations enregistrées utiles à la réponse. Yusri n'y enregistre rien.",
        "textbox": "Oui, le champ accepte plusieurs lignes et s'agrandit avec le texte, jusqu'à 300 caractères. Sur un ordinateur, Maj+Entrée commence une nouvelle ligne ; sur un téléphone, c'est la touche Retour. Yusri n'efface rien quand vous vous taisez : ce que vous avez tapé ou dicté reste dans le champ. La dictée fait partie du clavier de votre appareil : après une pause, touchez de nouveau son micro et continuez.",
        "to_iphone": "Un foyer fonctionne d'une seule façon, sur un serveur ou sur des iPhone, et aucun bouton ne transforme l'un en l'autre. Vous déménagez en commençant sur l'iPhone avec une sauvegarde :",
        "to_iphone_1": "Un administrateur ouvre Plus, Réglages, Données et sauvegardes, touche Télécharger la dernière sauvegarde et transfère le fichier sur l'iPhone. Yusri fait d'abord une nouvelle sauvegarde.",
        "to_iphone_2": "Si l'app Yusri de l'iPhone utilise déjà ce foyer, touchez Quitter ce foyer dans ses réglages.",
        "to_iphone_3": "Sur la première page de l'app, touchez Restaurer une sauvegarde et choisissez le fichier. Ensuite, n'utilisez plus que l'iPhone, car les deux copies ne seront plus identiques.",
        "mismatch": "Ici, Demander à Yusri explique l'app que vous avez ouverte, l'app web. L'app iPhone a quelques boutons et noms différents, donc ses réponses diffèrent. Dites-moi de quelle page ou de quel bouton il s'agit, et je l'explique tel qu'il est ici. Si une réponse est fausse, vous pouvez le signaler : Plus, Réglages, À propos de Yusri, Ouvrir le code source mène à la page du projet.",
        "outside": "Je ne peux pas vous aider pour cela. Je peux vous aider pour le calendrier, les tâches, le stock, les courses et les tickets, et vous expliquer comment Yusri fonctionne.",
    },
    "es": {
        "slow": "Siento que haya ido lento. Vuelve a cargar la página y comprueba que este dispositivo está en la wifi de casa. Las páginas vienen del ordenador donde funciona Yusri, así que también esperan cuando está ocupado, por ejemplo leyendo un ticket.",
        "weather": "Yusri no tiene el pronóstico del tiempo. Funciona sin internet y solo conoce lo que ha guardado tu familia. Sí puedo decirte qué hay planeado para un día.",
        "connected": "Sí, este dispositivo está conectado al servidor de Yusri de tu familia en {host}. El servidor funciona desde el {since}.",
        "ai_ok": "El servidor de IA en {a} también responde.",
        "ai_away": "El servidor de IA en {a} no responde en este momento.",
        "ai_here": "La IA funciona en el mismo ordenador que Yusri, sin un servidor de IA propio.",
        "connect": "Este dispositivo ya está conectado al servidor de Yusri de tu familia. Para otro móvil, tableta u ordenador:",
        "connect_1": "Conéctalo a la misma wifi de casa, abre {url} en el navegador y toca tu nombre.",
        "connect_2": "En la app Yusri del iPhone, toca Conectar con nuestro servidor y escribe la misma dirección.",
        "connect_3": "Un administrador encuentra todas las direcciones en Más, Ajustes, Dónde viven tus datos.",
        "noserver": "Yusri también puede funcionar solo en iPhone y iPad, con la app Yusri. Entonces todo se guarda en el dispositivo y funciona sin internet, y otros dispositivos se unen desde el primero en la misma wifi. Un hogar funciona de una sola manera, elegida al principio, y el tuyo usa un servidor.",
        "model": "El modelo de IA lo cambia un administrador en Más, Ajustes, Modelo de IA. Toca Usar junto a un modelo de la lista. Instalar descarga antes otro.",
        "ai_data": "Tus datos se quedan donde están, en el ordenador donde funciona Yusri, así que no hay nada que llevarse. Un administrador conecta el servidor de IA así:",
        "ai_data_1": "Abre Más, Ajustes, Modelo de IA. En Dónde se ejecuta la IA, elige Servidor IA en tu red.",
        "ai_data_2": "Toca Buscar servidores de IA, o escribe la dirección y toca Comprobar.",
        "ai_data_3": "El servidor de IA solo recibe la foto o la pregunta en la que trabaja, con los datos guardados que necesita para responder. Yusri no guarda nada allí.",
        "textbox": "Sí, el cuadro admite varias líneas y crece con el texto, hasta 300 caracteres. En un ordenador, Mayús+Intro empieza una línea nueva; en un móvil, la tecla Intro. Yusri no borra nada cuando te callas: lo que has escrito o dictado se queda en el cuadro. El dictado es del teclado de tu dispositivo: tras una pausa, toca otra vez su micrófono y sigue.",
        "to_iphone": "Un hogar funciona de una sola manera, en un servidor o en iPhone, y ningún botón convierte uno en otro. Te mudas empezando en el iPhone con una copia de seguridad:",
        "to_iphone_1": "Un administrador abre Más, Ajustes, Datos y copias de seguridad, toca Descargar última copia de seguridad y pasa el archivo al iPhone. Yusri hace antes una copia nueva.",
        "to_iphone_2": "Si la app Yusri del iPhone ya usa este hogar, toca Salir de este hogar en sus ajustes.",
        "to_iphone_3": "En la primera página de la app, toca Restaurar una copia y elige el archivo. A partir de entonces usa solo el iPhone, porque las dos copias ya no serán iguales.",
        "mismatch": "Aquí, Preguntar a Yusri explica la app que tienes abierta, la app web. La app del iPhone tiene algunos botones y nombres distintos, así que sus respuestas cambian. Dime a qué página o botón te refieres y te lo explico tal como es aquí. Si una respuesta está mal, puedes avisar: Más, Ajustes, Sobre Yusri, Abrir el código fuente lleva a la página del proyecto.",
        "outside": "No puedo ayudarte con eso. Puedo ayudarte con el calendario, las tareas, las existencias, la compra y los tickets, y explicarte cómo funciona Yusri.",
    },
    "ar": {
        "slow": "نعتذر عن هذا البطء. أعد تحميل الصفحة، وتأكد أن هذا الجهاز على شبكة البيت اللاسلكية. تأتي الصفحات من الحاسوب الذي يعمل عليه يُسري، فتتأخر أيضاً حين يكون مشغولاً، مثلاً بقراءة إيصال.",
        "weather": "لا توجد في يُسري نشرة للطقس. فهو يعمل دون إنترنت ولا يعرف إلا ما حفظته عائلتك. لكنني أستطيع أن أخبرك بما هو مخطط ليوم ما.",
        "connected": "نعم، هذا الجهاز متصل بخادم يُسري الخاص بعائلتك على العنوان {host}. ويعمل الخادم منذ {since}.",
        "ai_ok": "وخادم الذكاء الاصطناعي على العنوان {a} يجيب أيضاً.",
        "ai_away": "أما خادم الذكاء الاصطناعي على العنوان {a} فلا يجيب الآن.",
        "ai_here": "يعمل الذكاء الاصطناعي على الحاسوب نفسه الذي يعمل عليه يُسري، دون خادم خاص به.",
        "connect": "هذا الجهاز متصل بالفعل بخادم يُسري الخاص بعائلتك. ولتوصيل هاتف أو جهاز لوحي أو حاسوب آخر:",
        "connect_1": "اتصل بشبكة البيت اللاسلكية نفسها، وافتح {url} في المتصفح، ثم اضغط على اسمك.",
        "connect_2": "في تطبيق يُسري على الآيفون اضغط «اتصل بخادم بيتنا» واكتب العنوان نفسه.",
        "connect_3": "يجد المشرف كل العناوين في المزيد ← الإعدادات ← أين تعيش بياناتك.",
        "noserver": "يمكن أن يعمل يُسري أيضاً على أجهزة الآيفون والآيباد وحدها، بتطبيق يُسري. عندها يُحفظ كل شيء على الجهاز ويعمل دون إنترنت، وتنضم الأجهزة الأخرى من الجهاز الأول على الشبكة نفسها. ويعمل البيت بطريقة واحدة تُختار في البداية، وبيتك يستخدم خادماً.",
        "model": "يغيّر المشرف نموذج الذكاء الاصطناعي من المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي. اضغط «استخدام» بجانب نموذج في القائمة. وزر «تثبيت» ينزّل نموذجاً آخر أولاً.",
        "ai_data": "تبقى بياناتك في مكانها على الحاسوب الذي يعمل عليه يُسري، فلا حاجة إلى نقل شيء. ويوصل المشرف خادم الذكاء الاصطناعي هكذا:",
        "ai_data_1": "افتح المزيد ← الإعدادات ← نموذج الذكاء الاصطناعي. وتحت «مكان تشغيل الذكاء الاصطناعي» اختر «خادم ذكاء اصطناعي على شبكتك».",
        "ai_data_2": "اضغط «البحث عن خوادم الذكاء الاصطناعي»، أو اكتب العنوان واضغط «فحص».",
        "ai_data_3": "لا يصل إلى خادم الذكاء الاصطناعي إلا الصورة أو السؤال الذي يعمل عليه، مع ما تحتاجه الإجابة من البيانات المحفوظة. ولا يحفظ يُسري شيئاً هناك.",
        "textbox": "نعم، يقبل الحقل عدة أسطر ويكبر مع النص، حتى 300 حرف. ويبدأ السطر الجديد على الهاتف بزر الإدخال، وعلى الحاسوب بزر الإدخال مع زر العالي (⇧). ولا يحذف يُسري شيئاً عندما تسكت: ما كتبته أو أمليته يبقى في الحقل. والإملاء جزء من لوحة مفاتيح جهازك، فاضغط ميكروفونها مرة أخرى بعد التوقف وأكمل.",
        "to_iphone": "يعمل البيت بطريقة واحدة، على خادم أو على أجهزة الآيفون، ولا يوجد زر يحوّل هذا إلى ذاك. تنتقل بأن تبدأ على الآيفون بنسخة احتياطية:",
        "to_iphone_1": "يفتح المشرف المزيد ← الإعدادات ← البيانات والنسخ الاحتياطي، ويضغط «تنزيل أحدث نسخة احتياطية» وينقل الملف إلى الآيفون. وينشئ يُسري قبل ذلك نسخة احتياطية جديدة.",
        "to_iphone_2": "إذا كان تطبيق يُسري على الآيفون يستخدم هذا البيت بالفعل، فاضغط «مغادرة هذا البيت» في إعداداته.",
        "to_iphone_3": "في الصفحة الأولى من التطبيق اضغط «استعادة نسخة احتياطية» واختر الملف. واستخدم الآيفون وحده بعد ذلك، لأن النسختين لن تتطابقا.",
        "mismatch": "يشرح «اسأل يُسري» هنا التطبيق المفتوح أمامك، وهو تطبيق الويب. وفي تطبيق الآيفون بعض الأزرار والأسماء المختلفة، فتختلف إجاباته. أخبرني أي صفحة أو زر تقصد، وأشرحه لك كما هو هنا. وإذا كانت إجابة خاطئة يمكنك الإبلاغ عنها: المزيد ← الإعدادات ← حول يُسري ← فتح الشيفرة المصدرية يقودك إلى صفحة المشروع.",
        "outside": "لا أستطيع المساعدة في هذا. أساعدك في التقويم والمهام والمخزون والتسوق والإيصالات، وفي كيفية عمل يُسري.",
    },
}
STEPS = {name: sorted(k for k in TEXT["en"] if re.fullmatch(name + r"_\d", k)) for name in TEXT["en"]}
