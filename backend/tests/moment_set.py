"""A fixed set of spoken texts, to measure how well the app chooses moments.

The texts are in ``moments/*.txt``. All of them were made up for this set, so there are
no real people in them. Every text says where its good moments start and end:

    <<  the best first word follows        >>  the best last word was just before
    <   this start is good too             >   this end is good too
    |   a second of silence                /   half a second

Four sets: ``tuning`` and ``holdout`` are written neatly, ``review`` comes from somebody
who did not make the choices, and ``noisy`` has half sentences, no punctuation, or periods
in the wrong places. All of them have been used to work on the choices by now, so the
numbers for a video nobody has seen are lower. ``spoken.json`` holds what speech
recognition heard when a computer voice read them (``tests/speak_moments.py``).

``python tests/moment_set.py`` prints the tables of docs/MOMENTS.md, and with
``--clips NAME`` what was chosen in one set.
"""

from __future__ import annotations

import json
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from trendknip.db.models import Clip
from trendknip.pipeline import quick
from trendknip.pipeline.highlights import _lines, build_clips
from trendknip.pipeline.language import plain, word_set
from trendknip.pipeline.prepare import Silence
from trendknip.pipeline.transcript import Transcript, Word
from trendknip.providers import DetectionConfig, TranscriptWindow, base

FOLDER = Path(__file__).with_name("moments")

#: How long an average speaker takes.
LETTER_S = 0.055
WORD_S = 0.12
COMMA_S = 0.15
SENTENCE_S = 0.45
PAUSES = {"|": 1.0, "/": 0.5}

MAX_TITLE_CHARS = 60
#: A title that ends with one of these was cut off.
DANGLING = word_set(
    "the a an and or but of to in on at for with that because if when de het een en "
    "of maar van naar in op voor met dat omdat als toen die te"
)


@dataclass
class Moment:
    #: The best first word comes first.
    starts: list[int] = field(default_factory=list)
    ends: list[int] = field(default_factory=list)

    @property
    def first(self) -> int:
        return min(self.starts)

    @property
    def last(self) -> int:
        return max(self.ends)

    def shares(self, clip: Clip) -> bool:
        return clip.start_word <= self.last and clip.end_word >= self.first


@dataclass
class Case:
    name: str
    transcript: Transcript
    silences: list[Silence]
    moments: list[Moment]
    #: How many words a clip may start or end beside the mark. Speech recognition hears
    #: other words, so there the place of a mark is not exact.
    slack: int = 0


SETS = ("review", "noisy", "tuning", "holdout")


def load(name: str) -> list[Case]:
    blocks = (FOLDER / f"{name}.txt").read_text(encoding="utf-8").split("== ")[1:]
    return [_read(*block.split("\n", 1)) for block in blocks]


def load_spoken(name: str) -> list[Case]:
    """The same texts as speech recognition heard them."""
    heard = json.loads((FOLDER / "spoken.json").read_text(encoding="utf-8"))
    return [
        _as_heard(case, **heard[key])
        for case in load(name)
        if (key := f"{name}/{case.name}") in heard
    ]


def _as_heard(
    case: Case, words: list[tuple[str, float, float]], silences: list[tuple[float, float]]
) -> Case:
    written = [plain(word.text) for word in case.transcript.words]
    heard = [plain(text) for text, _, _ in words]
    blocks = SequenceMatcher(None, written, heard, autojunk=False).get_matching_blocks()
    places = {b.a + i: b.b + i for b in blocks for i in range(b.size)}

    def place(index: int, step: int) -> int:
        """Of a word, or else of the first one after or before it that was understood."""
        known = next(i for i in range(index, index + 40 * step, step) if i in places)
        return max(0, min(len(words) - 1, places[known] - (known - index)))

    return Case(
        case.name,
        Transcript(words=[Word(*word) for word in words], language=case.transcript.language),
        [Silence(*silence) for silence in silences],
        [
            Moment([place(i, 1) for i in m.starts], [place(i, -1) for i in m.ends])
            for m in case.moments
        ],
        slack=2,
    )


