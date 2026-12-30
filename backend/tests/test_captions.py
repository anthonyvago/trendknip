"""Caption grouping and ASS generation."""

from __future__ import annotations

import re

import pysubs2
import pytest
from pydantic import ValidationError

from trendknip.pipeline import captions
from trendknip.pipeline.transcript import Word


def words_from(spec: list[tuple[str, float, float]]) -> list[Word]:
    return [Word(text=t, start=s, end=e) for t, s, e in spec]


def evenly_spaced(texts: list[str], *, step: float = 0.4) -> list[Word]:
    return [
        Word(text=text, start=i * step, end=i * step + step * 0.8) for i, text in enumerate(texts)
    ]


class TestGrouping:
    def test_respects_the_word_ceiling(self) -> None:
        groups = captions.group_words(evenly_spaced([f"w{i}" for i in range(12)]), max_words=4)

        assert all(len(g.words) <= 4 for g in groups)
        assert sum(len(g.words) for g in groups) == 12

    def test_breaks_on_a_long_pause(self) -> None:
        words = words_from([("one", 0.0, 0.3), ("two", 0.3, 0.6), ("three", 2.0, 2.3)])

        groups = captions.group_words(words, max_words=10, max_gap_s=0.4)

        assert len(groups) == 2
        assert groups[1].words[0].text == "three"

    def test_breaks_after_sentence_punctuation(self) -> None:
        words = words_from([("Hello.", 0.0, 0.3), ("Next", 0.4, 0.7), ("thing", 0.8, 1.0)])

        groups = captions.group_words(words, max_words=10)

        assert len(groups) == 2
        assert groups[0].text == "Hello."

    def test_trailing_sentence_end_does_not_make_an_empty_group(self) -> None:
        words = words_from([("Hello", 0.0, 0.3), ("world.", 0.4, 0.7)])

        groups = captions.group_words(words, max_words=10)

        assert len(groups) == 1
        assert all(g.words for g in groups)

    def test_every_word_appears_exactly_once(self) -> None:
        words = evenly_spaced([f"w{i}" for i in range(37)])

        grouped = [w for g in captions.group_words(words, max_words=4) for w in g.words]

        assert [w.text for w in grouped] == [w.text for w in words]

    def test_empty_input_gives_no_groups(self) -> None:
        assert captions.group_words([]) == []

    def test_group_times_span_its_words(self) -> None:
        groups = captions.group_words(evenly_spaced(["a", "b", "c"]), max_words=3)

        assert groups[0].start == 0.0
        assert groups[0].end == pytest.approx(0.8 + 0.32, abs=0.01)


class TestStyles:
    def test_the_four_built_in_styles(self) -> None:
        styles = captions.list_styles()

        assert [s.id for s in styles] == ["bold_pop", "karaoke_fill", "clean_lower", "boxed"]
        assert all(s.builtin for s in styles)

    def test_has_the_fields_of_the_contract(self) -> None:
        body = captions.get_style("boxed").model_dump()

        assert body["box"] == {"color": "#000000", "opacity": 0.88}
        assert body.keys() == {
            *("id", "name", "builtin", "font", "size", "primary", "accent", "outline"),
            *("outline_width", "shadow", "bold", "all_caps", "position", "words_per_line"),
            *("animation", "scale_percent", "box", "css_font_scale"),
        }

    def test_unknown_style_raises(self) -> None:
        with pytest.raises(captions.UnknownStyle):
            captions.get_style("neon-explosion")

    def test_a_removed_style_of_the_user_becomes_the_default(self) -> None:
        assert captions.get_style("user-gone").id == captions.DEFAULT_STYLE

    @pytest.mark.parametrize("colour", ["#FFF", "red", "#12345G", "#FFFFFF&\\b1"])
    def test_a_colour_is_six_hex_digits(self, colour: str) -> None:
        with pytest.raises(ValidationError):
            captions.CaptionStyle(id="x", name="x", primary=colour)

    @pytest.mark.parametrize("font", ["Anton", "Inter", "Archivo"])
    def test_every_font_and_its_licence_are_there(self, font: str) -> None:
        # Without the file libass silently takes another font.
        assert (captions.FONT_DIR / f"{font}-Regular.ttf").exists()
        assert (captions.FONT_DIR / f"{font}-OFL.txt").exists()
        assert 0.4 < captions.css_font_scale(font) < 1


