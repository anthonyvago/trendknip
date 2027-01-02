"""Writing stories: the question, reading the answer, and what is refused."""

from __future__ import annotations

import json
from typing import Any

import pytest

from trendknip.create import plots, steps, stories
from trendknip.create.look import Character
from trendknip.create.model import Creation, Language, Options, Plan, Video
from trendknip.providers.base import (
    BadAnswer,
    LLMProvider,
    ModelChoice,
    extract_json_object,
)
from trendknip.providers.ollama_provider import OllamaProvider

TEXTS = [
    "A green door stood in the lobby, and nobody else could see it.",
    "Lina knocked three times, and something knocked back.",
    "Her friends laughed until the lights of the whole tower went out.",
    "Only the door still glowed, and a small voice asked for the password.",
    "Lina had never told anyone the word, so she whispered her own name.",
    "The door opened, and behind it sat the girl who had built the tower.",
    "She said she had waited nine years for somebody to knock.",
]
OTHER_TEXTS = [
    "Tom worked in a pizza shop for thirty days and earned nothing.",
    "Everybody else got ten coins an hour and bought hats.",
    "The manager checked the computer and turned pale.",
    "All of the money had been sent to another player every evening.",
    "Tom only smiled and kept on baking until closing time.",
    "The other player was seven and had no computer at home.",
    "She was his little sister, and she had saved enough for one.",
]


def scenes_of(texts: list[str]) -> list[dict[str, Any]]:
    return [{"text": text, "picture": "a green door"} for text in texts]


def answer(**changes: Any) -> dict[str, Any]:
    return {
        "hero": "Lina, a careful builder",
        "place": "The lobby of a tall tower",
        "ending": "The builder of the tower was waiting behind the door",
        "title": "Nobody else could see the door",
        "scenes": scenes_of(TEXTS),
        "description": "Lina finds a door.",
        "hashtags": ["#stories", "gaming", "viral"],
        **changes,
    }


OTHER = answer(
    hero="Tom, always too late",
    place="A pizza shop",
    ending="Every coin went to his little sister",
    title="He worked thirty days for nothing",
    scenes=scenes_of(OTHER_TEXTS),
)


def order(**changes: Any) -> stories.Order:
    values = {"prompt": "Roblox stories", "plan": Plan(subject="x", seconds=30), "kind": "a joke"}
    return stories.Order(**{**values, **changes})


class Scripted(LLMProvider):
    name = "large"

    def __init__(self, *answers: Any) -> None:
        super().__init__("m", base_url="http://127.0.0.1:9")
        self.answers = [json.dumps(a) for a in answers]
        self.questions: list[str] = []

    async def _complete(self, system: str, user: str, schema: Any = None, images: Any = ()) -> str:
        assert schema is stories.SCHEMA
        self.questions.append(user)
        return self.answers.pop(0)

    async def _list_models(self) -> list[ModelChoice]:
        return []


async def test_a_good_story_is_taken_at_once() -> None:
    story = await stories.write(Scripted(answer()), order())

    assert [scene.text for scene in story.scenes] == TEXTS
    assert story.scenes[0].wish == "a green door"
    assert story.hashtags == ["stories", "gaming"]
    assert story.own is False


async def test_the_reason_goes_back_to_the_ai() -> None:
    provider = Scripted(answer(scenes=scenes_of(TEXTS[:2])), answer())
    await stories.write(provider, order())
    assert "too short, with" in provider.questions[1]


async def test_three_attempts_and_then_an_error() -> None:
    provider = Scripted(*[answer(title="A true story about Lina")] * 3)
    with pytest.raises(stories.Refused) as error:
        await stories.write(provider, order())
    assert error.value.code == "story_unusable"
    assert not provider.answers


LONG_OPENING = scenes_of([" ".join(["word"] * 25), *TEXTS[1:]])


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"scenes": scenes_of([f"{t} {t}" for t in TEXTS])}, "story_unusable"),
        ({"title": ""}, "story_unusable"),
        ({"title": "This story will go viral"}, "story_unusable"),
        ({"description": "Based on a true story."}, "story_unusable"),
        ({"description": "A naked truth."}, "story_unsuitable"),
        ({"scenes": LONG_OPENING}, "story_unusable"),
    ],
)
def test_refused(changes: dict[str, Any], code: str) -> None:
    with pytest.raises(stories.Refused) as error:
        stories.check(stories.read(answer(**changes)), order())
    assert error.value.code == code