def _read(name: str, text: str) -> Case:
    words: list[Word] = []
    silences: list[Silence] = []
    moments: list[Moment] = []
    now = 0.0
    quiet_since = 0.0
    for piece in text.split():
        if piece in PAUSES:
            now += PAUSES[piece]
        elif piece in ("<<", "<"):
            if piece == "<<":
                moments.append(Moment([len(words)]))
            else:
                moments[-1].starts.append(len(words))
        elif piece == ">":
            moments[-1].ends.append(len(words) - 1)
        elif piece == ">>":
            moments[-1].ends.insert(0, len(words) - 1)
        else:
            if now - quiet_since >= 0.3 and words:
                silences.append(Silence(quiet_since, now))
            end = now + WORD_S + LETTER_S * len(piece)
            words.append(Word(piece, round(now, 3), round(end, 3)))
            quiet_since = end
            now = end + (SENTENCE_S if words[-1].ends_sentence else 0.02)
            now += COMMA_S if piece.endswith((",", ":")) else 0
    return Case(name, Transcript(words=words, language=name[:2]), silences, moments)


def combined(cases: list[Case]) -> Case:
    """One long video with everything in it, to compare moments with each other."""
    words: list[Word] = []
    silences: list[Silence] = []
    moments: list[Moment] = []
    for case in cases:
        offset, late = len(words), (words[-1].end + 2.0 if words else 0.0)
        words += [Word(w.text, w.start + late, w.end + late) for w in case.transcript.words]
        silences += [Silence(s.start + late, s.end + late) for s in case.silences]
        moments += [
            Moment([i + offset for i in m.starts], [i + offset for i in m.ends])
            for m in case.moments
        ]
    language = cases[0].name[:2]
    return Case(f"{language} all", Transcript(words=words, language=language), silences, moments)


# --------------------------------------------------------------------------
# Choosing
# --------------------------------------------------------------------------

Choose = Callable[[Case, DetectionConfig], list[base.ClipCandidate]]


def without_ai(case: Case, config: DetectionConfig) -> list[base.ClipCandidate]:
    return quick.select(case.transcript, config)


def clips_of(case: Case, choose: Choose, config: DetectionConfig | None = None) -> list[Clip]:
    config = config or DetectionConfig()
    return build_clips(
        case.transcript,
        choose(case, config),
        config,
        job_id="job",
        provider="test",
        duration_s=case.transcript.duration + 1,
        silences=case.silences,
    )


# --------------------------------------------------------------------------
# Imitations of an AI
# --------------------------------------------------------------------------


def _answer(
    case: Case, clips: list[dict[str, object]], *, by_line: bool = False
) -> list[base.ClipCandidate]:
    window = TranscriptWindow(
        "",
        0,
        len(case.transcript.words) - 1,
        words=[word.text for word in case.transcript.words],
        lines=_lines(case.transcript) if by_line else [],
    )
    return base.parse_answer(json.dumps({"clips": clips}), window)


def _good(case: Case, moment: Moment) -> dict[str, object]:
    text = case.transcript.text_between
    start, end = moment.starts[0], moment.ends[0]
    answer: dict[str, object] = {
        "start_word_index": start,
        "hook": text(start, start + 6),
        "score": 85,
        "reason": "Strong opening and a clear point.",
    }
    if "payoff_word_index" not in str(base.ANSWER_SCHEMA):  # version 2 of the prompt
        return answer | {"end_word_index": end, "title": "A title for viewers"}
    return answer | {
        "payoff_word_index": end,
        "payoff": text(end - 5, end),
        "titles": ["A title for viewers", "Another title", "A third title"],
        "opening_text": "Watch this",
        "description": "What this is about.",
        "hashtags": ["subject"],
    }


def perfect_ai(case: Case, _: DetectionConfig) -> list[base.ClipCandidate]:
    return _answer(case, [_good(case, moment) for moment in case.moments])


