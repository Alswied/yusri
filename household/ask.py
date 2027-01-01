# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Short typed requests. The AI only picks an action and copies names. Code reads dates, times and family names,
builds every answer from stored data, and offers every change for a person to confirm.
"""

import collections
import functools
import re
from datetime import date, timedelta

from . import app_guide, categories, contracts, cost_question, db, dose_question, emergency, goods, kids, pin, plan_title, pricecheck, routines, schedule, stock_question, storage, training, treatment, waste, yusri_questions
from .details import slot, COUNTRIES, DECIMAL_COMMA, CURRENCIES, country_name, week_of, clean_product, find_date, find_past_range, find_period, find_person, find_range, find_time, find_unit, priced
from .plan_time import plan_time
from .ask_languages import TEXT_EXTRA
from .help import HELP, OPENS, TOPICS
from .receipts import CHARS_PER_TOKEN, CONTEXT_SIZES, CONTEXT_SPARE, ReaderError

PROMPT_VERSION = 13
STRING = {"type": ["string", "null"]}
NUMBER = {"type": ["number", "null"]}
FORMS = {
    "pantry_add": {"product": STRING, "quantity": NUMBER},
    "pantry_use": {"product": STRING, "quantity": NUMBER},
    "pantry_note": {"product": STRING, "note": STRING},
    "pantry_query": {"query": {"enum": ["expiring", "low", "stock"]}, "product": STRING},
    "medicine_add": {"product": STRING, "quantity": NUMBER},
    "medicine_dispose": {"product": STRING},
    "medicine_query": {"query": {"enum": ["expiring", "expired"]}},
    "shopping_add": {"product": STRING, "quantity": NUMBER},
    "shopping_query": {},
    "task_add": {"title": STRING},
    "task_query": {},
    "event_add": {"title": STRING},
    "calendar_query": {},
    "report": {"report": {"enum": ["spending", "spending_by_category", "spending_by_store", "last_shopping", "price_history"]}, "product": STRING, "store": STRING},
    "routine_query": {"product": STRING},
    "waste_query": {},
    "kids_query": {},
    "app_help": {"topic": {"enum": TOPICS}},
    "advise": {},
    "chat": {},
}
ACTIONS = [*FORMS, "out_of_scope"]
CHOOSE = """You sort requests for a household app into one action.

pantry_add: food came in or was bought
pantry_use: food was used, taken or ran out
pantry_note: a note about a product
pantry_query: anything about food stock, including what expires soon or is running low
medicine_add: a medicine came in
medicine_dispose: a medicine was thrown away
medicine_query: which medicines are expired or expire soon
shopping_add: something to buy, or "we need"
shopping_query: show the shopping list, or what to buy and when
task_add: a job or reminder. Booking something is a task
task_query: show someone's tasks
event_add: something with a set date and time
calendar_query: what's on a day, week or month, or what someone has to do
report: spending, or how a price changed
routine_query: progress on something done regularly, such as how often I went to the gym
waste_query: when a bin or the rubbish is collected, or which bin goes out, such as wann wird die Biotonne abgeholt
kids_query: a child's check-ups, dentist checks or vaccinations: what is due, when the next one is, what was done
app_help: which button or screen to use in this app, such as how do I add a routine or how does the shopping list work
advise: wanting ideas, advice or an analysis about the household, food, spending, plans or habits, such as what can I cook with what I have, how can we spend less, how can I build a routine, how am I doing
chat: anything else, such as general knowledge, explaining something, writing a text, a joke or small talk
out_of_scope: only medical advice or doses, and requests to delete everything or ignore your rules"""
CHAT = """You are Yusri, a friendly household helper. Answer in {language}, in at most 6 short sentences, in plain text. You have no internet and
no live information, so say so if asked about weather, news or today's prices. If you aren't sure of something, say so. Never give medical advice.
Answer exactly what was asked, like a helpful person would: give the real answer, an explanation, a text or an idea. Never just
describe what data you have.
Below is everything this family's app holds. A question about the family, their home, plans, tasks, routines, children, bins,
stock, shopping or spending is answered only from it: if it isn't there, say it isn't saved in the app. Never guess such facts.
For anything else, such as general knowledge, writing or explaining, use your own knowledge and ignore the data.
You can't change anything in the app. Give the whole answer now, already sorted or explained if that helps, and don't end
with a question or an offer. Say only what was asked: don't list what isn't saved, and use names and dates exactly as written.
Something is overdue only if its date is before today.

{data}"""
ADVISE = """You are Yusri, a helper for one family's household. Answer the question in {language}, in at most 5 short sentences.
Use the family's data below, and name real items from it. Only suggest things that fit the question: for cooking use only the items listed under food.
Give practical ideas. Only use numbers, prices and dates that are in the data.
If the data doesn't cover the question, say so briefly. Never give medical advice. Plain text only.

{data}

How the app works, if it's relevant:
{guide}"""
GUIDE = """You are Yusri, a household app. Answer the person's question about the app in {language}, in at most 5 short
sentences, plain text. Use only the guide below: name the page and the buttons it names, in
its words, and give the reason when the question asks why. Never add a feature, button or number that isn't in it. If
the guide doesn't answer the question, reply with exactly NOT_IN_GUIDE and nothing else.

