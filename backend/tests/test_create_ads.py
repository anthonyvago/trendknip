"""Ads and invitations: the facts of the user are in them, and nothing else is claimed."""

from __future__ import annotations

import json
from typing import Any

import pytest

from trendknip.create import ads, facts, stories
from trendknip.create.model import Creation, Video
from trendknip.create.understand import understand
from trendknip.providers.base import BadAnswer, ModelChoice
from trendknip.providers.ollama_provider import OllamaProvider

#: Prompt, name, and words that have to be in the text.
PROMPTS = [
    (
        'create an ad about my new company called "Social Media Kit", which is about teaching new '
        "Instagram users how to edit and capture their photos to make their photos more aesthetic.",
        "Social Media Kit",
        "photos edit capture aesthetic new Instagram users",
    ),
    (
        'Make an ad for my bakery "Sweet Corner" in Leeds. We bake fresh bread and cinnamon rolls '
        "every morning. Open from 7 am.",
        "Sweet Corner",
        "Leeds fresh bread cinnamon rolls 7 am",
    ),
    (
        "promo video for FixMyBike, we repair bikes at your home in Bristol, first check is free",
        "FixMyBike",
        "repair bikes at your home Bristol first check free",
    ),
    (
        "Advertentie voor mijn kapsalon Knip & Co in Utrecht, 20% korting op je eerste knipbeurt",
        "Knip & Co",
        "kapsalon Utrecht 20% korting eerste knipbeurt",
    ),
    (
        "Maak een reclamefilmpje van 20 seconden over mijn bedrijf genaamd "
        '"De Groene Tuin", dat tuinen aanlegt en onderhoudt voor drukke gezinnen.',
        "De Groene Tuin",
        "tuinen onderhoudt drukke gezinnen",
    ),
    (
        "I need a commercial for my dog walking service called Happy Paws for people who work "
        "all day",
        "Happy Paws",
        "dog walking people who work all day",
    ),
    (
        "Maak een video om mijn webshop Loods 12 te promoten, wij verkopen tweedehands meubels en "
        "lampen. www.loods12.nl",
        "Loods 12",
        "tweedehands meubels lampen www.loods12.nl",
    ),
    (
        "an ad for Bright Math, online tutoring that helps teenagers with math exams",
        "Bright Math",
        "helps teenagers math exams",
    ),
    (
        "Reclame voor schoonmaakbedrijf Fris & Klaar, wij maken kantoren en trappenhuizen schoon. "
        "Bel 030-1234567",
        "Fris & Klaar",
        "kantoren trappenhuizen schoon 030-1234567",
    ),
    (
        "Create a short promo for my yoga studio Still Water in Austin: morning classes for "
        "beginners, first class free",
        "Still Water",
        "Austin morning classes beginners first class free",
    ),
    (
        "Maak een advertentie voor mijn bedrijf 'Mooi Beeld', dat ondernemers leert hoe ze betere "
        "foto's maken en bewerken om hun webshop mooier te maken",
        "Mooi Beeld",
        "ondernemers betere foto's te maken en te bewerken webshop mooier",
    ),
]


def order(prompt: str, position: int = 1) -> stories.Order:
    creation = Creation(prompt=prompt, plan=understand(prompt))
    creation.videos = [Video(creation_id=creation.id, position=position)]
    return stories.order_for(creation, position)


@pytest.mark.parametrize(("prompt", "name", "words"), PROMPTS)
def test_every_fact_is_in_it_and_nothing_else(prompt: str, name: str, words: str) -> None:
    for _ in range(12):
        wanted = order(prompt)
        assert wanted.plan.kind == "ad"
        assert wanted.is_told
        story = stories.tell(wanted)
        text = story.text
        assert text.count(name) >= 2
        assert name in story.scenes[-1].text or name in story.scenes[-2].text
        assert name not in story.scenes[0].text
        for word in words.split():
            assert word.lower() in text.lower(), (word, text)
        given = wanted.plan.facts
        assert given
        assert ads.faults([scene.text for scene in story.scenes], given, prompt) is None, text
        assert not set("{}¤") & set(text)
        assert stories.language_of(text) == wanted.plan.language
        signs = [t.word for s in story.scenes if s.shows for t in s.shows.things if t.word]
        assert signs[-1] == name[:24]