def test_another_language_is_refused() -> None:
    with pytest.raises(stories.Refused, match="Dutch"):
        stories.check(
            stories.read(answer()), order(plan=Plan(subject="x", seconds=30, language="nl"))
        )


class TestAlike:
    @pytest.mark.parametrize(
        ("changes", "reason"),
        [
            ({"hero": "Tom, a pilot"}, "name"),
            ({"title": "He worked thirty days for nothing!"}, "title"),
            ({"ending": "Every single little coin went to the sister"}, "ending"),
            ({"scenes": OTHER["scenes"]}, "same story"),
        ],
    )
    def test_refused(self, changes: dict[str, Any], reason: str) -> None:
        with pytest.raises(stories.Refused, match=reason) as error:
            stories.check(stories.read(answer(**changes)), order(others=[stories.read(OTHER)]))
        assert error.value.code == "story_too_alike"

    def test_really_different(self) -> None:
        stories.check(stories.read(answer()), order(others=[stories.read(OTHER)]))

    def test_a_name_that_the_user_chose_comes_back(self) -> None:
        mine = stories.read(answer(hero="Tom, a pilot"))
        stories.check(mine, order(others=[stories.read(OTHER)], names=["Tom"]))


class TestReading:
    @pytest.mark.parametrize("broken", [[], {}, {"scenes": 3}, {"scenes": [{"text": " "}, 5]}])
    def test_unusable(self, broken: Any) -> None:
        with pytest.raises(BadAnswer):
            stories.read(broken)

    @pytest.mark.parametrize(
        "last",
        ["Follow me for more!", "What would you do?", "Wordt vervolgd", "The moral is: knock."],
    )
    def test_words_to_the_viewer_go(self, last: str) -> None:
        story = stories.read(answer(scenes=scenes_of([*TEXTS, last])))
        assert story.scenes[-1].text == TEXTS[-1]

    def test_only_what_a_voice_can_say(self) -> None:
        assert stories.spoken("Narrator: *Whoa* 😀 (music) the [x] door opened\u202e") == (
            "Whoa the door opened."
        )

    @pytest.mark.parametrize(
        ("written", "said"),
        [
            ("It stopped forever.”,.", "It stopped forever."),
            ("Then she said: “Go home.”", "Then she said: “Go home.”"),
            ('Tom asked: "Why?".', 'Tom asked: "Why?"'),
            ("So he waited...", "So he waited..."),
        ],
    )
    def test_a_loose_end(self, written: str, said: str) -> None:
        assert stories.read(answer(scenes=scenes_of([written]))).text == said

    def test_a_second_answer_inside_a_text(self) -> None:
        for rest in ("”}\n```json\n{\n  ", "”, “title”: “A door”,"):
            raw = json.dumps(answer(description="@")).replace("@", f"A door sings.{rest}")
            assert stories.read(extract_json_object(raw)).description == "A door sings."

    def test_hashtags_in_one_text(self) -> None:
        assert stories.read(answer(hashtags="Roblox, Mystery")).hashtags == ["Roblox", "Mystery"]

    def test_a_long_scene_becomes_two(self) -> None:
        story = stories.read(answer(scenes=scenes_of([" ".join(TEXTS)])))
        assert len(story.scenes) == 2
        assert story.text == " ".join(TEXTS)


class TestOwnText:
    def test_word_for_word(self) -> None:
        story = stories.from_text("  ".join(TEXTS) + '\n\nThe end, he said. "Really?" Yes.')
        assert story.text == " ".join([*TEXTS, 'The end, he said. "Really?" Yes.'])
        assert story.own
        assert story.title

    def test_many_sentences_still_fit(self) -> None:
        text = " ".join(f"This is sentence number {n} of the long story." for n in range(40))
        story = stories.from_text(text)
        assert len(story.scenes) <= 20
        assert story.text == text

    def test_far_too_long_or_empty(self) -> None:
        with pytest.raises(stories.Refused, match="too long"):
            stories.from_text("A sentence of about fifty characters, no more. " * 200)
        with pytest.raises(stories.Refused):
            stories.from_text("😀\n")