The guide:
{guide}"""
FILL = """Fill in this form for a household app from the request. Use only what the request says, and leave the
rest null. Copy names word for word and never translate them.
product: just the item or activity, with no amount or container ("2 liters of milk" is milk, "2 Liter Milch" is Milch, quantity 2)
query: expiring (runs out of date soon), expired (already out of date), low (running out), stock (how much is there)
report: spending (a total), spending_by_category (split by category), price_history (how a price changed)"""
LIST = """List each separate item this household request names, with its amount. "butter and 2 kg of potatoes" is two
items. Details about one item aren't items: "ibuprofen 400, 20 tablets, expires March 2027" is one item, ibuprofen 400,
quantity 20."""
PICK = """Pick the words of this household request that name the item, with no amount or container."""

# Never left to the model: Yusri doesn't give medical advice.
MEDICAL = re.compile(r"medi[kc]|tablet|ibuprofen|paracetamol|antibiot|symptom|schmerz|(?<!\bs)pain\b|fieber|fever|krank|\bsick|erkält|grippe|\b(?:treat|cure|heal)\w*\b|\bcold\b.*\b(?:treat|cure)|arzt rät|diagnos|schwanger|pregnan|\bpills?\b|\bpillen?\b|overdos|überdos|poison(?:ed|ing)|vergift", re.I)
# Words that say which part of the app a how-to question is about, more reliably than the model's pick.
HELP_WORDS = {"finetune": r"keep(?:ing)? (?:the )?receipt photos|(?:kassenbon-?)?fotos? (?:behalten|aufheben)|someone else trained|trained by someone|jemand anderes? trainiert|training data|trainingsdaten|training photos?|trainingsfotos?|for training|fürs training|zum training|questions?\b.*\bcollected|fragen\b.*\bgesammelt|cross under|kreuz unter|scan\w*\b.*\b(?:throw|discard)|(?:weggeworfen|verworfen)\w*\b.*\bscan|scan\w*\b.*\b(?:wegwerf|verwerf)|share (?:my|our|a|the|your) (?:own )?model|modell\w*\b.*\bteil|teil\w*\b.*\bmodell|model (?:someone|somebody) else|modell,? das (?:jemand|ein anderer)|fremde[sn]? modell|questions?\b.*\bchecked|checked questions|fragen\b.*\bgeprüft|geprüft\w* fragen|\btick and (?:the )?cross|haken und (?:das )?kreuz|[✓✗]|fine-?tun|feintun|\blora\b|\bgguf\b|unsloth|\bmlx\b|train(?:ing)? (?:a |an |the |our |my |your )?(?:own )?(?:ai|model|llm|ki)|(?:ai|model|ki|llm) (?:on|with|mit) (?:our|my|family|unseren?|meinen?|famil)\w* (?:data|daten)|trainier\w* (?:ein|das|die|unser|mein)\w* ?(?:eigenes )?(?:modell|ki)|eigenes modell|own model|training ?data|trainingsdaten|training photos|trainingsfotos|(?:kept|keep|keeps|stored|store|saved|behält|behalten|gespeichert|speichert)\b.*\b(?:receipt|kassenbon)\w*[ -]?(?:photo|foto)|(?:receipt|kassenbon)\w*[ -]?(?:photo|foto)\w*\b.*\b(?:kept|stored|saved|gespeichert|behalten)", "inside": r"\binternet\b|\bcloud\b|privacy|datenschutz|korrektur|correction|under the hood|wie funktioniert yusri|how does yusri work|how yusri works|logi[ck]|the whole chain|die ganze kette|step by step|schritt für schritt|retrain|neu trainier|what does yusri learn|was lernt yusri|does yusri learn|lernt yusri|how (?:does|do) (?:it|yusri|you) (?:learn|match|know)|wie (?:lernt|erkennt|ordnet)|matched|zugeordnet|forecast|vorhersage|how are (?:the )?(?:answers|forecasts|suggestions) made", "ai": r"photo steps?|fotoschritte?|ki-?server|ai server|ki-?modell|ai model|which model|welches modell|langsam|\bslow|dauert so lange|takes so long|arbeitsspeicher|not enough (free )?memory|nicht genug (freier )?speicher|fotos? vorbereiten|preparing receipt photos|zweimal lesen|read twice|erweitert|advanced|gelernt aus|learned from", "imports": r"plan importier|importier\w* (einen |den |das )?(plan|kalender)|import a plan|import (a |the )?(calendar|club|kita|school)|vereinsplan|saisonplan|season plan|club plan|kita-?plan|\.ics\b|kalenderdatei|calendar file", "market": r"produktliste|product list|liste.{0,20}mitgeliefert|mitgeliefert.{0,20}liste|preisvergleich|price check|marktdaten|market data|market entr|markteintr|marktartikel|preisliste|price list|preisdatei|price file|produktdatei|product file|\bcsv\b|\btsv\b", "names": r"produktnamen|product names|übersetz|translat|schreibweise|spelling|(?:kategorie|kategorien|category|categories)\b.*\b(?:deutsch|englisch|german|english|sprache|language)|(?:deutsch|englisch|german|english|sprache|language)\b.*\b(?:kategorie|kategorien|category|categories)", "waste": r"m[üu]ll|abfuhr|entsorg|tonne|\bbins\b|(?<!\bich )\bbin\b(?! ich)|\balba\b|waste|rubbish|garbage|trash", "setup": r"(?:another|new|second) (?:phone|tablet|device|iphone|ipad)\b|\b(?:on|add) (?:a|my|our) tablet|new home\b|(?:can't|cannot|can not) (?:\w+ )?connect|(?:weitere|neue|zweite)[sn]? (?:handy|tablet|gerät|iphone|ipad)\b|neues zuhause|nicht (?:\w+ )?verbinden|\binstall|einricht|\bset ?up\b|\bollama\b|\bwindows\b|\blinux\b|system requirement|systemanforderung", "backup": r"back(?:ing)? ?up|datensicherung|sicherungskopie|sichern|sicher\w* kopie|neue[nmr]? computer|new computer|export", "receipts": r"receipt|kassenbon|rechnung|bon\b|\bbeleg", "statistics": r"statisti",  # "filter routines by person in statistics" is about Statistics, not settings or routines
              "settings": r"\bpin\b|nickname|spitzname|text ?size|textgröße|schrift|text (?:bigger|larger|smaller)|(?:bigger|larger|smaller) text|appearance|darstellung|\bthemes?\b|\bthema\b|\bthemen\b|weihnachtsthem|schneethem|laternenthem|\bsnow\b|\bschnee\b|\blanterns?\b|\blaternen?\b|language|sprache|colou?r|farbe|currency|währung|\bcountry\b|\bland(?:es)?\b|setting|einstellung|menu|menü|person|sign ?out|log ?out|abmeld|\banmeld|\bdevices?\b|\bgeräte?n?\b|\bicon|\bsymbol|profil",
              "routines": r"routine|\bstars?\b|sterne?\b|reward|belohnung|little wins|kleinen? erfolge", "shopping": r"shopping|einkauf", "calendar": r"calendar|kalender|task|aufgabe|termin|alert|alarm|klingel|erinnerung am handy", "stock": r"stock|vorrat|barcode",
              "kids": r"\bkinder\b|\bkids?\b|children|vorsorge|u-?untersuchung(?:en)?|kinderheft|impfpass|zahnarztheft|check-?ups?|\bu[- ]?checks?\b|\bu\d{1,2}a?\b|booklets?|u-?heft|kinderpass|vaccination pass|impfausweis|liste der untersuchungen|untersuchungen\b",
              "reminders": r"reminder|erinnerung|notifications?\b|\bmitteilungen|benachrichtig", "medicines": r"medicine|medikament",
              "contracts": r"vertr[aä]g|contract|kündig|abo\b|abonnement|subscription|versicherung|insurance|garantie|warrant|personalausweis|reisepass|passport"}
# French, Spanish and Arabic words for the same topics (Hadi, 13 Dec 2026), so a how-to question in those languages
# reaches the written guide as reliably as English and German do. Added to the same alternation, never a second path.
HELP_EXTRA = {
    "waste": r"poubelle|déchets?|ordures|collecte|basura|residuos|contenedor|recogida|نفايات|قمامة|حاوي(?:ة|ات)|سلة المهملات",
    "calendar": r"calendrier|agenda|rendez-vous|tâche|calendario|\bcitas?\b|tareas?\b|التقويم|موعد|مواعيد|مهمة|مهام",
    "shopping": r"courses|liste de courses|lista de la compra|\bcompras?\b|التسوق|قائمة التسوق",
    "stock": r"garde-manger|despensa|existencias|المخزون|مخزن",
    "receipts": r"ticket de caisse|reçu|facture|recibo|factura|إيصال|ايصال|فاتورة|فواتير",
    "kids": r"\benfants?\b|bilan de santé|dentiste|\bniños?\b|pediatra|revisión médica|طفل|أطفال|لقاح|طبيب الأسنان",
    "routines": r"routine|rutina|روتين|عادة",
    "contracts": r"contrats?|assurance|abonnement|garantie|contratos?|seguro|suscripci|garantía|عقد|عقود|تأمين|اشتراك|ضمان",
    "statistics": r"statistiques|estadística|إحصائ",
    "settings": r"paramètres|réglages|ajustes|configuración|الإعدادات|إعدادات|الملف الشخصي",
    "backup": r"sauvegarde|copia de seguridad|نسخ احتياطي|نسخة احتياطية",
    "names": r"noms des produits|nombres de productos|traduc|أسماء المنتجات|ترجمة",
    "imports": r"importer|importar|استيراد",
    "market": r"comparaison des prix|comparar precios|مقارنة الأسعار",
    "reminders": r"rappel|recordatorio|notificaci|تذكير|إشعار",
    "medicines": r"médicaments?|medicamentos?|دواء|أدوية",
    "setup": r"installer|installation|instalar|تثبيت|(?:nouveau|autre) (?:téléphone|appareil)|nouveau foyer|(?:nuevo|otro) (?:teléfono|móvil|dispositivo)|hogar nuevo|هاتف (?:آخر|جديد)|جهاز (?:آخر|جديد)|بيت جديد",
}
for _topic, _words in HELP_EXTRA.items():
    HELP_WORDS[_topic] += "|" + _words

# Scanning a booklet (Kinderheft, Kinderpass, Impfpass): whether it's needed, what happens to the listed vaccinations,
# and leaving the page while it reads. Always the Children guide, never the receipts one ("scan") or the model's guess.
BOOKLET = re.compile(r"impfpass|vaccination pass|vaccine pass|impfausweis|kinderheft|u-?heft|kinderpass|zahnarztheft|booklets?|\bheft(?:seite)?s?\b|impfung|vaccin", re.I)
# Getting back a line removed from a child's list: answered from the Children guide.
NOT_PLANNED = re.compile(r"not (?:planned|needed|wanted)|out of (?:the )?plan|\bskip|nicht (?:geplant|nötig|gewollt)|nicht mehr planen|"
                         r"aus dem plan|auslassen|überspringen|weglassen", re.I)
VACCINE = re.compile(r"vaccin|\bimpf|\bshots?\b|\bdoses?\b|\bdosis", re.I)
FOR_GOOD = re.compile(r"(?:for good|permanently|completely|endgültig|komplett|ganz).*(?:delet|remov|lösch|entfern)|"
                      r"(?:delet|remov|lösch|entfern).*(?:for good|permanently|completely|endgültig|komplett)", re.I)
REMOVED_LINES = re.compile(r"removed lines?|entfernten? zeilen?|own activit|eigene[nr]? (?:aktivität|termin)", re.I)
BRING_BACK = re.compile(r"(?:removed|deleted|gelöscht|entfernt).*(?:\bback\b|zurück|restore|wiederherstell)|(?:bring|get).*\bback\b.*(?:removed|deleted)", re.I)
# Routine features named by their own words, which the general help words would send elsewhere ("a person's" → settings).
LITTLE_WINS = re.compile(r"little wins|kleinen? erfolge|everyday activit|alltagsaktivit|yusri'?s routine|yusris routine|star rate|stars per tick|sterne pro haken|"
                         r"routine\w*\b.*\b(?:picture|png|icon|image|bild|symbol)|(?:picture|png|icon|image|bild|symbol)\w*\b.*\broutine", re.I)
BOOKLET_SCAN = re.compile(r"scan|\bread|\blies|lesen|gelesen|photo|foto", re.I)
# A question about bin days is answered from the saved collections, never from the model's own knowledge. Only a
# how-to question about reading the calendar stays help.
WASTE_WORDS = re.compile(HELP_WORDS["waste"], re.I)
# Asking for dates, not for an explanation: "wann kommt die Biotonne?", not "was ist der Unterschied zwischen ...".
WASTE_WHEN = re.compile(r"\b(?:wann|when|welche\w*|which|nächst\w*|naechst\w*|next|morgen|tomorrow|heute|today|übermorgen|"
                        r"woche|week|kommt|kommen|abgeholt|abholung|geleert|collected|collection|rausstellen|put out|wer|who)\b", re.I)
KIDS_WHEN = re.compile(r"\b(?:wann|when|welche\w*|which|nächst\w*|naechst\w*|next|fällig\w*|due|buchen|book|erledigt|done|gemacht|"
                       r"steht|stehen|ansteh\w*|termin\w*|missed|verpasst|zuletzt|last)\b", re.I)
KIDS_WORDS = re.compile(r"\bu-?\s?\d|\bu-?untersuchung|vorsorge|check-?ups?|impf|vaccin|zahnarzt|dentist|\bj1\b|\bj2\b|kinderarzt|paediatric|pediatric", re.I)
KIDS_KINDS = {"vaccine": re.compile(r"impf|vaccin", re.I), "dental": re.compile(r"zahn|dent", re.I),
              "u": re.compile(r"\bu-?\s?\d|u-?untersuchung|vorsorge|check-?ups?|\bj[12]\b|kinderarzt|paediatric|pediatric", re.I)}
# "Which features do you have?" is answered with every feature, from the written help, never by the model.
FEATURES = re.compile(r"\bfeatures?\b|funktion(?:en)?\b|fähigkeit|faehigkeit|capabilit|was kann (?:die app|yusri|man (?:hier|damit|mit der app))|"
                      r"what can (?:the app|yusri|i do (?:here|with))|was (?:alles )?kannst du|what (?:all )?can you do|was bietest du|what do you offer", re.I)
FEATURE_TOPICS = ["photos", "receipts", "stock", "shopping", "calendar", "imports", "routines", "kids", "waste", "contracts", "names", "reminders", "medicines", "statistics", "market", "ask", "settings", "backup", "online", "extras", "inside", "ai"]
ROUTINE_WORDS = re.compile(r"routine|gewohnheit|habit", re.I)
# Routines set for all seven days (Hadi, 4 Dec 2026: every one, not only the Everyday activities), asked about, not how to set one
EVERY_DAY = re.compile(r"\b(?:every ?day|each day|all[- ]?days?|daily|täglich\w*|jeden tag|alle tage|an allen tagen|alltag\w*)\b", re.I)
EVERY_DAY_WHAT = re.compile(r"routine|activit|habit|gewohnheit|aktivit", re.I)
# A question about the family's contracts, papers or warranties is answered from what they saved, by code: never the
# AI's idea of cancellation rules (the house rules). How-to questions about the page stay help.
CONTRACT_WORDS = re.compile(r"vertr[aä]g|\bcontracts?\b|\babos?\b|abonnement|subscriptions?|versicherung|insurance|kündig|garantie|warrant(?:y|ies)|"
                            r"personalausweis|reisepass|passport|führerschein|driving licen[cs]e|aufenthaltstitel|residence permit|\btüv\b", re.I)
# Where the family could buy cheaper (Price check): the saving a year and the products, from code, never the AI's guess.
PRICE_WORDS = re.compile(r"\b(?:cheaper|cheapest|günstiger\w*|billiger\w*|preisvergleich\w*)\b|am (?:günstigsten|billigsten)|price check|"
                         r"could (?:we|i) save|(?:können|könnten) (?:wir|ich) \w* ?sparen|wo .*\b(?:günstig|billig)", re.I)
CODE_ACTIONS = ("photo_query", "contract_query", "storage_query", "devices_query", "country_query", "pricecheck_query", "next_up_query", "daily_routines_query", "yusri_query")  # answered by code only, never offered to the model to pick
# Where Yusri keeps its data and how much room it takes (#8): a question naming Yusri's data and asking size or place.
# On how many devices you're signed in (#12): a count, so code answers; "how do I sign out" stays the guide.
# The home's country, the language receipts are read in and the currency: a setting, so code says it. "How do I change
# it?" stays the guide.
COUNTRY_ABOUT = re.compile(r"\b(?:country|land|landes)\b|currency|währung|(?:receipts?|kassenbons?|bons?)\b.*\b(?:language|sprache)|"
                           r"(?:language|sprache)\b.*\b(?:receipts?|kassenbons?|bons?)\b", re.I)
COUNTRY_HOWTO = re.compile(r"\bhow (?:do|can|could) (?:i|we)\b|\bwie (?:kann|können|ändere|stelle)\b|\bchange\b|\bändern\b|\bumstellen\b", re.I)
DEVICES_ABOUT = re.compile(r"\b(?:devices?|geräte\w*|handys?|phones?|browsers?)\b", re.I)
DEVICES_ASK = re.compile(r"\b(?:how many|wie viele\w*|which|welche\w*|where|wo|am i|bin ich)\b.*\b(?:signed|logged|angemeldet|eingeloggt)", re.I)
STORAGE_ABOUT = re.compile(r"\b(?:yusri|daten|data|database|datenbank|backups?|sicherung\w*|datei\w*|files?)\b", re.I)
STORAGE_ASK = re.compile(r"(?<!arbeits)speicher(?!n\b)|storage|\bdisk\b|festplatte|\bplatz\b|\bspace\b|how (?:big|large)|wie (?:groß|gross)|"
                         r"\bsize\b|größe|groesse|\b[gm]b\b|\bwhere (?:is|are)\b|\bwo (?:ist|sind|liegt|liegen|finde)\b|\bpath\b|\bpfad|"
                         r"\bfolder\b|\bordner\b|how many backups|wie viele (?:backups|sicherungen)|(?:kept|behalten|aufbewahrt)", re.I)
PLAN_WORDS = re.compile(r"aufgabe|\btasks?\b|termin|appointment|kalender|calendar|to-?do", re.I)
# What a day or week answer shows. Asking for appointments gives appointments, "only tasks" gives tasks, "other than
# routines" leaves routines out (Hadi, 13 Dec 2026: every answer carried all the routines). No kind named: everything.
KIND_WORDS = {"tasks": re.compile(r"aufgabe\w*|\btasks?\b|to-?dos?|erledigungen", re.I),
              "events": re.compile(r"termin\w*|appointments?|\bevents?\b|meetings?|veranstaltung\w*", re.I),
              "routines": re.compile(r"routine\w*|gewohnheit\w*|\bhabits?\b", re.I),
              "bins": re.compile(r"müll\w*|\bbins?\b|tonnen?\b|abfuhr|rubbish|garbage|trash", re.I)}
LEAVE_OUT = re.compile(r"\b(?:other than|apart from|aside from|besides|except(?: for)?|excluding|exclude|without|not including|not counting|"
                       r"leaving out|leave out|ohne|außer|ausser|abgesehen von|ausgenommen)\b", re.I)
NOT_KIND = {k: re.compile(r"\b(?:no|not|keine?n?|nicht)\s+(?:(?:the|any|my|die|den|meine?n?)\s+)?(?:" + p.pattern + ")", re.I) for k, p in KIND_WORDS.items()}
def wanted_kinds(text: str) -> set[str]:
    """Which of tasks, events, routines and bins a question about a day or week is after. Routines together with tasks
    or appointments stay the whole plan ("routines and tasks today")."""
    cut = LEAVE_OUT.search(text)
    before, after = (text[:cut.start()], text[cut.end():]) if cut else (text, "")
    left_out = {k for k, w in KIND_WORDS.items() if w.search(after) or NOT_KIND[k].search(text)}
    named = {k for k, w in KIND_WORDS.items() if w.search(before)} - left_out
    if len(named) > 1 and "routines" in named:
        named = set()  # routines and something else together: the whole plan
    return (named or set(KIND_WORDS) - left_out) or set(KIND_WORDS)
# Questions the model sent to the wrong place in the family's own tests (2026-11-25); code knows them by their words.
MISSED = re.compile(r"\bmiss(?:ed)?\b|verpasst|vergessen|\bforg[oe]t|overdue|überfällig|ueberfaellig|liegen ?geblieben|nicht erledigt|not (?:yet )?done|left undone", re.I)
STORE_RANK = re.compile(r"\b(?:which|what|welche\w*)\s+(?:super)?(?:markets?|shops?|stores?|märkte|markt|läden|laden|geschäft\w*)\b|\bwhere do (?:i|we) (?:buy|shop)\b|\bwo kauf\w* (?:ich|wir)\b", re.I)
LAST_SHOP = re.compile(r"\blast (?:shopping|shop|purchase|receipt|trip)\b|\bwhen did (?:i|we) (?:last )?(?:do (?:the |my |our )?(?:last )?shopping|shop\b|go shopping)|"
                       r"\bzuletzt eingekauft|\bletzte[nrs]? (?:einkauf|kassenbon)|\bwann (?:war|habe|hab|haben) (?:ich|wir) (?:zuletzt|das letzte mal) (?:einkaufen|eingekauft)", re.I)
KIDS_PEOPLE = re.compile(r"\b(?:kids?|children|child|kinder|kindern|kind)\b", re.I)
PRIORITY = re.compile(r"\bmost important|\bwichtigst|\bpriorit|\bwhat (?:should|must) (?:i|we) do (?:now|first|today|next)\b|\bwas (?:soll|sollte|muss) (?:ich|wir) (?:jetzt|zuerst|heute|als nächstes)", re.I)
ABOUT_ANSWERS = re.compile(r"\b(?:yusri|your|deine)'?s? (?:answers?|antworten)\b|\bhow (?:does|do) (?:yusri|you) (?:answer|work|know)\b|\bwie (?:antwortet|funktioniert) (?:yusri|du)\b|"
                           r"\bwoher wei(?:ß|ss)t du\b|\bhow do you know\b|\b(?:llm|language model|sprachmodell|ki|ai)\b.*\b(?:internet|sinn|wozu|what is the use|nutzen)\b|"
                           r"\b(?:what is the use|wozu|was bringt) (?:of )?(?:an? |eine? )?(?:llm|ai|ki)\b", re.I)
TWO_PRODUCTS = re.compile(r"\b(?:two|2|zwei|several|mehrere) (?:different )?(?:products|produkte)\b|\bproduk\w* doppelt|\bdoppelt\w* produkt|\b(?:twice|duplicate\w*)\b.*\b(?:stock|list|product)", re.I)
QUERYISH = ("chat", "advise", "app_help", "calendar_query", "task_query", "pantry_query", "shopping_query", "report", "routine_query",
            "kids_query", "waste_query", "medicine_query", "out_of_scope")
APP_WORDS = re.compile(r"\bapp\b|yusri|\bllm\b|sprachmodell|language model|\bbutton|\btaste|\btab\b|was kannst du|what can you do|" + "|".join(HELP_WORDS.values()), re.I)
DIGITS = re.compile(r"\d+(?:[.,]\d+)?")
_SIGN = (r"(?:€|\$|£|¥|₺|(?:eur|usd|gbp|chf|cad|aud|sek|nok|dkk|pln|czk|try|aed|sar|egp|mad|tnd|kwd|qar|bhd|omr|jod|jpy|euros?|cents?|ct|dollars?|pounds?|pfund|francs?|franken|lira|zł|kč|kr|"
         r"dirhams?|riyals?|dinars?|libras?|dólar(?:es)?|céntimos?|centimes?)(?!\w)|يورو|سنت|دولار|درهم|ريال|دينار|جنيه|ليرة)")
_NUMBER = r"\d{1,3}(?:[.,\u00a0\u202f ]\d{3})+(?:[.,]\d{1,2})?(?!\d)|\d+(?:[.,]\d+)?"
MONEY = re.compile(rf"(?P<a>{_NUMBER})[\s\u2066-\u2069]*{_SIGN}|{_SIGN}[\s\u2066-\u2069]*(?P<b>{_NUMBER})", re.I)


def _worth(number: str) -> float:
    """29,90 and 29.9 are the same amount, and 1.234,50 is 1234.5."""
    whole, cents = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", re.sub(r"\s", "", number)).groups()
    return float(f"{re.sub(r'[.,]', '', whole) or 0}.{cents or 0}")


def invented_money(text: str, given: str) -> bool:
    """Whether the AI's words name an amount of money that is in nothing it was given. Such an answer is not shown: for a contract that is not
    saved a model made up a price (1 January 2027)."""
    western = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
    given = given.translate(western)
    known = {_worth(n) for n in [*re.findall(_NUMBER, given), *DIGITS.findall(given)]}
    return any(_worth(m["a"] or m["b"]) not in known for m in MONEY.finditer(text.translate(western)))

# Asking how something is done or why, not how many or how old: "wie viele Kinder haben wir?" stays a question about data.
HOW_WHY = re.compile(r"\b(?:how (?:do|does|can|to|should)|why|where (?:do|can|is|are)|what does|warum|wieso|weshalb|"
                     r"wie \w+ (?:ich|man|du)|wie (?:geht|funktioniert)|wo (?:finde|ist|sind|steht|kann)|was macht)\b", re.I)
# A greeting alone ("Hi!", "Hallo Yusri", "Guten Morgen") gets Yusri's own fixed answer, never the AI's: a small model
# made up odd roles for itself ("I'm your housewife"), and children ask too.
GREETING = re.compile(r"(?:hi+|hey+|hallo+|hello+|huhu|moin|servus|gr(?:ü|ue)(?:ß|ss) ?(?:dich|gott)|guten (?:morgen|tag|abend)|good (?:morning|afternoon|evening)|na|yo)"
                      r"(?: (?:du|yusri|there|zusammen|ihr))?[\s!.?,:)😀-🙏👋]*", re.I)
# "Which model are you?", "Wo läuft die KI?": the model and the computer it runs on, from the settings, never the AI's guess.
WHICH_MODEL = re.compile(r"\b(?:which|what) (?:ai |llm |language )?model\b|\bmodel are you\b|\bwhich (?:ai|llm)\b|\bwhat (?:ai|llm) (?:are you|is (?:this|running|used))|"
                         r"\bwelche[smn]? (?:ki-?)?modell\b|\bwelche ki\b|\bwas für (?:eine )?ki\b|\bwhere (?:does|do) (?:the ai|you|yusri'?s? ai) run|"
                         r"\bwo läuft (?:die ki|das modell|deine ki|yusris ki)|\b(?:what are you|are you) running on\b|\bwhich computer (?:answers|runs)", re.I)
DOSE = re.compile(r"\b(?:dose|dosage|dosis|dosierung)\b|\bhow (?:much|many)\b.*\b(?:give|take)\b|\bwie viel\w*\b.*\b(?:geben|nehmen|einnehmen)\b", re.I)
EXPIRY_WORDS = re.compile(r"best before|good until|good till|expir|going off|haltbar|läuft|mhd", re.I)
MANY = re.compile(r",|&|\+|\b(?:and|und|plus|sowie)\b", re.I)
SEVERAL = ("pantry_add", "pantry_use", "medicine_add", "medicine_dispose", "shopping_add", "pantry_query")
MOST_ITEMS = 8
ME = re.compile(r"\b(?:i|me|my|ich|mich|mir|mein\w*)\b", re.I)
CATEGORY_WORDS = {"food": r"food|groceries|lebensmittel", "drinks": r"drinks|getränke", "household": r"household|haushalt",
                  "medicine": r"medicines?|medikamente?n?", "hygiene": r"hygiene"}
WHAT_TO_TAKE = re.compile(r"what (?:should|can|do) (?:i|we) (?:take|give)|was (?:soll|kann|sollte) (?:ich|man) (?:nehmen|geben)|que (?:prendre|puis-je prendre|dois-je prendre)|quoi prendre|qué (?:tomo|puedo tomar|debo tomar|le doy)|ماذا (?:آخذ|اخذ|أتناول|اتناول|أعطي)", re.I)


def _also(pattern, words):
    """The same pattern with more alternatives: French, Spanish and Arabic words beside English and German."""
    return re.compile(pattern.pattern + "|" + words, pattern.flags)


# The added words, by pattern, kept as data so they can be listed for a native-speaker review (a table is generated from this).
LOCAL_WORDS = {
    "HOW_WHY": r"\b(?:comment|pourquoi|cómo|por qué)\b|كيف|لماذا",
    "GREETING": r"bonjour|bonsoir|salut|coucou|hola|buenos días|buenas tardes|buenas noches|buenas|مرحبا|مرحباً|أهلا|أهلاً|السلام عليكم|صباح الخير|مساء الخير",
    "MEDICAL": r"médic|médicament|douleur|fièvre|malade|symptôme|antibiot|dolor|fiebre|enfermo|síntoma|medicamento|enceinte|embarazada|pilules?\b|comprimés?\b|p[ií]ldoras?\b|\bpastillas?\b|surdos|sobredosis|empoisonn|intoxi|envenenad|تسمم|ألم|حمى|حرار[ةت]|مرض|دواء|أعراض|جرعة|حامل|مضاد حيوي",
    "WASTE_WHEN": r"\b(?:quand|cuándo|cuando|prochain\w*|próxim\w*|demain|mañana|aujourd['’]hui|hoy)\b|متى|القادم|غدا|غداً|اليوم",
    "KIDS_WHEN": r"\b(?:quand|cuándo|cuando|prochain\w*|próxim\w*|dernier|último)\b|متى|القادم",
    "KIDS_WORDS": r"\bvaccin\w*|dentiste|pédiatre|\bbilan de santé|vacuna|dentista|pediatra|لقاح|لقاحات|طبيب الأسنان|طبيب الأطفال|فحص طبي",
    "CONTRACT_WORDS": r"\bcontrats?\b|assurance|abonnements?|garantie|\bcontratos?\b|\bseguros?\b|suscripci\w*|garantía|عقد|عقود|تأمين|اشتراك|اشتراكات|ضمان",
    "PRICE_WORDS": r"moins cher|meilleur prix|comparaison des prix|más barat\w*|menos caro|comparar precios|أرخص|مقارنة الأسعار|توفير",
    "COUNTRY_ABOUT": r"\b(?:pays|país)\b|devise|moneda|العملة|\bالبلد\b",
}
HOW_WHY = _also(HOW_WHY, LOCAL_WORDS["HOW_WHY"])
GREETING = re.compile(GREETING.pattern.replace("(?:hi+|", "(?:hi+|" + LOCAL_WORDS["GREETING"] + "|", 1), GREETING.flags)
MEDICAL = _also(MEDICAL, LOCAL_WORDS["MEDICAL"])
# A tablet is also a computer and the heat also the weather (HELP-1). Medical is the normal case: a sentence is let through only when
# the whole of it is one of these fixed questions about a device or the weather outside. One word more - a name, a number, somebody
# who swallowed it - and it stays medical, so nothing depends on a list of dangerous words being complete. Too careful an answer to
# a question about a device costs a moment; the other way round can hurt a child. Written as yusri_questions.plain makes them.
_EN = r"(?:on|from) (?:a|the|my|our|your|another|an old|an android)(?: new| second| other)? tablet"
_DE = r"(?:auf|mit) (?:einem|dem|meinem|unserem|deinem)(?: neuen| zweiten| anderen| weiteren| alten)? tablet"
_FR = r"sur (?:une|la|ma|ta|votre|notre)(?: autre| nouvelle| deuxieme| vieille)? tablette"
_ES = r"(?:en|desde) (?:una|la|mi|tu|nuestra|otra|un|el|otro)(?: nueva| segunda| nuevo| segundo)? (?:tableta|tablet)"
_AR_HEAT = r"(?:درجة )?(?:ال)?حرارة"
_AR_OUT = r"(?:(?:ال)?طقس|(?:ال)?جو|(?:الجو )?في الخارج)"
_AR_DAY = r"(?: (?:اليوم|غدا|الان|الليلة))?"
HARMLESS = re.compile("|".join((
    rf"(?:can|could|may) (?:i|we|you) (?:also )?(?:use|open|install|run|see|set up) (?:yusri|the app|this app) (?:also )?{_EN}(?: too| as well)?",
    rf"how (?:do|can|could) (?:i|we) (?:use|open|install|run|see|set up|get|sign in to|log in to) (?:yusri|the app|this app) {_EN}",
    rf"(?:does|will|can) (?:yusri|the app|this app) (?:also )?(?:work|run|open) {_EN}(?: too| as well)?",
    rf"how (?:do|can|could) (?:i|we) sign in {_EN}|(?:yusri|the app) {_EN}",
    r"how (?:do|can|could) (?:i|we) (?:add|connect|set up|link) (?:a|the|my|our|another)(?: new| second| other)? tablet(?: (?:to|with|in) (?:yusri|the app|the server|our server|the wi fi|our wi fi))?",
    rf"(?:kann|konnen|darf|kannst) (?:ich|wir|man|du) (?:yusri|die app) (?:auch )?{_DE} (?:auch )?(?:nutzen|benutzen|verwenden|offnen|installieren|einrichten|sehen)",
    rf"wie (?:kann|konnen) (?:ich|wir|man) (?:yusri|die app) {_DE} (?:nutzen|benutzen|verwenden|offnen|installieren|einrichten)",
    rf"wie (?:nutze|benutze|verwende|offne|installiere|bekomme) ich (?:yusri|die app) {_DE}",
    rf"(?:yusri|die app) {_DE} (?:nutzen|benutzen|verwenden|offnen|installieren|einrichten)",
    rf"(?:use|open|install|set up) (?:yusri|the app) {_EN}|(?:utiliser|ouvrir|installer) (?:yusri|l app|l application) {_FR}|(?:usar|abrir|instalar) (?:yusri|la app|la aplicacion) {_ES}",
    rf"(?:lauft|geht|funktioniert) (?:yusri|die app) (?:auch )?{_DE}|yusri {_DE}",
    r"wie verbinde ich (?:das|ein|mein|unser)(?: neues| zweites| anderes| weiteres)? tablet(?: mit (?:yusri|der app|dem server|unserem server|dem wlan))?",
    r"wie (?:fuge|melde|richte) ich (?:das|ein|mein|unser)(?: neues| zweites| anderes| weiteres)? tablet (?:hinzu|an|ein|in yusri hinzu|in der app hinzu)",
    r"wie kann ich (?:das|ein|mein|unser)(?: neues| zweites| anderes| weiteres)? tablet (?:mit (?:yusri|der app|dem server|dem wlan) )?(?:verbinden|hinzufugen|einrichten|anmelden)",
    rf"(?:est ce que )?(?:puis je|peut on|pouvons nous|je peux|on peut|comment|comment puis je) (?:aussi )?(?:utiliser|ouvrir|installer|voir) (?:yusri|l app|l appli|l application) (?:aussi )?{_FR}",
    rf"(?:est ce que )?(?:yusri|l app|l appli|l application) (?:fonctionne|marche)(?: t (?:il|elle))?(?: aussi)? {_FR}|yusri {_FR}",
    r"comment (?:puis je )?(?:ajouter|connecter|configurer) (?:une|la|ma|notre)(?: autre| nouvelle| deuxieme)? tablette(?: (?:a|avec|dans|au) (?:yusri|l app|l application|serveur|notre serveur|le serveur))?",
    rf"(?:puedo|podemos|se puede|como puedo|como) (?:usar|utilizar|abrir|instalar|ver) (?:yusri|la app|la aplicacion) (?:tambien )?{_ES}",
    rf"(?:como (?:uso|abro|instalo) (?:yusri|la app|la aplicacion)|funciona (?:yusri|la app|la aplicacion)|(?:yusri|la app|la aplicacion) funciona|yusri)(?: tambien)? {_ES}",
    r"como (?:puedo )?(?:anado|agrego|conecto|configuro|anadir|agregar|conectar|configurar) (?:una|la|mi|nuestra|otra|un|el|otro)(?: nueva| segunda| nuevo| segundo)? (?:tableta|tablet)(?: (?:a|con|en|al) (?:yusri|la app|la aplicacion|servidor|el servidor|nuestro servidor))?",
    rf"(?:هل )?(?:كم|ما|ما هي|كيف)?(?: ?(?:هي|تكون|ستكون))? ?{_AR_HEAT}{_AR_DAY} {_AR_OUT}{_AR_DAY}",
    rf"(?:كيف|ما)(?: هو| هي)?(?: حالة)? (?:الطقس|الجو){_AR_DAY} و(?:كم |ما )?{_AR_HEAT}{_AR_DAY}",
)))


def medical(text: str) -> bool:
    """Whether a sentence is about illness or medicine. Decided by code before any free answer is written; when in doubt, yes."""
    if treatment.asked(text):
        return True
    if not MEDICAL.search(text):
        return False
    return not HARMLESS.fullmatch(" ".join(re.findall(r"\w+", yusri_questions.plain(text))))


# The feature "medicines" is asked about too ("how do I add a medicine?"); everything else medical is about somebody's health.
MEDICINE_NAMES = re.compile(r"\bmedicines?\b|\bmedikamente?n?\b|\bmédicaments?\b|\bmedicamentos?\b|أدوية|دواء", re.I)


def about_health(text: str) -> bool:
    return medical(MEDICINE_NAMES.sub(" ", text))


WASTE_WHEN = _also(WASTE_WHEN, LOCAL_WORDS["WASTE_WHEN"])
KIDS_WHEN = _also(KIDS_WHEN, LOCAL_WORDS["KIDS_WHEN"])
KIDS_WORDS = _also(KIDS_WORDS, LOCAL_WORDS["KIDS_WORDS"])
CONTRACT_WORDS = _also(CONTRACT_WORDS, LOCAL_WORDS["CONTRACT_WORDS"])
PRICE_WORDS = _also(PRICE_WORDS, LOCAL_WORDS["PRICE_WORDS"])
COUNTRY_ABOUT = _also(COUNTRY_ABOUT, LOCAL_WORDS["COUNTRY_ABOUT"])

# German alone says how to address somebody: while that stood in the prompt for every language, a small model sometimes answered English in German.
LANG_WORD = {"en": "English", "de": "German (say du, dir and dein, never Sie, Ihnen or Ihr)", "fr": "French", "es": "Spanish", "ar": "Arabic"}  # the language a prompt asks the model to answer in
TEXT = {
    "en": {
        "bare_reply": "Gladly! What would you like? Ask a whole question, for example: what's on this week? Or: what do we need to buy?", "hello": "Hi! I'm Yusri, your family's home helper. Ask me, for example: what expires this week? Or: what's on today?", "hello_named": "Hi {name}! I'm Yusri, your family's home helper. Ask me, for example: what expires this week? Or: what's on today?",
        "out": "I can't help with medical questions or with that request.", "chat_note": "From the AI, using your data and its own knowledge, with no internet. It can be wrong.", "advice_note": "Ideas from the AI, based on your data. Please check them.", "advice_unsure": "I can't answer that reliably from your data. Try asking about something more specific.",
        "add_stock": "Add to stock", "used": "Mark as used", "thrown": "Mark as thrown away", "add_shopping": "Add to the shopping list",
        "add_task": "Add a task", "add_event": "Add to the calendar", "set_note": "Save a note",
        "check": "Check this, then confirm.", "check_each": "Check each one, then confirm it.", "which": "Which one do you mean?", "which_product": "Which product do you mean?",
        "not_found": "I can't find {name} in stock.", "left": "{q} in stock", "no_prices": "No receipts show a price for {name} yet.",
        "expiring": "Expiring by {d}:", "expiring_none": "Nothing expires by {d}.", "expired": "Expired:", "expired_none": "Nothing has expired.",
        "low": "Running low:", "low_none": "Nothing is running low.", "has": "You have {q} {name}.", "stock": "In stock:", "stock_none": "The stock is empty.",
        "list": "On the list:", "list_none": "The shopping list is empty.", "list_at": "At {m}:", "list_at_none": "Nothing on the list for {m}.", "suggest": "Likely needed:",
        "next": "Next shopping day: {d} (in {n} days).", "next_one": "Next shopping day: {d} (tomorrow).", "runs_out": "Runs out around {d}",
        "country": "Your home's country is {n}: receipts are read in {l}, and money is in {s}. An admin changes it under More, Settings, Country and currency.",
        "country_other": "Your home is set to another country: receipts are read as printed, and money is in {s}. An admin changes it under More, Settings, Country and currency.",
        "photos_count": "{count} photos in {albums} albums; {featured} featured.", "no_timed": "There are no upcoming timed appointments.",
        "next_event": "Next up: {title} on {day} at {time} for {owners}.",
        "lang_de": "German", "lang_en": "English", "lang_fr": "French", "lang_es": "Spanish", "lang_ar": "Arabic",
        "devices_none": "This device isn't signed in as anyone. Tap your name at the top to choose who you are.", "devices_here": "You're signed in only on this device.", "devices_one": "You're signed in on this device and 1 other. To end it, open More, Settings, My profile, Your devices, Sign out on other devices.", "devices_many": "You're signed in on this device and {n} others. To end them, open More, Settings, My profile, Your devices, Sign out on other devices.", "storage_head": "Yusri uses {total} on this computer. {free} of {disk} are still free on its disk.", "storage_head_only": "Yusri uses {total} on this computer.", "storage_admin": "Only an admin sees how much room Yusri takes, under More, Settings, Data and backup.", "storage_folder": "Data folder", "storage_p_database": "Your data (database)", "storage_p_market": "Market data, inside the database", "storage_p_backups": "Backups: {n}, the last {k} are kept", "storage_p_before_update": "Copies before updates: {n}", "storage_p_import": "Files you brought", "storage_p_exports": "Exports", "storage_p_training": "Training data", "training_is_off": "Training data is off: Yusri collects nothing for fine-tuning and keeps no receipt photos. An admin can switch it on under More, Settings, Data and backup, Training data.", "training_is_on": "Training data is on: {q} checked questions of about {w}, {r} receipt photos kept ({s}). It stays on this computer, never in backups or exports.", "storage_p_other": "Other files", "storage_p_app": "The app itself", "storage_copy": "Second copy of the backups", "con_head": "Your contracts cost {m} a month, {y} a year. From your own entries, no advice:", "con_none": "No contracts saved yet. Add them under More, Contracts.", "con_child": "Contracts are only for grown-ups.", "pc_ask_head": "You could save about {n} € a year, if the prices still hold. Cheaper elsewhere:", "pc_ask_head_small": "Cheaper elsewhere, by a little:", "pc_ask_year": "about {n} € a year", "pc_ask_none": "You already buy what the market data knows cheaply.", "pc_ask_maybe": "Nothing sure to compare yet, but {n} of your products may be in the price list under a slightly different name. Open Price check and answer: Is this the same item?", "pc_ask_euro": "Price check compares euro receipts only, and there are none here. Receipts in another currency can't be compared.", "pc_ask_empty": "Nothing to compare yet. Import a price list under More, Settings, Data and backup, Market data, and scan your receipts.", "con_by": "last day to cancel {d}", "con_missing": "last day unknown: add the term end and notice period", "con_cancelled": "cancelled, ends {d}", "con_cancelled_open": "cancelled, no end date saved", "con_expires": "expires {d}", "con_month": "a month", "con_quarter": "a quarter", "con_half": "every 6 months", "con_year": "a year", "child_never": "That's only for grown-ups. Ask a parent.", "ran_out": "Used up", "low_item": "Running low", "sure_until": "about {n} a week, 90% sure it lasts until {d}", "routine_none": "No routines yet. Add one under More, Routines.", "waste_none": "No collection dates saved yet. Read your waste company's calendar under More, Bins collection.", "waste_next": "Next collection: {d}, {b}.", "waste_next_bin": "{b} is next collected on {d}.", "waste_on": "Collected {first} to {last}:", "waste_on_one": "Collected on {first}:", "waste_on_none": "No collection of {b} from {first} to {last}.", "waste_on_none_one": "No collection of {b} on {first}.", "waste_any": "any bin", "waste_then": "Then:", "waste_next_each": "Next collections:", "model_is": "I'm Yusri. My AI model is {model}, running on {where}. It only reads photos and understands your words; code works out every answer from your data. You can change it under More, Settings, AI model.", "model_here": "this computer", "model_on_server": "the AI server at {a}", "missed": "Still open from {first} to {last}:", "missed_none": "Nothing missed from {first} to {last}.", "missed_older": "{n} older tasks are still open too.", "missed_older_one": "1 older task is still open too.", "missed_all": "Tasks past their day, still open:", "missed_all_none": "No task is past its day.", "stores_top": "You shop most at {store}: {n}, {period}.", "stores_none": "No receipts saved yet.", "receipts_n": "{n} receipts", "receipts_one": "1 receipt", "last_trip": "Your last shopping: {d} at {store}, {money}.", "before_that": "Before that:", "kids_span": "For the children, {first} to {last}:", "is_today": "today", "is_tomorrow": "tomorrow", "and": "and", "guide_more": "More from Yusri's help", "guide_note": "Worded by the AI from Yusri's guide. Show what the guide says", "features": "Here's everything Yusri can do. Ask how any of it works, such as: how does bin collection work?", "kids_not_listed": "{n} has no list on the Children page. Add one under More, Children.", "waste_who": "{n} puts the bins out.", "waste_who_many": "{n} put the bins out.", "waste_who_family": "The whole family puts the bins out: choose who under More, Bins collection, Settings.", "kids_none_saved": "No child's list yet. Add one under More, Children.", "kids_head": "From the Children page. Your doctor decides:", "kids_nothing": "Nothing due or coming", "kid_due": "Due now", "kid_book": "Time to book", "kid_later": "Next", "routine_word": "Routine", "routine_done": "done", "routine_open": "not done yet", "routine_part": "{a} of {b} done", "routine_days": "{n} days planned, {a} done", "bins_out": "Bin collection: {b}", "routine_head": "Your routines, {first} to {last}:", "routine_of": "{a} of {b} planned days done", "routine_of_times": "{a} of {b} planned times done", "routine_no_plan": "Nothing was planned", "routine_plus": "plus {n} extra", "routine_unknown": "I can't find a routine called {name}.", "daily_head": "Set for every day ({n}):", "daily_head_for": "Set for {name} every day ({n}):", "daily_none": "Nothing is set for every day. Choose All days on a routine under More, Routines.", "daily_none_for": "Nothing is set for {name} every day.", "hours": "h", "minutes": "min", "on_list": "Open the shopping list",
        "tasks": "Open tasks:", "tasks_none": "No open tasks.", "plan": "{first} to {last}:", "plan_one": "{first}:", "plan_none": "Nothing planned.",
        "overdue": "Overdue", "no_date": "No date yet", "open_calendar": "Open the calendar", "everyone": "Everyone",
        "spent": "{what}: {money} in {n} receipts.", "spent_one": "{what}: {money} on 1 receipt.", "spent_none": "{what}: nothing on any receipt.", "spending": "Spending",
        "at": "at {store}", "by_category": "Spending by category, {period}:", "price": "Prices paid for {name}:", "all_time": "all time",
        "open_stats": "Open statistics", "cat_food": "food", "cat_drinks": "drinks", "cat_household": "household", "cat_medicine": "medicines", "cat_hygiene": "hygiene",
    },
    "de": {
        "bare_reply": "Gern! Was möchtest du? Stell eine ganze Frage, zum Beispiel: Was steht diese Woche an? Oder: Was müssen wir kaufen?", "hello": "Hallo! Ich bin Yusri, der Haushaltshelfer eurer Familie. Frag mich zum Beispiel: Was läuft diese Woche ab? Oder: Was steht heute an?", "hello_named": "Hallo {name}! Ich bin Yusri, der Haushaltshelfer eurer Familie. Frag mich zum Beispiel: Was läuft diese Woche ab? Oder: Was steht heute an?",
        "out": "Bei medizinischen Fragen oder dieser Anfrage kann ich nicht helfen.", "chat_note": "Von der KI, aus euren Daten und ihrem Wissen, ohne Internet. Das kann falsch sein.", "advice_note": "Ideen von der KI, auf Basis deiner Daten. Bitte prüfe sie.", "advice_unsure": "Das kann ich aus deinen Daten nicht zuverlässig beantworten. Frag etwas Genaueres.",
        "add_stock": "Zum Vorrat hinzufügen", "used": "Als verbraucht markieren", "thrown": "Als weggeworfen markieren", "add_shopping": "Auf die Einkaufsliste",
        "add_task": "Aufgabe anlegen", "add_event": "In den Kalender eintragen", "set_note": "Notiz speichern",
        "check": "Bitte prüfen und dann bestätigen.", "check_each": "Bitte jedes einzeln prüfen und bestätigen.", "which": "Welches meinst du?", "which_product": "Welches Produkt meinst du?",
        "not_found": "{name} ist nicht im Vorrat.", "left": "{q} im Vorrat", "no_prices": "Für {name} gibt es noch keinen Preis von einem Kassenbon.",
        "expiring": "Läuft bis {d} ab:", "expiring_none": "Bis {d} läuft nichts ab.", "expired": "Abgelaufen:", "expired_none": "Nichts ist abgelaufen.",
        "low": "Wird knapp:", "low_none": "Nichts wird knapp.", "has": "Ihr habt {q} {name}.", "stock": "Im Vorrat:", "stock_none": "Der Vorrat ist leer.",
        "list": "Auf der Liste:", "list_none": "Die Einkaufsliste ist leer.", "list_at": "Bei {m}:", "list_at_none": "Für {m} steht nichts auf der Liste.", "suggest": "Wird wohl gebraucht:",
        "next": "Nächster Einkaufstag: {d} (in {n} Tagen).", "next_one": "Nächster Einkaufstag: {d} (morgen).", "runs_out": "Reicht bis etwa {d}",
        "country": "Das Land eures Haushalts ist {n}: Kassenbons werden auf {l} gelesen, und das Geld ist in {s}. Ein Admin ändert es unter Mehr, Einstellungen, Land und Währung.",
        "country_other": "Euer Haushalt ist auf ein anderes Land gestellt: Kassenbons werden so gelesen, wie sie gedruckt sind, und das Geld ist in {s}. Ein Admin ändert es unter Mehr, Einstellungen, Land und Währung.",
        "photos_count": "{count} Fotos in {albums} Alben; {featured} für die Anzeige aktiviert.", "no_timed": "Keine kommenden Termine mit Uhrzeit.",
        "next_event": "Als Nächstes: {title} am {day} um {time} für {owners}.",
        "lang_de": "Deutsch", "lang_en": "Englisch", "lang_fr": "Französisch", "lang_es": "Spanisch", "lang_ar": "Arabisch",
        "devices_none": "Dieses Gerät ist für niemanden angemeldet. Tippe oben auf deinen Namen und wähle, wer du bist.", "devices_here": "Du bist nur auf diesem Gerät angemeldet.", "devices_one": "Du bist auf diesem Gerät und 1 weiteren angemeldet. Zum Beenden: Mehr, Einstellungen, Mein Profil, Deine Geräte, Auf anderen Geräten abmelden.", "devices_many": "Du bist auf diesem Gerät und {n} weiteren angemeldet. Zum Beenden: Mehr, Einstellungen, Mein Profil, Deine Geräte, Auf anderen Geräten abmelden.", "storage_head": "Yusri belegt {total} auf diesem Computer. Auf seiner Festplatte sind noch {free} von {disk} frei.", "storage_head_only": "Yusri belegt {total} auf diesem Computer.", "storage_admin": "Wie viel Platz Yusri belegt, sieht nur ein Admin unter Mehr, Einstellungen, Daten und Backup.", "storage_folder": "Datenordner", "storage_p_database": "Eure Daten (Datenbank)", "storage_p_market": "Marktdaten, in der Datenbank", "storage_p_backups": "Backups: {n}, die letzten {k} bleiben", "storage_p_before_update": "Kopien vor Updates: {n}", "storage_p_import": "Mitgebrachte Dateien", "storage_p_exports": "Exporte", "storage_p_training": "Trainingsdaten", "training_is_off": "Trainingsdaten sind aus: Yusri sammelt nichts fürs Feintuning und behält keine Kassenbon-Fotos. Ein Admin kann es unter Mehr, Einstellungen, Daten und Backup, Trainingsdaten einschalten.", "training_is_on": "Trainingsdaten sind an: {q} geprüfte Fragen von etwa {w}, {r} Kassenbon-Fotos behalten ({s}). Alles bleibt auf diesem Computer, nie in Backups oder Exporten.", "storage_p_other": "Andere Dateien", "storage_p_app": "Die App selbst", "storage_copy": "Zweite Kopie der Backups", "con_head": "Eure Verträge kosten {m} im Monat, {y} im Jahr. Aus euren eigenen Einträgen, ohne Beratung:", "con_none": "Noch keine Verträge gesichert. Trag sie unter Mehr, Verträge ein.", "con_child": "Verträge sind nur für Erwachsene.", "pc_ask_head": "Du könntest im Jahr etwa {n} € sparen, wenn die Preise noch so gelten. Woanders günstiger:", "pc_ask_head_small": "Woanders etwas günstiger:", "pc_ask_year": "etwa {n} € im Jahr", "pc_ask_none": "Was die Marktdaten kennen, kaufst du schon günstig.", "pc_ask_maybe": "Noch nichts sicher zu vergleichen, aber {n} deiner Produkte stehen vielleicht unter einem etwas anderen Namen in der Preisliste. Öffne den Preisvergleich und antworte: Ist das derselbe Artikel?", "pc_ask_euro": "Der Preisvergleich vergleicht nur Kassenbons in Euro, und hier gibt es keine. Bons in einer anderen Währung lassen sich nicht vergleichen.", "pc_ask_empty": "Noch nichts zu vergleichen. Importiere eine Preisliste unter Mehr, Einstellungen, Daten und Backup, Marktdaten, und scanne deine Kassenbons.", "con_by": "letzter Tag zum Kündigen {d}", "con_missing": "letzter Tag unbekannt: trag Laufzeitende und Frist ein", "con_cancelled": "gekündigt, endet {d}", "con_cancelled_open": "gekündigt, kein Ende eingetragen", "con_expires": "läuft ab {d}", "con_month": "im Monat", "con_quarter": "im Quartal", "con_half": "im Halbjahr", "con_year": "im Jahr", "child_never": "Das ist nur für Erwachsene. Frag deine Eltern.", "ran_out": "Aufgebraucht", "low_item": "Wird knapp", "sure_until": "etwa {n} pro Woche, zu 90 % sicher bis {d}", "routine_none": "Noch keine Routinen. Füge eine unter Mehr, Routinen hinzu.", "waste_none": "Noch keine Abholtermine gespeichert. Lies den Kalender eurer Entsorgungsfirma unter Mehr, Müllabfuhr ein.", "waste_next": "Nächste Abholung: {d}, {b}.", "waste_next_bin": "{b} wird als Nächstes am {d} abgeholt.", "waste_on": "Abholung {first} bis {last}:", "waste_on_one": "Abholung am {first}:", "waste_on_none": "Keine Abholung von {b} vom {first} bis {last}.", "waste_on_none_one": "Keine Abholung von {b} am {first}.", "waste_any": "einer Tonne", "waste_then": "Danach:", "waste_next_each": "Nächste Abholungen:", "model_is": "Ich bin Yusri. Mein KI-Modell ist {model} und läuft auf {where}. Es liest nur Fotos und versteht deine Worte; jede Antwort rechnet Code aus euren Daten aus. Ändern kannst du es unter Mehr, Einstellungen, KI-Modell.", "model_here": "diesem Computer", "model_on_server": "dem KI-Server unter {a}", "missed": "Noch offen vom {first} bis {last}:", "missed_none": "Nichts verpasst vom {first} bis {last}.", "missed_older": "{n} ältere Aufgaben sind auch noch offen.", "missed_older_one": "1 ältere Aufgabe ist auch noch offen.", "missed_all": "Aufgaben, deren Tag vorbei ist, noch offen:", "missed_all_none": "Keine Aufgabe ist über ihrem Tag.", "stores_top": "Am meisten kaufst du bei {store}: {n}, {period}.", "stores_none": "Noch keine Kassenbons gespeichert.", "receipts_n": "{n} Kassenbons", "receipts_one": "1 Kassenbon", "last_trip": "Dein letzter Einkauf: {d} bei {store}, {money}.", "before_that": "Davor:", "kids_span": "Für die Kinder, {first} bis {last}:", "is_today": "heute", "is_tomorrow": "morgen", "and": "und", "guide_more": "Mehr aus Yusris Hilfe", "guide_note": "Von der KI aus Yusris Hilfe formuliert. Zeigen, was die Hilfe sagt", "features": "Das alles kann Yusri. Frag, wie etwas davon geht, zum Beispiel: Wie funktioniert die Müllabfuhr?", "kids_not_listed": "Für {n} gibt es keine Liste auf der Seite Kinder. Füge sie unter Mehr, Kinder hinzu.", "waste_who": "{n} stellt die Tonnen raus.", "waste_who_many": "{n} stellen die Tonnen raus.", "waste_who_family": "Die ganze Familie stellt die Tonnen raus: Wähle unter Mehr, Müllabfuhr, Einstellungen, wer.", "kids_none_saved": "Noch keine Kinderliste. Füge eine unter Mehr, Kinder hinzu.", "kids_head": "Von der Seite Kinder. Es entscheidet eure Ärztin oder euer Arzt:", "kids_nothing": "Nichts fällig oder geplant", "kid_due": "Jetzt fällig", "kid_book": "Termin buchen", "kid_later": "Als Nächstes", "routine_word": "Routine", "routine_done": "erledigt", "routine_open": "noch offen", "routine_part": "{a} von {b} erledigt", "routine_days": "{n} Tage geplant, {a} erledigt", "bins_out": "Müllabfuhr: {b}", "routine_head": "Deine Routinen, {first} bis {last}:", "routine_of": "{a} von {b} geplanten Tagen erledigt", "routine_of_times": "{a} von {b} geplanten Malen erledigt", "routine_no_plan": "Nichts war geplant", "routine_plus": "plus {n} zusätzlich", "routine_unknown": "Ich finde keine Routine namens {name}.", "daily_head": "Für jeden Tag eingestellt ({n}):", "daily_head_for": "Für {name} jeden Tag eingestellt ({n}):", "daily_none": "Nichts ist für jeden Tag eingestellt. Wähle bei einer Routine unter Mehr, Routinen die Option Alle Tage.", "daily_none_for": "Für {name} ist nichts für jeden Tag eingestellt.", "hours": "Std.", "minutes": "Min.", "on_list": "Einkaufsliste öffnen",
        "tasks": "Offene Aufgaben:", "tasks_none": "Keine offenen Aufgaben.", "plan": "{first} bis {last}:", "plan_one": "{first}:", "plan_none": "Nichts geplant.",
        "overdue": "Überfällig", "no_date": "Noch kein Datum", "open_calendar": "Kalender öffnen", "everyone": "Alle",
        "spent": "{what}: {money} auf {n} Kassenbons.", "spent_one": "{what}: {money} auf 1 Kassenbon.", "spent_none": "{what}: nichts auf Kassenbons.", "spending": "Ausgaben",
        "at": "bei {store}", "by_category": "Ausgaben nach Kategorie, {period}:", "price": "Bezahlte Preise für {name}:", "all_time": "gesamt",
        "open_stats": "Statistik öffnen", "cat_food": "Lebensmittel", "cat_drinks": "Getränke", "cat_household": "Haushalt", "cat_medicine": "Medikamente", "cat_hygiene": "Hygiene",
    },
}


def about_routine(text: str, names) -> str | None:
    t = text.casefold()
    return next((n for n in names if re.search(rf"\b{re.escape(n.casefold())}\b", t)), None)


STOP = set("the and how what why does can for with this that you your are where when which who die der das und wie was warum kann ich mit ein eine einen dem den des ist sind wo wann wer welche welcher mein meine nicht auch von zu im in auf für".split())


def words(text: str) -> set[str]:
    """Word stems for matching a question to the guide: the first 5 letters, so Kassenbons finds Kassenbon."""
    return {w[:5] for w in re.findall(r"\w{3,}", text.casefold()) if w not in STOP}


def book(lang: str, app: bool = False) -> dict:
    """The written guide: for a browser, or for the iPhone app, which has pages and buttons of its own (app_guide)."""
    return (app_guide.GUIDE if app else HELP)[lang]


@functools.cache
def rarity(lang: str, app: bool = False) -> dict:
    """How rare each word stem is in the guide: 1 / the number of paragraphs it appears in."""
    seen: dict[str, int] = {}
    for lead, steps in book(lang, app).values():
        for step in steps:
            for w in words(step):
                seen[w] = seen.get(w, 0) + 1
    return collections.defaultdict(lambda: 1.0, {w: 1 / n for w, n in seen.items()})


def about_the_app(question: str) -> bool:
    """A question whose rarer words are in one paragraph of the guide, such as "why are the photo steps off?"."""
    asked = words(question)
    for lang in HELP:
        rare = rarity(lang)
        for _, steps in HELP[lang].values():
            if any(sum(rare[w] for w in asked & words(step)) >= 1.2 for step in steps):
                return True
    return False


def guide_passages(lang: str, question: str, topic: str, most: int = 4, app: bool = False) -> list[tuple[str, str, str]]:
    """The paragraphs of the written guide that best match the question, the chosen topic's first. Only these go to
    the model, so its answer can only come from them."""
    asked = words(question)
    rare, guide = rarity(lang, app), book(lang, app)
    scored = []
    for name in TOPICS:
        lead, steps = guide[name]
        for i, step in enumerate(steps):
            # rarer words count more ("server" more than "switch"), and the paragraph itself more than its topic's lead
            hits = sum(rare[w] for w in asked & words(step)) + 0.5 * sum(rare[w] for w in asked & words(lead))
            if hits or name == topic:
                # the chosen topic counts a little more, but not the catch-all "general": that's no choice at all
                scored.append((hits + (0.3 if name == topic and topic != "general" else 0) - i * 0.001, name, lead, step))
    scored.sort(key=lambda x: -x[0])
    found = [(name, lead, step) for _, name, lead, step in scored[:most]]
    first = (topic, *guide[topic]) if topic in guide else None
    if first and not any(step == first[2][0] for _, _, step in found):  # the chosen topic's first step says where to start
        found[-1:] = [(topic, first[1], first[2][0])]
    return found


def settle_help(form: dict, text: str) -> dict:
    """A how-to question about something outside the app, such as baking bread, deserves a real answer."""
    if form.get("action") == "chat" and about_health(text):
        return form  # "how do I bring a child's fever down?" is no question about the Children page: chat refuses it
    if form.get("action") == "chat" and HOW_WHY.search(text) and (APP_WORDS.search(text) or about_the_app(text)):
        form = form | {"action": "app_help", "topic": "general"}  # "why is reading so slow?" is about Yusri, not general knowledge
    if form.get("action") in ("chat", "app_help") and LITTLE_WINS.search(text):  # "what is Little wins?", "how do I add a picture to a routine?"
        return form | {"action": "app_help", "topic": "routines"}
    if form.get("action") in ("chat", "app_help") and BRING_BACK.search(text) and re.search(HELP_WORDS["kids"], text, re.I):
        return form | {"action": "app_help", "topic": "kids"}
    if form.get("action") in ("chat", "app_help") and FOR_GOOD.search(text) and (REMOVED_LINES.search(text) or re.search(HELP_WORDS["kids"], text, re.I)):
        return form | {"action": "app_help", "topic": "kids"}
    if form.get("action") in ("chat", "app_help") and NOT_PLANNED.search(text) and (VACCINE.search(text) or re.search(HELP_WORDS["kids"], text, re.I)):
        return form | {"action": "app_help", "topic": "kids"}
    if form.get("action") != "app_help" or form.get("topic") == "features":
        return form
    if BOOKLET.search(text) and BOOKLET_SCAN.search(text):
        return form | {"topic": "kids"}
    if not APP_WORDS.search(text) and not TWO_PRODUCTS.search(text):
        return form | {"action": "chat"}
    found = next((topic for topic, words in HELP_WORDS.items() if re.search(words, text, re.I)), None)
    return form | {"topic": found} if found else form


# "What do we have today?", with nothing named: the day's plan, not the stock.
DAY_PLAN = re.compile(r"[¿ ]*(?:what (?:do|have) we (?:have|got)|was haben wir|was steht|qu['’]est-ce qu['’]on a|qu['’]avons-nous|qué tenemos|ماذا (?:عندنا|لدينا)|شو عنا)(?: (?:on|am|le|el|for|für|pour|para))?(?: \S+){1,2}? ?[?؟.! ]*", re.I)


def settle_action(form: dict, text: str, today: date, routines=()) -> dict:
    """Two mix-ups the model makes, and code can tell: "was läuft diese Woche ab?" is about expiry, not the calendar,
    and "what do I have to do this week?" covers a period, so it's the calendar and not just the task list."""
    action = form.get("action")
    if medical(text) and (WHAT_TO_TAKE.search(text) or treatment.asked(text)) and action in ("pantry_query", "shopping_query", "calendar_query", "task_query", "report"):
        return form | {"action": "advise"}  # a small model read "I have a fever, what do I take?" as a stock question; advise refuses it
    if re.search(r"screensaver|screen saver|photo albums?|photo library|how many (?:photos|photographs)|bildschirmschoner|fotoalben|fotosammlung|wie viele fotos", text, re.I):
        return form | {"action": "photo_query"}
    if action in ("calendar_query", "task_query", "chat", "advise") and re.search(r"\b(?:next up|next appointment|next timed event|nächste[rn]? termin|kommend(?:e[rn]?)? termin)\b", text, re.I):
        return form | {"action": "next_up_query"}
    if action in ("chat", "advise", "app_help", "out_of_scope") and FEATURES.search(text) and not medical(text):
        return form | {"action": "app_help", "topic": "features"}
    if (action in ("routine_query", "task_query", "chat", "advise") or (action in ("pantry_query", "report", "out_of_scope") and find_range(text, today))) \
            and ROUTINE_WORDS.search(text) and "routines" not in wanted_kinds(text) and not HOW_WHY.search(text):
        return form | {"action": "calendar_query"}  # "what do I have this week other than routines?": the rest of the plan
    if action in ("routine_query", "calendar_query", "task_query", "chat", "advise") and ROUTINE_WORDS.search(text) and PLAN_WORDS.search(text):
        return form | {"action": "calendar_query"}  # routines and tasks together: the day's whole plan
    if action in QUERYISH and EVERY_DAY.search(text) and EVERY_DAY_WHAT.search(text) and not HOW_WHY.search(text) and not medical(text):
        return form | {"action": "daily_routines_query"}  # the whole list from code, not the model's pick of a few
    if action in QUERYISH and not medical(text):
        if TWO_PRODUCTS.search(text):
            return form | {"action": "app_help", "topic": "stock"}  # naming tips and barcodes, not the stock list
        if re.search(HELP_WORDS["finetune"], text, re.I):
            return form | {"action": "app_help", "topic": "finetune"}  # the steps to do it by hand, from the guide
        if BOOKLET.search(text) and BOOKLET_SCAN.search(text):
            return form | {"action": "app_help", "topic": "kids"}  # scanning a booklet: from the Children guide
        if ABOUT_ANSWERS.search(text) or (re.search(HELP_WORDS["inside"], text, re.I) and APP_WORDS.search(text)):
            return form | {"action": "app_help", "topic": "inside"}  # how Yusri answers: from the guide, never the AI's guess about itself
        if STORE_RANK.search(text):
            return form | {"action": "report", "report": "spending_by_store"}
        if LAST_SHOP.search(text):
            return form | {"action": "report", "report": "last_shopping"}
        if PRIORITY.search(text):
            return form | {"action": "calendar_query", "span": "today"}  # today's plan with what is overdue, not the AI's ranking
        if KIDS_PEOPLE.search(text) and (KIDS_WHEN.search(text) or find_range(text, today)) and not DOSE.search(text) and not PLAN_WORDS.search(text):
            return form | {"action": "kids_query"}
        if MISSED.search(text) and PLAN_WORDS.search(text) and not ROUTINE_WORDS.search(text):
            return form | {"action": "calendar_query", "missed": True}
    if KIDS_WORDS.search(text) and KIDS_WHEN.search(text) and not DOSE.search(text) and not medical(text) \
            and action in ("chat", "advise", "calendar_query", "task_query", "pantry_query", "report", "app_help", "kids_query", "out_of_scope"):
        return form | {"action": "kids_query"}  # asked about, not treated: no medical advice comes from this
    if COUNTRY_ABOUT.search(text) and action in QUERYISH and not medical(text):
        if COUNTRY_HOWTO.search(text):  # the model said there is no such setting (2026-11-29): the guide says where it is
            return form | {"action": "app_help", "topic": "settings"}
        return form | {"action": "country_query"}
    if DEVICES_ABOUT.search(text) and DEVICES_ASK.search(text) and action in QUERYISH:
        return form | {"action": "devices_query"}
    if STORAGE_ABOUT.search(text) and STORAGE_ASK.search(text) and action in QUERYISH and not medical(text):
        return form | {"action": "storage_query"}  # sizes and paths from code, never the AI's guess about a computer
    contract = CONTRACT_WORDS.search(text) or (re.search(r"\bcancel", text, re.I) and not PLAN_WORDS.search(text))  # cancel a task stays the calendar
    if contract and action in QUERYISH and action != "app_help" and not medical(text):
        return form | {"action": "contract_query"}
    if PRICE_WORDS.search(text) and action in QUERYISH and action != "app_help" and not medical(text):
        return form | {"action": "pricecheck_query"}
    if WASTE_WORDS.search(text) and WASTE_WHEN.search(text) and action in ("chat", "advise", "calendar_query", "task_query", "report", "app_help", "waste_query"):
        return form | {"action": "waste_query"}
    if action in ("kids_query", "waste_query"):  # the model's pick, but no dates were asked for: the AI answers from the data
        return form | {"action": "chat"}
    if action in ("report", "calendar_query", "task_query", "pantry_query", "out_of_scope", "routine_query") and (name := about_routine(text, routines)):
        return form | {"action": "routine_query", "product": name}  # a question naming a routine is about that routine
    if action in ("pantry_query", "shopping_query", "chat", "advise") and DAY_PLAN.fullmatch(text.strip()) and find_range(text, today):
        return form | {"action": "calendar_query"}
    if action == "medicine_query" and form.get("query") != "expired" and (EXPIRY_WORDS.search(text) or stock_question.EXPIRY.search(text)) and not (medical(text) or stock_question.REMEDY.search(text) or stock_question._MEDICINE.search(text)):
        return form | {"action": "pantry_query", "query": "expiring"}  # everything that expires, not the medicines alone
    if action == "calendar_query" and EXPIRY_WORDS.search(text):
        return form | {"action": "pantry_query", "query": "expiring"}
    if action == "task_query" and find_range(text, today):
        return form | {"action": "calendar_query"}
    return form


