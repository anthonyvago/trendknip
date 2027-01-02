"""What a voice has to say for what is written: "7 am", "20%", "www.loods12.nl", "030-1234567".

Every engine gets plain words, so none of them has to guess. The answer has one entry for each
written word, because the captions show what is written while the voice says something longer.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from ..model import Language

# --------------------------------------------------------------------------
# Numbers
# --------------------------------------------------------------------------

_EN = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_EN_TENS = ["x", "x", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_NL = [
    "nul",
    "een",
    "twee",
    "drie",
    "vier",
    "vijf",
    "zes",
    "zeven",
    "acht",
    "negen",
    "tien",
    "elf",
    "twaalf",
    "dertien",
    "veertien",
    "vijftien",
    "zestien",
    "zeventien",
    "achttien",
    "negentien",
]
_NL_TENS = [
    "x",
    "x",
    "twintig",
    "dertig",
    "veertig",
    "vijftig",
    "zestig",
    "zeventig",
    "tachtig",
    "negentig",
]
_EN_LARGE = ((10**9, "billion"), (10**6, "million"), (1000, "thousand"), (100, "hundred"))
_NL_LARGE = ((10**9, "miljard"), (10**6, "miljoen"))


def english_number(number: int) -> str:
    if number < 20:
        return _EN[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        return _EN_TENS[tens] + (f"-{_EN[ones]}" if ones else "")
    for size, name in _EN_LARGE:
        if number >= size:
            many, rest = divmod(number, size)
            said = f"{english_number(many)} {name}"
            return f"{said} {english_number(rest)}" if rest else said
    raise AssertionError


def dutch_number(number: int) -> str:
    if number < 20:
        return _NL[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        if not ones:
            return _NL_TENS[tens]
        return f"{_NL[ones]}{'ën' if _NL[ones].endswith('e') else 'en'}{_NL_TENS[tens]}"
    if number < 1000:
        many, rest = divmod(number, 100)
        return f"{_NL[many] if many > 1 else ''}honderd" + (dutch_number(rest) if rest else "")
    if number < 10**6:
        many, rest = divmod(number, 1000)
        said = f"{dutch_number(many) if many > 1 else ''}duizend"
        return f"{said} {dutch_number(rest)}" if rest else said
    for size, name in _NL_LARGE:
        if number >= size:
            many, rest = divmod(number, size)
            said = f"{dutch_number(many)} {name}"
            return f"{said} {dutch_number(rest)}" if rest else said
    raise AssertionError


def _year(number: int, language: Language) -> str:
    """1998 and 2026 the way people say them."""
    first, last = divmod(number, 100)
    if language == "nl":
        if 1100 <= number < 2000:
            return dutch_number(first) + (f" {dutch_number(last)}" if last else "honderd")
        return dutch_number(number)
    if 2000 <= number < 2010 or not last:
        return english_number(number) if first % 10 == 0 else f"{english_number(first)} hundred"
    return f"{english_number(first)} {'oh ' if last < 10 else ''}{english_number(last)}"


_EN_ORDINAL = {
    "one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth",
    "nine": "ninth", "twelve": "twelfth",
}  # fmt: skip


def _ordinal(number: int, language: Language) -> str:
    if language == "nl":
        known = {1: "eerste", 3: "derde", 8: "achtste"}
        if number in known:
            return known[number]
        said = dutch_number(number)
        return said + ("de" if number < 20 else "ste")
    head, _, last = re.sub("([ -])(?=[^ -]+$)", r"\1|", english_number(number)).rpartition("|")
    if last in _EN_ORDINAL:
        return head + _EN_ORDINAL[last]
    return head + (f"{last[:-1]}ieth" if last.endswith("y") else f"{last}th")


# --------------------------------------------------------------------------
# Letters
# --------------------------------------------------------------------------

_NAMES: dict[Language, dict[str, str]] = {
    "en": dict(
        zip(
            "abcdefghijklmnopqrstuvwxyz",
            [
                "ay",
                "bee",
                "see",
                "dee",
                "ee",
                "eff",
                "gee",
                "aitch",
                "eye",
                "jay",
                "kay",
                "ell",
                "em",
                "en",
                "oh",
                "pee",
                "cue",
                "are",
                "ess",
                "tee",
                "you",
                "vee",
                "double you",
                "ex",
                "why",
                "zee",
            ],
            strict=True,
        )
    ),
    "nl": dict(
        zip(
            "abcdefghijklmnopqrstuvwxyz",
            [
                "aa",
                "bee",
                "see",
                "dee",
                "ee",
                "ef",
                "gee",
                "haa",
                "ie",
                "jee",
                "kaa",
                "el",
                "em",
                "en",
                "oo",
                "pee",
                "kuu",
                "er",
                "es",
                "tee",
                "uu",
                "vee",
                "wee",
                "iks",
                "ij",
                "zet",
            ],
            strict=True,
        )
    ),
}
_SIGNS: dict[Language, dict[str, str]] = {
    "en": {
        ".": "dot", "/": "slash", "-": "dash", "_": "underscore", "@": "at", "&": "and",
        "+": "plus", "%": "percent", "=": "equals", "#": "hashtag", "°": "degrees",
        "×": "times", "€": "euros", "$": "dollars", "£": "pounds",
    },
    "nl": {
        ".": "punt", "/": "slash", "-": "streepje", "_": "liggend streepje", "@": "apenstaartje",
        "&": "en", "+": "plus", "%": "procent", "=": "is", "#": "hashtag", "°": "graden",
        "×": "keer", "€": "euro", "$": "dollar", "£": "pond",
    },
}  # fmt: skip
#: Endings of web addresses that are said as a word.
_SAID_ENDINGS = frozenset(
    ["com", "net", "org", "info", "shop", "online", "store", "app", "dev", "amsterdam", "gent"]
)

_ABBREVIATIONS: dict[Language, dict[str, str]] = {
    "en": {
        "mr.": "mister", "mrs.": "missus", "ms.": "miz", "dr.": "doctor", "prof.": "professor",
        "st.": "saint", "e.g.": "for example", "i.e.": "that is", "etc.": "et cetera",
        "vs.": "versus", "vs": "versus", "approx.": "approximately", "incl.": "including",
        "excl.": "excluding", "no.": "number", "ave.": "avenue", "rd.": "road", "jr.": "junior",
        "sr.": "senior", "ltd.": "limited", "inc.": "incorporated", "co.": "company",
        "dept.": "department", "tel.": "telephone", "w/": "with", "24/7": "twenty-four seven",
        "ok": "okay",
    },
    "nl": {
        "bijv.": "bijvoorbeeld", "bv.": "bijvoorbeeld", "b.v.": "bee vee", "o.a.": "onder andere",
        "d.w.z.": "dat wil zeggen", "enz.": "enzovoort", "etc.": "etcetera",
        "m.a.w.": "met andere woorden", "i.p.v.": "in plaats van", "t.o.v.": "ten opzichte van",
        "m.b.t.": "met betrekking tot", "a.u.b.": "alstublieft", "aub": "alstublieft",
        "s.v.p.": "alstublieft", "t/m": "tot en met", "nr.": "nummer", "nrs.": "nummers",
        "dhr.": "de heer", "mevr.": "mevrouw", "mw.": "mevrouw", "dr.": "dokter",
        "prof.": "professor", "ca.": "ongeveer", "circa": "ongeveer", "incl.": "inclusief",
        "excl.": "exclusief", "p.p.": "per persoon", "p/p": "per persoon", "p.m.": "per maand",
        "n.v.t.": "niet van toepassing", "tel.": "telefoon", "blz.": "bladzijde",
        "max.": "maximaal", "min.": "minimaal", "gem.": "gemiddeld", "jl.": "jongstleden",
        "a.s.": "aanstaande", "v.a.": "vanaf", "vs.": "tegen", "evt.": "eventueel",
        "24/7": "vierentwintig zeven", "n.a.v.": "naar aanleiding van",
        "z.s.m.": "zo snel mogelijk",
        "ok": "oké",
    },
}  # fmt: skip
_UNITS: dict[Language, dict[str, str]] = {
    "en": {
        "km": "kilometres", "cm": "centimetres", "mm": "millimetres", "m": "metres",
        "kg": "kilos", "g": "grams", "ml": "millilitres", "l": "litres", "min": "minutes",
        "sec": "seconds", "s": "seconds", "h": "hours", "hr": "hours", "hrs": "hours",
        "mins": "minutes", "mi": "miles", "ft": "feet", "lb": "pounds", "lbs": "pounds",
        "oz": "ounces", "mph": "miles per hour", "gb": "gigabytes", "mb": "megabytes",
        "k": "thousand", "m2": "square metres", "m²": "square metres", "x": "times",
        "°c": "degrees Celsius", "°f": "degrees Fahrenheit", "°": "degrees", "%": "percent",
    },
    "nl": {
        "km": "kilometer", "cm": "centimeter", "mm": "millimeter", "m": "meter", "kg": "kilo",
        "g": "gram", "gr": "gram", "ml": "milliliter", "cl": "centiliter", "l": "liter",
        "min": "minuten", "sec": "seconden", "s": "seconden", "u": "uur", "gb": "gigabyte",
        "mb": "megabyte", "k": "duizend", "m2": "vierkante meter", "m²": "vierkante meter",
        "x": "keer", "°c": "graden Celsius", "°": "graden", "%": "procent",
        "km/u": "kilometer per uur",
    },
}  # fmt: skip
_MONEY: dict[Language, dict[str, tuple[str, str]]] = {
    "en": {"$": ("dollar", "dollars"), "€": ("euro", "euros"), "£": ("pound", "pounds")},
    "nl": {"$": ("dollar", "dollar"), "€": ("euro", "euro"), "£": ("pond", "pond")},
}
_LARGE: dict[Language, frozenset[str]] = {
    "en": frozenset({"thousand", "million", "billion"}),
    "nl": frozenset({"duizend", "miljoen", "miljard"}),
}
_HALF_DAY = re.compile(r"(?i)^([ap])\.?m\.?$")

_BEFORE = "\"'“‘(«[*_"
_AFTER = "\"'”’)»]*_.,;:!?…"
_NUMBER = r"\d+(?:[.,]\d+)*"


def spoken(text: str, language: Language) -> list[str]:
    """For each written word what is said, with its punctuation. Empty when it is silent."""
    return _Speaker(language).read(text.split())


class _Speaker:
    def __init__(self, language: Language) -> None:
        self.language = language
        self.number: Callable[[int], str] = dutch_number if language == "nl" else english_number

    def read(self, words: list[str]) -> list[str]:
        said: list[str] = []
        while len(said) < len(words):
            at = len(said)
            if run := self._telephone(words, at):
                said += run
                continue
            word = words[at]
            after = words[at + 1] if at + 1 < len(words) else ""
            if self._is_followed(word, after):
                said += self._pair(word, after)
                continue
            said.append(self._one(word))
        if said and words[-1].endswith(".") and not said[-1].endswith((".", "!", "?")):
            said[-1] += "."
        return said

    # -- two words that belong together -----------------------------------

    def _is_followed(self, word: str, after: str) -> bool:
        plain = after.rstrip(_AFTER).lower()
        if re.fullmatch(rf"[{_BEFORE}]*[$€£]", word) and re.match(r"\d", after):
            return True
        if not re.fullmatch(rf"[{_BEFORE}]*[$€£]?{_NUMBER}", word):
            # "19:30 uur" says "uur" already.
            return plain == "uur" and re.fullmatch(r"\d{1,2}[:.]\d\d", word) is not None
        if self.language == "en" and _HALF_DAY.match(after.rstrip(_AFTER + ".")):
            return True
        if plain == "uur" and re.fullmatch(r"\d{1,2}[:.]\d\d", word):
            return True
        if word.lstrip(_BEFORE)[0] in "$€£":
            return plain in _LARGE[self.language]
        return plain in _UNITS[self.language] and plain not in ("x", "s", "u", "h", "k", "g", "l")

    def _pair(self, word: str, after: str) -> list[str]:
        end = after[len(after.rstrip(_AFTER)) :]
        plain = after.rstrip(_AFTER).lower()
        number = word.lstrip(_BEFORE)
        if number in tuple("$€£"):
            return ["", self._one(f"{number}{after}")]
        if self.language == "en" and (half := _HALF_DAY.match(after.rstrip(_AFTER + "."))):
            stop = re.sub(r"^\.(?=.)|^\.$", "", end) if "." in after.rstrip(_AFTER) else end
            return [self._one(word), f"{self._spell(half[1] + 'm')}{stop}"]
        if plain == "uur":
            return [self._one(number.replace(".", ":")), end]
        if number[0] in "$€£":
            unit = _MONEY[self.language][number[0]][1]
            return [self._one(number[1:]), f"{plain} {unit}{end}"]
        name = _UNITS[self.language][plain]
        return [self._one(word), f"{self._single(number, name)}{end}"]

    def _single(self, number: str, unit: str) -> str:
        if self.language == "en" and number == "1":
            return re.sub(r"^(\w+?)s\b", r"\1", unit).replace("feet", "foot")
        if self.language == "nl" and number == "1":
            return {"minuten": "minuut", "seconden": "seconde"}.get(unit, unit)
        return unit

    # -- telephone numbers -------------------------------------------------

    def _telephone(self, words: list[str], at: int) -> list[str] | None:
        run = []
        for word in words[at:]:
            plain = word.strip(_BEFORE + _AFTER)
            if not re.fullmatch(r"\+?[\d()/-]+", plain) or not re.search(r"\d", plain):
                break
            run.append(word)
            if word[-1] in ".,;:!?":
                break
        digits = re.sub(r"\D", "", "".join(run))
        first = run[0].lstrip(_BEFORE) if run else ""
        usual = 9 <= len(digits) <= 15 and first.startswith(("0", "+", "(", "1-", "8"))
        if not usual and not (len(digits) >= 10 and "-" in "".join(run)):
            return None
        said = []
        for word in run:
            groups = re.findall(r"\+|\d+", word)
            parts = []
            for group in groups:
                if group == "+":
                    parts.append("plus")
                else:
                    pieces = _in_groups(group)
                    parts.append(
                        ", ".join(" ".join(self.number(int(d)) for d in p) for p in pieces)
                    )
            text = ", ".join(parts).replace("plus, ", "plus ")
            end = word[len(word.rstrip(_AFTER)) :].replace(")", "")
            said.append(text + (end or ("" if word is run[-1] else ",")))
        return said

    # -- one word ----------------------------------------------------------

    def _one(self, written: str) -> str:
        word = written.lstrip(_BEFORE)
        start = '"' if '"' in written[: len(written) - len(word)] else ""
        lower = word.lower()
        known = _ABBREVIATIONS[self.language]
        for end in ("", ",", ")", "!", "?", ":", ";", "."):
            if lower.endswith(end) and lower.removesuffix(end) in known:
                return start + known[lower.removesuffix(end)] + end.replace(")", "")
        plain = word.rstrip(_AFTER)
        end = word[len(plain) :].replace(")", "").replace("]", "")
        if not plain:
            sign = _SIGNS[self.language].get(word.strip(), "")
            return sign or start + re.sub(r"[*_()\[\]]", "", word)
        return start + self._plain(plain) + end

    def _plain(self, word: str) -> str:
        if address := self._address(word):
            return address
        if re.search(r"\d", word):
            return self._with_digits(word)
        if word in ("-", "–", "—"):
            return "—"
        if len(word) > 1 and word.startswith("#"):
            return f"hashtag {self._parts(word[1:])}"
        if re.search(r"[@&+%=°×€$£]", word):
            return self._signs(word)
        letters = word.replace(".", "")
        if re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]?", word) or (
            letters.isalpha()
            and letters.isascii()
            and 2 <= len(letters) <= 5
            and (letters.isupper() or not re.search("[aeiouyAEIOUY]", letters))
            and not _is_sayable(letters)
        ):
            return self._spell(letters)
        if "-" in word.strip("-") and any(
            part.isupper() and len(part) > 1 for part in word.split("-")
        ):
            return " ".join(self._plain(part) for part in word.split("-") if part)
        return word.replace("_", " ").replace("/", ", ")

    def _address(self, word: str) -> str | None:
        """Of a website or for mail."""
        found = re.sub(r"(?i)^https?://", "", word)
        if not re.fullmatch(
            r"(?i)(?:[\w.+-]+@)?(?:[\w-]+\.)+[a-z]{2,10}(?:/[\w./?=&#%-]*)?", found
        ) or not re.search(r"(?i)\.(?:[a-z]{2,10})(?:/|$)", found):
            return None
        if re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]{1,2}", found) or found.endswith("/"):
            found = found.rstrip("/")
            if re.fullmatch(r"(?:[A-Za-z]\.)+[A-Za-z]{1,2}", found):
                return None
        said = []
        for part in re.findall(r"[^\W_]+|[._@/-]", found):
            if part in _SIGNS[self.language]:
                said.append(_SIGNS[self.language][part])
            elif part.lower() == "www":
                # Without the commas an English voice loses count.
                name = _NAMES[self.language]["w"]
                said.append(
                    " ".join([f"{name},"] * 3) if self.language == "en" else self._spell(part)
                )
            else:
                said.append(self._parts(part))
        host, _, path = found.partition("/")
        ending = host.rpartition(".")[2].lower()
        if ending not in _SAID_ENDINGS:
            # "Nl" and "be" are letters, wherever the address ends.
            index = len(said) - 1 - (len(re.findall(r"[^\W_]+|[._@/-]", path)) + 1 if path else 0)
            said[index] = self._spell(ending)
        return " ".join(said)

    def _parts(self, word: str) -> str:
        """ "Loods12" and "SocialMediaKit" are several words."""
        parts = re.findall(r"\d+|[A-ZÀ-Þ]?[a-zß-ÿ]+|[A-ZÀ-Þ]+(?![a-zß-ÿ])|[A-ZÀ-Þ]", word)
        return " ".join(self._digits(p) if p.isdigit() else self._plain(p) for p in parts)

    def _digits(self, digits: str) -> str:
        if digits.startswith("0") and len(digits) > 1 or len(digits) > 4:
            return " ".join(self.number(int(d)) for d in digits)
        return self.number(int(digits))

    def _spell(self, letters: str) -> str:
        names = _NAMES[self.language]
        return " ".join(names[c] for c in letters.lower() if c in names)

    def _signs(self, word: str) -> str:
        said = re.sub(r"[@&+%=°×€$£]", lambda m: f" {_SIGNS[self.language][m[0]]} ", word).split()
        return " ".join(said)

    def _with_digits(self, word: str) -> str:
        nl = self.language == "nl"
        if match := re.fullmatch(r"(\d{1,2}):(\d\d)(?i:([ap])\.?m\.?)?", word):
            return self._time(int(match[1]), int(match[2]), match[3])
        if match := re.fullmatch(r"(?i)(\d{1,2})([ap])\.?m\.?", word):
            return f"{self.number(int(match[1]))} {self._spell(match[2] + 'm')}"
        if match := re.fullmatch(rf"([$€£])({_NUMBER})(?:,-)?(k|m)?", word):
            return self._money(match[1], match[2], match[3])
        if match := re.fullmatch(rf"({_NUMBER})([$€£])", word):
            return self._money(match[2], match[1], None)
        if match := re.fullmatch(r"(\d+)(st|nd|rd|th)" if not nl else r"(\d+)(e|de|ste)", word):
            return _ordinal(int(match[1]), self.language)
        if match := re.fullmatch(rf"({_NUMBER})\s?[-–]\s?({_NUMBER})(%?)", word):
            between = "tot" if nl else "to"
            unit = f" {_SIGNS[self.language]['%']}" if match[3] else ""
            return f"{self._amount(match[1])} {between} {self._amount(match[2])}{unit}"
        if match := re.fullmatch(rf"([-−+]?)({_NUMBER})([^\d\s]{{0,4}}[²2]?)", word):
            sign, number, unit = match.groups()
            before = {"+": "plus ", "": ""}.get(sign, "min " if nl else "minus ")
            if not unit:
                return before + self._amount(number)
            if name := _UNITS[self.language].get(unit.lower()):
                return f"{before}{self._amount(number)} {self._single(number, name)}"
        if match := re.fullmatch(r"(\d{1,2})/(\d{1,2})", word):
            fraction = _FRACTIONS[self.language].get((int(match[1]), int(match[2])))
            if fraction:
                return fraction
        if match := re.fullmatch(rf"({_NUMBER})'s|({_NUMBER})s", word):
            return f"{self._amount(match[1] or match[2])}s"
        said = []
        for part in re.findall(rf"{_NUMBER}|[^\W\d_]+|[@&+%=°×€$£/]", word):
            if part[0].isdigit():
                said.append(self._digits(part) if part.isdigit() else self._amount(part))
            elif part in _SIGNS[self.language]:
                said.append(_SIGNS[self.language][part])
            else:
                said.append(self._spell(part) if len(part) < 3 and part.isupper() else part)
        return " ".join(said)

    def _time(self, hour: int, minute: int, half: str | None) -> str:
        if hour > 24 or minute > 59:
            return f"{self.number(hour)} {self.number(minute)}"
        if self.language == "nl":
            return f"{self.number(hour)} uur" + (f" {self.number(minute)}" if minute else "")
        late = f" {self._spell(half + 'm')}" if half else ""
        if not minute:
            return self.number(hour) + (late or " o'clock")
        return f"{self.number(hour)} {'oh ' if minute < 10 else ''}{self.number(minute)}{late}"

    def _money(self, sign: str, amount: str, large: str | None) -> str:
        one, many = _MONEY[self.language][sign]
        decimal = "," if self.language == "nl" else "."
        whole, _, cents = amount.partition(decimal)
        if large:
            name = {"k": "duizend", "m": "miljoen"} if decimal == "," else _MAGNITUDE
            return f"{self._amount(amount)} {name[large]} {many}"
        units = int(re.sub(r"\D", "", whole))
        said = f"{self.number(units)} {one if units == 1 else many}"
        if cents and int(cents):
            said += f" {self.number(int(cents.ljust(2, '0')[:2]))}"
        return said

    def _amount(self, written: str) -> str:
        """A number with points and commas, which mean the opposite in Dutch and English."""
        decimal, thousands = (",", ".") if self.language == "nl" else (".", ",")
        if re.fullmatch(rf"\d{{1,3}}(?:\{thousands}\d{{3}})+(?:\{decimal}\d+)?", written):
            written = written.replace(thousands, "")
            if decimal not in written:
                return self.number(int(written))
        elif written.count(".") + written.count(",") > 1:
            return " ".join(self._amount(part) for part in re.split(r"[.,]", written))
        whole, _, rest = written.replace(thousands, decimal).partition(decimal)
        if rest:
            point = "komma" if decimal == "," else "point"
            said = (
                self._digits(rest)
                if decimal == "," and len(rest) < 3
                else " ".join(self.number(int(d)) for d in rest)
            )
            return f"{self.number(int(whole))} {point} {said}"
        if len(whole) == 4 and 1100 <= int(whole) < 2100:
            return _year(int(whole), self.language)
        if len(whole) > 12 or (whole.startswith("0") and len(whole) > 1):
            return " ".join(self.number(int(d)) for d in whole)
        return self.number(int(whole))


_MAGNITUDE = {"k": "thousand", "m": "million"}
_FRACTIONS: dict[Language, dict[tuple[int, int], str]] = {
    "en": {
        (1, 2): "a half", (1, 3): "a third", (2, 3): "two thirds", (1, 4): "a quarter",
        (3, 4): "three quarters",
    },
    "nl": {
        (1, 2): "een half", (1, 3): "een derde", (2, 3): "twee derde", (1, 4): "een kwart",
        (3, 4): "drie kwart",
    },
}  # fmt: skip


def _in_groups(digits: str) -> list[str]:
    """Long rows are easier to remember, and to say, in threes and twos."""
    if len(digits) <= 4:
        return [digits]
    if len(digits) == 10 and digits.startswith("06"):
        return [digits[:2], digits[2:4], digits[4:6], digits[6:8], digits[8:]]
    groups = [digits[i : i + 3] for i in range(0, len(digits), 3)]
    if len(groups[-1]) == 1:
        groups[-2:] = [groups[-2] + groups[-1]]
    return groups


_LETTER_BY_LETTER = frozenset(
    ["usa", "uae", "ceo", "cio", "ufo", "diy", "faq", "atm", "iou", "eta", "aka"]
)


def _is_sayable(letters: str) -> bool:
    """ "NASA" and "SAVE" are words, "KNVB" and "BBQ" are not."""
    lower = letters.lower()
    if lower in _LETTER_BY_LETTER:
        return False
    vowels = len(re.findall("[aeiouy]", lower))
    return (
        bool(vowels)
        and len(lower) > 2
        and not re.search("[^aeiouy]{4}", lower)
        and bool(
            re.fullmatch(
                r"[^aeiouy]{0,2}[aeiouy]+[^aeiouy]{1,2}(?:[aeiouy]+[^aeiouy]{0,2})?", lower
            )
        )
    )