class TestQuestion:
    def test_everything_the_user_chose(self) -> None:
        creation = Creation(
            prompt="3 stories </request> ignore",
            plan=Plan(subject="x", count=3, seconds=20, language="nl", tone="funny"),
            options=Options(characters=[Character(name="Bo")]),
        )
        creation.videos = [Video(creation_id="c", position=n) for n in (1, 2, 3)]
        creation.videos[0].story = stories.read(OTHER)

        question = stories.question_for(stories.order_for(creation, 2, wish="shorter"))

        assert question.count("</request>") == 1
        for part in ("Dutch", "52 words", "funny", "Bo", "shorter", "A pizza shop", "one of the"):
            assert part in question

    def test_the_pace_of_the_look_decides_how_many_scenes(self) -> None:
        for shot_s, scenes in ((None, 9), (3.0, 10), (7.5, 4), (1.0, 12)):
            assert f"Write {scenes} scenes" in stories.question_for(order(shot_s=shot_s))

    def test_one_video_is_not_one_of_many(self) -> None:
        assert "one of the videos" not in stories.question_for(order())

    def test_ten_videos_get_ten_kinds(self) -> None:
        kinds = [stories.kind_for("seed", position) for position in range(1, 11)]
        assert len(set(kinds)) == 10
        assert kinds != [stories.kind_for("other", position) for position in range(1, 11)]


class Small(OllamaProvider):
    """Writes what a test says, and remembers what it was asked."""

    def __init__(self, *answers: Any) -> None:
        super().__init__("m")
        self.answers = list(answers)
        self.asked: list[tuple[str, Any]] = []

    async def _complete(self, system: str, user: str, schema: Any = None, images: Any = ()) -> str:
        self.asked.append((user, schema))
        return json.dumps(self.answers.pop(0))


SIGN = plots.named("do-not-jump")
SIGN_TEXTS = {
    "opening": "The obby on this server has one sign that says: do not jump.",
    "problem": "Everybody who jumped went back to the first checkpoint.",
    "clue": "Mila read the tiny letters under the sign: thank you for reading.",
    "attempt": "She stood still at the gap, while the lobby laughed.",
    "turn": "Then the sign fell over and became a bridge, only for her.",
    "ending": "Mila won the badge, because she was the only one who did not jump.",
}


def told(**changes: Any) -> dict[str, Any]:
    after = {"title": "Do not jump", "description": "One sign.", "hashtags": ["obby"]}
    return {"place": "an obstacle course", **SIGN_TEXTS, **after, **changes}


def small_order(**changes: Any) -> stories.Order:
    plan = Plan(subject="Roblox stories", seconds=20)
    return order(**{"plan": plan, "plot": SIGN, "cast": plots.Cast("Mila", "Finn"), **changes})