class TestUntrustedText:
    def test_override_tags_are_escaped(self) -> None:
        words = evenly_spaced(["{\\b1}", "a\\Nb", "}{"])

        for style in captions.list_styles():
            subs = captions.build_ass(words, style, width=1080, height=1920)
            for event in subs.events:
                own_tags = re.compile(r"(?<!\\)\{\\(?:an7|pos|k|c&H)[^{}]*\}")
                rest = own_tags.sub("", event.text)
                assert not re.search(r"(?<!\\)[{}]", rest), rest
                assert not re.search(r"\\[a-zA-Z]", rest), rest

    def test_a_line_break_cannot_add_an_event(self, tmp_path) -> None:
        evil = "x\nDialogue: 0,0:00:00.00,0:00:09.00,TrendKnip,,0,0,0,,INJECTED\r\x85\u2028y"
        style = captions.get_style("clean_lower")

        path = captions.write_ass(
            tmp_path / "x.ass", evenly_spaced([evil]), style, width=1080, height=1920
        )

        rows = path.read_text(encoding="utf-8").split("[Events]")[1].splitlines()[2:]
        assert rows
        assert all(row.startswith("Dialogue: 1,") and "{\\pos(" in row for row in rows)

    def test_srt_keeps_braces_and_stays_one_cue(self, tmp_path) -> None:
        words = evenly_spaced(["{\\b1}hi", "a\n\n2\n00:00:00,000"])

        text = captions.write_srt(tmp_path / "x.srt", words).read_text(encoding="utf-8")

        assert text == "1\n00:00:00,000 --> 00:00:00,720\n{\\b1}hi a 2 00:00:00,000\n"


class TestAssGeneration:
    @pytest.fixture
    def words(self) -> list[Word]:
        return evenly_spaced(["the", "quick", "brown", "fox", "jumps", "over."])

    @pytest.mark.parametrize("key", list(captions.PRESETS))
    def test_every_preset_produces_events(self, key: str, words: list[Word]) -> None:
        subs = captions.build_ass(words, captions.get_style(key), width=1080, height=1920)

        assert len(subs.events) > 0
        assert captions.STYLE_NAME in subs.styles

    def test_resolution_is_recorded(self, words: list[Word]) -> None:
        subs = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1920)

        assert subs.info["PlayResX"] == "1080"
        assert subs.info["PlayResY"] == "1920"

    def test_font_size_scales_with_height(self, words: list[Word]) -> None:
        tall = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1920)
        square = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1080)

        assert (
            tall.styles[captions.STYLE_NAME].fontsize > square.styles[captions.STYLE_NAME].fontsize
        )

    def test_time_offset_rebases_to_clip_relative(self, words: list[Word]) -> None:
        offset = captions.build_ass(
            words,
            captions.get_style("clean_lower"),
            width=1080,
            height=1920,
            time_offset_s=100.0,
        )

        assert offset.events == []  # over long before the clip starts

    def test_offset_preserves_relative_spacing(self) -> None:
        words = [Word(text=t, start=100.0 + i, end=100.5 + i) for i, t in enumerate("abc")]

        subs = captions.build_ass(
            words,
            captions.get_style("clean_lower"),
            width=1080,
            height=1920,
            time_offset_s=100.0,
        )

        assert subs.events[0].start == pytest.approx(0, abs=20)

    def test_all_caps_is_applied(self, words: list[Word]) -> None:
        subs = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1920)

        assert "QUICK" in " ".join(e.text for e in subs.events)

    def test_clean_lower_preserves_case(self, words: list[Word]) -> None:
        subs = captions.build_ass(words, captions.get_style("clean_lower"), width=1080, height=1920)

        assert "quick" in " ".join(e.text for e in subs.events)

    def test_karaoke_emits_kf_tags(self, words: list[Word]) -> None:
        subs = captions.build_ass(
            words, captions.get_style("karaoke_fill"), width=1080, height=1920
        )

        assert any("\\kf" in event.text for event in subs.events)

    def test_bold_pop_emits_one_event_per_word(self, words: list[Word]) -> None:
        # Per-word highlighting has no per-glyph timeline in libass, so each
        # word needs its own event showing the whole group.
        subs = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1920)

        assert len(subs.events) == len(words)

    def test_clean_lower_emits_one_event_per_group(self, words: list[Word]) -> None:
        style = captions.get_style("clean_lower")
        groups = captions.group_words(words, max_words=style.words_per_line)

        subs = captions.build_ass(words, style, width=1080, height=1920)

        assert len(subs.events) == len(groups)

    def test_a_box_is_one_block_behind_the_caption(self) -> None:
        words = evenly_spaced(["een", "veel", "te", "lange", "zin", "voor", "één", "regel"])
        style = captions.get_style("boxed").model_copy(update={"words_per_line": 8})

        subs = captions.build_ass(words, style, width=1080, height=1920)

        boxes = [event for event in subs.events if event.layer == 0]
        assert len(boxes) == 1
        assert "\\1c&H000000&\\1a&H1F&" in boxes[0].text
        assert (boxes[0].start, boxes[0].end) == (0, subs.events[-1].end)

    def test_karaoke_goes_from_the_primary_to_the_accent_colour(self, words: list[Word]) -> None:
        style = captions.get_style("karaoke_fill")

        ass = captions.build_ass(words, style, width=1080, height=1920).styles[captions.STYLE_NAME]

        assert ass.secondarycolor == pysubs2.Color(255, 255, 255, 0)
        assert ass.primarycolor == pysubs2.Color(0x31, 0xE9, 0x81, 0)

    def test_overlapping_words_do_not_stack_captions(self) -> None:
        words = words_from([("One.", 0.0, 1.0), ("Two.", 0.8, 1.5)])

        for style in captions.list_styles():
            events = captions.build_ass(words, style, width=1080, height=1920).events
            first, second = (
                [e for e in events if text in e.text.upper()] for text in ("ONE", "TWO")
            )
            assert max(e.end for e in first) <= min(e.start for e in second)

    def test_events_never_start_before_zero(self, words: list[Word]) -> None:
        subs = captions.build_ass(
            words,
            captions.get_style("bold_pop"),
            width=1080,
            height=1920,
            time_offset_s=1.0,
        )

        assert all(event.start >= 0 for event in subs.events)

    def test_written_file_is_valid_ass(self, words: list[Word], tmp_path) -> None:
        path = captions.write_ass(
            tmp_path / "out.ass",
            words,
            captions.get_style("bold_pop"),
            width=1080,
            height=1920,
        )

        reloaded = pysubs2.load(str(path), encoding="utf-8")

        assert len(reloaded.events) > 0

    def test_srt_sidecar_is_written(self, words: list[Word], tmp_path) -> None:
        path = captions.write_srt(tmp_path / "out.srt", words)

        assert path.exists()
        assert len(pysubs2.load(str(path), encoding="utf-8").events) > 0


