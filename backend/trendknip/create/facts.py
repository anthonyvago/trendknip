"""What kind of video a prompt asks for, and the facts that the user gives in it.

By rules, like the rest of understanding. Only what stands in the prompt is a fact: what the
rules cannot place is asked for, never made up.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from .look import Part

Kind = Literal["story", "ad", "invitation", "announcement"]
Missing = Literal["name", "what", "when"]
Tongue = Literal["en", "nl"]


class Facts(Part):
    """All in the words of the user, in the language of the prompt."""

    name: str = Field(default="", max_length=80)
    #: "is a bakery", "teaches new users how to ...": what follows the name.
    does: str = Field(default="", max_length=300)
    #: The same said by the company: "bake fresh bread", with "we" in front.
    we: str = Field(default="", max_length=300)
    #: What somebody learns or can do with it: "edit your photos".
    skill: str = Field(default="", max_length=200)
    result: str = Field(default="", max_length=200)
    audience: str = Field(default="", max_length=120)
    offer: str = Field(default="", max_length=160)
    where: str = Field(default="", max_length=120)
    when: str = Field(default="", max_length=120)
    #: A website or telephone number.
    contact: str = Field(default="", max_length=120)
    proof: str = Field(default="", max_length=160)


_KINDS: tuple[tuple[Kind, str], ...] = (
    ("invitation", r"invitation|invite|uitnodiging|uitnodigen"),
    ("announcement", r"announcement|announce|announcing|aankondiging|aankondigen"),
    (
        "ad",
        r"ads?|adverts?|advertisements?|advertising|commercials?|promos?|promotion(?:al)?|promote|"
        r"reclame\w*|advertentie\w*|promotie\w*|promoten|promofilm\w*|wervende?",
    ),
)
#: "A story about an ad" is a story.
_STORY = re.compile(r"\b(?:story|stories|verhaal|verhalen|verhaaltje)\b", re.IGNORECASE)

#: Somebody who names something of their own wants it to be seen: "my new company called X".
_OWN = re.compile(
    r"\b(?:my|our|mijn|ons|onze)\s+(?:[\w-]+\s+){0,3}?"
    r"(?:company|business|shop|store|startup|brand|app|service|course|agency|studio|salon|"
    r"restaurant|website|webshop|bedrijf|zaak|winkel|merk|dienst|cursus|bureau|praktijk)\b"
    r"[^.!?]{0,40}?\b(?:called|named|genaamd|heet|(?:met de naam))\b",
    re.IGNORECASE,
)


def kind_of(prompt: str) -> Kind:
    for kind, words in _KINDS:
        found = re.search(rf"\b(?:{words})\b", prompt, re.IGNORECASE)
        story = _STORY.search(prompt)
        if found and not (story and story.start() < found.start()):
            return kind
    if _OWN.search(prompt) and not _STORY.search(prompt):
        return "ad"
    return "story"


# --------------------------------------------------------------------------
# The name
# --------------------------------------------------------------------------

_QUOTED = re.compile(r"[\"“”„«]([^\"“”„«»]{2,60})[\"“”»]")
_CAPITALS = (
    r"(?P<name>[A-Z0-9][\w'’.]*[\w](?:\s+(?:(?:&|and|en|of|the|de|het|van|'t)\s+)?"
    r"(?:[A-Z][\w'’]*|\d+)){0,4})"
)
_CALLED = re.compile(
    r"\b(?:called|named|(?:whose )?name is|genaamd|genoemd|met de naam|die heet|dat heet|heet)\s+"
    + _CAPITALS
)
_SINGLE = re.compile(
    r"\b(?:called|named|name is|genaamd|genoemd|met de naam|heet)\s+['‘]([^'’‘]{2,60})['’]",
    re.IGNORECASE,
)
_SINGLE_NAME = re.compile(r"(?<=\s)['‘]([A-Z0-9][^'’‘]{1,50})['’](?=[\s,.;:]|$)")
#: "for my bakery Sweet Corner", "schoonmaakbedrijf Fris & Klaar", "for FixMyBike".
_AFTER_NOUN = re.compile(r"(?<=[a-z]\s)" + _CAPITALS)
_NOT_A_NAME = re.compile(
    r"(?:I|We|Wij|Ik|My|Mijn|YouTube|Instagram|TikTok|Facebook|Google|Shorts|Reels|English|Dutch|"
    r"Nederlands|Engels|The|De|Het|A|An|Een|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|"
    r"Sunday|January|February|March|April|May|June|July|August|September|October|November|"
    r"December|\d[\d.:-]*)"
)
_PLACE_WORD = re.compile(r"\b(?:in|at|near|from|te|bij|uit|op|on)\s*$", re.IGNORECASE)


def _name(prompt: str) -> str:
    for pattern in (_QUOTED, _SINGLE, _SINGLE_NAME):
        if match := pattern.search(prompt):
            return match[1].strip(" .,")
    if match := _CALLED.search(prompt):
        return match["name"].strip(" .,")
    for match in _AFTER_NOUN.finditer(prompt):
        name = match["name"].strip(" .,")
        before = prompt[: match.start()]
        if _NOT_A_NAME.fullmatch(name.split()[0]) or _PLACE_WORD.search(before):
            continue
        return name
    return ""


# --------------------------------------------------------------------------
# What it does
# --------------------------------------------------------------------------

#: What companies do: infinitive, third person, and "-ing".
_EN_VERBS = {
    verb: (third, ing)
    for verb, third, ing in (
        line.split()
        for line in """teach teaches teaching|help helps helping|sell sells selling