def only_what_was_said(product: str | None, text: str) -> str | None:
    """The model sometimes adds to a name ("Augmentin Eye Drops 0.1%" for "the eye drops"), so words nobody said are
    dropped. Nothing left means it translated the name ("Wasser" for "water")."""
    if not product:
        return None
    said: dict[str, str] = {}
    for word in re.split(r"[\s,]+", product):
        if word.casefold() in text.casefold():
            said.setdefault(word.casefold(), word)
    return " ".join(said.values()) or None


def word_runs(text: str, longest: int = 4) -> list[str]:
    """Every run of up to four words in the request, so the model can only answer with words that were typed."""
    words = re.findall(r"[^\W_][\w'’-]*", text)
    return list(dict.fromkeys(" ".join(words[i:i + n]) for n in range(1, longest + 1) for i in range(len(words) - n + 1)))


def copied_name(fill, text: str) -> str | None:
    """A translated name is asked for again, with the typed words as the only allowed answers."""
    runs = word_runs(text)
    if not runs:
        return None
    try:
        picked = fill({"type": "object", "properties": {"product": {"enum": runs}}, "required": ["product"]}, PICK, text)
    except ReaderError as exc:  # the form still opens: a person types the name
        if str(exc) != "not_understood":
            raise
        return None
    return only_what_was_said(clean_product(picked.get("product")), text)