def sloppy_ai(case: Case, _: DetectionConfig) -> list[base.ClipCandidate]:
    """Miscounts words, and forgets or stretches the other fields."""
    chance = random.Random(case.name)
    end = "payoff_word_index"
    clips = []
    for moment in case.moments:
        clip = _good(case, moment)
        end = end if end in clip else "end_word_index"
        clip["start_word_index"] = max(0, moment.starts[0] + chance.randint(-6, 6))
        clip[end] = moment.ends[0] + chance.randint(-6, 6)
        if "titles" in clip:
            clip["payoff"] = "in other words"
            if chance.random() < 0.5:
                clip["hook"] = "something like this was said"
                clip["payoff"] = _good(case, moment)["payoff"]
            clip["titles"] = ["Long title " * 12, "", "Fits"]
            clip["hashtags"] = ["#two words", "#ok", "ok", "x" * 60, "fine"]
            clip["opening_text"] = "Far too long for the screen " * 5
            del clip["description"]
        clips.append(clip)
    return _answer(case, clips)


def line_ai(case: Case, _: DetectionConfig) -> list[base.ClipCandidate]:
    """A small model at home, which only sees a number per line and quotes half of the time."""
    chance = random.Random(case.name)
    lines = _lines(case.transcript)
    clips = []
    for moment in case.moments:
        clip = _good(case, moment)
        clip["start_word_index"] = max(i for i in lines if i <= moment.starts[0])
        clip["payoff_word_index"] = max(i for i in lines if i <= moment.ends[0])
        if chance.random() < 0.5:
            clip["payoff"] = "in other words"
        del clip["opening_text"], clip["description"]
        clips.append(clip)
    return _answer(case, clips, by_line=True)


def wrong_ai(case: Case, _: DetectionConfig) -> list[base.ClipCandidate]:
    """Invents positions, turns them around, and praises the filler."""
    chance = random.Random(case.name)
    last = len(case.transcript.words) - 1
    clips = []
    for _ in range(4):
        clip = _good(case, Moment([0], [last]))
        end = "payoff_word_index" if "payoff_word_index" in clip else "end_word_index"
        clip["start_word_index"] = chance.randint(0, last * 2)
        clip[end] = chance.randint(0, last * 2)
        clip["hook"] = "nobody ever said this"
        if "payoff" in clip:
            clip["payoff"] = "nor this either"
        clips.append(clip)
    try:
        return _answer(case, clips)
    except base.BadAnswer:
        return []  # the app reports it, instead of making clips


# --------------------------------------------------------------------------
# Measuring
# --------------------------------------------------------------------------


@dataclass
class Result:
    clips: int = 0
    #: Clips with any part of a good moment.
    useful: int = 0
    opens: int = 0
    lands: int = 0
    one_subject: int = 0
    #: All three.
    right: int = 0
    titles: int = 0
    moments: int = 0
    found: int = 0
    dull: int = 0
    refused: int = 0
    right_scores: list[int] = field(default_factory=list)
    wrong_scores: list[int] = field(default_factory=list)

    @property
    def score_says_something(self) -> float:
        """How often a right clip scores higher than a wrong one. A half is chance."""
        pairs = [(r, w) for r in self.right_scores for w in self.wrong_scores]
        return self.share(sum((r > w) + 0.5 * (r == w) for r, w in pairs), len(pairs))

    def share(self, part: float, whole: int) -> float:
        return part / whole if whole else 1.0

    def _percent(self, part: int) -> str:
        return f"{part / self.clips:.0%}" if self.clips else "no clips"

    def row(self) -> list[str]:
        return [
            f"{self.found} of {self.moments}",
            *map(self._percent, (self.opens, self.lands, self.one_subject, self.right)),
            f"{self.refused} of {self.dull}" if self.dull else "n/a",
            self._percent(self.titles),
        ]