def test_eight_videos_get_eight_shapes() -> None:
    prompt = f"{PROMPTS[2][0]}"
    told: list[stories.Story] = []
    for position in range(1, 9):
        creation = Creation(prompt=prompt, plan=understand(prompt))
        creation.videos = [Video(creation_id=creation.id, position=position)]
        used = [story.plot for story in told]
        told.append(stories.tell(stories.order_for(creation, position, used=used)))
    assert {story.plot for story in told} == set(ads.SHAPES)


@pytest.mark.parametrize(
    ("prompt", "missing"),
    [
        ("make an ad for my company", ["name", "what"]),
        ('an ad for my company "Blue Door"', ["what"]),
        ("Reclame voor een bedrijf dat fietsen repareert", ["name"]),
        ("uitnodiging voor het feest van Studio Zon", ["when"]),
        ("a story about an ad", []),
        ("een spannend verhaal over een dief", []),
    ],
)
def test_asks_for_what_is_missing(prompt: str, missing: list[str]) -> None:
    plan = understand(prompt)
    assert (facts.missing(plan.kind, plan.facts) if plan.facts else []) == missing


def test_an_invitation() -> None:
    prompt = (
        "Uitnodiging voor de opening van mijn winkel Studio Zon op zaterdag 6 juni om 14.00 uur "
        "in Gouda"
    )
    text = stories.tell(order(prompt)).text
    assert text.count("zaterdag 6 juni om 14.00 uur") == 2
    assert "voor de opening van Studio Zon" in text
    assert "In Gouda." in text


GOOD = [
    "You take twenty photos and keep none.",
    "So your page stays empty for another week.",
    "Social Media Kit changes that for new Instagram users.",
    "You learn how to capture a photo and how to edit it, until it looks aesthetic.",
    "You see it yourself, photo after photo, on your own phone.",
    "Look up Social Media Kit and start with your first photo today.",
]


class Large(OllamaProvider):
    name = "large"  # so it is not asked in steps, see stories.write

    def __init__(self, *answers: list[str]) -> None:
        super().__init__("large", base_url="http://127.0.0.1:9")
        self.answers, self.asked = list(answers), list[str]()

    async def _complete(self, system: str, user: str, schema: Any = None, images: Any = ()) -> str:
        self.asked.append(user)
        scenes = [{"text": text, "picture": "a photo"} for text in self.answers.pop(0)]
        return json.dumps({"title": "A kit", "description": "For you.", "scenes": scenes})

    async def _list_models(self) -> list[ModelChoice]:
        return []


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({2: "The right kit changes that for new Instagram users."}, "has to be in it twice"),
        ({5: "That is how good your photos can be with Social Media Kit."}, "what the viewer"),
        ({4: "Already 500 customers did it before you, photo after photo."}, "did not say this"),
        ({1: "That's when things get difficult for you and for your page."}, "says nothing"),
    ],
)
async def test_a_large_model_is_held_to_the_facts(change: dict[int, str], reason: str) -> None:
    bad = [change.get(number, text) for number, text in enumerate(GOOD)]
    model = Large(bad, GOOD)
    story = await stories.write(model, order(PROMPTS[0][0]))
    assert reason in model.asked[1]
    assert story.text == " ".join(GOOD)


async def test_after_three_times_the_app_writes_it() -> None:
    bad = ["People often take bad photos.", "That is hard.", "It is for anyone.", *GOOD[3:5]]
    story = await stories.write(Large(bad, bad, bad), order(PROMPTS[0][0]))
    assert story.plot in ads.SHAPES


@pytest.mark.parametrize(
    ("prompt", "kind"),
    [
        (PROMPTS[0][0].replace("create an ad about ", ""), "ad"),
        ('mijn nieuwe bedrijf genaamd "Loods 12", dat oude meubels opknapt', "ad"),
        ("a story about my company called Loods 12", "story"),
        ("how my company grew in one year", "story"),
    ],
)
def test_something_of_the_user_with_a_name_is_an_ad(prompt: str, kind: str) -> None:
    assert understand(prompt).kind == kind


async def test_a_model_without_a_usable_answer_gets_the_text_of_the_app() -> None:
    class Broken(Large):
        async def _complete(self, *_: Any, **__: Any) -> str:
            raise BadAnswer("it stopped early (length)")

    story = await stories.write(Broken(), order(PROMPTS[0][0]))
    assert story.plot in ads.SHAPES