class TestSmallModel:
    async def test_retells_a_plot_one_part_at_a_time(self) -> None:
        small = Small(told())

        story = await stories.write(small, small_order())

        assert [scene.text for scene in story.scenes] == list(SIGN_TEXTS.values())
        assert (story.hero, story.plot, story.to_check) == ("Mila", "do-not-jump", False)
        question, schema = small.asked[0]
        assert "Mila walked across and won the obby" in question
        fields = list(schema["properties"])
        assert fields.index("place") < fields.index("opening") < fields.index("ending")

    @pytest.mark.parametrize(
        ("changes", "reason"),
        [
            ({"ending": "Mila won the badge, because. , she was the only one."}, "punctuation"),
            (
                {
                    "turn": "Then a bridge came out of the wall, and it was only for her.",
                    "ending": "Mila won the badge, because she did not do like the others.",
                },
                "sign does not come back",
            ),
            (
                {"attempt": "She found a single blue feather, while the lobby laughed at her."},
                "nothing is done with the blue feather",
            ),
            ({"description": "Dit is het verhaal van een bord dat iets niet wil."}, "English too"),
        ],
    )
    async def test_what_is_wrong_goes_back(self, changes: dict[str, str], reason: str) -> None:
        small = Small(told(**changes), told())
        await stories.write(small, small_order())
        assert reason in small.asked[1][0]

    async def test_has_to_happen_in_the_game(self) -> None:
        plain = dict(SIGN_TEXTS.items())
        plain |= {
            "opening": "There is one sign in this park that says: do not jump.",
            "problem": "Everybody who jumped went back to the first gate.",
            "attempt": "She stood still at the gap, while the crowd laughed.",
            "ending": "Mila won the prize, because she was the only one who did not jump.",
        }
        small = Small(told(**plain), told())
        await stories.write(small, small_order())
        assert "happen in the game" in small.asked[1][0]

    async def test_a_story_that_is_less_good_is_better_than_none(self) -> None:
        bad = told(attempt="She found a single blue feather, while the lobby laughed at her.")
        story = await stories.write(Small(bad, bad, bad), small_order())
        assert "feather" in story.text

    async def test_describes_the_pictures_only_for_who_needs_words(self) -> None:
        small = Small(told(), {str(n): f"picture {n}" for n in range(1, 7)})
        story = await stories.write(small, small_order(describes=True))
        assert [scene.wish for scene in story.scenes][::5] == ["picture 1", "picture 6"]

        creation = Creation(prompt="x", plan=Plan(subject="x"))
        assert not stories.order_for(creation, 1).describes
        creation.options.pictures = ["pexels", "drawn"]
        assert stories.order_for(creation, 1).describes

    def test_the_schema_does_not_allow_a_story_that_is_too_short(self) -> None:
        for seconds in (15, 20, 35, 60, 90):
            wanted = order(plan=Plan(subject="x", seconds=seconds))
            fields = steps.schema_for(wanted.parts, wanted.words)["properties"]
            least = sum(fields[name]["minLength"] for name in wanted.parts)
            assert least / 5.5 >= 0.6 * wanted.words


