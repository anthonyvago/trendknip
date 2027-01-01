"""The description of a voice: one that fits a prompt, and what the app does not ask for."""

from __future__ import annotations

import re
from typing import Literal

from ..model import Language, Plan
from ..unsuitable import is_unsuitable

#: What services take. https://elevenlabs.io/docs/api-reference/text-to-voice/design
SHORTEST, LONGEST = 20, 500

Refusal = Literal["voice_real_person", "voice_description_unsuitable", "voice_description_length"]

#: Like somebody, or the voice of somebody.
_COPY = re.compile(
    r"\b(?:clon(?:e|ed|ing)|imitat\w*|impersonat\w*|mimic\w*|deep ?fake|klon(?:en)?|gekloond\w*|"
    r"kloon|imite\w*|na(?:doen|maken|bootsen|gemaakt\w*|gebootst\w*))\b"
    r"|\b(?:voice|stem)\s+(?:of|van)\s+(?:my|his|her|our|mijn|zijn|haar|onze?|a famous|"
    r"een bekende)\b"
    r"|\b(?:like|as|zoals|als)\s+(?:my|mijn)\s+(?:\w+\s+)?(?:mother|father|mum|mom|dad|boss|wife|husband|brother|sister|"
    r"friend|ex|teacher|moeder|vader|baas|vrouw|man|broer|zus|vriend|vriendin|leraar|juf)\b"
    r"|\b(?:celebrit\w*|famous (?:actor|actress|singer|person|presenter|youtuber)|"
    r"bekende (?:acteur|actrice|zanger|zangeres|nederlander|presentator|youtuber))\b",
    re.IGNORECASE,
)
#: People who are asked for by one name, or without capitals.
_KNOWN = re.compile(
    r"\b(?:trump|obama|biden|putin|zelensk\w+|musk|zuckerberg|bezos|attenborough|morgan freeman|"
    r"beyonc[eé]|adele|drake|eminem|rihanna|taylor swift|oprah|mr ?beast|ronaldo|messi|hitler|"
    r"stephen hawking|scarlett johansson|snoop dogg|kardashian\w*|ishowspeed|pewdiepie|rutte|"
    r"wilders|m[aá]xima|willem[- ]alexander|linda de mol|andr[eé] hazes|matthijs van nieuwkerk|"
    r"enzo knol|siri|alexa)\b",
    re.IGNORECASE,
)
#: Two words with a capital are a name, unless they say where somebody is from.
_TWO_CAPITALS = re.compile(
    r"\b[A-Z][\w'’-]+(?:\s+(?:de|van|der|den|von|da|el|al))*\s+[A-Z][\w'’-]+"
)
_FROM = re.compile(
    r"\b(?:British|American|English|Scottish|Irish|Welsh|Australian|Canadian|African|Indian|"
    r"Dutch|Flemish|German|French|Spanish|Italian|Mexican|Brazilian|Swedish|Norwegian|Danish|"
    r"Polish|Turkish|Moroccan|Surinamese|Caribbean|Jamaican|Nigerian|Korean|Japanese|Chinese|"
    r"New|York|Yorker|Zealand|Zealander|South|North|Northern|Southern|East|West|Latin|Standard|"
    r"General|Received|Pronunciation|London|Texas|Texan|Californian|Brabants?e?|Vlaams\w*|"
    r"Nederlands\w*|Engels\w*|Amerikaans\w*|Brits\w*|Schots\w*|Iers\w*|Australisch\w*|Duits\w*|"
    r"Frans\w*|Spaans\w*|Italiaans\w*|Zuid|Noord|Zuid-\w+|Noord-\w+|Amsterdams\w*|Rotterdams\w*|"
    r"Limburgs\w*|Gronings\w*|Fries\w*|Gooise?|Algemeen|A|An|The|Een|De|Het|And|En|With|Met|He|"
    r"She|Hij|Zij|Ze|They|Voice|Stem|YouTube|TikTok|Instagram)\b"
)


def refusal(description: str) -> Refusal | None:
    """Why no service is asked for this voice."""
    text = " ".join(description.split())
    if not SHORTEST <= len(text) <= LONGEST:
        return "voice_description_length"
    if is_unsuitable(text):
        return "voice_description_unsuitable"
    if _COPY.search(text) or _KNOWN.search(text):
        return "voice_real_person"
    for match in _TWO_CAPITALS.finditer(text):
        # "Scottish. Talks": the second one only starts a sentence.
        before = text[: match.start()].rstrip()
        words = match.group().split()
        named = [word for word in words if word[0].isupper() and not _FROM.fullmatch(word)]
        starts = not before or before[-1] in ".!?:"
        if len(named) >= 2 and not (starts and len(words) == 2 and _FROM.search(words[1])):
            return "voice_real_person"
    return None