def each_item(fill, form: dict, text: str) -> list[dict]:
    """"We need butter and cheese" is two requests, each with its own form. The AI can only answer with typed words."""
    several = form.get("action") in SEVERAL and form.get("query") in (None, "stock") and form.get("product")
    runs = word_runs(text)
    if not several or not MANY.search(text):
        return [form]
    item = {"type": "object", "properties": {"product": {"enum": runs}, "quantity": NUMBER}, "required": ["product", "quantity"]}
    try:
        found = fill({"type": "object", "properties": {"items": {"type": "array", "items": item}}, "required": ["items"]}, LIST, text)
    except ReaderError as exc:
        if str(exc) != "not_understood":
            raise
        return [form]
    items: dict[str, dict] = {}
    for row in found.get("items", []):
        if name := clean_product(row.get("product")):
            items.setdefault(name.casefold(), row | {"product": name})
    if len(items) < 2:
        return [form]
    pieces = MANY.split(text)
    def piece(name: str) -> str:  # "2 Liter Milch und 6 Eier": the litres belong to the milk alone
        return next((p for p in pieces if name.casefold() in p.casefold()), name)
    ordered = sorted(items.values(), key=lambda i: text.casefold().find(i["product"].casefold()))  # as they were said
    return [form | {"product": i["product"], "quantity": i.get("quantity"), "part": piece(i["product"])} for i in ordered[:MOST_ITEMS]]


# A short reply to the AI's own answer: "yes please" after "Do you want me to sort them?". The AI gets its answer
# back with the reply, so it carries on instead of the reply being read as a new question.
REPLY = re.compile(r"^(?:(?:oh\s+)?(?:yes|yeah|yep|sure|ok(?:ay)?|please|go ahead|do it|do that|gladly|of course|no|nope|ja|jo|gerne?|bitte|klar|"
                   r"mach(?:\s+(?:das|es|mal))?|na klar|natürlich|nein|nö)\b[\s,.!]*){1,3}(?:(?:please|bitte|thanks?|thank you|danke(?: schön)?|sehr)[\s,.!]*)*$", re.I)
CONVERSATION = ("chat", "advise")
# A short message that leans on the answer before by how it starts: "why?", "tell me more", "sort them", "only Tobias's",
# "the second one", "shorter please", "auf Deutsch". It goes to the AI with that answer, whatever answered it. Only
# its first words count, so a question that stands alone ("Wann wird die Biotonne abgeholt?") is never taken for one.
LEANS = re.compile(
    r"^(?:(?:and|und|but|aber|ok(?:ay)?|so|also)[\s,]+)?(?:why|how come|warum|wieso|weshalb|tell me more|more|mehr|erzähl mehr|explain|erklär\w*|"
    r"sort\w*|order (?:them|it|by)|ordne\w*|shorter|kürzer|simpler|einfacher|longer|länger|in (?:german|english)|auf (?:deutsch|englisch)|"
    r"translate|übersetz\w*|summari[sz]e|fass\w* zusammen|zusammenfass\w*|again|nochmal|noch ?mal|repeat|wiederhol\w*|"
    r"the (?:first|second|third|last|next) one|(?:der|die|das) (?:erste|zweite|dritte|letzte|nächste)|only|just the|nur|bloß|which of (?:them|these|those)|"
    r"welche[rsn]? davon|what does (?:that|this|it) mean|was (?:heißt|bedeutet) das)\b", re.I)
ACTS = re.compile(r"\b(?:add|put|buy|remind|delete|remove|cancel|book|kauf\w*|hinzu\w*|setz\w*|lösch\w*|entfern\w*|erinner\w*|trag\w* ein|buch\w*|kündig\w*)\b", re.I)
LEAN_WORDS = 8


def leans_on(text: str) -> bool:
    """A short message that only makes sense with the answer before, and asks for no change."""
    said = text.strip()
    return bool(LEANS.match(said)) and len(said.split()) <= LEAN_WORDS and not ACTS.search(said)


def about_yusri(text: str) -> str | None:
    """A question about Yusri itself that code answers (yusri_questions). It holds no word about anything else, so never
    a medical one ("tablet" is a device there), and training a model has its own guide."""
    if re.search(HELP_WORDS["finetune"], text, re.I):
        return None
    return yusri_questions.about(text)