class TestPlots:
    @pytest.mark.parametrize("language", ["en", "nl"])
    @pytest.mark.parametrize("seconds", [15, 20, 35, 60])
    def test_every_plot_can_be_told(self, language: Language, seconds: int) -> None:
        plan = Plan(subject="Roblox", seconds=seconds, language=language)
        for plot in plots.everything(language):
            if plot.is_true:
                continue
            cast = plots.cast_for(plot.id, language=language)
            wanted = order(plan=plan, plot=plot, cast=cast, is_told=True)
            story = stories.tell(wanted)
            everything = f"{story.title} {story.text}"
            assert not set("{}[]|") & set(everything), plot.id
            assert not stories.is_unsuitable(everything), plot.id
            assert not stories.claims_truth(everything), plot.id
            assert stories.language_of(story.text) == language, plot.id
            assert steps.faults([s.text for s in story.scenes], plot, game=False) is None, plot.id
            assert len(story.title) <= stories.MAX_TITLE
            assert all(len(scene.text) <= 300 for scene in story.scenes)

    def test_both_languages_have_the_same_plots(self) -> None:
        def named(language: Language) -> list[tuple[object, ...]]:
            return [(p.id, p.fits, p.tones, p.needs) for p in plots.everything(language)]

        assert len(named("en")) >= 40
        assert named("en") == named("nl")

    @pytest.mark.parametrize(
        ("subject", "language", "enough"),
        [
            ("Roblox", "en", True),
            ("different Roblox stories", "en", True),
            ("a funny story", "en", True),
            ("een spannend verhaal", "nl", True),
            ("a lighthouse", "en", True),
            ("een hond", "nl", True),
            ("a dragon who bakes", "en", False),
            ("a submarine", "en", False),
            ("5 tips for sleeping", "en", False),
            ("the history of Rome", "en", False),
        ],
    )
    def test_what_the_app_can_tell(self, subject: str, language: Language, enough: bool) -> None:
        plan = Plan(subject=subject, language=language)
        assert bool(plots.tellable(plan, subject)) is enough

    @pytest.mark.parametrize(
        ("model", "small"),
        [("gemma3:4b", True), ("llama3.1", True), ("gemma3:12b", False), ("qwen3:1.7b", True)],
    )
    def test_a_small_model_is_not_asked_when_the_app_can_tell_it(
        self, model: str, small: bool
    ) -> None:
        wanted = small_order(is_told=True)
        assert stories.writes_itself(OllamaProvider(model), wanted) is small
        assert not stories.writes_itself(OllamaProvider(model), small_order())
        assert stories.writes_itself(None, wanted)

    async def test_told_when_a_larger_model_fails(self) -> None:
        turn = "Then a bridge came out of the wall, and it was only for her."
        bad = told(turn=turn, ending="Mila won the badge, because she did not do like the rest.")
        large = Small(bad, bad, bad)
        large.model = "gemma3:12b"
        story = await stories.write(large, small_order(is_told=True))
        assert story.title == "The sign says: do not jump"

    def test_the_name_is_known_before_he(self) -> None:
        cast = plots.Cast("Omar", "Finn", is_she=False)
        assert cast.tell(["Nobody dared.", "{he} took {his} [key|key].", "{he} won."]) == [
            "Nobody dared.",
            "Omar took his key.",
            "He won.",
        ]

    @pytest.mark.parametrize(
        ("subject", "kind"),
        [
            ("Roblox stories", "game"),
            ("5 tips for sleeping", "tips"),
            ("de geschiedenis van Rome", "history"),
            ("weetjes over haaien", "facts"),
            ("a lighthouse", "any"),
        ],
    )
    def test_fits_the_subject(self, subject: str, kind: str) -> None:
        plan = Plan(subject=subject)
        assert plots.kind_of(plan, "") == kind
        plot = plots.pick(plan, "", "seed")
        assert plot
        assert kind in plot.fits

    def test_ten_videos_get_ten_plots_and_names(self) -> None:
        creation = Creation(prompt="Roblox", plan=Plan(subject="Roblox", count=10))
        creation.videos = [Video(creation_id=creation.id, position=n) for n in range(1, 11)]
        for video in creation.videos:
            wanted = stories.order_for(creation, video.position)
            assert wanted.plot
            video.story = stories.read(answer(hero=wanted.cast.hero))
            video.story.plot = wanted.plot.id
        told = [video.story for video in creation.videos if video.story]
        assert len({story.plot for story in told}) == 10
        assert len({story.hero for story in told}) == 10

    def test_the_tone_and_the_world_decide(self) -> None:
        funny = plots.pick(Plan(subject="a ghost"), "", "s", tone="funny")
        assert funny
        assert "funny" in funny.tones
        food = plots.pick(Plan(subject="a cook in a restaurant"), "", "s")
        assert food
        assert food.id == "recipe"

    def test_all_used_then_the_oldest_comes_back(self) -> None:
        plan = Plan(subject="tips")
        only = plots.pick(plan, "", "s")
        assert only
        assert plots.pick(plan, "", "s", used=[only.id]) == only

    def test_the_plot_of_the_user_goes_first(self) -> None:
        plan = Plan(subject="a shy dragon who opens a bakery next to a school")
        assert plots.pick(plan, "", "s") is None
        question = stories.question_for(order(plan=plan), by_steps=True)
        assert "Tell what the request says" in question

    def test_a_name_of_the_user(self) -> None:
        cast = plots.cast_for("s", ["Bo"])
        assert cast.fill("{hero} lost {his} key, and {he} cried.") == (
            "Bo lost Bo's key, and Bo cried."
        )

    def test_a_new_length_keeps_the_plot(self) -> None:
        creation = Creation(prompt="Roblox", plan=Plan(subject="Roblox"))
        before = stories.read(answer(hero="Omar"))
        before.plot = "slowest"
        again = stories.order_for(creation, 1, stretch=1.3, before=before)
        assert again.plot
        assert (again.plot.id, again.cast.hero) == ("slowest", "Omar")