_PROPOSALS: dict[Language, dict[str, str]] = {
    "en": {
        "ad": "A friendly woman in her thirties with a light American accent. Clear and warm, "
        "with a smile in her voice, at an easy pace.",
        "invitation": "A cheerful man in his thirties with a British accent. Warm and a little "
        "excited, as if he tells good news to a friend.",
        "funny": "A cheeky young British woman. Lively and quick, with a laugh just under her "
        "voice.",
        "scary": "An older man with a low, calm voice and a British accent. He speaks slowly and "
        "close to the microphone, and never raises his voice.",
        "exciting": "A young American man, full of energy. Fast and bright, and he builds up to "
        "the important words.",
        "sad": "A gentle woman in her forties with a soft, warm voice. Slow and close, with "
        "small pauses.",
        "calm": "A calm man in his forties with a soft, low voice. Even and relaxed, with time "
        "between the sentences.",
        "facts": "A clear, curious woman in her thirties with a neutral American accent. She "
        "explains something surprising to a friend.",
        "story": "A natural storyteller, a young American man with a warm voice. Lively, at a "
        "good pace, as if he tells a friend what just happened.",
    },
    "nl": {
        "ad": "Een vriendelijke Nederlandse vrouw van in de dertig. Helder en warm, met een "
        "glimlach in haar stem, in een rustig tempo.",
        "invitation": "Een vrolijke Nederlandse man van in de dertig. Warm en een beetje "
        "opgewonden, alsof hij een vriend goed nieuws vertelt.",
        "funny": "Een brutale jonge Nederlandse vrouw. Levendig en vlot, met een lach net onder "
        "haar stem.",
        "scary": "Een oudere Nederlandse man met een lage, rustige stem. Hij praat langzaam en "
        "dicht bij de microfoon, en verheft nooit zijn stem.",
        "exciting": "Een jonge Nederlandse man vol energie. Snel en helder, en hij bouwt op naar "
        "de belangrijke woorden.",
        "sad": "Een zachte Nederlandse vrouw van in de veertig met een warme stem. Langzaam en "
        "dichtbij, met kleine pauzes.",
        "calm": "Een rustige Nederlandse man van in de veertig met een zachte, lage stem. "
        "Gelijkmatig, met tijd tussen de zinnen.",
        "facts": "Een heldere, nieuwsgierige Nederlandse vrouw van in de dertig. Ze legt een "
        "vriend iets verrassends uit.",
        "story": "Een natuurlijke verteller, een jonge Nederlandse man met een warme stem. "
        "Levendig en vlot, alsof hij een vriend vertelt wat er net gebeurde.",
    },
}


def propose(plan: Plan, kind: str, language: Language) -> str:
    """A voice that fits the prompt. ``kind`` is that of the plot: game, tips, facts, ..."""
    known = _PROPOSALS[language]
    if plan.kind in ("invitation", "announcement"):
        return known["invitation"]
    if plan.kind == "ad":
        return known["ad"]
    if plan.tone in known:
        return known[plan.tone]
    return known["facts" if kind in ("tips", "facts", "history") else "story"]


def tone_for(plan: Plan, kind: str) -> str:
    """What the list of voices is sorted for."""
    if plan.kind != "story":
        return "warm"
    return plan.tone or ("factual" if kind in ("tips", "facts", "history") else "")


#: What a preview says when there is no story yet. Services ask for at least 100 characters.
LEAST_TEXT, MOST_TEXT = 100, 300
_TEXT: dict[Language, str] = {
    "en": "The door had no handle. But when she knocked, somebody said her name. She had never "
    "told it to anyone in this town.",
    "nl": "De deur had geen klink. Maar toen ze klopte, zei iemand haar naam. Die had ze nog aan "
    "niemand in deze stad verteld.",
}


def preview_text(sentences: list[str], language: Language) -> str:
    """The beginning of the user's own story, as short as a service takes, because every
    character is paid."""
    text = ""
    for sentence in sentences:
        if len(text) >= LEAST_TEXT or len(text) + len(sentence) >= MOST_TEXT:
            break
        text = f"{text} {sentence}".strip()
    return text if len(text) >= LEAST_TEXT else _TEXT[language]