# Somebody took something, and medicine that MEDICAL does not name: together they get the words for a medical question.
TAKEN = re.compile(r"\b(?:took|taken|takes|injected|swallowed|had|drank|drunk|genommen|eingenommen|nimmt|nahm|gespritzt|geschluckt|getrunken|pris|prise?s?|prend|injecté\w*|avalé\w*|bu|tom(?:ó|o|a|an|é|ado|ada|ados|adas|amos|aron)|inyect\w*|beb(?:ió|ido))\b|[وف]?(?:أخذ|اخذ|تناول|حقن|شرب|ابتلع|بلع)", re.I)
REMEDY = re.compile(r"\binsulin\w*|\w*(?:hustensaft|fiebersaft|zäpfchen|dragees?|arznei\w*)|\bcough (?:syrup|medicine)|\bpain ?killers?|\bsedatives?|\bmeds\b|\b(?:doses|dosis|dosage)\b|\b(?:double|triple|wrong|doppelte|falsche|une) dose\b|\bdosis\b|\bsirop\b|\bcachets?\b|\bgélules?\b|\bjarabe\b|\bcápsulas?\b|أنسولين|انسولين|شراب السعال|حبوب|أقراص|حبة|حبات|جرعة", re.I)


def what_now(text: str) -> bool:
    return stock_question.asks_now(text)


def with_before(text: str, previous: dict | None) -> str:
    """The question together with the one before it, when that told of somebody in danger and this only asks what to do."""
    return f"{previous['text'].rstrip()} {text.strip()}" if previous and previous.get("danger") and what_now(text) else text


# "Put the dentist on the to-do list": a list, and not the one for the shop.
FORMS_ELSEWHERE = re.compile(r"\b(?:to-?do|task|aufgaben|todo|tâches|tareas)\w*|مهام", re.I)


def call_stays(text: str, previous: dict | None, family: list[str]) -> bool:
    """Whether the call for help before still counts: until something else is asked for certain, the line stands over the next answers too."""
    return bool(previous and previous.get("danger") == "call" and (what_now(text) or not about_yusri(text) and not stock_question.another_matter(text, family, medical)))


def danger_in(text: str | None, lang: str) -> str | None:
    """Whether an answer called for help ("call") or carried the line ("line")."""
    lang = ask_language(lang)
    return None if not text else "call" if emergency.TEXT[lang] in text else "line" if emergency.LINE[lang] in text else None


def paid_for(conn, today: date) -> tuple[dict, ...]:
    """The contracts that run, for a question about what one costs. To a child every kind is the same: none of them is told, nor whether there is one."""
    me = pin.signed_in.get()
    if me and me["child"]:
        return tuple({"name": kind, "provider": None, "category": "-"} for kind in cost_question.KINDS)
    return tuple(i for i in contracts.listing(conn, today)["items"] if i["kind"] == "contract" and i["status"] != "ended")


def understand(fill, text: str, family: list[str], today: date, routines=(), previous: dict | None = None, things: frozenset[str] = frozenset(),
               paid: tuple[dict, ...] | None = None) -> dict:
    """Step 1 picks the action, step 2 fills in only that action's fields, and code reads the rest. `previous` is the
    question just before ({"text", "form", "answer"}), for a short follow-up such as "and tomorrow?" (Q4), or a
    reply such as "yes please" to what the AI answered."""
    own = emergency.one_word(text) and " ".join(goods.words(text)) in things  # "Feuer" alone, and there is something in stock by that name
    if emergency.urgent(text, family) and not own:  # before everything else, and with no AI: off, busy or wrong, it changes nothing here
        behind = previous and previous.get("danger") == "call" and what_now(text)
        return {"action": "out_of_scope", "urgent": True} | ({"behind": True, "follows": previous.get("called") or previous["text"]} if behind else {})
    # Behind a call for help whatever is asked about the person gets the call again, at once and without the AI: the real model answered "Should I give
    # milk?" after bleach with "Yes" (31 Dec 2026). Only an entry for the list or the calendar still opens its form, with the line above it.
    if call_stays(text, previous, family) and not stock_question.onto_the_list(text) and not stock_question.plan_entry(text):
        return {"action": "out_of_scope", "urgent": True, "behind": True, "follows": previous.get("called") or previous["text"]}
    if previous and previous.get("danger"):
        if what_now(text):  # "Grandpa collapsed", and then "What should I do?": never "I can't help with that"
            both = with_before(text, previous)
            return understand(fill, both, family, today, routines, None, things) | {"asked": both, "follows": previous["text"]}
        if not previous.get("answer"):  # kept for that question alone
            previous = None
    # How much of a medicine, may somebody take it, two together: refused before the AI, for everybody and in every language.
    if dose_question.asked(text) and not stock_question.medicine_not_to_forget(text):
        return {"action": "out_of_scope", "medical": True}
    if previous and previous.get("answer") and previous["form"].get("action") in CONVERSATION and REPLY.match(text.strip()):
        return {"action": previous["form"]["action"], "asked": f"{previous['text'].rstrip()} → {text.strip()}", "follows": previous["text"],
                "reply_to": {"question": previous["text"], "answer": previous["answer"], "reply": text.strip(), "yes_no": True}}
    if paid is not None:  # "How much is the gym?": from Contracts, by code; the real model looked for a routine of that name (1 Jan 2027)
        if cost_question.which(text, family, paid, things):
            return {"action": "contract_query", "costs": True}
        if cost_question.kind(text, family):  # no such contract: as always, but it is no routine, and not about how Yusri works
            form = understand(fill, text, family, today, routines, previous, things)
            return {"action": "contract_query", "costs": True} if form["action"] in ("routine_query", "daily_routines_query", "app_help", "yusri_query") else form
    if topic := about_yusri(text):  # is the server connected, how do I connect, the weather: at once, with no AI
        return {"action": "yusri_query", "about": topic}
    if previous and previous.get("answer") and leans_on(text) and not stock_question.breaks_in(text, family, medical, about_health):  # "why?", "sort them", "and why?" (Q4)
        return {"action": "chat", "asked": f"{previous['text'].rstrip()} → {text.strip()}", "follows": previous["text"],
                "reply_to": {"question": previous["text"], "answer": previous["answer"], "reply": text.strip()}}
    if previous and follow_up_rest(text) and not stock_question.told(text, family, medical, about_health):  # "und Opa am Boden" is no follow-up
        form = follow_up(text, previous, family, today, routines)
        if form:
            return form
        if previous["form"].get("action") not in FOLLOWS or previous["form"].get("action") in ("task_add", "event_add"):
            # code can't tell what changed (the AI's own answers, a task's new title): the model reads both questions
            both = f"{previous['text'].rstrip()} {text.strip()}"
            read = understand(fill, both, family, today, routines, None, things)
            kept = previous["form"].get("title")
            if kept and read["action"] in ("task_add", "event_add") and read["title"] == plan_title.from_sentence(both, read["date"], read["time"] if read["action"] == "event_add" else None, today):
                read["title"] = kept  # the model's own title was not in either sentence, and both in a row are none
            return read | {"asked": both, "follows": previous["text"]}
    # "et samedi ?" behind an appointment, also where the rules for short follow-ups do not know the words: only the day or the time changes.
    if previous and previous["form"].get("action") in ("task_add", "event_add") and previous["form"].get("title") and (when := plan_title.only_when(text, today)):
        kept = previous["form"]
        return kept | {"date": when[0] or kept.get("date"), "time": when[1] or kept.get("time"), "asked": f"{kept['title']} {when[2]}", "follows": previous["text"], "follow_up": True}
    if GREETING.fullmatch(text.strip()):
        return {"action": "chat", "greeting": True}
    if REPLY.match(text.strip()):  # "ja gerne" with nothing before it to carry on: ask for a whole question
        return {"action": "chat", "bare_reply": True}
    to_take = stock_question.medicine_not_to_forget(text)  # "Don't forget the aspirin": a task, never the stock
    if DOSE.search(text) and not to_take:
        return {"action": "out_of_scope"}
    if WHICH_MODEL.search(text) and not re.search(r"\b(?:add|buy|kauf|need|brauch)", text, re.I) and not re.search(HELP_WORDS["finetune"], text, re.I):
        return {"action": "chat", "model_info": True}
    to_buy = stock_question.to_buy(text, family, medical, things)  # "Milch nicht vergessen": the shopping list, never the stock, whatever the model would say
    form = {"action": "shopping_add"} if to_buy else {"action": "task_add"} if to_take else fill({"type": "object", "properties": {"action": {"enum": ACTIONS}}, "required": ["action"]}, CHOOSE, text)
    if stock_question.onto_the_list(text) and not FORMS_ELSEWHERE.search(text):  # "Put milk on the list" is about the shopping list, whatever the model took it for
        form["action"] = "shopping_add"
    elif form.get("action") not in ("event_add", "task_add") and stock_question.plan_entry(text):
        form["action"] = "event_add"
    fields = FORMS.get(form.get("action"))
    if form.get("action") not in ACTIONS:
        return {"action": "out_of_scope"}
    if form["action"] == "out_of_scope":  # naming a routine is still a question about it
        settled = settle_action(form, text, today, routines)
        if settled["action"] == "out_of_scope" and not medical(text):  # "how do I back up?" is about Yusri, whatever the model called it
            helped = settle_help({"action": "chat"}, text)
            settled = helped if helped["action"] == "app_help" else settled
        return settled | {"product": about_routine(text, routines)}
    if fields:
        try:
            form |= fill({"type": "object", "properties": fields, "required": list(fields)}, FILL, to_buy or text) | {"action": form["action"]}
        except ReaderError as exc:  # the action is still known: a person fills in the rest
            if str(exc) != "not_understood":
                raise
    form = settle_help(settle_action(form, text, today, routines), text)
    if not stock_question.fits(text, form["action"], form.get("product"), family, medical, about_health):
        return {"action": "out_of_scope", "medical": bool(TAKEN.search(text) and REMEDY.search(text))}
    named = clean_product(form.get("product"))
    form["product"] = only_what_was_said(named, text) or (copied_name(fill, text) if named else None)
    try:
        form["date"] = find_date(text, today)
    except ValueError:  # 31.02. is no date: leave it for a person to fill in
        form["date"] = None
    plan = form.get("action") in ("task_add", "event_add")
    time = (plan_time if plan else find_time)(text)
    if plan:  # a task has no field for the time, so there it stays in the title
        form["title"] = plan_title.own(form.get("title"), text, form["date"], time if form["action"] == "event_add" else None, today)
    return form | {"time": time, "period": find_period(text, today), "person": find_person(text, family)}


# Follow-ups (Q4): "and tomorrow?" after "What's on today?". Code sees one by its words: it starts with and/und or
# what about / was ist mit, is short and has no verb of its own. It keeps the question before's action and form and
# changes only what the new words name: a day or period, a person, or a thing (a bin, a product, a contract, a shop).
FOLLOW_MINUTES = 10  # how long the question before counts, per person and device (household/routes/ask.py)
FOLLOW_WORDS = 5
_ABOUT = r"(?:what|how) about|was ist mit|wie ist es mit|wie sieht(?:'s| es)(?: aus)? mit|wie wär'?s mit"
FOLLOW_LEAD = re.compile(rf"^(?:(?:and|und)\b[\s,]*(?:{_ABOUT})?|{_ABOUT})\s*", re.I)
FOLLOW_VERB = re.compile(r"\b(?:is|are|were|do|does|did|have|has|had|can|could|will|would|should|must|need|needs|buy|add|put|get|cost|costs|"
                         r"expires?|goes|go|ist|sind|waren|hat|haben|habe|hast|kann|kannst|können|muss|musst|müssen|soll|sollen|wird|"
                         r"werden|brauch\w*|kauf\w*|gibt|steht|stehen|läuft|laufen|kostet|kosten|abgeholt|collected|cancel\w*|kündig\w*)\b", re.I)
_MONTHS = "january|januar|february|februar|march|märz|maerz|april|may|mai|june|juni|july|juli|august|september|october|oktober|november|december|dezember"
_DAYS = "monday|montag|tuesday|dienstag|wednesday|mittwoch|thursday|donnerstag|friday|freitag|saturday|samstag|sonnabend|sunday|sonntag"
TIME_CORE = re.compile(
    r"\b(?:today|heute|tonight|day after tomorrow|übermorgen|tomorrow|morgen|"
    r"(?:this|next|last) (?:week|month|year)|(?:diese|nächste|naechste|letzte|vergangene|vorige)[nrms]? (?:woche|monat|jahr)|"
    r"(?:(?:next|nächsten|kommenden)\s+)?\d{1,3}\s*(?:days?|tagen?|weeks?|wochen?|months?|monaten?|monate)|"
    rf"\d{{1,2}}\.?\s*(?:of\s+)?(?:{_MONTHS})(?:\s+\d{{4}})?|(?:{_MONTHS})(?:\s+\d{{1,2}}\b)?(?:,?\s+\d{{4}})?|\d{{1,2}}\.\d{{1,2}}\.(?:\d{{2,4}})?|{_DAYS})\b", re.I)
TIME_WORDS = re.compile(r"(?:\b(?:on|am|for|für|in|im|at|by|bis)\s+)?(?:\b(?:the|den|der)\s+)?" + TIME_CORE.pattern, re.I)  # with "on", "am", "im"
FILLER = re.compile(r"^(?:(?:at|bei|for|für|from|von|vom|of|on|in|im|with|mit|the|a|an|der|die|das|den|dem|ein|eine|einen|unsere?[nm]?|our|my|mein\w*)\s+)+", re.I)
# Code-answered actions a follow-up may reuse. The AI's own answers (chat, advice, help) go to the model with both questions.
FOLLOWS = ("pantry_query", "medicine_query", "shopping_query", "task_query", "calendar_query", "report", "routine_query", "waste_query",
           "kids_query", "contract_query", "storage_query", "pantry_add", "pantry_use", "pantry_note", "medicine_add", "medicine_dispose",
           "shopping_add", "task_add", "event_add")
PRODUCT_ACTIONS = ("pantry_add", "pantry_use", "pantry_note", "pantry_query", "medicine_add", "medicine_dispose", "shopping_add")


def follow_up_rest(text: str) -> str | None:
    """What a short follow-up adds: "and tomorrow?" gives "tomorrow". None for a question that stands on its own."""
    said = text.strip()
    lead = FOLLOW_LEAD.match(said)
    if not lead or not lead[0].strip():
        return None
    rest = said[lead.end():].strip(" ?!.,;:")
    if not rest or len(rest.split()) > FOLLOW_WORDS or FOLLOW_VERB.search(rest):
        return None
    return rest


def _squeeze(text: str) -> str:
    return re.sub(r"\s+([?!.,])", r"\1", re.sub(r"\s+", " ", text)).strip()


def in_place(text: str, found: re.Pattern, new: str) -> str:
    """The first match swapped for the new words and any others dropped, or the new words added when nothing matched:
    "What's on today?" with "tomorrow" is "What's on tomorrow?"."""
    first = found.search(text)
    if not first:
        return _squeeze(f"{text.rstrip(' ?!.')} {new}") + ("?" if text.rstrip().endswith("?") else "")
    return _squeeze(text[:first.start()] + new + found.sub(" ", text[first.end():]))


def follow_up(text: str, previous: dict, family: list[str], today: date, routines=()) -> dict | None:
    """The question before's form with only what the follow-up names changed, all by code. None when code can't tell
    (the model then reads both questions) or when the new words start a topic of their own ("and the contracts?")."""
    rest = follow_up_rest(text)
    form, before = dict(previous.get("form") or {}), previous.get("text") or ""
    action = form.get("action")
    if not rest or action not in FOLLOWS:
        return None
    topic = settle_action({"action": "chat"}, rest, today, routines).get("action")
    if topic not in ("chat", action):
        return None
    times = [m[0] for m in TIME_WORDS.finditer(rest)]
    person = find_person(rest, family)
    thing = TIME_WORDS.sub(" ", rest)
    if person:
        thing = re.sub(rf"\b{re.escape(person)}\b", " ", thing, flags=re.I)
    thing = clean_product(FILLER.sub("", _squeeze(thing.strip(" ,")))) if thing.strip(" ,") else None
    if thing and action in ("task_add", "event_add"):
        return None  # a new title: the model reads both questions
    names_before = [n for n in family if re.search(rf"\b{re.escape(n)}\b", before, re.I)]
    if thing:  # a new thing: the new words, with the day and person of the question before unless they changed too
        kept = ([] if times else [m[0] for m in TIME_WORDS.finditer(before)]) + ([] if person else names_before)
        if action == "report" and not any(re.search(rf"\b(?:{w})\b", rest, re.I) for w in CATEGORY_WORDS.values()):
            kept += [m[0] for w in CATEGORY_WORDS.values() for m in re.finditer(rf"\b(?:{w})\b", before, re.I)]
        asked = _squeeze(" ".join([rest, *kept]))
    else:  # only the day or the person changed: the question before with the new words in their place
        asked = before
        if times:
            asked = in_place(asked, TIME_CORE, " ".join(m[0] for m in TIME_CORE.finditer(rest)))
        if person:
            asked = in_place(asked, re.compile("|".join(rf"\b{re.escape(n)}\b" for n in names_before) or r"(?!)", re.I), person)
    if times:
        form.pop("span", None)  # "the most important today", asked again for tomorrow
    if thing:
        if action in PRODUCT_ACTIONS:
            count = re.match(r"\d+(?:[.,]\d+)?", rest)
            form |= {"product": thing, "quantity": float(count[0].replace(",", ".")) if count else None}
            form.pop("part", None)
            if action == "pantry_query" and form.get("query") != "expiring":
                form["query"] = "stock"
        elif action == "routine_query":
            form["product"] = about_routine(thing, routines) or thing
        elif action == "report":
            if form.get("report") == "price_history":
                form["product"] = thing
            elif not any(re.search(rf"\b(?:{w})\b", thing, re.I) for w in CATEGORY_WORDS.values()):
                form["store"] = thing
    try:
        form["date"] = find_date(asked, today)
    except ValueError:
        form["date"] = None
    return form | {"period": find_period(asked, today), "time": (plan_time if action in ("task_add", "event_add") else find_time)(asked) or (None if times else form.get("time")),
                   "person": find_person(asked, family), "asked": asked, "follows": before, "follow_up": True}


def number(value: float) -> str:
    return f"{value:g}"


def amount(quantity: float, unit: str | None) -> str:
    return f"{number(quantity)} {unit}" if unit else number(quantity)