make makes making|offer offers offering|repair repairs repairing|fix fixes fixing
clean cleans cleaning
bake bakes baking|build builds building|design designs designing|rent rents renting
coach coaches coaching|train trains training|give gives giving|provide provides providing
deliver delivers delivering|organize organizes organizing|organise organises organising
create creates creating|wash washes washing|walk walks walking|paint paints painting
cut cuts cutting|cook cooks cooking|serve serves serving|brew brews brewing|print prints printing
plan plans planning|install installs installing|connect connects connecting|roast roasts roasting
restore restores restoring|photograph photographs photographing|show shows showing
let lets letting|take takes taking|do does doing|run runs running|host hosts hosting
grow grows growing|write writes writing|groom grooms grooming|style styles styling""".replace(
            "\n", "|"
        ).split("|")
    )
}
_EN_FORMS = {form: verb for verb, forms in _EN_VERBS.items() for form in (verb, *forms)}
#: Dutch: third person and plural.
_NL_VERBS = dict(
    line.split()
    for line in """leert leren|helpt helpen|verkoopt verkopen|maakt maken|biedt bieden
repareert repareren|bakt bakken|bouwt bouwen|ontwerpt ontwerpen|verhuurt verhuren
traint trainen|geeft geven
verzorgt verzorgen|bezorgt bezorgen|organiseert organiseren|wast wassen|knipt knippen
schildert schilderen|kookt koken|serveert serveren|brouwt brouwen|print printen
installeert installeren|brengt brengen|levert leveren|doet doen|laat laten|onderhoudt onderhouden
begeleidt begeleiden|coacht coachen|fotografeert fotograferen|plant plannen|brandt branden
poetst poetsen
legt leggen|regelt regelen|behandelt behandelen|restaureert restaureren|laat laten""".replace(
        "\n", "|"
    ).split("|")
)
#: Of a verb in two parts, "schoonmaakt": what goes to the end of the sentence.
_NL_SPLIT = re.compile(r"^(schoon|aan|op|uit|in|af|rond|weg|klaar|uit)(?=[a-z]{3})")

_EN_ANY = "|".join(sorted(_EN_FORMS, key=len, reverse=True))
_NL_ANY = "|".join(sorted({*_NL_VERBS, *_NL_VERBS.values()}, key=len, reverse=True))
#: Until the end of a sentence, or a next fact.
_REST = r"(?P<rest>[^.!?;:]*)"

_EN_WE = re.compile(rf"\b(?:we|i)\s+(?P<verb>{_EN_ANY})\b{_REST}", re.IGNORECASE)
_EN_DOES = re.compile(
    rf"\b(?:which|that|who|it|they)?\s*(?:is |are )?(?:all )?(?:about |for )?"
    rf"(?P<verb>{_EN_ANY})\b{_REST}",
    re.IGNORECASE,
)
_NL_WE = re.compile(rf"\b(?:wij|we|ik)\s+(?P<verb>{_NL_ANY})\b{_REST}", re.IGNORECASE)
_NL_WHO = re.compile(r"\b(?:die|dat|waar(?:mee|bij)?(?: je| wij| we)?|wat)\s+(?P<rest>[^.!?;:]*)")


def _first(text: str) -> str:
    """One clause: what comes after a comma is often a next fact."""
    parts = re.split(
        r",\s*(?=(?:and |en |the |de |het |your |je |now |nu |with |met )?(?:first|eerste|"
        r"free|gratis|\d+ ?%|only|alleen|open|call|bel|since|sinds|this|deze|now|nu|visit|"
        r"ga naar|www))",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    return parts[0].strip(" ,")


def _english(text: str, facts: Facts) -> None:
    if match := _EN_WE.search(text):
        facts.we = f"{_EN_FORMS[match['verb'].lower()]} {_first(match['rest'])}".strip()
        return
    if match := _EN_DOES.search(text):
        verb = _EN_FORMS[match["verb"].lower()]
        rest = _first(match["rest"])
        # "Dog walking service": a noun, not what somebody does.
        if rest and not _EN_NOUN.match(rest):
            facts.does = f"{_EN_VERBS[verb][0]} {rest}"


_EN_NOUN = re.compile(
    r"(?:service|company|business|studio|shop|store|school|lessons?|classes|course|agency)\b",
    re.IGNORECASE,
)


def _dutch(text: str, facts: Facts) -> None:
    if match := _NL_WE.search(text):
        verb = match["verb"].lower()
        facts.we = f"{_NL_VERBS.get(verb, verb)} {_first(match['rest'])}".strip()
        return
    for match in _NL_WHO.finditer(text):
        # "Die fietsen aan huis repareert" becomes "repareert fietsen aan huis".
        clause = _first(match["rest"])
        words = clause.split()
        for place, word in enumerate(words):
            split = _NL_SPLIT.match(word.lower())
            bare = word.lower()[split.end() :] if split else word.lower()
            if bare not in _NL_VERBS:
                continue
            tail = [split[1]] if split else []
            before, after = words[:place], words[place + 1 :]
            second = None
            if after[:1] == ["en"] and after[1:2] and after[1].lower() in _NL_VERBS:
                # "aanlegt en onderhoudt": two verbs for the same thing.
                second, after = after[1].lower(), after[2:]
            first = " ".join([bare, *before, *tail])
            facts.does = " ".join([first, *([f"en {second} ze"] if second else []), *after]).strip()
            return


# --------------------------------------------------------------------------
# The other facts
# --------------------------------------------------------------------------

_BUSINESS = {
    "en": (
        r"(?:(?:online|mobile|local|small|new|little|family|dog|cat|pet|yoga|dance|music|hair|nail|"
        r"beauty|coffee|flower|book|bike|phone|car|cleaning|garden|gardening|photo|photography|"
        r"walking|wedding|fitness|personal|tutoring|second-hand|vintage|toy|web|graphic|design)\s+)*"
        r"(?:bakery|salon|barber ?shop|barber|webshop|web shop|shop|store|studio|caf[eé]|"
        r"restaurant|gym|school|garage|service|agency|hotel|b&b|bar|brewery|florist|practice|clinic|app|"
        r"platform|course|tutoring|market stall|food truck|farm)"
    ),
    "nl": (
        r"(?:(?:online|mobiele|lokale|kleine|nieuwe|tweedehands)\s+)*"
        r"(?:\w*(?:bakkerij|salon|winkel|webshop|studio|caf[eé]|restaurant|sportschool|rijschool|"
        r"school|garage|bedrijf|dienst|hotel|bar|brouwerij|bloemist|praktijk|app|platform|cursus|"
        r"kraam|boerderij|kapper|hovenier|schilder|loodgieter|service|atelier|trimsalon))"
    ),
}
_GENERAL_BUSINESS = re.compile(r"(?:bedrijf|company|business|dienst|service|app|platform)", re.I)

_CONTACT = re.compile(
    r"(?:https?://)?(?:www\.)?[\w-]+(?:\.[\w-]+)*\.(?:com|nl|be|org|net|shop|eu|co\.uk|io|app)\b"
    r"(?:/[\w./-]*)?|\+?\d[\d\s()-]{7,}\d",
    re.IGNORECASE,
)
_OFFER = re.compile(
    r"(?P<offer>(?:(?:your |the |je |de )?(?:first|eerste)\s[^,.!?;]*?\b(?:free|gratis)\b)"
    r"|(?:(?:now |nu )?\d{1,2}\s?%[^,.!?;]*)"
    r"|(?:(?:now |nu )?(?:free|gratis)\s(?!time)[^,.!?;]*)"
    r"|(?:[^,.!?;]*\b(?:discount|korting|for only|voor maar|voor slechts)\b[^,.!?;]*)"
    r"|(?:[^,.!?;:]*[€$£]\s?\d[^!?;]*?(?=[,.!?;]\s|[.!?;]?$)))",
    re.IGNORECASE,
)
_WHERE = re.compile(
    r"\b(?P<word>in|at|op|aan|te)\s+(?P<place>(?:de |het |the )?(?:\d+\s)?[A-Z][\w'’-]+"
    r"(?:\s+(?:[A-Z][\w'’-]+|\d+\w?))*)"
)
_DAY = (
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|maandag|dinsdag|woensdag|"
    r"donderdag|vrijdag|zaterdag|zondag|tomorrow|morgen|tonight|vanavond)"
)
_MONTH = (
    r"(?:jan\w*|feb\w*|mar\w*|maart|apr\w*|may|mei|juni|june?|juli|july?|aug\w*|sep\w*|o[ck]t\w*|"
    r"nov\w*|dec\w*)"
)
_TIME = r"(?:\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm|uur|o['’]clock)|\d{1,2}[:.]\d{2})"
_WHEN = re.compile(
    rf"\b(?:(?:on|op|this|next|deze|volgende)\s+)?(?:{_DAY}|\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}|"
    rf"{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?)"
    rf"(?:[\s,]+(?:the\s+)?(?:\d{{1,2}}(?:st|nd|rd|th)?\s+)?{_MONTH}(?:\s+\d{{1,2}})?)?"
    rf"(?:[\s,]+(?:at|om|from|vanaf|van)\s+{_TIME})?",
    re.IGNORECASE,
)
_OPEN = re.compile(
    r"\b(?:we (?:are|zijn) )?open\s+(?:from|every|van|vanaf|elke)\s+[^,.!?;]+", re.IGNORECASE
)
_PROOF = re.compile(
    r"[^,.!?;]*\b(?:since \d{4}|sinds \d{4}|years? of experience|jaar ervaring|"
    r"\d+ (?:happy |tevreden )?(?:customers|clients|klanten|reviews)|award\w*|bekroond\w*|"
    r"\d(?:[.,]\d)? (?:stars|sterren))\b"
    r"[^,.!?;]*",
    re.IGNORECASE,
)
_FOR_WHOM = re.compile(
    r"\b(?:for|voor)\s+(?P<who>(?!my\b|our\b|mijn\b|onze?\b|me\b|a\b|an\b|een\b|only\b|maar\b|free\b|"
    r"youtube|instagram|tiktok|shorts|reels|facebook|the opening|de opening)"
    r"[a-z][\w'’-]*(?:\s+(?!(?:in|at|to|about|with|called|named|op|om|over|met|genaamd)\b)"
    r"[a-z][\w'’-]*){0,6})"
)
_PEOPLE = re.compile(
    r"\b(?:people|users|students|beginners|parents|families|teenagers|kids|children|owners|women|"
    r"men|couples|seniors|runners|travell?ers|companies|businesses|starters|everyone|artists|"
    r"mensen|gebruikers|studenten|ouders|gezinnen|families|jongeren|tieners|kinderen|eigenaren|"
    r"vrouwen|mannen|stellen|ouderen|bedrijven|ondernemers|iedereen|makers|lovers|liefhebbers)\b",
    re.IGNORECASE,
)
_TEACHES = re.compile(
    r"^(?:teaches|helps)\s+(?P<who>.+?)\s+(?:how\s+to|to)\s+(?P<skill>.+?)"
    r"(?:\s+(?:so that they can|so they can|in order to|to)\s+(?P<result>.+))?$"
)
_LEERT = re.compile(
    r"^(?:leert|helpt)\s+(?P<who>.+?)\s+(?:hoe (?:ze|zij|je)|om)\s+(?P<skill>.+?)"
    r"(?:,?\s+(?:zodat|om)\s+(?P<result>.+))?$"
)
_TO_YOU = {
    "en": (
        (r"\btheir\b", "your"),
        (r"\bthey\b", "you"),
        (r"\bthem\b", "them"),
        (r"\bthemselves\b", "yourself"),
    ),
    "nl": ((r"\bhun\b", "je"), (r"\b(?:ze|zij)\b", "je"), (r"\bzichzelf\b", "jezelf")),
}


def to_you(text: str, language: Tongue) -> str:
    for pattern, word in _TO_YOU[language]:
        text = re.sub(pattern, word, text)
    return text


#: What the prompt says about the video itself. It ends before the company is named.
_ABOUT_VIDEO = re.compile(
    r"^.*?\b(?:ads?|adverts?|advertisements?|commercials?|promos?|promotional|promotion|promote|"
    r"reclame\w*|advertentie\w*|promotie\w*|promofilm\w*|video\w*|invitation|uitnodiging|"
    r"announcement|aankondiging)\b(?:\s+(?:video|film|clip|filmpje|short))?",
    re.IGNORECASE,
)


def read(prompt: str, language: Tongue) -> Facts:
    text = " ".join(prompt.split())
    facts = Facts(name=_name(text)[:80])
    rest = text.replace(facts.name, " ¤ ") if facts.name else text
    rest = re.sub(r"[\"“”„«»‘]\s*¤\s*,?[\"“”»’]?,?", "¤,", rest)
    rest = _ABOUT_VIDEO.sub("", rest, count=1)

    def take(pattern: re.Pattern[str], name: str | int = 0) -> str:
        nonlocal rest
        match = pattern.search(rest)
        if not match:
            return ""
        rest = f"{rest[: match.start()]}, {rest[match.end() :]}"
        return match[name].strip(" ,.;:")

    facts.contact = take(_CONTACT)
    facts.proof = take(_PROOF)[:160]
    facts.offer = take(_OFFER, "offer")[:160]
    opening = take(_OPEN)
    facts.when = (opening or take(_WHEN))[:120]
    if match := _WHERE.search(rest):
        facts.where = match.group().strip()[:120]
        rest = f"{rest[: match.start()].rstrip()} {rest[match.end() :]}"
    rest = re.sub(r"\s+([,.;:])", r"\1", " ".join(rest.split()))

    (_english if language == "en" else _dutch)(rest, facts)
    teaches = (_TEACHES if language == "en" else _LEERT).match(facts.does)
    if teaches:
        facts.audience = teaches["who"].strip()[:120]
        skill, result = (
            to_you(teaches[part] or "", language).strip(" ,") for part in ("skill", "result")
        )
        if language == "nl":
            skill, result = _with_te(skill), _with_te(result)
        facts.skill, facts.result = skill[:200], result[:200]
    if not facts.audience:
        facts.audience = _audience(rest, facts)
    if not facts.does and not facts.we:
        facts.does = _what_it_is(rest, language)
    for name in ("does", "we"):
        setattr(facts, name, _bare(getattr(facts, name)))
    return facts


_LAST_VERBS = re.compile(
    r"(?<!te )\b(?P<a>\w+en)(?:\s+(?:kunnen|moeten))?(?P<b>\s+en\s+(?!te )\w+en)?$"
)


def _with_te(text: str) -> str:
    """ "Foto's maken en bewerken" becomes "foto's te maken en te bewerken"."""
    text = re.sub(r"\bkunnen\s+(\w+en)", r"\1", text)

    def put(match: re.Match[str]) -> str:
        second = (match["b"] or "").split()[-1:]
        return f"te {match['a']}" + (f" en te {second[0]}" if second else "")

    return _LAST_VERBS.sub(put, text)


def _audience(rest: str, facts: Facts) -> str:
    for match in _FOR_WHOM.finditer(rest):
        who = match["who"].strip()
        if _PEOPLE.search(who):
            # It gets a sentence of its own.
            facts.does = facts.does.replace(match.group(), " ")
            facts.we = facts.we.replace(match.group(), " ")
            return who[:120]
    return ""


def _what_it_is(rest: str, language: Tongue) -> str:
    match = re.search(rf"\b(?P<what>{_BUSINESS[language]})\b", rest, re.IGNORECASE)
    listed = re.search(r":\s*(?P<list>[a-z][^.!?;:]{4,})", rest)
    if listed:
        found = _first(re.sub(r"\b(?:for|voor)\s.*$", "", listed["list"]))
        return f"{'offers' if language == 'en' else 'biedt'} {found}"
    if match is None or _GENERAL_BUSINESS.fullmatch(match["what"]):
        return ""
    what = match["what"].lower()
    if language == "nl":
        return f"is een {what}"
    if re.search(r"(?:tutoring|walking|gardening|cleaning)$", what):
        return f"is {what}"
    return f"is {'an' if what[0] in 'aeio' else 'a'} {what}"


def _bare(text: str) -> str:
    text = re.sub(r"\s+([,.;:])", r"\1", " ".join(text.replace("¤", " ").split()))
    return re.sub(r"(?:,|\b(?:and|en|for|voor|in|at|on|op))\s*$", "", text.strip(" ,")).strip(" ,")[
        :300
    ]


def missing(kind: Kind, facts: Facts) -> list[Missing]:
    """What the app has to ask before it can make this."""
    wanted: list[Missing] = []
    if kind == "story":
        return wanted
    if not facts.name:
        wanted.append("name")
    if kind == "ad" and not (facts.does or facts.we or facts.offer):
        wanted.append("what")
    if kind != "ad" and not facts.when:
        wanted.append("when")
    return wanted