class TestReadableTime:
    def spans(self, *words: tuple[str, float, float], style: str = "bold_pop") -> list[list[int]]:
        subs = captions.build_ass(
            words_from(list(words)), captions.get_style(style), width=1080, height=1920
        )
        return [[event.start, event.end] for event in subs.events]

    @pytest.mark.parametrize("style", list(captions.PRESETS))
    def test_a_word_without_length_can_be_read(self, style: str) -> None:
        spans = self.spans(("Ja.", 1.0, 1.0), style=style)

        assert {tuple(span) for span in spans} == {(1000, 1300)}

    def test_never_into_the_next_caption(self) -> None:
        assert self.spans(("Ja.", 1.0, 1.0), ("Nee.", 1.2, 1.25)) == [[1000, 1200], [1200, 1500]]

    def test_the_srt_file_too(self, tmp_path) -> None:
        text = captions.write_srt(tmp_path / "x.srt", words_from([("Ja.", 1.0, 1.0)])).read_text()

        assert "00:00:01,000 --> 00:00:01,300" in text


class TestRightToLeft:
    @pytest.mark.parametrize("style", list(captions.PRESETS))
    def test_a_caption_has_no_effects_per_word(self, style: str) -> None:
        words = evenly_spaced(["שלום", "עולם", "2026"])

        subs = captions.build_ass(words, captions.get_style(style), width=1080, height=1920)

        texts = [event.text for event in subs.events if event.layer == 1]
        assert len(texts) == 1
        assert texts[0].endswith("}שלום עולם 2026")
        assert "\\fe-1" in texts[0]

    def test_other_captions_keep_theirs(self) -> None:
        words = evenly_spaced(["Hij", "zei.", "שלום"])

        subs = captions.build_ass(words, captions.get_style("bold_pop"), width=1080, height=1920)

        assert len(subs.events) == 3
