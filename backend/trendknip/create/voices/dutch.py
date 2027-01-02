"""How Dutch is pronounced, in the alphabet that the Dutch voices of Kitten learned.

Our own rules. The makers of Kitten used espeak-ng for this, which is GPL, so nothing of it is in
here or near here. Dutch spelling follows its sound closely: what is hard is which vowel is a
"stomme e", where a word is made of two words, and the stress. The lists below are for that.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

PRIMARY, SECONDARY = "ˈ", "ˌ"

# --------------------------------------------------------------------------
# Words that do not follow the rules
# --------------------------------------------------------------------------

#: Little words, which have no stress in a sentence.
_WEAK = {
    "de": "də",
    "het": "hət",
    "een": "ən",
    "en": "ɛn",
    "te": "tə",
    "je": "jə",
    "ze": "zə",
    "we": "ʋə",
    "me": "mə",
    "er": "ər",
    "der": "dər",
    "den": "dən",
    "ge": "ɣə",
    "ie": "i",
    "'t": "ət",
    "'n": "ən",
    "'s": "s",
    "m'n": "mən",
    "z'n": "zən",
    "d'r": "dər",
    "'m": "əm",
    "hij": "hɛɪ",
    "zij": "zɛɪ",
    "jij": "jɛɪ",
    "wij": "ʋɛɪ",
    "mij": "mɛɪ",
    "jou": "jʌʊ",
    "mijn": "mɛɪn",
    "zijn": "zɛɪn",
    "haar": "haːr",
    "jouw": "jʌʊ",
    "ik": "ɪk",
    "u": "y",
    "is": "ɪs",
    "ben": "bɛn",
    "bent": "bɛnt",
    "als": "ɑls",
    "dan": "dɑn",
    "dus": "døs",
    "van": "vɑn",
    "in": "ɪn",
    "op": "ɔp",
    "om": "ɔm",
    "met": "mɛt",
    "bij": "bɛɪ",
    "uit": "œyt",
    "aan": "aːn",
    "voor": "voːr",
    "naar": "naːr",
    "tot": "tɔt",
    "door": "doːr",
    "maar": "maːr",
    "want": "ʋɑnt",
    "of": "ɔf",
    "zo": "zoː",
    "ook": "oːk",
    "die": "di",
    "zich": "zɪx",
    "wil": "ʋɪl",
    "wilt": "ʋɪlt",
    "wordt": "ʋɔrt",
    "mag": "mɑx",
    "per": "pɛr",
    "dat": "dɑt",
}

#: The sound of whole words, and of the parts that compounds are made of.
_WORDS = {
    "één": "ˈeːn", "deze": "dˌeːzə", "iets": "ˈits", "niet": "nˌit", "waarom": "ʋˈaːrɔm",
    "daarom": "dˈaːrɔm", "alle": "ˈɑlə", "altijd": "ˈɑltɛɪt", "zoals": "zoːˈɑls",
    "alsof": "ɑlsˈɔf", "iemand": "ˈimɑnt", "niemand": "nˈimɑnt", "iedereen": "ˌidərˈeːn",
    "allemaal": "ˌɑləmˈaːl", "helemaal": "hˌeːləmˈaːl", "bijna": "bˈɛɪnaː",
    "opeens": "ɔpˈeːns", "ineens": "ɪnˈeːns", "meteen": "mətˈeːn", "terug": "tərˈøx",
    "samen": "sˈaːmən", "opnieuw": "ɔpnˈiʊ", "gewoon": "ɣəʋˈoːn", "misschien": "mɪsxˈin",
    "natuurlijk": "naːtˈyrlək", "eigenlijk": "ˈɛɪɣələk", "moment": "moːmˈɛnt",
    "minuut": "minˈyt", "minuten": "minˈytən", "seconde": "səkˈɔndə", "seconden": "səkˈɔndən",
    "begin": "bəɣˈɪn", "verhaal": "vərhˈaːl", "computer": "kɔmpjˈutər", "idee": "idˈeː",
    "kwam": "kʋˈɑm", "was": "ʋˈɑs", "had": "hˈɑt", "kon": "kˈɔn", "zou": "zˈʌʊ",
    "tweede": "tʋˈeːdə", "zeventig": "sˈeːvəntəx", "zestig": "sˈɛstəx", "veertig": "fˈeːrtəx",
    "vijftig": "fˈɛɪftəx", "tachtig": "tˈɑxtəx", "twintig": "tʋˈɪntəx", "dertig": "dˈɛrtəx",
    "negentig": "nˈeːɣəntəx", "miljoen": "mɪljˈun", "euro": "ˈøːroː", "procent": "proːsˈɛnt",
    "januari": "jˌɑnyʋˈaːri", "februari": "fˌeːbryʋˈaːri", "maart": "mˈaːrt",
    "april": "ɑprˈɪl", "juni": "jˈyni", "juli": "jˈyli", "augustus": "ʌʊɣˈøstøs",
    "september": "sɛptˈɛmbər", "oktober": "ɔktˈoːbər", "november": "noːvˈɛmbər",
    "december": "deːsˈɛmbər", "maandag": "mˈaːndɑx", "dinsdag": "dˈɪnsdɑx",
    "woensdag": "ʋˈunsdɑx", "donderdag": "dˈɔndərdɑx", "vrijdag": "vrˈɛɪdɑx",
    "zaterdag": "zˈaːtərdɑx", "zondag": "zˈɔndɑx",
    # From other languages.
    "level": "lˈɛvəl", "levels": "lˈɛvəls", "online": "ˈɔnlIn", "offline": "ˈɔflIn",
    "chat": "ʧˈɛt", "game": "ɡˈeːm", "games": "ɡˈeːms", "gamer": "ɡˈeːmər", "app": "ˈɛp",
    "apps": "ˈɛps", "website": "ʋˈɛpsIt", "websites": "ʋˈɛpsIts", "site": "sˈIt",
    "video": "vˈideːjoː", "video's": "vˈideːjoːs", "foto": "fˈoːtoː", "foto's": "fˈoːtoːs",
    "team": "tˈim", "teams": "tˈims", "server": "sˈørvər", "account": "əkˈʌʊnt",
    "social": "sˈoːʃəl", "media": "mˈeːdijaː", "kit": "kˈɪt", "instagram": "ˈɪnstaːɡrˌɛm",
    "youtube": "jˈutjup", "tiktok": "tˈɪktɔk", "facebook": "fˈeːsbuk", "google": "ɡˈuɡəl",
    "roblox": "rˈoːblɔks", "minecraft": "mˈInkrɑːft", "shorts": "ʃˈɔrts", "short": "ʃˈɔrt",
    "clip": "klˈɪp", "clips": "klˈɪps", "link": "lˈɪŋk", "post": "pˈɔst", "like": "lˈIk",
    "likes": "lˈIks", "e-mail": "ˈimeːl", "mail": "mˈeːl", "mailen": "mˈeːlən",
    "smartphone": "smˈɑrtfoːn", "laptop": "lˈɛptɔp", "design": "dizˈIn", "logo": "lˈoːɣoː",
    "race": "rˈeːs", "racen": "rˈeːsən", "cake": "kˈeːk", "cakes": "kˈeːks",
    "trend": "trˈɛnt", "trends": "trˈɛnts", "feed": "fˈit", "fan": "fˈɛn", "fans": "fˈɛns",
    "sale": "sˈeːl", "shop": "ʃˈɔp", "webshop": "ʋˈɛpʃɔp", "workshop": "ʋˈørkʃɔp",
    "workshops": "ʋˈørkʃɔps", "coach": "kˈoːʧ", "coaching": "kˈoːʧɪŋ", "yoga": "jˈoːɣaː",
    "barbecue": "bˈɑrbəkju", "bakery": "bˈeːkəri", "party": "pˈɑrti", "event": "ivˈɛnt",
    "events": "ivˈɛnts", "weekend": "ʋˈikɛnt", "deal": "dˈil", "deals": "dˈils",
    "team's": "tˈims", "story": "stˈɔːri", "okay": "oːkˈeː", "oké": "oːkˈeː", "baby": "bˈeːbi",
    "jeans": "ʤˈins", "jazz": "ʤˈɛs", "jury": "ʒˈyri", "jaloezie": "ʒˌalyzˈi",
    "chef": "ʃˈɛf", "chocolade": "ʃˌoːkoːlˈaːdə", "machine": "maːʃˈinə", "douche": "dˈuʃ",
    "champignon": "ʃˈɑmpiɲɔn", "route": "rˈutə", "garage": "ɣaːrˈaːʒə", "horloge": "hɔrlˈoːʒə",
    "etage": "eːtˈaːʒə", "massage": "mɑsˈaːʒə", "restaurant": "rˌɛstoːrˈɑnt",
    "bureau": "byrˈoː", "cadeau": "kaːdˈoː", "cadeaus": "kaːdˈoːs", "niveau": "nivˈoː",
    "café": "kɑfˈeː", "cafés": "kɑfˈeːs", "privé": "privˈeː", "controle": "kɔntrˈɔːlə",
    "record": "rəkˈɔːr", "records": "rəkˈɔːrs", "truc": "trˈyk", "museum": "myzˈeːjøm",
    "museums": "myzˈeːjøms", "politie": "poːlˈitsi", "auto": "ˈʌʊtoː", "auto's": "ˈʌʊtoːs",
    "radio": "rˈaːdijoː", "piano": "pijˈaːnoː", "pizza": "pˈitsaː", "pizza's": "pˈitsaːs",
    "trottoir": "trɔtʋˈaːr", "ijs": "ˈɛɪs", "huis": "hˈœys", "bord": "bˈɔrt",
    "muziek": "myzˈik", "publiek": "pyblˈik", "persoon": "pərsˈoːn", "personen": "pərsˈoːnən",
    "contact": "kɔntˈɑkt", "kwaliteit": "kʋˌaːlitˈɛɪt", "adres": "aːdrˈɛs",
    "telefoon": "tˌeːləfˈoːn", "nummer": "nˈømər", "programma": "proːɣrˈɑmaː",
    "gemeente": "ɣəmˈeːntə", "bedrijf": "bədrˈɛɪf", "parkeren": "pɑrkˈɪːrən",
    "gisteren": "ɣˈɪstərən", "anderen": "ˈɑndərən", "kinderen": "kˈɪndərən",
    "wereld": "ʋˈɪːrəlt", "geweldig": "ɣəʋˈɛldəx", "lichaam": "lˈɪxaːm",
    "vanavond": "vɑnˈaːvɔnt", "vandaag": "vɑndˈaːx", "vanaf": "vɑnˈɑf", "vooraf": "voːrˈɑf",
    "achteraf": "ˌɑxtərˈɑf", "vooruit": "voːrˈœyt", "vooral": "voːrˈɑl", "overal": "ˌoːvərˈɑl",
    "sindsdien": "sɪntsdˈin", "voorbij": "voːrbˈɛɪ", "voordat": "vˈoːrdɑt",
    "zodat": "zoːdˈɑt", "omdat": "ɔmdˈɑt", "totdat": "tɔtdˈɑt", "nadat": "naːdˈɑt",
    "hoeveel": "huvˈeːl", "zoveel": "zoːvˈeːl", "elkaar": "ɛlkˈaːr", "alleen": "ɑlˈeːn",
    "helaas": "heːlˈaːs", "succes": "søksˈɛs", "gratis": "ɣrˈaːtɪs", "extra": "ˈɛkstraː",
    "vrede": "vrˈeːdə", "beneden": "bənˈeːdən", "verleden": "vərlˈeːdən",
    "erbij": "ərbˈɛɪ", "eruit": "ərˈœyt", "erin": "ərˈɪn", "erop": "ərˈɔp", "ervan": "ərvˈɑn",
    "ermee": "ərmˈeː", "ervoor": "ərvˈoːr", "hiervoor": "hˈirvoːr", "welkom": "ʋˈɛlkɔm",
    "antwoord": "ˈɑntʋoːrt", "antwoorden": "ˈɑntʋoːrdən", "zeker": "zˈeːkər",
    "vereniging": "vərˈeːnəɣˌɪŋ", "energie": "ˌeːnərʒˈi", "energiek": "ˌeːnərʒˈik",
    "dezelfde": "dəzˈɛlvdə", "hetzelfde": "hətsˈɛlvdə", "serieus": "sˌɪːrijˈøːs",
    "hebben": "hˈɛbən", "microfoon": "mˌikroːfˈoːn", "advies": "ɑtvˈis", "bewaard": "bəʋˈaːrt", "midden": "mˈɪdən",
    "beter": "bˈeːtər", "ogenblik": "ˈoːɣənblɪk", "bijzonder": "bizˈɔndər",
}  # fmt: skip

#: Names of letters, for words in capitals and for web addresses.
LETTERS = {
    "a": "ˈaː", "b": "bˈeː", "c": "sˈeː", "d": "dˈeː", "e": "ˈeː", "f": "ˈɛf", "g": "ɣˈeː",
    "h": "hˈaː", "i": "ˈi", "j": "jˈeː", "k": "kˈaː", "l": "ˈɛl", "m": "ˈɛm", "n": "ˈɛn",
    "o": "ˈoː", "p": "pˈeː", "q": "kˈy", "r": "ˈɛr", "s": "ˈɛs", "t": "tˈeː", "u": "ˈy",
    "v": "vˈeː", "w": "ʋˈeː", "x": "ˈɪks", "y": "ˈɛɪ", "z": "zˈɛt",
}  # fmt: skip

# --------------------------------------------------------------------------
# What words are made of
# --------------------------------------------------------------------------

#: Never stressed, with a "stomme e" or a short vowel.
_UNSTRESSED_START = ("ge", "be", "ver", "ont", "her", "er")
#: Words that often come first in another word. The stress stays on them.
_FIRST = (
    "achter", "aan", "af", "avond", "auto", "beeld", "beurs", "binnen", "boven", "buiten",
    "bij", "brood", "computer", "dag", "deel", "deur", "dienst", "door", "drie", "dubbel",
    "een", "film", "foto", "geld", "geluids", "groot", "half", "hand", "handels", "hoofd",
    "hoog", "honden", "huis", "in", "jaar", "kinder", "klant", "klein", "kunst", "land",
    "lang", "laag", "leer", "levens", "licht", "los", "mede", "mee", "middag", "mid", "midden",
    "morgen", "muziek", "na", "nacht", "nieuws", "nieuw", "nood", "onder", "om", "on", "oor",
    "oog", "op", "over", "plaats", "proef", "samen", "school", "schoon", "slaap", "sleutel",
    "spel", "speel", "spraak", "stil", "straat", "stads", "stad", "start", "sport", "tegen",
    "tegenover", "tekst", "terug", "toe", "trap", "tuin", "tussen", "twee", "uit", "vast",
    "verhalen", "vertel", "video", "vlieg", "vol", "voor", "voet", "vrij", "warm", "water",
    "web", "weg", "week", "weer", "welk", "werk", "winkel", "winter", "woon", "woord", "zaterdag",
    "zee", "zelf", "zomer", "zon", "zonne", "zondag", "zwem", "vuur", "regen", "goud", "haar",
    "honderd", "vijf", "zes", "zeven", "acht", "negen", "vier", "school", "verjaardags",
    "volgende", "opname", "bestands", "import", "export", "scherm", "hulp", "fout", "bron",
    "stem", "tijd", "knip", "kaart", "melk", "boek", "boeken", "groente", "fiets", "fietsen",
    "tand", "haven", "markt", "koffie", "ochtend", "woning", "vakantie", "reis", "kopieer",
    "gezond", "gebruikers", "bedrijfs", "toegangs", "besturings",
)  # fmt: skip
#: Words that often come last in another word.
_LAST = (
    "achtig", "achtige", "avond", "baan", "baar", "bare", "bak", "balk", "bank", "bel", "cel", "cellen", "heid", "heden", "zaam", "loze", "stel", "stellen", "stelling", "hotel", "vereniging", "delen", "beeld", "beelden", "bericht", "berichten",
    "bestand", "blad", "blik", "boek", "boeken", "boer", "boom", "bord", "borden", "brief",
    "brood", "bureau", "code", "dag", "dagen", "deel", "delen", "deur", "deuren", "dienst",
    "diensten", "doek", "dorp", "draad", "draaien", "einde", "feest", "feesten", "film",
    "films", "gang", "gangen", "gebouw", "gebruik", "geest", "geld", "geluid", "gesprek",
    "gever", "gezicht", "gids", "groep", "groepen", "haar", "handel", "hanger", "haven",
    "herkenning", "hoek", "hok", "hond", "houder", "houden", "huis", "huizen", "huisje", "jaar",
    "jaren", "kaart", "kaarten", "kaartje", "kamer", "kamers", "kant", "kast", "kind", "klant",
    "klas", "klok", "knop", "knoppen", "komen", "komt", "koop", "kopen", "kracht", "kring",
    "kundig", "land", "landen", "leven", "lezen", "lichaam", "licht", "lichten", "lijn",
    "lijst", "lijsten", "loos", "loop", "lopen", "maal", "maken", "maker", "makers", "maakt",
    "man", "mannen", "markt", "meester", "mens", "mensen", "middel", "model", "modellen",
    "moment", "motor", "muur", "naam", "namen", "nacht", "nummer", "nummers", "ochtend", "pad",
    "papier", "park", "plaats", "plaatsen", "plan", "plank", "plein", "prijs", "prijzen",
    "programma", "punt", "punten", "raad", "raam", "ramen", "rand", "recht", "rechten", "reis",
    "rijk", "ruimte", "school", "schap", "schappen", "scherm", "schermen", "schrijven",
    "schrift", "sleutel", "slot", "spel", "spelen", "speler", "spraak", "stand", "standen",
    "stad", "steen", "stem", "stemmen", "ster", "stof", "stoel", "straat", "stuk", "stukken",
    "systeem", "taal", "tafel", "tas", "tekst", "teksten", "tijd", "tijden", "tocht", "toren",
    "trap", "tuin", "uur", "uren", "vaart", "vak", "veld", "verhaal", "verhalen", "verkoop",
    "vlak", "vorm", "vormen", "vraag", "vragen", "vriend", "vrienden", "vrouw", "vuur", "waarde",
    "wagen", "water", "web", "weg", "wegen", "werk", "werken", "werker", "wijzer", "winkel",
    "winkels", "winkelier", "woord", "woorden", "woning", "zaak", "zaken", "zaal", "zee",
    "zoek", "zoeken", "gezien", "gaan", "gaat", "gegevens", "halen", "haalt", "kaas", "koek",
    "lamp", "lampen", "leiding", "letsel", "pan", "zak", "top", "fles", "feiten",
)  # fmt: skip

_V = "aeiouyàáâäèéêëìíîïòóôöùúûü"
#: Endings that draw the stress to their own first vowel.
_STRESSED_END = re.compile(
    r"(?<![aeiou])(?:eer(?:d|t|de|den|der)?|er(?:en|end|ende|ing|ingen)|iteit(?:en)?|eel|euse|ij(?:en)?"
    r"|ine|iek|ief|ieve|ieven|ier(?:en|e)?|ière|aal|aat|aten|ale|alen|aar(?:s|den)?(?<=[a-z]{6})"
    r"|air|èr(?:e)?|ant(?:en)?|(?<![kpn])ent(?:en|e)?|ment(?:en)?|enţies?|isme|ist(?:en|e)?|uur|uren"
    r"|aazjes?|oor|oir|ion(?:en|s)?|sjon(?:en|s)?|sjoneel|sjonele|oon|onen|eur(?:s)?|eren|esse"
    r"|et(?:ten)|ette|aan|eem|emen|oog|ogen|ode|eau|é|ee|eeën|iel|iële|ieel|iele|uut|uus|iet"
    r"|in|an|on)$"
)
#: And those that draw it to the vowel before them.
_BEFORE = re.compile(
    r"(?:ţies?|(?<=[aeiouynrlkp])sies?|ies(?:e|en)?(?<=[a-z]{5})|ica|ici|ium|io|ia|ius|aties?)$"
)


@lru_cache(maxsize=5000)
def say(word: str) -> str:
    """One written word, without punctuation."""
    word = unicodedata.normalize("NFC", word)
    lower = word.lower().replace("’", "'").replace("ĳ", "ij")
    if lower in _WEAK:
        return _WEAK[lower]
    if len(lower) == 1 and lower in LETTERS:
        return LETTERS[lower]
    if not _has_vowel(lower) or (word.isupper() and len(word) > 1 and not _sayable(lower)):
        return spelled(word)
    return _say(lower)


def spelled(word: str) -> str:
    """Letter by letter. The last one has the stress."""
    names = [LETTERS[c] for c in word.lower() if c in LETTERS]
    return "".join(name.replace(PRIMARY, SECONDARY) for name in names[:-1]) + "".join(names[-1:])


def _sayable(word: str) -> bool:
    return bool(re.fullmatch(rf"[^{_V}]{{0,2}}[{_V}]+[^{_V}]{{1,2}}[{_V}]*[^{_V}]?", word))


_ER = re.compile(
    "er(achter|aan|af|door|heen|langs|na|naast|om|onder|over|tegen|tegenaan|tussen|toe|vandoor)"
)


def _say(word: str) -> str:
    if word in _WORDS:
        return _WORDS[word]
    if match := _ER.fullmatch(word):
        rest = _strong(match[1]) if match[1] in _WEAK else _say(match[1])
        return f"ər{rest}"
    if "-" in word:
        return " ".join(_say(part) for part in word.split("-") if part)
    # The s of "Lisa's" and the 's of "foto's" belong to the word.
    if match := re.fullmatch(r"(.+)'(s|er|ers|en|tje|tjes)", word):
        stem = match.group(1)
        end = {"s": "s", "er": "ər", "ers": "ərs", "en": "ən", "tje": "ʧə", "tjes": "ʧəs"}
        return _say(stem) + end[match.group(2)]
    word = word.replace("'", "")
    for ending, sound in (("s", "s"), ("en", "ən"), ("je", "jə"), ("jes", "jəs")):
        stem = word.removesuffix(ending)
        if stem != word and stem in _WORDS and not _WORDS[stem].endswith(("s", "ə", "t", "x")):
            return _WORDS[stem] + sound
    if parts := _split(word):
        return _joined(parts)
    return _by_rules(word)


def _split(word: str) -> tuple[str, str] | None:
    """A compound in two words, when one of them is known."""
    best: tuple[int, tuple[str, str]] | None = None
    for first in _FIRST:
        rest = word.removeprefix(first)
        if rest != word and len(rest) > 2 and _can_start(rest) and _has_vowel(rest):
            if rest.startswith(first[-1]) and first[-1] in _V:
                continue
            score = 2 * len(first) + (6 if rest in _LAST_SET else 0)
            if _prefers_whole(word, first):
                continue
            if best is None or score > best[0]:
                best = score, (first, rest)
    for last in _LAST:
        rest = word.removesuffix(last)
        if rest != word and len(rest) > 2 and _has_vowel(rest) and _can_end(rest):
            if len(last) < 4 and len(rest) < 4:
                continue
            score = 2 * len(last) + (6 if rest in _FIRST_SET else 0)
            if best is None or score > best[0]:
                best = score, (rest, last)
    return best[1] if best else None


_FIRST_SET, _LAST_SET = frozenset(_FIRST), frozenset(_LAST)
_STARTS = re.compile(
    rf"(?:[bcdfghjklmnprstvwzx]|bl|br|ch|chr|dr|dw|fl|fr|gl|gr|gn|kl|kn|kr|kw|pl|pr|qu|sch|schr"
    rf"|sl|sm|sn|sp|spl|spr|st|str|sj|sh|sc|sk|th|tr|tw|ts|vl|vr|wr|zw|cl|cr)?(?=[{_V}])"
)


#: What is left of "achteren" and "bronnen" after a word that we know is only an ending.
_ONLY_END = re.compile(
    r"[bdfgklmnprstvz]?(?:e|en|er|el|em|ers|els|es|eren|erde|erden|ert|erd|elen|elt|elde|end"
    r"|ende|ig|ige|ing|ingen|ste|st|etje|etjes|je|jes|sel|sels|ster|sters|te|ten|de|den|eer|eert|eerd|eerde|eerden|ering|atie|aties)"
)


def _can_start(text: str) -> bool:
    return bool(_STARTS.match(text)) and not _ONLY_END.fullmatch(text)


def _can_end(text: str) -> bool:
    """A vowel at the end of a first part is rare: "zee" and "twee", and not "ma" of "maken"."""
    if re.search(rf"[^{_V}](?:[aou]|i)$", text) or text.endswith(("v", "z", "ge", "be")):
        return False
    return not re.search(r"(.)\1$", text) or text[-1] in _V


def _has_vowel(text: str) -> bool:
    return any(c in _V for c in text)


def _prefers_whole(word: str, first: str) -> bool:
    """ "Inkt" and "online" do not start with "in" and "on", and "nader" not with "na"."""
    rest = word[len(first) :]
    if first in ("in", "on", "om", "op", "af", "na", "een", "aan", "mee", "toe", "oor", "mid"):
        # One consonant after a short word opens its syllable: "open", "ander", "nade-loos".
        if rest[0] in _V and first[-1] not in _V and len(rest) < 5:
            return True
        if first == "na" and not re.match(r"(?:de|ge|be|ver|ma|slag|druk|kijk|me)", rest):
            return True
        if first == "in" and re.match(r"(?:g|k)(?:[^aeiouyrl]|$|s)", rest):
            return True
        if first == "op" and re.match(r"(?:en|er|ti|e$|p)", rest):
            return True
        if first == "on" and re.match(r"(?:der|t(?!e|r|o)|line|s$|ze)", rest):
            return True
        if first == "af" and rest.startswith(("fi", "ri")):
            return True
    return False


def _joined(parts: tuple[str, str]) -> str:
    first, rest = (_say(part) if part not in _WEAK else _strong(part) for part in parts)
    if PRIMARY not in first:
        first = _stress_first(first)
    if parts[0] in ("over", "onder", "door", "voor", "achter", "om") and parts[1].startswith(
        ("ge", "be", "ver")
    ):
        pass
    return _met(first, rest.replace(PRIMARY, SECONDARY))


def _strong(word: str) -> str:
    return _stress_first(_WEAK[word])


def _stress_first(sound: str) -> str:
    match = re.search(r"[aeiouyøœɑɔəɛɪʌIɒæA]", sound)
    return sound[: match.start()] + PRIMARY + sound[match.start() :] if match else sound


def _met(first: str, rest: str) -> str:
    """Two words in one: "goed" and "doen" share one sound."""
    plain = rest.lstrip(SECONDARY + PRIMARY)
    if first.endswith("t") and plain.startswith("d"):
        return first[:-1] + rest
    if first and plain and first[-1] == plain[0] and first[-1] not in "aeiouyːə":
        return first[:-1] + rest
    return first + rest


# --------------------------------------------------------------------------
# From letters to sounds
# --------------------------------------------------------------------------

_LONG = {"a": "aː", "e": "eː", "i": "i", "o": "oː", "u": "y", "y": "i"}
_SHORT = {"a": "ɑ", "e": "ɛ", "i": "ɪ", "o": "ɔ", "u": "ø", "y": "ɪ"}
_PAIRS = {
    "aai": "aːj", "ooi": "oːj", "oei": "uj", "eeuw": "eʊ", "ieuw": "iw", "auw": "ʌʊ",
    "ouw": "ʌʊ", "aa": "aː", "ee": "eː", "oo": "oː", "uu": "y", "ie": "i", "oe": "u",
    "eu": "øː", "ui": "œy", "ij": "ɛɪ", "ei": "ɛɪ", "ou": "ʌʊ", "au": "ʌʊ", "ai": "ɑj",
    "uw": "yʊ", "eau": "oː", "oi": "ɔj",
}  # fmt: skip
_ACCENTED = {
    "é": "eː", "è": "ɛ", "ê": "ɛː", "á": "aː", "à": "aː", "â": "aː", "ó": "oː", "ò": "ɔ",
    "ô": "oː", "ú": "y", "û": "y", "í": "i", "î": "i", "ö": "øː", "ü": "y", "ä": "ɛː",
}  # fmt: skip
_DIAERESIS = {"ë": "e", "ï": "i", "ö": "o", "ü": "u", "ä": "a"}

_CONSONANTS = (
    ("schr", "sxr"), ("sch", "sx"), ("tsch", "ʧ"), ("tch", "ʧ"), ("ch", "x"), ("ţ", "ts"), (r"\|", ""), ("zj", "ʒ"), ("sj", "ʃ"),
    ("sh(?=.)", "ʃ"), ("ngk", "ŋk"), ("nk", "ŋk"), ("nc(?=k)", "ŋ"), ("ng", "ŋ"), ("qu", "kʋ"),
    ("th", "t"), ("ph", "f"), ("ck", "k"), ("dt$", "t"), ("bt$", "pt"), ("x", "ks"), ("cc(?=[eiy])", "ks"),
    ("c(?=[eiyéèë])", "s"), ("c", "k"), ("tj", "tʲ"), ("wr", "vr"), ("w", "ʋ"), ("j", "j"),
    ("g", "ɣ"), ("v", "v"), ("z", "z"), ("q", "k"),
)  # fmt: skip


#: Words that end in -er of themselves, so -eren after them is not stressed.
_OWN_ER = re.compile(
    r"(?:lev|tov|bet|zek|ham|wat|ad|zom|cijf|off|regent|lett|numm|av|ov|kam|log|ned|ed|wed"
    r"|sch?ouw|vied|vijz|verov|bew|[a-z]*(?:ui|ij|ei|ie|oe|ou|au|aa|eu)[a-z]{1,3}"
    r"|[a-z]*[aeiou](?:nd|st|mm|tt|dd|kk|bb|pp|nn|ld|lt|nt|nk|rk|cht|mp|rst|kst|ng))$"
)

#: Spelling that does not say how it sounds, written the way it does.
_RESPELLED: tuple[tuple[str, str], ...] = (
    (r"(?<=[cp])tie(?!f|v)", "sie"),
    (r"(?<=[aeiouynr])tie(?!f|n|nd|r|k|p|t|v)", "ţie"),
    (r"(?<=[aeiouynrcp])tion", "sjon"),
    (r"tiaal", "sjaal"),
    (r"tial", "sjal"),
    (r"ciaal", "sjaal"),
    (r"cial", "sjal"),
    (r"(?<=[^aeiou])iseer", "izeer"),
    (r"(?<=[^aeiou])iser(?=(?:en|end|ende|ing|ingen)$)", "izer"),
    (r"(?<=[^aeiou])isa(?=ţ)", "iza"),
    (r"isch(?=$|en?$|e?[a-z]{4,})", "ies"),
    (r"(?<=[a-z]{2})age(?=s?$)", "aazje"),
    (r"air(?=e?$)", "èr"),
    (r"^chr", "kr"),
    (r"^ch", "sj"),
    (r"ieu(?!w)", "jeu"),
    (r"ie(?=e[erl])", "i|"),
    (r"(?<=[^aeiou][aeiou])tje", "ttje"),
    (r"qu", "kw"),
    (r"eau", "oo"),
)


def _respelled(word: str) -> str:
    for pattern, replacement in _RESPELLED:
        word = re.sub(pattern, replacement, word)
    return word


def _by_rules(word: str) -> str:
    word = _respelled(word)
    syllables = _syllables(word)
    return _render(word, syllables)


@lru_cache(maxsize=1)
def _vowel_pattern() -> re.Pattern[str]:
    pairs = "|".join(sorted(_PAIRS, key=len, reverse=True))
    return re.compile(rf"(?:{pairs})|[{_V}]")


def _syllables(word: str) -> list[tuple[str, str, str]]:
    """Each as what comes before the vowel, the vowel, and what comes after."""
    vowels = list(_vowel_pattern().finditer(word))
    found: list[tuple[str, str, str]] = []
    start = 0
    for number, vowel in enumerate(vowels):
        last = number == len(vowels) - 1
        after = word[vowel.end() :] if last else word[vowel.end() : vowels[number + 1].start()]
        keep = after if last else after[: _cut(after)]
        found.append((word[start : vowel.start()], vowel.group(), keep))
        start = vowel.end() + len(keep)
    return found


_ONSETS = re.compile(
    r"(?:schr|sch|spr|str|spl|chr|[bdfgkptv]r|[bfgkpsv]l|kn|kw|tw|dw|zw|sj|zj|ch|th|ph|qu|tj"
    r"|st(?=$)|.)$"
)


def _cut(between: str) -> int:
    """How many of the consonants between two vowels close the first syllable."""
    if len(between) < 2:
        return int(between == "x")
    if between in ("ch", "ng", "sch", "sj", "zj", "sh", "ph", "th", "x", "tj"):
        return {"ch": 2, "ng": 2, "sch": 1, "sh": 1, "x": 1}.get(between, 0)
    onset = _ONSETS.search(between)
    size = len(onset.group()) if onset else 1
    if between[:-1].endswith("ng") and size == 1:
        size = 1
    return max(1, len(between) - size)


_SCHWA_ENDS = re.compile(
    r"^(?:|n|r|l|m|s|nd|nde|rd|rt|rs|ls|lt|ld|ns|nt|rts|rst|lst|ne?n|mt|ms|d|t|rm|ren)$"
)


def _render(word: str, syllables: list[tuple[str, str, str]]) -> str:
    if not syllables:
        return _consonants(word, at_end=True)
    vowels = [_vowel(syllables, index) for index in range(len(syllables))]
    len(syllables)
    start = 0
    for prefix in _UNSTRESSED_START:
        rest = word[len(prefix) :]
        if (
            word.startswith(prefix)
            and len(syllables) > 1
            and _STARTS.match(rest)
            and _has_vowel(rest)
            and not _no_prefix(prefix, rest)
        ):
            size = len(prefix)
            vowels[0] = "ɔ" if prefix == "ont" else "ɛ" if prefix in ("her",) else "ə"
            # The prefix is a syllable of its own, whatever the letters after it.
            first = re.match(rf"([^{_V}]*)([{_V}])(.*)", prefix)
            assert first
            inner = _syllables(word[size:])
            syllables = [(first[1], first[2], first[3]), *inner]
            vowels = [vowels[0], *(_vowel(inner, i) for i in range(len(inner)))]
            start = 1
            break
    drawn = _drawn(word, syllables, start)
    vowels = _reduce(syllables, vowels, start, drawn)
    main = drawn if drawn is not None else _first_full(word, vowels, start)
    return _write(syllables, vowels, main)


def _no_prefix(prefix: str, rest: str) -> bool:
    """ "Geel", "beter", and "erg" have no prefix."""
    if prefix in ("ge", "be"):
        if rest[0] in "eiu" and not rest.startswith(("ei", "ij", "ui", "in", "ie")):
            return True
        # "gele", "beker", "beter", "geven", "bezem": one more syllable with a stomme e.
        return bool(re.fullmatch(r"[^aeiouy]{1,2}(?:e|en|er|el|em|ers|els|ens)", rest))
    if prefix == "her":
        return bool(re.match(r"(?:fst|t|s|b|m|p|r)", rest)) and not rest.startswith("ste")
    if prefix == "er":
        return not rest.startswith(("var", "ken", "naar", "gens"))
    return False


def _vowel(syllables: list[tuple[str, str, str]], index: int) -> str:
    before, letters, after = syllables[index]
    if letters in _PAIRS:
        sound = _PAIRS[letters]
        following = after or (syllables[index + 1][0] if index + 1 < len(syllables) else "")
        if following.startswith("r"):
            if letters == "ee":
                closes = index and after in ("r", "rd", "rt")
                return "ɪ" if closes else "ɪː"
            if letters == "oo" and after:
                return "ɔː"
        return sound
    if letters in _ACCENTED and letters not in _DIAERESIS:
        return _ACCENTED[letters]
    plain = _DIAERESIS.get(letters, letters)
    if after:
        return _SHORT[plain]
    if plain == "e" and index + 1 < len(syllables) and syllables[index + 1][0].startswith("r"):
        return "ɪː"
    return _LONG[plain]


def _reduce(
    syllables: list[tuple[str, str, str]], vowels: list[str], start: int, drawn: int | None
) -> list[str]:
    """Which e is a "stomme e"."""
    vowels = list(vowels)
    count = len(vowels)
    for index in range(start, count):
        _, letters, after = syllables[index]
        last = index == count - 1
        if index in (start, drawn):
            continue
        if drawn is not None and index < drawn and letters == "e":
            if not after and not syllables[index + 1][0].startswith("r"):
                vowels[index] = "ə"
        elif letters in ("e", "ë"):
            following = syllables[index + 1][0] if not last else ""
            if (last and _SCHWA_ENDS.match(after)) or (
                not last
                and (after in ("", "r", "l", "n", "m", "s") or not after)
                and not (after in ("l", "n", "s", "m", "r") and following.startswith(after))
            ):
                vowels[index] = "ə"
        elif letters == "i" and after in ("g", "gs", "gst"):
            vowels[index] = "ə"
        elif letters == "i" and not after and not last and syllables[index + 1][0] == "g":
            if syllables[index + 1][1] == "e":
                vowels[index] = "ə"
        elif (
            letters == "ij"
            and syllables[index][0].endswith("l")
            and (after.startswith("k") or (not last and syllables[index + 1][0].startswith("k")))
        ):
            vowels[index] = "ə"
    return vowels


def _drawn(word: str, syllables: list[tuple[str, str, str]], start: int) -> int | None:
    """The syllable that an ending from another language gives the stress."""
    count = len(syllables)
    if match := _BEFORE.search(word):
        # "Situatie" and "politie": the vowel right before -tsie, -sie, -iek.
        at = sum(1 for _ in _vowel_pattern().finditer(word[: match.start()])) - 1
        return at if at >= start else None
    if (match := _STRESSED_END.search(word)) is None:
        return None
    ending = match.group()
    if ending.startswith("er") and _OWN_ER.match(word[: match.start()][_prefix_size(word) :]):
        return None
    at = sum(1 for _ in _vowel_pattern().finditer(word[: match.start()]))
    if ending.startswith(("ion",)):
        at += 1
    return at if start <= at < count and at >= 1 and (at > start or start == 0) else None


def _prefix_size(word: str) -> int:
    return next((len(p) for p in _UNSTRESSED_START if word.startswith(p)), 0)


def _first_full(word: str, vowels: list[str], start: int) -> int:
    count = len(vowels)
    full = [i for i in range(start, count) if vowels[i] != "ə"]
    if not full:
        return min(start, count - 1)
    # "Pyjama" and "tomaten" have it on the last but one.
    if len(full) > 2 and word[-1] in "aeiou" and full[-1] == count - 1:
        return full[-2]
    return full[0]


def _write(syllables: list[tuple[str, str, str]], vowels: list[str], main: int) -> str:
    said = []
    previous = main
    marks = {main: PRIMARY}
    for index in range(main - 2, -1, -2):
        if vowels[index] != "ə":
            marks[index] = SECONDARY
    for index in range(main + 2, len(vowels)):
        if vowels[index] not in ("ə",) and index - previous >= 2 and index < len(vowels) - 0:
            marks[index] = SECONDARY
            previous = index
    for index, (before, _, after) in enumerate(syllables):
        last = index == len(syllables) - 1
        ahead = "" if last else syllables[index + 1][0]
        onset = _consonants(before, at_end=False, vowel=syllables[index][1])
        coda = _consonants(after, at_end=True, ahead=ahead)
        if coda.endswith("n") and re.match(
            "k|q|c(?!h|[eiyé]|$)", ahead + ("" if last else syllables[index + 1][1])
        ):
            coda = f"{coda[:-1]}ŋ"
        said.append(onset + marks.get(index, "") + vowels[index] + coda)
    return _smooth("".join(said))


_HARD = str.maketrans({"b": "p", "d": "t", "z": "s", "v": "f", "ɣ": "x"})
_VOICELESS = frozenset("ptksfxʃʧ")


def _consonants(letters: str, *, at_end: bool, ahead: str = "", vowel: str = "") -> str:
    if not letters:
        return ""
    text = letters
    out = ""
    while text:
        for pattern, sound in _CONSONANTS:
            if match := re.match(pattern, text + vowel):
                out += sound
                text = text[match.end() :]
                break
        else:
            out += text[0]
            text = text[1:]
    out = re.sub(r"(.)\1", r"\1", out)
    if at_end:
        out = out.replace("ɡ", "ɣ")
        # "Hebben" and "liggen" have one soft sound, and so has "abrupt".
        if not (ahead and (ahead[0] == letters[-1] or re.match("[rl]", ahead) and len(out) == 1)):
            soft = len(ahead) == 1 and ahead == "d" and out[-1:] in ("v", "z", "ɣ", "f", "s")
            out = out if soft else out.translate(_HARD)
    return out


def _smooth(sound: str) -> str:
    sound = re.sub(r"([ptkbdfvszxɣmnlrŋʋ])([ˈˌ]?)\1", r"\2\1", sound)
    return sound.replace("nˌk", "ŋˌk")