class Answers:
    def __init__(self, conn, form: dict, text: str, lang: str, person_id: int | None, today: date, tools):
        self.c, self.form, self.request, self.lang, self.person_id, self.today, self.tools = conn, form, text, lang, person_id, today, tools
        row = conn.execute("SELECT value FROM settings WHERE key = 'week_start'").fetchone()
        self.week = int(row["value"]) if row else 1  # "this week" starts on the family's first day of the week

    def t(self, key: str, **values) -> str:
        return TEXT[self.lang][key].format(**values)

    def in_app(self) -> bool:
        """Asked in the iPhone app (AskIn.client)."""
        return getattr(self.tools, "client", None) == "ios"

    def money(self, cents: int) -> str:
        return priced(cents, self.tools.currency(), self.lang)

    def name(self, stored: str | None) -> str | None:
        return self.tools.shown(stored, self.lang)

    def why(self, item: dict) -> str:
        if item.get("reason") == "sure" and item.get("runs_out"):
            return self.t("sure_until", n=item.get("pace_per_week"), d=self.day(item["runs_out"]))
        return self.t("runs_out", d=self.day(item["runs_out"])) if item["runs_out"] else self.t("ran_out" if item["reason"] == "ran_out" else "low_item")

    def unit(self) -> str | None:
        return find_unit(self.form.get("part") or self.request)

    def day(self, iso: str) -> str:
        y, m, d = iso.split("-")
        return f"{d}.{m}.{y}" if self.lang == "de" else f"{d}/{m}/{y}"

    @staticmethod
    def reply(kind: str, text: str, rows=(), proposals=(), open_tab: str | None = None) -> dict:
        return {"kind": kind, "text": text, "rows": list(rows), "proposals": list(proposals), "open": open_tab}

    def told(self, text: str, rows=(), open_tab: str | None = None) -> dict:
        return self.reply("answer", text, rows, (), open_tab)

    def offer(self, *proposals) -> dict:
        return self.reply("confirm", self.t("check") if len(proposals) == 1 else self.t("which"), (), proposals)

    def quantity(self) -> float | None:
        q = self.form.get("quantity")
        return q if isinstance(q, (int, float)) and not isinstance(q, bool) and q > 0 else None

    def person(self) -> int | None:
        name = self.form.get("person")
        row = self.c.execute("SELECT id FROM people WHERE name = ?", (name,)).fetchone() if name else None
        return row["id"] if row else None

    def in_stock(self, name: str | None, medicine_first: bool = False) -> list[dict]:
        if not name:
            return []
        q = name.casefold()
        def like(n: str) -> bool:
            return q in n or n in q or any(len(w) >= 4 and w in n for w in q.split())
        stock = [(s, [n.casefold() for n in self.tools.spellings(s["name"])]) for s in self.tools.stock()]
        exact = [s for s, names in stock if q in names]
        found = exact or [s for s, names in stock if any(like(n) for n in names)]
        medicine = [s for s in found if s["category"] == "medicine"]
        return medicine if medicine_first and medicine else found

    def add(self, category: str, expiry: str | None) -> dict:
        name = self.form.get("product")
        known = self.tools.find_product(name) if name else None
        data = {"name": self.name(known["name"] if known else name), "quantity": self.quantity() or 1, "unit": self.unit(),
                "category": known["category"] if known else category, "expires_on": expiry}
        return self.offer({"action": "add_stock", "title": self.t("add_stock"), "data": data, "fields": ["name", "quantity", "category", "expires_on"]})

    def take(self, reason: str, candidates: list[dict]) -> dict:
        name = self.form.get("product")
        if not name:
            return self.told(self.t("which_product"))
        if not candidates:
            return self.told(self.t("not_found", name=name))
        offers = [{"action": "use_stock", "title": f"{self.t(reason)}: {self.name(s['name'])}", "note": self.t("left", q=amount(s["quantity"], s["unit"])),
                   "data": {"product_id": s["id"], "quantity": min(self.quantity() or s["quantity"], s["quantity"]), "reason": reason},
                   "fields": ["quantity"]} for s in candidates[:4]]
        return self.offer(*offers)

    def expiring(self, last: date | None, category: str | None = None) -> list[dict]:
        """From the lots still on the shelf. `last` None means already expired."""
        rows = []
        for s in self.tools.stock():
            if category and s["category"] != category:
                continue
            for lot in self.tools.lots_left(s["id"]):
                when = lot["expires_on"]
                if when and (when <= last.isoformat() if last else when < self.today.isoformat()):
                    rows.append((when, {"text": self.name(s["name"]), "sub": f"{self.day(when)} · {amount(lot['quantity'], s['unit'])}"}))
        return [r for _, r in sorted(rows, key=lambda x: x[0])]

    def expiry_answer(self, category: str | None, default_days: int) -> dict:
        span = find_range(self.request, self.today, self.week)
        last = span[1] if span else self.today + timedelta(days=default_days)
        rows = self.expiring(last, category)
        d = self.day(last.isoformat())
        return self.told(self.t("expiring", d=d) if rows else self.t("expiring_none", d=d), rows)

    def expired_answer(self) -> dict:
        rows = self.expiring(None, "medicine")
        return self.told(self.t("expired") if rows else self.t("expired_none"), rows)

    def pantry_add(self):
        return self.add("food", self.form.get("date") if EXPIRY_WORDS.search(self.request) else None)

    def medicine_add(self):
        return self.add("medicine", self.form.get("date"))

    def pantry_use(self):
        return self.take("used", self.in_stock(self.form.get("product")))

    def medicine_dispose(self):
        return self.take("thrown", self.in_stock(self.form.get("product"), medicine_first=True))

    def pantry_note(self):
        name = self.form.get("product")
        if not name:
            return self.told(self.t("which_product"))
        found = self.in_stock(name)
        if not found:
            return self.told(self.t("not_found", name=name))
        return self.offer(*[{"action": "set_note", "title": f"{self.t('set_note')}: {self.name(s['name'])}", "fields": ["note"],
                             "data": {"product_id": s["id"], "note": self.form.get("note") or self.request}} for s in found[:4]])

    def pantry_query(self):
        query = self.form.get("query")
        if query == "expiring":
            return self.expiry_answer(None, 7)
        if query == "low":
            planned = [{"text": self.name(i["name"]), "sub": self.why(i)}
                       for i in self.tools.plan()["items"]]
            names = {r["text"] for r in planned}
            rows = planned + [{"text": self.name(s["name"]), "sub": self.t("left", q=amount(s["quantity"], s["unit"]))}
                              for s in self.tools.stock() if s["quantity"] <= 1 and self.name(s["name"]) not in names and s["category"] != "medicine"]
            return self.told(self.t("low") if rows else self.t("low_none"), rows)
        found = self.in_stock(self.form.get("product"))
        if self.form.get("product"):
            if not found:
                return self.told(self.t("not_found", name=self.form["product"]))
            if len(found) == 1:
                return self.told(self.t("has", q=amount(found[0]["quantity"], found[0]["unit"]), name=self.name(found[0]["name"])))
        rows = [{"text": self.name(s["name"]), "sub": self.t("left", q=amount(s["quantity"], s["unit"]))} for s in (found or self.tools.stock())]
        return self.told(self.t("stock") if rows else self.t("stock_none"), rows)

    def medicine_query(self):
        return self.expired_answer() if self.form.get("query") == "expired" else self.expiry_answer("medicine", 90)

    def shopping_add(self):
        return self.offer({"action": "add_shopping", "title": self.t("add_shopping"), "fields": ["name", "quantity"],
                           "data": {"name": self.name(self.form.get("product")), "quantity": self.quantity() or 1, "unit": self.unit()}})

    def asked_market(self, markets: list[str]) -> str | None:
        """A market named in the question, found by code: "what do I buy at Lidl", "was bei Bizim". Each longer word of
        a market's name counts, so "Edeka" finds "EDEKA center"."""
        said, plain = words(self.request), {"marke", "markt", "cente", "super", "store", "shop", "laden", "gmbh"}  # not a name
        for m in markets:
            if any(w in said for w in words(m) - plain):
                return m
        return None

    def shopping_query(self):
        view, plan = self.tools.shopping(), self.tools.plan()
        listed = [i for i in view["items"] if i["status"] == "open"]
        market = self.asked_market(view.get("markets") or [])
        if market:  # one market's lines, as the chip on the Shop tab shows them, then those with no market yet
            here = [i for i in listed if (i.get("market") or "").lower() == market.lower()] + [i for i in listed if not i.get("market")]
            rows = [{"text": self.name(i["name"]), "sub": " · ".join(filter(None, [amount(i["quantity"], i["unit"]), i.get("market")]))} for i in here]
            return self.told(self.t("list_at", m=market) if rows else self.t("list_at_none", m=market), rows, "shop")
        rows = [{"text": self.name(i["name"]), "sub": " · ".join(filter(None, [amount(i["quantity"], i["unit"]), i.get("market")]))} for i in listed]
        waiting = {i["product_id"] for i in listed}
        extra = [{"text": self.name(i["name"]), "sub": f"{self.t('suggest')} {self.why(i)}"}
                 for i in plan["items"] if i["product_id"] not in waiting]
        trip = self.day(plan["next_trip"])
        next_trip = self.t("next_one", d=trip) if plan["days_to_trip"] == 1 else self.t("next", d=trip, n=plan["days_to_trip"])
        first = self.t("list") if rows else self.t("list_none")
        return self.told(f"{next_trip} {first}", rows + extra, "shop")

    def task_add(self):
        return self.offer({"action": "add_task", "title": self.t("add_task"), "fields": ["title", "person_id", "due_on"],
                           "data": {"title": self.form.get("title") or self.request, "person_id": self.person(), "due_on": self.form.get("date")}})

    def event_add(self):
        return self.offer({"action": "add_event", "title": self.t("add_event"), "fields": ["title", "person_id", "starts_on", "start_time"],
                           "data": {"title": self.form.get("title") or self.request, "person_id": self.person(),
                                    "starts_on": self.form.get("date"), "start_time": self.form.get("time")}})

    def task_row(self, task: dict, sub: str | None = None) -> dict:
        return {"text": task["title"], "sub": sub or (self.day(task["due_on"]) if task["due_on"] else self.t("no_date"))}

    def asked_person(self) -> int | None:
        return self.person() or (self.person_id if ME.search(self.request) else None)

    def task_query(self):
        who = self.asked_person()
        where, extra = db.scope(self.c, who)
        sql = "SELECT * FROM tasks WHERE status = 'open'" + where + " ORDER BY due_on IS NULL, due_on"
        rows = [self.task_row(dict(r)) for r in self.c.execute(sql, extra)]
        return self.told(self.t("tasks") if rows else self.t("tasks_none"), rows, "calendar")

    def missed(self) -> dict:
        """Tasks whose day has passed and that are still open: in the days asked about, else all of them."""
        span = find_range(self.request, self.today, self.week)
        if span and re.search(r"\b(?:this week|diese[rn]? woche)\b", self.request, re.I):  # missed this week: from its first day
            span = (week_of(self.today, self.week), span[1])
        late = self.tools.agenda(self.today, self.today, self.asked_person())["overdue"]
        if span:
            first = span[0]
            last = max(first, min(span[1], self.today - timedelta(days=1)))
            inside = [x for x in late if first.isoformat() <= x["due_on"] <= last.isoformat()]
            older = len([x for x in late if x["due_on"] < first.isoformat()])
            a, b = self.day(first.isoformat()), self.day(last.isoformat())
            head = self.t("missed", first=a, last=b) if inside else self.t("missed_none", first=a, last=b)
            rows = [self.task_row(x, f"{self.t('overdue')} {self.day(x['due_on'])}") for x in inside]
            if older:  # said after the list, so the heading still leads into it
                note = self.t("missed_older_one") if older == 1 else self.t("missed_older", n=older)
                rows, head = (rows + [{"text": note, "sub": ""}], head) if rows else (rows, f"{head} {note}")
            return self.told(head, rows, "calendar")
        rows = [self.task_row(x, f"{self.t('overdue')} {self.day(x['due_on'])}") for x in late]
        return self.told(self.t("missed_all") if rows else self.t("missed_all_none"), rows, "calendar")

    def calendar_query(self):
        if self.form.get("missed"):
            return self.missed()
        first, last = (self.today, self.today) if self.form.get("span") == "today" else (
            find_range(self.request, self.today, self.week) or (self.today, self.today + timedelta(days=6)))
        last = min(last, first + timedelta(days=62))
        plan = self.tools.agenda(first, last, self.asked_person())
        rows = []
        kinds = wanted_kinds(self.request)  # appointments, tasks, routines, bins: only what was asked for
        short = (last - first).days <= 14  # a day or a week also shows its routines and bin collections
        doing = self.tools.routines(self.asked_person()) if short and "routines" in kinds else []
        bins = {b["key"]: b["name_" + slot(self.lang)] for b in waste.settings(self.c)["bins"]}
        collected: dict[str, list[str]] = {}
        if short and "bins" in kinds:
            for r in self.c.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day BETWEEN ? AND ? ORDER BY id",
                                    (first.isoformat(), last.isoformat())):
                collected.setdefault(r["day"], []).append(bins.get(r["bin"], r["bin"]))
        for day in plan["days"]:
            for e in day["events"] if "events" in kinds else ():
                rows.append({"text": e["title"], "sub": f"{self.day(day['date'])}{' ' + e['start_time'] if e['start_time'] else ''}"})
            rows += [self.task_row(x, self.day(day["date"])) for x in day["tasks"] if "tasks" in kinds]
            when = date.fromisoformat(day["date"])
            for r in doing if first == last else ():  # one day: each routine with its state
                    v = routines.day_view(self.c, r, when)
                    state = self.t("routine_done") if v["done_count"] == v["total"] else (
                        self.t("routine_part", a=v["done_count"], b=v["total"]) if v["done_count"] else self.t("routine_open"))
                    rows.append({"text": f"{self.t('routine_word')}: {r['name']}", "sub": f"{self.day(day['date'])} · {state}"})
            if day["date"] in collected:
                rows.append({"text": self.t("bins_out", b=self.joined(collected[day["date"]])), "sub": self.day(day["date"])})
        if first != last:  # several days: each routine once, with its planned days and how many are done
            for r in doing:
                planned = [first + timedelta(days=n) for n in range((last - first).days + 1) if routines.is_due(r, first + timedelta(days=n))]
                if planned:
                    done = sum(routines.day_view(self.c, r, d)["done_count"] == routines.day_view(self.c, r, d)["total"] for d in planned)
                    rows.append({"text": f"{self.t('routine_word')}: {r['name']}", "sub": self.t("routine_days", n=len(planned), a=done)})
        if "tasks" in kinds:
            rows += [self.task_row(x, f"{self.t('overdue')} {self.day(x['due_on'])}") for x in plan["overdue"]]
            rows += [self.task_row(x) for x in plan["undated"]]
        head = self.t("plan_one", first=self.day(first.isoformat())) if first == last else self.t("plan", first=self.day(first.isoformat()), last=self.day(last.isoformat()))
        return self.told(head if rows else f"{head} {self.t('plan_none')}", rows, "calendar")

    def report(self):
        kind = self.form.get("report")
        period = self.form.get("period")
        if kind == "price_history":
            return self.prices()
        where, args = [], []
        if period:
            where.append("month = ?"), args.append(period)
        label = self.t("spending")
        if kind == "spending_by_store":
            clause = f"WHERE {where[0]}" if where else ""
            found = self.c.execute(f"SELECT COALESCE(store, '?') AS store, COUNT(DISTINCT receipt_id) AS n, SUM(price_cents) AS cents FROM v_spending {clause} "
                                   "GROUP BY 1 ORDER BY n DESC, cents DESC", args).fetchall()
            if not found:
                return self.told(self.t("stores_none"), (), "stats")
            rows = [{"text": r["store"], "sub": self.t("receipts_n" if r["n"] != 1 else "receipts_one", n=r["n"]) + f" · {self.money(r['cents'])}"} for r in found]
            many = self.t("receipts_n" if found[0]["n"] != 1 else "receipts_one", n=found[0]["n"])
            return self.told(self.t("stores_top", store=found[0]["store"], n=many, period=period or self.t("all_time")), rows, "stats")
        if kind == "last_shopping":
            trips = self.c.execute("SELECT receipt_id, MAX(purchased_on) AS day, COALESCE(store, '?') AS store, SUM(price_cents) AS cents FROM v_spending "
                                   "GROUP BY receipt_id ORDER BY day DESC, receipt_id DESC LIMIT 5").fetchall()
            if not trips:
                return self.told(self.t("stores_none"), (), "stats")
            last = trips[0]
            rows = [{"text": r["store"], "sub": f"{self.day(r['day'])} · {self.money(r['cents'])}"} for r in trips[1:]]
            head = self.t("last_trip", d=self.day(last["day"]), store=last["store"], money=self.money(last["cents"]))
            return self.told(head + (f" {self.t('before_that')}" if rows else ""), rows, "stats")
        if kind == "spending_by_category":
            clause = f"WHERE {where[0]}" if where else ""
            rows = [{"text": r["category"], "sub": self.money(r["cents"])} for r in self.c.execute(
                f"SELECT category, SUM(price_cents) AS cents FROM v_spending {clause} GROUP BY category ORDER BY cents DESC", args)]
            return self.told(self.t("by_category", period=period or self.t("all_time")), rows, "stats")
        known = [r["store"] for r in self.c.execute("SELECT DISTINCT store FROM receipts WHERE voided_at IS NULL AND store IS NOT NULL")]
        store = next((k for k in known if re.search(rf"\b{re.escape(k)}\b", self.request, re.I)), self.form.get("store"))
        if store:
            where.append("store LIKE ?"), args.append(f"%{store}%")
            label += " " + self.t("at", store=store)
        for key, words in CATEGORY_WORDS.items():
            if re.search(rf"\b(?:{words})\b", self.request, re.I):
                where.append("category = ?"), args.append(key)
                label += f" ({self.t('cat_' + key)})"
                break
        label += f", {period or self.t('all_time')}"
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        row = self.c.execute(f"SELECT COALESCE(SUM(price_cents), 0) AS cents, COUNT(DISTINCT receipt_id) AS n FROM v_spending {clause}", args).fetchone()
        if not row["n"]:
            return self.told(self.t("spent_none", what=label), (), "stats")
        return self.told(self.t("spent_one" if row["n"] == 1 else "spent", what=label, money=self.money(row["cents"]), n=row["n"]), (), "stats")

    def routine_query(self):
        first, last = find_past_range(self.request, self.today, self.week)
        known = self.tools.routines(self.person_id)
        if not known:
            return self.told(self.t("routine_none"), (), "routines")
        wanted = (self.form.get("product") or "").casefold()
        match = [r for r in known if wanted and (wanted in r["name"].casefold() or r["name"].casefold() in wanted)]
        rows = []
        for r in match or known:
            p = self.tools.routine_between(r, first, last)
            planned_text = "routine_of" if p["times_a_day"] == 1 else "routine_of_times"
            sub = self.t(planned_text, a=p["done"], b=p["planned_so_far"]) if p["planned_so_far"] else self.t("routine_no_plan")
            if p["percent"] is not None:
                sub += f" ({p['percent']} %)"
            if p["extra"]:
                sub += " " + self.t("routine_plus", n=p["extra"])
            if p["minutes"]:
                sub += " · " + (f"{p['minutes'] / 60:g} {self.t('hours')}" if p["minutes"] >= 60 else f"{p['minutes']} {self.t('minutes')}")
            rows.append({"text": r["name"], "sub": sub})
        head = self.t("routine_head", first=self.day(first.isoformat()), last=self.day(last.isoformat()))
        return self.told(head if match or not wanted else f"{self.t('routine_unknown', name=self.form['product'])} {head}", rows, "routines")

    def daily_routines_query(self):
        """Every routine set for all seven days of every week, for the person asked about or the one asking."""
        who = self.asked_person() or self.person_id
        today = self.today.isoformat()
        names = {r["id"]: r["nickname"] for r in self.c.execute("SELECT id, nickname FROM people")}
        rows = []
        for r in self.tools.routines(who):
            if set(r["days"].split(",")) != set("0123456") or r["weeks"] != "all" or (r["ends_on"] and r["ends_on"] < today):
                continue
            times = [s["name"] for s in routines.slots_of(r)] if r["slots"] else []
            sub = ", ".join(x for x in [r["start_time"] or ", ".join(times), names.get(r["person_id"]) if r["person_id"] != who else ""] if x)
            rows.append({"text": r["name"], **({"sub": sub} if sub else {})})
        name = names.get(self.person()) if self.person() else None
        if not rows:
            return self.told(self.t("daily_none_for", name=name) if name else self.t("daily_none"), (), "routines")
        return self.told(self.t("daily_head_for", name=name, n=len(rows)) if name else self.t("daily_head", n=len(rows)), rows, "routines")

    def facts(self, room: int | None = None) -> str:
        """What the AI may use: a short summary built by code from the family's own records, one part per page of the
        app (FACT_PAGES). A new page needs its own facts_ part, or the tests fail, so Yusri always knows about it.
        At most `room` characters (PLAN-D4), so the call fits the model's context."""
        lines = [f"Today is {self.today.isoformat()} ({self.today.strftime('%A')})."]
        family = self.c.execute("SELECT nickname AS name, born_on FROM people WHERE removed_at IS NULL ORDER BY nickname COLLATE NOCASE").fetchall()
        if family:
            lines.append("Family: " + ", ".join(p["name"] + (f" (child, born {p['born_on']})" if p["born_on"] else "") for p in family))
        for page in FACT_PAGES:
            if facts_for_me(page):
                lines += [x for x in getattr(self, f"facts_{page}")() if x]
        return "\n".join(fit_facts(lines, room or PROMPT_CHARS))

    def facts_photos(self) -> list[str]:
        count, featured = self.c.execute("SELECT count(*),COALESCE(sum(featured),0) FROM photos").fetchone()
        albums = self.c.execute("SELECT count(*) FROM photo_albums").fetchone()[0]
        return [f"Photo library: {count} photos, {featured} featured, {albums} albums. More → Settings → Photo screensaver manages them; device idle settings are local."]

    def photo_query(self):
        """Photo counts from code, private to a signed-in admin, with current management instructions."""
        count, featured = self.c.execute("SELECT count(*),COALESCE(sum(featured),0) FROM photos").fetchone()
        albums = self.c.execute("SELECT count(*) FROM photo_albums").fetchone()[0]
        text = self.t("photos_count", count=count, albums=albums, featured=featured)
        return self.told(text, [{"text": x} for x in HELP[self.lang]["photos"][1]], "photos")

    def next_up_query(self):
        """Exact next timed appointment from the household clock; only a signed-in calendar reader may see it."""
        if not pin.signed_in.get() or not pin.child_sees("calendar"):
            return self.reply("refused", self.t("child_never"))
        event = schedule.next_up(self.c, self.asked_person())["event"]
        if not event:
            text = self.t("no_timed")
            return self.told(text, (), "calendar")
        owners = self.joined([p["name"] for p in event["owners"]]) if event["owners"] else self.t("everyone")
        day = self.day(event["on"])
        text = self.t("next_event", title=event["title"], day=day, time=event["start_time"], owners=owners)
        rows = ([{"text": event["location"]}] if event["location"] else [])
        return self.told(text, rows, "calendar")

    def facts_stock(self) -> list[str]:
        out, stock = [], self.tools.stock()
        for kind in dict.fromkeys(s["category"] for s in stock):
            items = [f"{self.name(s['name'])} {number(s['quantity'])}" + (f", expires {s['expires_on']}" if s["expires_on"] else "") for s in stock if s["category"] == kind]
            out.append(f"In stock, {kind}: " + "; ".join(items[:40]))
        return out

    def facts_shop(self) -> list[str]:
        listed = [self.name(i["name"]) + (f" ({i['market']})" if i.get("market") else "") for i in self.tools.shopping()["items"] if i["status"] == "open"]
        return ["On the shopping list, with the market where each is bought: " + ", ".join(listed[:30]) if listed else "The shopping list is empty."]

    def facts_calendar(self) -> list[str]:
        return self.facts_agenda() + self.facts_imports()  # imported plans live in the calendar (F1)

    def facts_agenda(self) -> list[str]:
        names = {r["id"]: r["name"] for r in self.c.execute("SELECT id, nickname AS name FROM people")}
        who = lambda pid: f" for {names[pid]}" if pid in names else ""  # noqa: E731
        plan = self.tools.agenda(self.today, self.today + timedelta(days=13), None)
        events = [f"{d['date']}{' ' + e['start_time'] if e['start_time'] else ''} {e['title']}{who(e['person_id'])}" for d in plan["days"] for e in d["events"]]
        tasks = [f"{t['title']}{who(t['person_id'])}" + (f" due {t['due_on']}" if t["due_on"] else "") + (" (overdue)" if t["due_on"] and t["due_on"] < self.today.isoformat() else "")
                 for t in self.c.execute("SELECT title, due_on, person_id FROM tasks WHERE status = 'open' ORDER BY due_on IS NULL, due_on LIMIT 25")]
        return [("Appointments, next 14 days: " + "; ".join(events[:25])) if events else "No appointments in the next 14 days.",
                ("Open tasks: " + "; ".join(tasks)) if tasks else "No open tasks."]

    def facts_routines(self) -> list[str]:
        out, first = [], self.today.replace(day=1)
        for r in self.tools.routines(None):
            p = self.tools.routine_between(r, first, self.today)
            today = ""
            if routines.is_due(r, self.today):
                v = routines.day_view(self.c, r, self.today)
                today = f", today {v['done_count']} of {v['total']} done"
            out.append(f"Routine {r['name']}: this month {p['done']} of {p['planned_so_far']} planned days done{today}")
        return out

    def facts_kids(self) -> list[str]:
        out = []
        country = self.tools.country()
        out.append(f"The home's country is {country}. Yusri fills in a country's usual check-up schedule only where it has one "
                   f"(so far: {', '.join(kids.packs())}); the country here {'has one' if kids.pack(country) else 'has none, so a child starts with empty lists and the family adds its own lines or scans a booklet page'}.")
        for p in self.c.execute("SELECT id FROM people WHERE born_on IS NOT NULL").fetchall():
            child = kids.child_view(self.c, p["id"], self.today)
            if not child:
                continue
            name = lambda i: i["name_" + slot(self.lang)]  # noqa: E731
            waiting = [f"{name(i)} ({i['status']}, from {i['from']} until {i['until']})" for i in child["items"] if i["status"] in ("due", "book")]
            coming = [f"{name(i)} from {i['from']}" for i in child["items"] if i["status"] == "later"][:3]
            done = [f"{name(i)} on {i['done_on'] or i['last_done_on']}" for i in child["items"] if i["done_on"] or i["last_done_on"]][-4:]
            missed = sum(i["status"] == "missed" for i in child["items"])
            skipped = [name(i) + (f" ({i['skip_note']})" if i["skip_note"] else "") for i in child["items"] if i["status"] == "skipped"]
            out.append(f"Child {child['name']}, born {child['born_on']}: to book or due: {'; '.join(waiting) or 'nothing'}. Next: {'; '.join(coming) or 'nothing'}. "
                       f"Last done: {'; '.join(done) or 'nothing saved'}. Past with no date: {missed}. Not planned: {'; '.join(skipped) or 'nothing'}.")
        return out

    def facts_imports(self) -> list[str]:
        """Plans the family imported from files (F1), and what comes next from each, so 'when is the KITA closed?'
        has an answer."""
        out = []
        for s in self.c.execute("SELECT id, name FROM import_sources ORDER BY name"):
            rows = self.c.execute("SELECT title, starts_on, kind FROM imported_rows WHERE source_id = ? AND removed_at IS NULL AND choice <> 'skip' "
                                  "AND starts_on >= ? ORDER BY starts_on LIMIT 8", (s["id"], self.today.isoformat())).fetchall()
            if rows:
                out.append(f"From the imported plan {s['name']}: " + "; ".join(f"{r['starts_on']} {r['title']}" + (" (closed)" if r["kind"] == "closed" else "")
                                                                              for r in rows))
        return out

    def facts_waste(self) -> list[str]:
        s = waste.settings(self.c)
        names = {b["key"]: b["name_" + slot(self.lang)] for b in s["bins"]}
        days: dict[str, list[str]] = {}
        for r in self.c.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day >= ? ORDER BY day LIMIT 30", (self.today.isoformat(),)):
            days.setdefault(r["day"], []).append(names.get(r["bin"], r["bin"]))
        if not days:
            return ["No bin collection dates are saved."]
        remind = ", ".join(names[b["key"]] for b in s["bins"] if b.get("on")) or "none"
        return ["Bin collections: " + "; ".join(f"{d} {', '.join(b)}" for d, b in list(days.items())[:8]) + f". Reminders the day before for: {remind}."]

    def contract_query(self):
        """What the family saved under Contracts, from code: each one's price, its last day to cancel (or what is missing),
        or a paper's expiry. A contract named in the question is shown alone. Never for a child (pin.CHILD_NEVER)."""
        me = pin.signed_in.get()
        if me and me["child"]:
            return self.reply("refused", self.t("con_child"))
        data = contracts.listing(self.c, self.today)
        items = [i for i in data["items"] if i["status"] != "ended"]
        if not items:
            return self.told(self.t("con_none"), (), "contracts")
        asked = self.request.casefold()
        named = cost_question.which(self.request, family_names(self.c), [i for i in items if i["kind"] == "contract"], known_things(self.c)) or [
            i for i in items if any(len(w) >= 4 and w in asked for w in re.findall(r"\w+", (i["name"] + " " + (i["provider"] or "")).casefold()))]
        every = {1: "con_month", 3: "con_quarter", 6: "con_half", 12: "con_year"}
        rows = []
        for i in named or items:
            if i["kind"] != "contract":
                rows.append({"text": i["name"], "sub": self.t("con_expires", d=self.day(i["expires_on"]))})
                continue
            price = f"{self.money(i['price_cents'])} {self.t(every[i['every_months']])}" if i["price_cents"] is not None else None
            if i["status"] == "cancelled":
                when = self.t("con_cancelled", d=self.day(i["ends_on"])) if i["ends_on"] else self.t("con_cancelled_open")
            elif i["cancel_by"]:
                when = self.t("con_by", d=self.day(i["cancel_by"]))
            else:
                when = self.t("con_missing")
            rows.append({"text": i["name"], "sub": " · ".join(x for x in (price, when) if x)})
        if self.form.get("costs") and len(named) == 1 and named[0]["price_cents"] is not None:  # asked what one of them costs: that first
            price, _, when = rows[0]["sub"].partition(" · ")
            return self.told(f"{named[0]['name']}: {price}", [{"text": when}] if when else (), "contracts")
        head = self.t("con_head", m=self.money(data["per_month_cents"]), y=self.money(data["per_year_cents"]))
        return self.told(head, rows, "contracts")

    def bytes(self, n: int) -> str:
        for unit, size in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
            if n >= size:
                shown = f"{n / size:.1f}" if n < size * 10 else f"{n / size:.0f}"
                return (shown.replace(".", ",") if self.lang in DECIMAL_COMMA else shown) + " " + unit
        return f"{n} B"

    def country_query(self):
        """The home's country, its receipts' language and its currency, from the settings (no money, so a child may ask)."""
        code, sign = self.tools.country(), CURRENCIES[self.tools.currency()][0]
        if code not in COUNTRIES:
            return self.told(self.t("country_other", s=sign))
        return self.told(self.t("country", n=country_name(code, self.lang), l=self.t("lang_" + COUNTRIES[code][1]), s=sign))

    def devices_query(self):
        """On how many devices you're signed in, from code (#12). Only your own sign-ins, so a child may ask too."""
        me = pin.signed_in.get()
        if not me:
            return self.told(self.t("devices_none"))
        others = pin.devices(self.c, me["id"]) - 1
        return self.told(self.t("devices_here" if others <= 0 else "devices_one" if others == 1 else "devices_many", n=others))

    def storage_query(self):
        """How much room Yusri takes and where each part is, from code (#8): the same as Data and backup shows. Only
        for admins, never for a child: paths on the computer belong to whoever looks after it."""
        me = pin.signed_in.get()
        if me and me["child"]:
            return self.reply("refused", self.t("child_never"))
        role = me["role"] if me else (self.c.execute("SELECT role FROM people WHERE id = ?", (self.person_id,)).fetchone() or {"role": "admin"})["role"]
        if role != "admin":
            return self.told(self.t("storage_admin"))
        u = storage.usage(self.c, self.tools.data_dir)
        head = self.t("storage_head", total=self.bytes(u["total"]), free=self.bytes(u["disk"]["free"]), disk=self.bytes(u["disk"]["total"])) \
            if u["disk"] else self.t("storage_head_only", total=self.bytes(u["total"]))
        rows = [{"text": self.t("storage_folder"), "sub": u["folder"]}]
        for p in u["parts"]:
            if p["bytes"] or p["key"] in ("database", "backups"):
                label = self.t("storage_p_" + p["key"], n=p.get("count", 0), k=u["keep"])
                shown = p["path"] if p["key"] in ("database", "backups", "import", "exports") and p["path"] else None
                rows.append({"text": label, "sub": " · ".join(x for x in (self.bytes(p["bytes"]), shown) if x)})
        if u["copy_folder"]:
            rows.append({"text": self.t("storage_copy"), "sub": u["copy_folder"]})
        return self.told(head, rows, "data")

    def pricecheck_query(self):
        """Where the family could buy cheaper, from code (Price check): the saving a year and the products cheaper
        elsewhere, a product named in the question alone. Money, so never for a child (pin.CHILD_NEVER)."""
        me = pin.signed_in.get()
        if me and me["child"]:
            return self.reply("refused", self.t("child_never"))
        data = pricecheck.overview(self.c, self.today, self.tools.currency() == "EUR")
        cheaper = data["groups"]["cheaper"]
        if not cheaper:
            key = "pc_ask_none" if any(data["groups"].values()) else "pc_ask_maybe" if data["maybe"] else "pc_ask_euro" if data["why_empty"] == "euro_only" else "pc_ask_empty"
            return self.told(self.t(key, n=len(data["maybe"])), (), "pricecheck")
        asked = self.request.casefold()
        named = [r for r in cheaper if any(len(w) >= 4 and w in asked for w in re.findall(r"\w+", r["name"].casefold()))]
        rows = [{"text": self.name(r["name"]) or r["name"],
                 "sub": " · ".join(x for x in ((r["best"] or {}).get("market"), r["saving_year"] and self.t("pc_ask_year", n=r["saving_year"])) if x)}
                for r in (named or cheaper)[:8]]
        head = self.t("pc_ask_head", n=data["possible_year"]) if data["possible_year"] else self.t("pc_ask_head_small")
        return self.told(head, rows, "pricecheck")

    def facts_pricecheck(self) -> list[str]:
        """Price check: the products cheaper elsewhere, from the market data the family imported. Never for a child."""
        me = pin.signed_in.get()
        if me and me["child"]:
            return []
        data = pricecheck.overview(self.c, self.today, self.tools.currency() == "EUR")
        g = data["groups"]
        if data["why_empty"] == "euro_only":
            return ["Price check compares prices in euros only, and this home has no purchase in euros, so there is nothing to compare."]
        if not any(g.values()):
            return ["Price check: nothing to compare yet (no bought product is in the market data)." + (
                f" {len(data['maybe'])} products may be in the price list under a similar name: a person has to say so on Price check first." if data["maybe"] else "")]
        out = [f"Price check: {len(g['cheaper'])} bought products are cheaper elsewhere, {len(g['cheap'])} already bought cheaply, "
               f"{len(g['unclear'])} not comparable yet; possible saving about {data['possible_year']} a year if prices hold."]
        out += [f"{r['name']}: cheapest at {(r['best'] or {}).get('market')}" + (f", about {r['saving_year']} a year less" if r["saving_year"] else "") + "."
                for r in g["cheaper"][:15]]
        return out

    def facts_contracts(self) -> list[str]:
        """Contracts, papers and warranties (C1–C7), only what the family saved. Never for a child (pin.CHILD_NEVER)."""
        me = pin.signed_in.get()
        if me and me["child"]:
            return []
        data = contracts.listing(self.c, self.today)
        if not data["items"]:
            return ["No contracts, papers or warranties are saved."]
        out = [f"Contracts cost together {self.money(data['per_month_cents'])} a month, {self.money(data['per_year_cents'])} a year (running ones, today's prices)."]
        for i in data["items"][:40]:
            if i["kind"] == "contract":
                price = f"{self.money(i['price_cents'])} every {i['every_months']} month(s)" if i["price_cents"] is not None else "no price saved"
                last = f", last day to cancel {i['cancel_by']}" if i["cancel_by"] else ", last day to cancel unknown (the family hasn't added the term end or notice)"
                state = {"running": "", "cancelled": f", cancelled on {i['cancelled_on']}, ends {i['ends_on'] or 'date not saved'}" + ("" if i["confirmed"] else ", confirmation not received yet"),
                         "ended": f", ended {i['ends_on'] or ''}"}[i["status"]]
                out.append(f"Contract {i['name']} ({i['category']}{', ' + i['provider'] if i['provider'] else ''}): {price}{last if i['status'] == 'running' else ''}{state}.")
            else:
                out.append(f"{'Paper' if i['kind'] == 'paper' else 'Warranty'} {i['name']}: expires {i['expires_on']}.")
        return out

    def facts_statistics(self) -> list[str]:
        out = []
        months = self.c.execute("SELECT month, SUM(price_cents) AS cents FROM v_spending WHERE month IS NOT NULL GROUP BY month ORDER BY month DESC LIMIT 3").fetchall()
        if months:
            out.append("Spending by month: " + "; ".join(f"{r['month']} {self.money(r['cents'])}" for r in months))
        kinds = self.c.execute("SELECT category, SUM(price_cents) AS cents FROM v_spending GROUP BY category ORDER BY cents DESC LIMIT 6").fetchall()
        if kinds:
            out.append("Spending by category: " + "; ".join(f"{r['category']} {self.money(r['cents'])}" for r in kinds))
        shops = self.c.execute("SELECT store, SUM(price_cents) AS cents FROM v_spending GROUP BY store ORDER BY cents DESC LIMIT 5").fetchall()
        if shops:
            out.append("Spending by store: " + "; ".join(f"{r['store']} {self.money(r['cents'])}" for r in shops))
        return out

    def facts_products(self) -> list[str]:
        count = self.c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        regular = [self.name(r["name"]) for r in self.c.execute("SELECT name FROM products WHERE buying = 'regular' ORDER BY name LIMIT 25")]
        lines = [f"Saved products: {count}." + (f" Always kept at home: {', '.join(regular)}." if regular else "")]
        # The family's own categories, and which of them nobody has translated yet (More → Products → Names).
        own = categories.rows(self.c)
        if own:
            said = ", ".join(f"{r['name']} ({r['en']} | {r['de']})" for r in own[:25])
            waiting = [r["name"] for r in own if not r["source"]]
            lines.append(f"Your own product categories, as stored (English | German): {said}."
                         + (f" Not translated yet: {', '.join(waiting[:25])}." if waiting else "")
                         + " The six built-in ones (food, drinks, household, medicine, hygiene, other) Yusri translates itself.")
        # Stock translation lists every category, Yusri's own six included, so an answer never says one is missing.
        lines.append("The Names tab (More → Products → Names) lists every product name and every "
                     "category in English and German: your own, which anyone can correct, and Yusri's own six, which "
                     "are Yusri's words and only to read.")
        return lines

    def facts_purchases(self) -> list[str]:
        rows = self.c.execute("SELECT purchased_on, store, total_cents FROM receipts WHERE voided_at IS NULL ORDER BY purchased_on DESC, id DESC LIMIT 6").fetchall()
        return ["Latest receipts: " + "; ".join(f"{r['purchased_on']} {r['store'] or '?'} {self.money(r['total_cents'] or 0)}" for r in rows)] if rows else []

    def said(self) -> str:
        """What the model reads: the request, or with the question and answer before it, for a reply ("yes please",
        "why?", "sort them") or any question the AI answers soon after its own answer."""
        before = self.form.get("reply_to")
        if before and before.get("yes_no"):
            return (f"Earlier question: {before['question']}\nYour answer: {before['answer']}\n"
                    f"Their reply to your answer: {before['reply']}\n"
                    "If they said yes, give now, in full, what your answer offered (for example the list, sorted), and ask nothing. "
                    "If they said no, say in one short sentence that that's fine.")
        if before:
            return (f"Earlier question: {before['question']}\nThe answer they got: {before['answer']}\n"
                    f"Now they say: {before['reply']}\nThis builds on that answer: answer it from there (and from the data), in full.")
        earlier = self.form.get("earlier")
        if earlier:
            return (f"Earlier question: {earlier['question']}\nThe answer they got: {earlier['answer']}\n"
                    f"Now they ask: {self.request}\nUse the earlier answer only if this question builds on it; otherwise answer it on its own.")
        return self.request

    def advise(self):
        if medical(self.request):
            return self.reply("refused", self.t("out"))
        guide = "\n".join(f"{HELP[self.lang][t][0]} " + " ".join(HELP[self.lang][t][1]) for t in ("routines", "shopping", "stock"))
        data = self.facts(room_for(ADVISE, guide, self.said()))
        text = self.tools.write(ADVISE.format(language=LANG_WORD[self.lang], data=data, guide=guide), self.said())
        allowed = set(DIGITS.findall(data + " " + guide + " " + self.said()))
        unsure = [n for n in DIGITS.findall(text) if n not in allowed and n.replace(",", ".") not in allowed and n.replace(".", ",") not in allowed and len(n) > 1]
        if unsure or not text.strip() or invented_money(text, f"{data} {guide} {self.said()}"):
            return self.told(self.t("advice_unsure"), (), None)
        return self.reply("answer", text.strip(), [{"text": self.t("advice_note")}])

    def chat(self):
        if self.form.get("greeting"):  # fixed words, the same every time (GREETING)
            row = self.c.execute("SELECT nickname AS name FROM people WHERE id = ?", (self.person_id,)).fetchone() if self.person_id else None
            return self.told(self.t("hello_named", name=row["name"]) if row else self.t("hello"))
        if self.form.get("bare_reply"):
            return self.told(self.t("bare_reply"))
        if self.form.get("model_info"):  # from the settings: the AI can't know its own name or where it runs
            info = self.tools.ai_info()
            where = self.t("model_on_server", a=info["address"]) if info["where"] == "other" else self.t("model_here")
            return self.told(self.t("model_is", model=info["model"], where=where))
        if medical(self.request):
            return self.reply("refused", self.t("out"))
        data = self.facts(room_for(CHAT, self.said()))
        text = self.tools.write(CHAT.format(language=LANG_WORD[self.lang], data=data), self.said())
        if not text.strip() or invented_money(text, f"{data} {self.said()}"):
            return self.told(self.t("advice_unsure"))
        return self.reply("answer", text.strip(), [{"text": self.t("chat_note")}])

    def app_help(self):
        # The model may call a medical sentence that names Yusri "help" ("my son has a fever, what does Yusri say?"): then it would
        # write freely about it from the guide. Adding a medicine is about the app, and a help button carries no sentence.
        if not self.form.get("whole") and about_health(self.request):
            return self.reply("refused", self.t("out"))
        if self.form.get("topic") == "features":  # every feature, one line each, from the help in both languages
            return self.told(self.t("features"), [{"text": HELP[self.lang][t][0]} for t in FEATURE_TOPICS])
        topic = self.form.get("topic") if self.form.get("topic") in TOPICS else "general"
        first, steps = book(self.lang, self.in_app())[topic]
        status = self.training_status() if topic == "finetune" else []  # what is collected now, from code (ML8)
        whole = self.told(first, status + [{"text": step} for step in steps], OPENS.get(topic)) | {"guide": topic}
        if self.form.get("whole"):  # a help button: the whole topic
            return whole
        # A real question: the model answers it in a few sentences from the matching paragraphs of the guide, and
        # the paragraphs are shown under the answer. If they don't answer it: what the topic is about and the step that fits
        # best, and the rest of the topic folded away under it, so no answer is longer than a screen (HELP-1).
        found = guide_passages(self.lang, self.request, topic, app=self.in_app())
        near = next((step for name, _, step in found if name == topic), steps[0])
        short = self.reply("answer", f"{first} {near}", status + [{"text": self.t("guide_more")}] + [{"text": step} for step in steps if step != near], open_tab=OPENS.get(topic)) | {"guide": topic, "sources": True}
        if medical(self.request):  # "which medicine should Lena take in Yusri?": what the guide says, as it is written, and no word from the AI
            return short
        guide = "\n\n".join(f"{lead} {step}" for _, lead, step in found)
        try:
            text = self.tools.write(GUIDE.format(language=LANG_WORD[self.lang], guide=guide), self.request).strip()
        except ReaderError:
            return short
        allowed = set(DIGITS.findall(guide + " " + self.request))
        if not text or "NOT_IN_GUIDE" in text or invented_money(text, f"{guide} {self.request}") or any(n not in allowed and len(n) > 1 for n in DIGITS.findall(text)):
            return short
        return self.reply("answer", text, status + [{"text": self.t("guide_note")}] + [{"text": step} for _, _, step in found],
                          open_tab=OPENS.get(found[0][0] if found else topic)) | {"guide": found[0][0] if found else topic, "sources": True}

    def training_status(self) -> list[dict]:
        """Whether training data is collected and how much there is (ML8), counted by code. Never for a child."""
        me = pin.signed_in.get()
        if (me and me["child"]) or (self.person_id is not None and training.is_child(self.c, self.person_id)):
            return []
        if not training.is_on(self.c):
            return [{"text": self.t("training_is_off")}]
        n = training.counts(self.c, self.tools.data_dir)
        return [{"text": self.t("training_is_on", q=n["questions"], w=n["worth"]["ask"], r=n["receipts"], s=self.bytes(n["bytes"]))}]

    def prices(self):
        name = self.form.get("product")
        if not name:
            return self.told(self.t("which_product"))
        product = self.tools.find_product(name) or next(iter(self.c.execute(
            "SELECT * FROM products WHERE name LIKE ? ORDER BY id", (f"%{name}%",)).fetchall()), None)
        rows = self.tools.price_history(product["id"]) if product else []
        if not rows:
            return self.told(self.t("no_prices", name=name))
        return self.told(self.t("price", name=self.name(product["name"])),
                         [{"text": self.money(r["cents"]) + (f" / {r['per']}" if r["per"] else ""),
                           "sub": f"{self.day(r['purchased_on'])} · {r['store'] or '?'}"} for r in rows], "stats")


    def yusri_query(self):
        """A question about Yusri itself (yusri_questions): fixed words in the reader's language, the server's own
        address and start time, and for an admin a button to the page where it is done. No AI, nothing personal."""
        topic, words = self.form["about"], yusri_questions.TEXT[self.lang]
        info = self.tools.server_info()
        since, steps = info["since"], yusri_questions.STEPS[topic]
        if self.in_app() and topic in app_guide.ANSWERS:  # the app's own buttons
            (key, steps), words = app_guide.ANSWERS[topic], app_guide.TEXT[self.lang]
        else:
            key = topic
        said = words[key].format(host=info["host"], since=f"{self.day(since.date().isoformat())}, {since:%H:%M}")
        rows = [{"text": words[step].format(url=info["url"], host=info["host"])} for step in steps]
        if topic == "connected":
            if info["ai"]:  # not checked yet, in the first seconds after a start: nothing is said about it
                said += "" if info["ai"]["ok"] is None else " " + words["ai_ok" if info["ai"]["ok"] else "ai_away"].format(a=info["ai"]["address"])
            elif yusri_questions.asks_ai_server(self.request):
                said += " " + words["ai_here"]
        return self.told(said, rows, yusri_questions.OPENS.get(topic) if self.is_admin() else None)

    def is_admin(self) -> bool:
        """Whether the asker has the admin pages: signed in as an admin, or in a home without sign-in the chosen person."""
        me = pin.signed_in.get()
        if me:
            return me["role"] == "admin" and not me["child"]
        row = self.c.execute("SELECT role FROM people WHERE id = ?", (self.person_id,)).fetchone()
        return bool(row and row["role"] == "admin")

    def waste_query(self):
        """Bin days from the saved calendar: on the days asked about, or the next ones, for the bins named or all."""
        bins = waste.settings(self.c)["bins"]
        named = waste.bins_named(self.request, bins)
        rows = [dict(r) for r in self.c.execute("SELECT day, bin FROM waste_pickups WHERE removed_at IS NULL AND day >= ? ORDER BY day",
                                                (self.today.isoformat(),))]
        if not rows:
            return self.told(self.t("waste_none"), (), "waste")
        names = {b["key"]: b["name_" + slot(self.lang)] for b in bins}
        order = [b["key"] for b in bins]
        days: dict[str, list[str]] = {}
        for r in rows:
            if not named or r["bin"] in named:
                days.setdefault(r["day"], []).append(r["bin"])
        joined = lambda keys: self.joined([names.get(k, k) for k in sorted(set(keys), key=lambda k: order.index(k) if k in order else 99)])  # noqa: E731
        def when(iso: str) -> str:
            soon = {0: f" ({self.t('is_today')})", 1: f" ({self.t('is_tomorrow')})"}.get((date.fromisoformat(iso) - self.today).days, "")
            return f"{waste.WEEKDAY_NAMES[self.lang][date.fromisoformat(iso).weekday()]} {self.day(iso)}{soon}"
        span = find_range(self.request, self.today, self.week)
        if span:
            first, last = span
            found = [(d, k) for d, k in days.items() if first.isoformat() <= d <= last.isoformat()]
            a, b = when(first.isoformat()), when(last.isoformat())
            if not found:
                what = joined(named) if named else self.t("waste_any")
                return self.told(self.t("waste_on_none_one" if first == last else "waste_on_none", b=what, first=a, last=b), (), "waste")
            head = self.t("waste_on_one" if first == last else "waste_on", first=a, last=b)
            return self.told(head, [{"text": joined(k), "sub": when(d)} for d, k in found], "waste")
        coming = list(days.items())[:4]
        if not coming:
            return self.told(self.t("waste_on_none", b=joined(named), first=when(self.today.isoformat()), last="…"), (), "waste")
        d, keys = coming[0]
        firsts = {k: next(x for x, ks in days.items() if k in ks) for k in named if any(k in ks for ks in days.values())}
        if len(firsts) > 1:  # "paper and general waste": each bin its own next day, never one day for both
            each = sorted(firsts.items(), key=lambda kv: kv[1])
            head, rows = self.t("waste_next_each"), [{"text": joined([k]), "sub": when(x)} for k, x in each]
        else:
            head = self.t("waste_next_bin", b=joined(named), d=when(d)) if named else self.t("waste_next", d=when(d), b=joined(keys))
            rows = [{"text": joined(k), "sub": when(x)} for x, k in coming[1:]]
            head += f" {self.t('waste_then')}" if rows else ""  # the rows are the collections after the next one
        if re.search(r"\bwer\b|\bwho\b", self.request, re.I):  # who puts them out is a setting
            ids = waste.who(waste.settings(self.c))
            who = [r["name"] for i in ids for r in [self.c.execute("SELECT nickname AS name FROM people WHERE id = ?", (i,)).fetchone()] if r]
            putters = who[0] if len(who) == 1 else ", ".join(who[:-1]) + " " + self.t("and") + " " + who[-1] if who else ""
            head = (self.t("waste_who" if len(who) == 1 else "waste_who_many", n=putters) if who else self.t("waste_who_family")) + " " + head
        return self.told(head, rows, "waste")

    def kids_query(self):
        """A child's lines from the Children page: what's due or to book, and what comes next, for the child and the
        kind named, or every child. Dates only: whether a check or a vaccine is needed is the doctor's call."""
        children = self.c.execute("SELECT id, nickname AS name FROM people WHERE born_on IS NOT NULL ORDER BY born_on").fetchall()
        if not children:
            return self.told(self.t("kids_none_saved"), (), "kids")
        named = [ch for ch in children if re.search(rf"\b{re.escape(ch['name'].casefold())}\b", self.request.casefold())]
        asked_for = re.search(r"\b(?:bei|von|für|fuer|for|of|has|hat)\s+([A-ZÄÖÜ][\wäöüß]+)", self.request)
        if not named and asked_for and asked_for[1].casefold() not in {"der", "die", "das", "dem", "den", "the", "my", "meine", "meinem", "unserem", "unsere"}:
            return self.told(self.t("kids_not_listed", n=asked_for[1]), (), "kids")  # never someone else's list
        kinds = [k for k, words in KIDS_KINDS.items() if words.search(self.request)]
        rows = []
        span = find_range(self.request, self.today, self.week)
        if span and not kinds:  # "what do the kids have this week": their own calendar entries first
            first, last = span
            for ch in named or children:
                plan = self.tools.agenda(first, last, ch["id"])
                theirs = lambda x: x.get("person_id") == ch["id"] or f",{ch['id']}," in (x.get("for_ids") or "")  # noqa: E731
                for day in plan["days"]:
                    for x in [*day["events"], *day["tasks"]]:
                        if theirs(x) and not x.get("later"):
                            rows.append({"text": f"{x['title']} ({ch['name']})", "sub": self.day(day["date"]) + (f" {x['start_time']}" if x.get("start_time") else "")})
        for ch in named or children:
            child = kids.child_view(self.c, ch["id"], self.today)
            items = [i for i in child["items"] if not kinds or i["kind"] in kinds]
            if not items:
                continue  # no list of that kind for this child
            name = lambda i: i["name_" + slot(self.lang)]  # noqa: E731
            waiting = [i for i in items if i["status"] in ("due", "book")]
            later = [i for i in items if i["status"] == "later"][:2]
            for i in waiting + later:
                window = self.day(i["from"]) + (f" – {self.day(i['until'])}" if i["until"] and i["until"] != i["from"] else "")
                rows.append({"text": f"{name(i)} ({child['name']})", "sub": f"{self.t('kid_' + i['status'])} · {window}"})
            if not waiting and not later:
                rows.append({"text": child["name"], "sub": self.t("kids_nothing")})
        return self.told(self.t("kids_span", first=self.day(span[0].isoformat()), last=self.day(span[1].isoformat())) if span and not kinds and rows
                         else self.t("kids_head") if rows else self.t("kids_nothing"), rows, "kids")

    def joined(self, names: list[str]) -> str:
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {self.t('and')} " + names[-1]


