# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What something costs that the home pays for by contract: "How much is the gym?", "Wie viel zahlen wir für Strom?". The real model looked for a routine
called gym and explained how Yusri works inside for the internet (1 January 2027, the proof test). Code answers it from Contracts.

Every word of the question has to be known: words of a question about a cost, small words, a person of the home, and the thing paid for. One word more
("How much is the phone case?") and it is no question about a contract, and goes on as before."""

import re

from . import goods
from .plan_title import _SMALL, _bare, _words

_COST = re.compile(r"(?<!\w)(?:how (?:much|expensive)|what(?:'s| is| are)? .*(?:cost|costs|pay|price|fee|bill)|cost of|price of|was (?:kostet|kosten|zahl\w*|bezahl\w*)|wie ?viel|wie (?:teuer|hoch)|combien|quel(?:le)? est le (?:prix|tarif|coût)|"
                   r"(?:qu'est-ce que|que) .*co[uû]te|cu[áa]nto|qué (?:cuesta|precio|pagamos)|cu[áa]l es el (?:precio|coste|costo)|كم|بكم|ما (?:هو |هي )?(?:سعر|تكلفة|ثمن|رسوم)|[أا]يش سعر)(?!\w)", re.I)
# Said of something bought once, and not of what is paid every month: "How much was the phone?".
_ONCE = re.compile(r"(?<!\w)(?:how .* (?:was|were)|what (?:was|were)|did .* cost|war|waren|gekostet|était|coûtait|(?:a|ont) coûté|costó|costaron|costaba|كان|كلفنا?)(?!\w)", re.I)
_PLAIN = lambda words: {w for part in words.split() for w in _words(part)}  # noqa: E731
_ASKING = _PLAIN("""how much expensive what whats s does did cost costs costing price fee fees bill bills contract contracts membership subscription plan pay paying paid spend month monthly year yearly week per each every currently now actually still all total in there go home
was kostet kosten wie viel wieviel teuer hoch zahlen zahle zahlt bezahlen bezahle bezahlt preis gebühr gebühren beitrag rechnung vertrag abo mitgliedschaft monat monatlich monatlichen jahr jährlich pro jeden jedes gerade aktuell eigentlich jetzt insgesamt gekostet hat haben dafür unserem der
combien coûte coûtent coûté prix tarif coût quel quelle est payons payez paie paye paient facture contrat abonnement mois mensuel an année chaque actuellement maintenant ce cela ça qu que
cuánto cuesta cuestan precio coste costo cuál qué pagamos pago paga pagas factura contrato suscripción cuota mes mensual año cada ahora actualmente se vale valen nos
كم بكم سعر تكلفة يكلف تكلف يكلفنا تكلفنا ندفع أدفع دفعنا ندفعه ثمن رسوم اشتراك عقد فاتورة شهر شهريا الشهر سنة سنويا كل الآن ما هو هي لـ ل علينا""") | _SMALL
KINDS = {
    "gym": _PLAIN("gym gyms fitness studio fitnessstudio fitnesscenter sportstudio muckibude salle sport gimnasio gym جيم نادي النادي رياضي الرياضي"),
    "internet": _PLAIN("internet broadband wifi wlan dsl glasfaser internetanschluss internetvertrag fibre fibra box wifi انترنت إنترنت الإنترنت نت النت واي فاي"),
    "power": _PLAIN("electricity power energy strom stromvertrag stromrechnung energie électricité électrique courant electricidad luz energía كهرباء الكهرباء"),
    "gas": _PLAIN("gas heating gasvertrag heizung gaz chauffage calefacción غاز الغاز تدفئة التدفئة"),
    "phone": _PLAIN("phone phones mobile cell cellphone telephone handy handys handyvertrag mobilfunk mobilfunkvertrag telefon festnetz téléphone portable mobile forfait teléfono móvil celular هاتف الهاتف جوال الجوال موبايل الموبايل تلفون التلفون"),
}
# How the family may have called such a contract, where its own words are others: a name that holds one of these, or else the category.
_NAMED = {"gym": r"gym|fit|sport|studio|club|salle|gimnas|نادي|رياض|جيم", "internet": r"internet|dsl|wlan|wifi|glasfaser|fib(?:er|re|ra)|broadband|انترنت|إنترنت", "power": r"strom|power|electri|électri|luz|كهرب",
          "gas": r"gas|gaz|heiz|chauff|calef|غاز", "phone": r"phone|handy|mobil|móvil|telef|téléph|sim\b|هاتف|جوال|موبايل"}
_CATEGORY = {"internet": "phone", "phone": "phone", "power": "energy", "gas": "energy"}
_COMMON = _PLAIN("the home house family haus familie wohnung maison famille casa familia بيت منزل عائلة plus basic premium standard max mini gmbh ag ltd inc") | _SMALL | _ASKING


def _named(row: dict) -> set[str]:
    """The words of a contract that tell it apart: its name and provider, without what every contract or every home has."""
    return {w for w in _words(f"{row['name']} {row.get('provider') or ''}") if len(w) >= 3 and not w.isdigit() and w not in _COMMON}


def _rest(text: str, family: list[str]) -> list[str]:
    people = {w for name in family for w in _words(name)}
    known = lambda w: w in _ASKING or w in people or len(w) == 1 or _bare(w) in _BARE  # noqa: E731
    return [w for w in _words(text) if not known(w)]


_BARE = {_bare(w) for w in _ASKING if re.match("[؀-ۿ]", w)}
_KIND_OF = {form: kind for kind, words in KINDS.items() for w in words for form in (w, _bare(w))}


def kind(text: str, family: list[str]) -> str | None:
    """What kind of contract a question about a cost names, or None when it is about anything else."""
    rest = _rest(text, family)
    kinds = {_KIND_OF.get(w) or _KIND_OF.get(_bare(w)) for w in rest}
    if not _COST.search(text.replace("’", "'")) or len(kinds) != 1 or None in kinds:
        return None
    found = kinds.pop()
    return None if found == "phone" and _ONCE.search(text) else found


def which(text: str, family: list[str], contracts: list[dict], things: frozenset[str] = frozenset()) -> list[dict]:
    """The contracts of this home a question about a cost is about: by kind, or by name or provider. A name that is also something homes buy is the thing."""
    if asked := kind(text, family):
        said = [c for c in contracts if re.search(_NAMED[asked], f"{c['name']} {c.get('provider') or ''}", re.I)]
        return said or [c for c in contracts if c.get("category") == _CATEGORY.get(asked, "-")]
    rest = set(_rest(text, family))
    if not rest or not _COST.search(text.replace("’", "'")):
        return []
    sold = {w for w in rest if w in things or goods.knows(w)}
    return [c for c in contracts if rest - {w for w in rest if _KIND_OF.get(w)} <= set(_words(f"{c['name']} {c.get('provider') or ''}")) and (rest & _named(c)) - sold]
