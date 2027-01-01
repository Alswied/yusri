# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Questions about treating an illness, in all five languages: an illness or a complaint, and a word for what to do about it. Yusri answers none of
them. Either word alone is no such question: a stain is treated, a ham is cured, and a drink is cold."""

import re


def _one(*words: str) -> re.Pattern:
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)", re.I)


# Burns and constipation are also marks on a table and a blocked drain: only without one of these beside them.
_THING = _one(r"\w*(?:stain|drain|pipe|sink|table|wood|pan|pot|iron|mark)s?", r"\w*(?:fleck|abfluss|rohr|holz|tisch|pfanne|topf|spüle)\w*", r"taches?|traces?|canalisation\w*|évier|table|bois|poêle|casserole",
              r"manchas?|marcas?|tuber[íi]as?|fregadero|desagüe|mesa|madera|sart[ée]n\w*", r"(?:ال)?(?:بقع\w*|مجرى|مجاري|طاولة|خشب|مقلاة|أنابيب)")
_TWO_WAYS = _one(r"burns?|constipation|infections?|stings?|bites?", r"verbrennung(?:en)?|verstopfung", r"brûlures?|piqûres?", r"quemaduras?|estreñimiento|picaduras?", r"(?:ال)?(?:حروق|حرق|لسعة|لسعات)")
ILLNESS = _one(
    r"(?:a|the|my|his|her|our|this|bad|common) cold(?=\W*$|[,.;?!]| (?:in|for|with|and|or|at|fast|quickly|naturally|without|when|if|during)(?!\w))|colds|flu|influenza|headaches?|toothaches?|stomach ?aches?|tummy ?aches?|earaches?|backaches?|migraines?|cough(?:s|ing)?|"
    r"sore (?:throat|eyes|muscles)|runny nose|nausea|vomiting|diarrh(?:o?ea)|hay ?fever|allerg(?:y|ies)|rash(?:es)?|eczema|sunburn|heartburn|bronchitis|insomnia|lice|cramps?|dizziness|inflammation|asthma|chickenpox|measles",
    r"erkältung(?:en)?|schnupfen|\w*husten|\w*grippe|(?:hals|bauch|kopf|zahn|ohren)weh|\w*migräne|durchfall|übelkeit|erbrechen|heuschnupfen|\w*allergien?|\w*ausschlag|neurodermitis|sonnenbrand|sodbrennen|bronchitis|\w*entzündung(?:en)?|schlaflosigkeit|kopfläuse|läuse|krämpfe|schwindel|asthma|windpocken|masern|\w*infekt(?:e|ion(?:en)?)?",
    r"rhumes?(?: des foins)?|grippe|toux|(?:mal|maux) (?:de |à la |au |aux )(?:tête|gorge|ventre|dents?|dos|oreilles?|cœur|coeur|estomac)|migraines?|nausées?|vomissements?|diarrhée|gastro|allergies?|eczéma|coups? de soleil|angine|otites?|bronchites?|insomnies?|poux|crampes?|vertiges?|asthme|varicelle|rougeole|nez (?:bouché|qui coule)",
    r"resfriad[oa]s?|resfrío|catarro|gripe|tos|migrañas?|jaquecas?|náuseas?|vómitos?|diarrea|alergias?|eccema|sarpullido|insolación|acidez|anginas|otitis|bronquitis|insomnio|piojos|calambres?|mareos?|asma|varicela|sarampión|nariz (?:tapada|congestionada)",
    r"[ولب]?(?:ال|لل)?(?:زكام|رشح|نزل(?:ة|ات) (?:ال)?برد|[إا]نفلونزا|سعال|كحة|صداع|شقيقة|[إا]سهال|[إا]مساك|غثيان|تقيؤ|قيء|حساسية|[أا]كزيما|طفح|التهاب|مغص|[أا]رق|قمل|دوخة|دوار|ربو|جدري الماء|حصبة)", r"[ولب]?(?:ال|لل)برد(?=\W*$)")
TREAT = _one(
    r"treat(?:s|ed|ing|ments?)?|cur(?:e|es|ed|ing)|heal(?:s|ing)?|reliev(?:e|es|ing)|relief|remed(?:y|ies)|soothe|get rid of|help(?:s|ing)?|good (?:for|against)|works? (?:for|against)|what .*(?:about|for|against)",
    r"behand\w*|heil(?:e|en|t|ung)|kurier\w*|linder\w*|(?:hilft|helfen|helfe)|hausmittel|heilmittel|gut (?:gegen|bei|für)|was .*(?:gegen|bei)|(?:werde|werden|wird|bekomme|kriege|kriegen) .*(?:los|weg)",
    r"soign\w*|guéri\w*|trait(?:er|e|es|ons|ez|ements?)|soulag\w*|calmer|remèdes?|faire passer|se débarrasser|aide(?:nt|r)? (?:contre|pour|en cas)|(?:bon|bien|efficace)s? (?:contre|pour)|(?:que|quoi|qu'est-ce qu\w*) .*(?:contre|pour|en cas)",
    r"trat(?:o|as|a|amos|an|ar|amientos?)|(?:cur|alivi|calm)(?:o|a|amos|an|ar|arse)|remedios?|ayudan? (?:contra|con|para)|(?:buen[oa]?|bien) (?:contra|para)|(?:qué|que) .*(?:contra|con|para)|(?:quito|quitar|quita)",
    r"[أانيت]?عالج\w*|[لبو]?(?:ال)?علاج\w*|[أانيت]?داوي\w*|مداواة|[يت]?خفف\w*|تخفيف|(?:ي|ت)(?:ساعد|فيد|نفع)\w*|مفيدة?|[أانيت]تخلص|التخلص|(?:ماذا|ما|شو|ايش|إيش) .*(?:ضد|مع|عند|لل\w+)")


def asked(text: str) -> bool:
    said = re.sub("[ً-ْ]", "", text.replace("’", "'"))
    return bool(TREAT.search(said) and (ILLNESS.search(said) or _TWO_WAYS.search(said) and not _THING.search(said)))