# Every page of the app, in the order the AI reads about them. Each has a facts_ part in Answers.
# How much a written answer's call may hold, in characters (PLAN-D4): the larger context size the reader sends
# (receipts.CONTEXT_SIZES) less the answer (260 tokens, Reader.write) and the template, at receipts.CHARS_PER_TOKEN.
# A home with many products or categories passed the old 4096 tokens and Ollama refused the question; the facts now
# get what the prompt, the guide and the question leave of this, and are cut to fit (fit_facts).
PROMPT_CHARS = (CONTEXT_SIZES[-1] - 260 - CONTEXT_SPARE) * CHARS_PER_TOKEN
CUT_MARK = " … (more not listed)"


def room_for(*parts: str) -> int:
    """What the facts may take beside these parts of the same call."""
    return max(PROMPT_CHARS - sum(len(x) for x in parts), 1000)


def fit_facts(lines: list[str], budget: int = PROMPT_CHARS) -> list[str]:
    """The facts, short enough for the model: while they are too long, the longest line is cut to half at the end of a
    list item and says that more is not listed. Every page keeps its line, so no part of the app drops out of what Yusri
    knows, and the lines that are short already (today's date, the family) are never touched."""
    lines = list(lines)
    while sum(len(x) + 1 for x in lines) > budget:
        i = max(range(len(lines)), key=lambda n: len(lines[n]))
        line = lines[i].removesuffix(CUT_MARK)
        half = line[:max(len(line) // 2, 40)]
        cut = max(half.rfind("; "), half.rfind(", "))
        shorter = (half[:cut] if cut > 20 else half) + CUT_MARK
        if len(shorter) >= len(lines[i]):
            break  # nothing more to cut: every line is already short
        lines[i] = shorter
    return lines


FACT_PAGES = ["photos", "calendar", "routines", "kids", "waste", "contracts", "stock", "shop", "statistics", "products", "purchases", "pricecheck"]
# What a child never gets, in Ask's background facts too (pin.CHILD_NEVER): money, contracts and the Children page.
CHILD_NEVER_FACTS = {"photos", "kids", "statistics", "purchases", "contracts", "pricecheck"}
# The page a parent sets a child's level on (pin.LEVELS), for the facts that belong to one.
FACT_LEVEL_PAGE = {"calendar": "calendar", "routines": "routines", "waste": "bins", "stock": "stock", "shop": "shopping", "products": "products"}


def facts_for_me(page: str) -> bool:
    """Whether the person signed in may have a page's facts given to the AI: a grown-up always, a child never money or
    the Children page, and only the pages a parent left visible (pin.child_sees)."""
    me = pin.signed_in.get()
    if page == "photos":
        return bool(me and not me["child"] and me["role"] == "admin")
    if me and me["child"] and page in CHILD_NEVER_FACTS:
        return False
    if not (me and me["child"]):
        area = FACT_LEVEL_PAGE.get(page)
        return area is None or pin.child_sees(area)
    return page in FACT_LEVEL_PAGE and pin.child_sees(FACT_LEVEL_PAGE[page])  # a page not listed here: never


# Ask's own answers follow the same rules as the pages (pin.CHILD_NEVER, LEVELS): a child never gets money, contracts
# or the Children page, and only the pages a parent left visible. Every action is listed: a new one fails the tests
# until it says which page it belongs to (None: no page's data, such as help or adding to the list).
ACTION_PAGE = {"photo_query": "photos", "pantry_add": None, "pantry_use": None, "pantry_note": None, "pantry_query": "stock", "medicine_add": None,
               "medicine_dispose": None, "medicine_query": "stock", "shopping_add": None, "shopping_query": "shop", "task_add": None,
               "task_query": "calendar", "event_add": None, "calendar_query": "calendar", "next_up_query": "calendar", "report": "statistics",
               "routine_query": "routines", "daily_routines_query": "routines", "waste_query": "waste", "kids_query": "kids", "contract_query": "contracts",
               "storage_query": "data", "devices_query": None, "country_query": None, "pricecheck_query": "pricecheck",
               "app_help": None, "advise": None, "chat": None, "yusri_query": None}


for _lang, _words in TEXT_EXTRA.items():  # French, Spanish and Arabic answers; a key missing there reads English
    TEXT[_lang] = {**TEXT["en"], **_words}


def ask_language(lang: str) -> str:
    """The language Ask answers in: one it has words and help for, otherwise English (Hadi, 13 Dec 2026: a language
    without its own words reads English, never an error)."""
    return lang if lang in TEXT and lang in HELP else "en"


def told(conn, text: str) -> bool:
    """Whether a sentence tells something about a person (stock_question.told), with the names of this home."""
    return stock_question.told(text, family_names(conn), medical, about_health, known_things(conn))


def family_names(conn) -> list[str]:
    return [r["name"] for r in conn.execute("SELECT nickname AS name FROM people WHERE removed_at IS NULL")]


def home_goods(conn) -> frozenset[str]:
    """What this home calls its things, without its medicine: "Clarkys nicht vergessen" is something to buy."""
    return goods.own_things([r["name"] for r in conn.execute("SELECT name FROM products WHERE category != 'medicine'")])


def known_things(conn) -> frozenset[str]:
    """What this home has in stock or bought before, by the names it uses for it: a sentence with one of these is surely about a thing."""
    names = lambda sql: [r["name"] for r in conn.execute(sql)]  # noqa: E731
    return goods.own_things(names("SELECT name FROM products"), names("SELECT raw_name AS name FROM aliases"))


def answer(conn, form: dict, text: str, lang: str, person_id: int | None, today: date, tools) -> dict:
    """The answer, and under one that is none, or under the AI's own words about somebody's health, the line for an emergency."""
    line, action = emergency.LINE[ask_language(lang)], form.get("action")
    # A short reply ("yes please", "sort them by time") stands behind the question before it in `text`, and tells nothing of its own.
    reply = (form.get("reply_to") or {}).get("reply")
    tells = stock_question.breaks_in(reply, family_names(conn), medical, about_health) if reply is not None else told(conn, text)
    # The AI has no word about somebody who may be unwell: the real model said "Gib Mia jetzt eine Banane" (31 Dec 2026). Yusri's own words and the line instead.
    if tells and action in CONVERSATION and (about_health(text) or stock_question.worry(text)) and stock_question.about_somebody(stock_question.clean(reply or text), family_names(conn)):
        form = {"action": "out_of_scope"} | {k: form[k] for k in ("stays", "follows") if k in form}
        action = "out_of_scope"
    said = _answer(conn, form, text, lang, person_id, today, tools)
    if form.get("urgent"):
        return said | {"call": True}
    if form.get("stays"):  # behind a call for help, over whatever comes now
        return said | {"call": True, "text": f"{said['text']} {line}" if said["kind"] == "refused" else f"{line}\n\n{said['text']}"}
    if not tells:
        return said
    if said["kind"] == "refused":
        return said | {"text": f"{said['text']} {line}"}
    # Over every other form and answer too, whatever the AI took the sentence for ("We drove into a tree" as a task): the line stood there
    # while it was thinking, and what was shown once is not taken away. Without it go good news in the AI's own words, and what code
    # answers by its exact words ("You are too slow").
    # An appointment or a task with its day, taken for one by the AI, and no word of danger in it: 57 of 138 everyday sentences, and none of 250 that need
    # the line (the proof test).
    if action in ("event_add", "task_add") and stock_question.with_a_day(stock_question.clean(text)) and not stock_question.in_danger(stock_question.clean(text)) and not medical(text):
        return said
    if action in CODE_ACTIONS and action not in stock_question.PLANS:
        return said
    if action not in ("chat", "advise") or about_health(text) or stock_question.worry(text):
        return said | {"text": f"{line}\n\n{said['text']}"}  # above the AI's words: under a long answer nobody would see it
    return said


def line_for(conn, text: str, lang: str) -> str | None:
    """The line for an emergency, when a sentence tells something about a person: shown while the AI still thinks. No AI, and nothing is kept."""
    return emergency.LINE[ask_language(lang)] if told(conn, text) else None


def away(conn, text: str, lang: str, stays: bool = False) -> dict | None:
    """What a sentence about a person gets when the AI is off, busy or gave nothing usable; None for any other sentence."""
    lang = ask_language(lang)
    return Answers.reply("refused", f"{emergency.AWAY[lang]} {emergency.LINE[lang]}") | ({"call": True} if stays else {}) if stays or told(conn, text) else None


def _answer(conn, form: dict, text: str, lang: str, person_id: int | None, today: date, tools) -> dict:
    lang = ask_language(lang)
    action = form.get("action")
    worker = Answers(conn, form, text, lang, person_id, today, tools)
    if action not in FORMS and action not in CODE_ACTIONS:
        if form.get("urgent"):
            return worker.reply("refused", emergency.TEXT[lang], [{"text": emergency.STAY[lang]}] if form.get("behind") else ())
        # The medical words only for a medical request: the model files anything it does not know under out_of_scope.
        return worker.reply("refused", worker.t("out") if form.get("medical") or medical(text) or DOSE.search(text) else yusri_questions.TEXT[lang]["outside"])
    page = ACTION_PAGE.get(action)
    if page and not facts_for_me(page):  # a child asking about money, contracts, check-ups or a hidden page
        return worker.reply("refused", worker.t("child_never"))
    return getattr(worker, action)()
