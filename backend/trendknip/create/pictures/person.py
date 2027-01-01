"""Who plays in a video with realistic pictures of an AI: the same words in every request."""

from __future__ import annotations

_PEOPLE = (
    "a woman of about 30 with shoulder-length dark brown hair, in a cream knitted sweater",
    "a man of about 35 with short black hair and a light beard, in a navy blue shirt",
    "a woman of about 40 with curly black hair, in an olive green jacket",
    "a man of about 28 with wavy blond hair, in a grey hooded sweater",
    "a woman of about 50 with short grey hair, in a dark red blouse",
    "a man of about 45 with a shaved head and glasses, in a white shirt",
)
_LIGHT = (
    "soft warm morning light from a window",
    "bright natural daylight",
    "golden light of the late afternoon",
)


def person_for(seed: int) -> str:
    return _PEOPLE[seed % len(_PEOPLE)]


def light_for(seed: int) -> str:
    return _LIGHT[seed // 7 % len(_LIGHT)]


def without_names(text: str) -> str:
    """Names of people have no place in a request: they can be of somebody real."""
    words = text.split()

    def is_name(i: int) -> bool:
        if not words[i][:1].isupper() or len(words[i]) == 1:
            return False
        begins = i == 0 or words[i - 1][-1] in ".!?"
        # The first word of a sentence, unless the next one shows that it is a name.
        return not begins or words[i + 1 : i + 2] != [] and words[i + 1][:1].isupper()

    kept = [word for i, word in enumerate(words) if not is_name(i)]
    return " ".join(kept) or "an everyday scene"
