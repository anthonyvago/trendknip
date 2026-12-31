"""What the app knows about spoken Dutch and English, without AI.

Only lists of common words and the shape of sentences. It understands nothing of what is
said; ``quick`` and ``openings`` use it to tell a strong sentence from a weak one.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property

from .transcript import Transcript, Word

#: Speakers without punctuation, or a model that leaves it out, would otherwise give one
#: endless sentence.
MAX_SENTENCE_WORDS = 25
#: Somebody can really say a sentence this long, when it has a period.
MAX_WITH_PERIOD = 60
#: A pause this long ends a sentence even without punctuation.
SENTENCE_PAUSE_S = 1.0
#: Greetings of two words that each mean something else.
GOOD_DAY = {"good morning", "good afternoon", "good evening", "fijn dat", "leuk dat"}

#: How a sentence starts that greets, or announces the video.
INTRODUCTIONS = (
    *("hello", "hi ", "hey ", "welcome", "in this video", "in this episode", "today we", *GOOD_DAY),
    *("hallo", "hoi ", "welkom", "goedemorgen", "goedemiddag", "goedenavond", "in deze video"),
    *("in deze aflevering", "vandaag gaan we", "we gaan vandaag", "fijn dat u", "zullen we"),
)

#: In a stretch without punctuation, this is enough.
SHORT_PAUSE_S = 0.35


@dataclass(frozen=True)
class Vocabulary:
    #: Sounds and words that say nothing at the start of a sentence.
    fillers: frozenset[str]
    #: The same, but only before a comma or another one: "So, um" and not "So nice".
    pause_words: frozenset[str]
    #: Words at the start that need what was said before.
    leaning: frozenset[str]
    #: Words that stand for a person or thing named before.
    references: frozenset[str]
    #: "It", which only leans on what came before in a short sentence.
    it: str
    #: Words of a greeting, and of talk about the channel or the video itself.
    greetings: frozenset[str]
    #: What else such a sentence is made of.
    small_talk: frozenset[str]
    #: Say nothing at the start of a sentence, before a comma.
    empty_phrases: tuple[str, ...]
    #: Announce a new subject, when they come first.
    shifts: frozenset[str]
    #: Words of loss, danger, money, feeling, extremes, and surprise: something is at stake.
    strong: frozenset[str]
    #: Words that turn a sentence against what somebody expects.
    contrast: frozenset[str]
    #: The speaker tells something about themselves.
    personal: frozenset[str]
    #: The viewer is spoken to.
    viewer: frozenset[str]
    #: Numbers written as words. "One" is left out: it is mostly not a number.
    numbers: frozenset[str]
    #: Words that tie a sentence to the one before it, anywhere in it.
    ties: frozenset[str]
    #: So common that sharing one says nothing about the subject.
    common: frozenset[str]


def word_set(text: str) -> frozenset[str]:
    """Reads better than a list with a hundred quotation marks."""
    return frozenset(text.split())


DUTCH = Vocabulary(
    fillers=word_set("eh ehm uh um uhm hm nou enfin afijn"),
    pause_words=word_set("ja oke oké ok goed zo kijk luister dus"),
    leaning=word_set("dus en maar want of ook daarom daardoor daarna toen dan bovendien waardoor"),
    references=word_set("hij zij ze hem hen hun die dat deze daar"),
    it="het",
    greetings=word_set(
        "welkom hallo hoi hey goedemorgen goedemiddag goedenavond abonneer abonneren kanaal video "
        "video's aflevering sponsor gesponsord kortingscode link linkje beschrijving bio reactie "
        "reacties duimpje kijken kijkt kijkers luisteren luistert bedankt dank"
    ),
    small_talk=word_set(
        "allemaal iedereen lieve beste mensen vrienden jullie terug nieuwe volgende keer week "
        "vandaag morgen beginnen begin gaan leuk fijn weer vergeet vergeten laat achter onder "
        "onderin hieronder geef even alvast tot bent klik vind vindt staat zien eerst samen"
    ),
    empty_phrases=(
        "zoals ik al zei",
        "zoals ik net zei",
        "weet je",
        "weet je wel",
        "even kijken",
        "hoe zeg je dat",
    ),
    shifts=word_set("goed oké ok verder kortom enfin afijn volgende trouwens"),
    strong=word_set(
        "nooit altijd niemand iedereen geheim fout fouten fouts beste slechtste ergste grootste "
        "engste duurste belangrijkste probleem oplossing waarheid leugen "
        "liegen loog mythe bewijs gevaar gevaarlijk risico gif dood doden dodelijk stierf "
        "overleden sterven ziek ziekte kanker ongeluk ambulance brand brandweer "
        "vuur politie gevangenis ruzie oorlog "
        "bang angst doodsbang huilen huilde tranen lachte trots schaamte spijt jaloers eenzaam "
        "verliefd liefde haat verloor verliezen verloren kwijt kwijtgeraakt gered redde redden "
        "ontslagen failliet geld euro euro's miljoen schuld schulden rekening betalen betaal kost "
        "kosten kostte gratis besparen bespaard verdienen verdiende rijk arm gestolen bedrogen "
        "geweigerd weigerde verboden stiekem ineens plotseling eindelijk opeens ongelooflijk "
        "bizar vreemd verrassend onthoud stop stoppen begin verander veranderde veranderen "
        "ontdekte ontdekt mislukt mislukte lukt lukte gewonnen won echt eigenlijk kapot verstopte "
        "raar gek droom dromen geheimen truc trucs tip tips verschil resultaat"
    ),
    contrast=word_set("niet geen maar toch zonder niets nergens behalve juist terwijl liever"),
    personal=word_set("ik mijn"),
    viewer=word_set("je jij jou jouw jullie u uw"),
    numbers=word_set(
        "twee drie vier vijf zes zeven acht negen tien elf twaalf vijftien twintig dertig veertig "
        "vijftig zestig zeventig tachtig negentig honderd duizend miljoen miljard procent helft "
        "dubbel"
    ),
    ties=word_set(
        "hij zij ze hem haar hen hun die dat dit deze daarom daardoor daarmee ervan erin eruit "
        "eraan omdat zodat want dus toen dan nog ook weer later"
    ),
    common=word_set(
        "de het een en of maar van naar in op aan uit om te tot voor met bij als dan toen er ik je "
        "jij we wij hij zij ze mijn zijn haar ons onze hun is was waren ben bent heb hebt heeft "
        "had hadden hebben wordt werd worden kan kun kon kunnen zal zou moet moest gaan ging "
        "gaat ga doen deed doe doet niet geen wel nog al ook dat die dit deze wat wie waar hoe "
        "waarom wanneer veel meer heel zo nu hier daar iets niets alles over onder door zich "
        "zei zegt zeggen zag kwam komt komen"
    ),
)

ENGLISH = Vocabulary(
    fillers=word_set("eh er uh um uhm hm yeah anyway"),
    pause_words=word_set("yes ok okay alright so well right like look listen now"),
    leaning=word_set("so and but because or also then therefore plus which whereas"),
    references=word_set("he she they him them that those these there"),
    it="it",
    greetings=word_set(
        "welcome hello hi hey goodmorning subscribe subscribed subscribing channel video videos "
        "episode sponsor sponsored discount code link links description bio comment comments like "
        "watching listening thanks thank"
    ),
    small_talk=word_set(
        "everybody everyone guys friends folks dear all back again new next last time week today "
        "today's tomorrow morning afternoon evening good great start begin before forget don't "
        "leave left below button hit click press please first you'll having nice"
    ),
    empty_phrases=(
        "like i said",
        "as i said",
        "as i mentioned",
        "you know",
        "i mean",
        "let me see",
        "let's see",
    ),
    shifts=word_set("anyway okay ok next alright right moving"),
    strong=word_set(
        "never always nobody everybody everyone secret secrets mistake mistakes wrong best worst "
        "worse biggest greatest hardest scariest problem solution truth lie lies "
        "lied lying myth proof danger dangerous risk poison dead death die dies died dying kill "
        "killed killing sick illness cancer accident fire firemen ambulance police "
        "prison fight war afraid fear "
        "scared terrified cry cried crying tears laughed proud shame regret jealous alone lonely "
        "love loved hate hated lost lose loses losing saved save saves fired bankrupt broke money "
        "euros dollars million debt debts pay pays paid cost costs free earn earned rich poor "
        "stole stolen cheated refused refuse forbidden secretly suddenly finally unbelievable "
        "incredible weird strange surprising remember stop quit start change changed changes "
        "discovered failed fail fails failing failure won win really actually broken ruin ruins "
        "ruined crazy dream dreams trick tricks tip tips difference result forget forgets hurt"
    ),
    contrast=word_set(
        "not no but without nothing nowhere except instead however don't didn't doesn't can't "
        "cannot isn't wasn't won't wouldn't yet until"
    ),
    personal=word_set("i my i'm i've i'd"),
    viewer=word_set("you your yours yourself you're you'll you've"),
    numbers=word_set(
        "two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty "
        "fifty sixty seventy eighty ninety hundred thousand million billion percent half double"
    ),
    ties=word_set(
        "he she they it him her them his their its that this those these because so then when "
        "again also still which later there"
    ),
    common=word_set(
        "the a an and or but of to in on at for with from by into over under up down out off as if "
        "when then than there here i you we he she they it me us him her them my your our his "
        "their its is was were are am be been being have has had do does did will would can could "
        "should may might must not no yes that this those these what who where how why which much "
        "more very so now just one some any all go goes went going get got say said says see saw "
        "come came"
    ),
)

BOTH = Vocabulary(
    fillers=DUTCH.fillers | ENGLISH.fillers,
    pause_words=DUTCH.pause_words | ENGLISH.pause_words,
    leaning=DUTCH.leaning | ENGLISH.leaning,
    references=DUTCH.references | ENGLISH.references,
    it="it",
    greetings=DUTCH.greetings | ENGLISH.greetings,
    small_talk=DUTCH.small_talk | ENGLISH.small_talk,
    empty_phrases=DUTCH.empty_phrases + ENGLISH.empty_phrases,
    shifts=DUTCH.shifts | ENGLISH.shifts,
    strong=DUTCH.strong | ENGLISH.strong,
    contrast=DUTCH.contrast | ENGLISH.contrast,
    personal=DUTCH.personal | ENGLISH.personal,
    viewer=DUTCH.viewer | ENGLISH.viewer,
    numbers=DUTCH.numbers | ENGLISH.numbers,
    ties=DUTCH.ties | ENGLISH.ties,
    common=DUTCH.common | ENGLISH.common,
)


def vocabulary(language: str) -> Vocabulary:
    return {"nl": DUTCH, "en": ENGLISH}.get(language, BOTH)


_NOT_WORD = re.compile(r"[^\w'’]+")


def plain(text: str) -> str:
    """A word without punctuation and capitals."""
    return _NOT_WORD.sub("", text).replace("’", "'").strip("'").lower()


@dataclass(frozen=True)
class Sentence:
    first: int
    last: int
    words: tuple[Word, ...]
    vocabulary: Vocabulary

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return max(self.words[-1].end, self.words[0].start)

    @cached_property
    def text(self) -> str:
        return " ".join(word.text.strip() for word in self.words)

    @cached_property
    def plain(self) -> tuple[str, ...]:
        return tuple(text for word in self.words if (text := plain(word.text)))

    @cached_property
    def is_question(self) -> bool:
        return "?" in self.words[-1].text

    @cached_property
    def says_nothing(self) -> bool:
        """As a whole only a greeting, talk about the channel, or sounds.

        One such word is not enough: "Saying hello cost me my job" is a fine opening.
        """
        known = self.vocabulary
        rest = self.after_warming_up
        if not rest:
            return True
        greets = " ".join(rest[:2]) in GOOD_DAY or any(text in known.greetings for text in rest)
        telling = [
            text
            for text in rest
            if text in known.greetings or (len(text) > 2 and text not in known.common)
        ]
        empty = sum(text in known.greetings | known.small_talk for text in telling)
        return greets and empty >= 0.8 * len(telling)

    @cached_property
    def introduces(self) -> bool:
        """It starts with a greeting, or says what the video is going to be about.

        Mostly a dull start. But it can be a good one, so somebody who understands the
        text may choose it.
        """
        said = " ".join(self.after_warming_up[:3])
        return self.says_nothing or said.startswith(INTRODUCTIONS)

    @cached_property
    def warm_up(self) -> int:
        """How many words at the start say nothing, as in "Well, um, the bank called"."""
        known = self.vocabulary
        texts = [plain(word.text) for word in self.words]
        stops = [word.text.strip()[-1:] in {",", ".", "…", "?"} for word in self.words]
        count = 0
        while count < len(texts):
            following = texts[count + 1] if count + 1 < len(texts) else ""
            phrase = next((p.split() for p in known.empty_phrases if self._has_at(count, p)), None)
            if phrase and stops[min(count + len(phrase), len(stops)) - 1]:
                count += len(phrase)
            elif (
                not texts[count]
                or texts[count] in known.fillers
                or (
                    texts[count] in known.pause_words
                    and (count or stops[count] or following in known.fillers | known.pause_words)
                )
            ):
                count += 1
            else:
                break
        return count

    def _has_at(self, index: int, phrase: str) -> bool:
        words = phrase.split()
        return [plain(w.text) for w in self.words[index : index + len(words)]] == words

    @cached_property
    def after_warming_up(self) -> tuple[str, ...]:
        return tuple(text for w in self.words[self.warm_up :] if (text := plain(w.text)))

    @cached_property
    def shifts(self) -> bool:
        """It announces something else: "Anyway, the oven"."""
        first = self.words[0]
        return plain(first.text) in self.vocabulary.shifts and (
            len(self.words) == 1 or first.text.strip()[-1:] in {",", "."} or self.warm_up > 1
        )

    @cached_property
    def leans_on_before(self) -> bool:
        """Whoever starts here misses who or what this is about."""
        rest = self.after_warming_up
        if not rest:
            return False
        return rest[0] in self.vocabulary.leaning | self.vocabulary.references or (
            rest[0] == self.vocabulary.it and len(rest) <= 4
        )

    def count(self, words: frozenset[str]) -> int:
        return sum(text in words for text in self.plain)

    @cached_property
    def numbers(self) -> int:
        return sum(text in self.vocabulary.numbers or text[:1].isdigit() for text in self.plain)

    @cached_property
    def subjects(self) -> frozenset[str]:
        """The words that say what it is about, without their endings."""
        return frozenset(
            text[:6] for text in self.plain if len(text) > 3 and text not in self.vocabulary.common
        )


def sentences(transcript: Transcript) -> list[Sentence]:
    known = vocabulary(transcript.language)
    return [
        Sentence(first, last, tuple(transcript.words[first : last + 1]), known)
        for first, last in _ranges(transcript.words)
    ]


def _ranges(words: list[Word]) -> Iterator[tuple[int, int]]:
    first = 0
    for index, word in enumerate(words):
        is_last = index == len(words) - 1
        if is_last or word.ends_sentence or _gap(words, index) >= SENTENCE_PAUSE_S:
            yield from _split(words, first, index)
            first = index + 1


def _gap(words: list[Word], index: int) -> float:
    return words[index + 1].start - words[index].end


def _split(words: list[Word], first: int, last: int) -> Iterator[tuple[int, int]]:
    """Without punctuation, the pauses show where a sentence ends."""
    count = last - first + 1
    if count <= MAX_SENTENCE_WORDS or (words[last].ends_sentence and count <= MAX_WITH_PERIOD):
        yield first, last
        return
    gaps = {index: _gap(words, index) for index in range(first + 1, last - 1)}
    ends = [index for index, gap in gaps.items() if gap >= SHORT_PAUSE_S]
    if not ends and count > MAX_WITH_PERIOD:
        ends = [max(gaps, key=lambda index: gaps[index])]
    if not ends:
        yield first, last
        return
    for end in [*ends, last]:
        # A piece can still be too long, but it has fewer pauses left.
        yield from _split(words, first, end) if len(ends) == 1 else [(first, end)]
        first = end + 1