def measure(cases: list[Case], choose: Choose) -> Result:
    result = Result()
    for case in cases:
        clips = clips_of(case, choose)
        result.moments += len(case.moments)
        result.found += sum(any(m.shares(clip) for clip in clips) for m in case.moments)
        if not case.moments:
            result.dull += 1
            result.refused += not clips
        for clip in clips:
            result.clips += 1
            moments = [m for m in case.moments if m.shares(clip)]
            moment = moments[0] if moments else None
            result.titles += _is_whole_title(case, clip, moment)
            if moment is None:
                result.wrong_scores.append(clip.score)
                continue
            result.useful += 1
            slack = case.slack
            opens = any(abs(clip.start_word - i) <= slack for i in moment.starts)
            lands = any(abs(clip.end_word - i) <= slack for i in moments[-1].ends)
            alone = (
                len(moments) == 1
                and moment.first - slack <= clip.start_word
                and clip.end_word <= moment.last + slack
            )
            right = opens and lands and alone
            result.opens += opens
            result.lands += lands
            result.one_subject += alone
            result.right += right
            (result.right_scores if right else result.wrong_scores).append(clip.score)
    return result


def _is_whole_title(case: Case, clip: Clip, moment: Moment | None) -> bool:
    """Not cut off, short enough, and the ending stays a surprise."""
    words = clip.title.rstrip("?!. ").split()
    if not words or len(clip.title) > MAX_TITLE_CHARS or "…" in clip.title:
        return False
    if words[-1].strip(",;:").lower() in DANGLING or clip.title[-1] in ",;:":
        return False
    end = moment.ends[0] if moment else clip.end_word
    start = end
    while start > clip.start_word and not case.transcript.words[start - 1].ends_sentence:
        start -= 1
    payoff = case.transcript.text_between(start, end).rstrip("?!. ")
    return clip.title.rstrip("?!. ") not in payoff or start == clip.start_word


METHODS: dict[str, Choose] = {
    "Without AI": without_ai,
    "Perfect AI": perfect_ai,
    "Sloppy AI": sloppy_ai,
    "AI with a number per line": line_ai,
    "Wrong AI": wrong_ai,
}


def main() -> None:
    print(
        "| Texts | Choice | Moments found | Opens well | Ends on the point | One subject "
        "| All three | Filler refused | Title whole |"
    )
    print("|" + "---|" * 9)
    results = []
    for name in SETS:
        for kind, cases in (("written", load(name)), ("spoken", load_spoken(name))):
            if cases:
                results.append((f"{name}, {kind}", "Without AI", measure(cases, without_ai)))
    for language in ("nl", "en"):
        cases = [case for name in SETS for case in load(name) if case.name[:2] == language]
        found = measure([combined(cases)], without_ai)
        results.append((f"all in one video, {language}", "Without AI", found))
    everything = [case for name in SETS for case in load(name)]
    for label, choose in METHODS.items():
        results.append(("all, written", label, measure(everything, choose)))
    heard = [case for name in SETS for case in load_spoken(name)]
    results.append(("all, spoken", "Without AI", measure(heard, without_ai)))
    for name, label, found in results:
        print("| " + " | ".join([name, label, *found.row()]) + " |")

    for name, cases in (("written", everything), ("spoken", heard)):
        found = measure(cases, without_ai)
        print(f"\n{name}: a right clip scores higher in {found.score_says_something:.0%}")
        print(f"right {sorted(found.right_scores)}\nwrong {sorted(found.wrong_scores)}")

    if "--clips" in sys.argv:
        name = sys.argv[sys.argv.index("--clips") + 1]
        for case in [*load(name), *load_spoken(name)]:
            print(f"\n== {case.name}: " + str([(m.starts, m.ends) for m in case.moments]))
            for clip in clips_of(case, without_ai):
                text = case.transcript.text_between(clip.start_word, clip.end_word)
                print(f"  {clip.score} {clip.start_word}-{clip.end_word} [{clip.title}] {text}")


if __name__ == "__main__":
    main()
