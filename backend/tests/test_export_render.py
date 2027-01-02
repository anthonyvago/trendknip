"""Real exports of generated videos: what comes out, not which arguments go in."""

from __future__ import annotations

import errno
import math
import os
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from media_files import (
    frame_at,
    loudness_of,
    make_audio,
    make_video,
    pitch_of,
    run_ffmpeg,
    samples_of,
    two_tracks,
)

from trendknip import disk
from trendknip.config import ExportSettings
from trendknip.pipeline import captions, encoders, export, ffmpeg, prepare
from trendknip.pipeline.framing import RATIOS
from trendknip.pipeline.reframe.croppath import CropKeyframe, CropPath, CropSegment, centre_crop
from trendknip.pipeline.timeline import Cut, Timeline
from trendknip.pipeline.transcript import Word

pytestmark = pytest.mark.slow

SOFTWARE = ExportSettings(prefer_hardware_encoder=False)


@pytest.fixture(autouse=True)
def fast_encoder(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests look at timing, places, and sound, which do not need the slow preset."""
    fast = encoders.Encoder("libx264", ("-preset", "ultrafast", "-crf", "{q}"))
    if "real_encoder" not in request.fixturenames:
        monkeypatch.setattr(encoders, "SOFTWARE", fast)


@pytest.fixture
def real_encoder() -> None:
    """Keep the settings users get."""


@pytest.fixture(scope="module")
def source(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_video(tmp_path_factory.mktemp("media") / "source.mp4", size="640x360", duration_s=8)


@pytest.fixture(scope="module")
def halves(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Red on the left, blue on the right."""
    path = tmp_path_factory.mktemp("media") / "halves.mp4"
    run_ffmpeg(
        *("-f", "lavfi", "-i", "color=red:s=320x360:r=30:d=3,pad=640:360:color=blue"),
        *("-f", "lavfi", "-i", "sine=duration=3", str(path)),
    )
    return path


@pytest.fixture(scope="module")
def grey(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A plain picture, so everything else in a frame is a caption."""
    return make_video(
        tmp_path_factory.mktemp("media") / "grey.mp4",
        size="640x360",
        video="color=c=0x404040",
        duration_s=4,
    )


def words(start_s: float = 2.0) -> list[Word]:
    texts = ["one", "two", "three", "four", "five", "six"]
    return [Word(t, start_s + i * 0.4, start_s + i * 0.4 + 0.35) for i, t in enumerate(texts)]


def centred(size: tuple[int, int], duration_s: float, ratio: str = "9:16") -> CropPath:
    aspect = RATIOS[ratio]
    return centre_crop(*size, duration_s, aspect_w=aspect[0], aspect_h=aspect[1])


def shot(start_s: float, end_s: float, x: float, *, fit: bool = False) -> CropSegment:
    size = (640, 360) if fit else (202, 360)
    return CropSegment(start_s, end_s, *size, [CropKeyframe(start_s, x, 0)], fit=fit)


def render(source: Path, folder: Path, **changes) -> Path:
    settings = changes.pop("settings", SOFTWARE)
    timeline = Timeline(
        changes.pop("start_s", 2.0), changes.pop("end_s", 5.0), changes.pop("cuts", ())
    )
    options = {
        "source": source,
        "directory": folder,
        "name": "clip",
        "timeline": timeline,
        "crop_path": centred((640, 360), 3.0, changes.get("ratio", "9:16")),
        "words": [],
        "style": captions.get_style("bold_pop"),
        **changes,
    }
    return export.export_clip(
        export.ExportRequest(**options), work_dir=source.parent / "work", settings=settings
    )


class TestFormat:
    @pytest.mark.parametrize("ratio", list(RATIOS))
    def test_every_ratio(
        self, source: Path, tmp_path: Path, ratio: str, real_encoder: None
    ) -> None:
        info = ffmpeg.probe(render(source, tmp_path, ratio=ratio, words=words()))

        assert (info.width, info.height) == RATIOS[ratio]
        assert (info.video_codec, info.audio_codec) == ("h264", "aac")
        assert info.pixel_format == "yuv420p"
        assert "mp4" in info.container
        assert info.fps == pytest.approx(30)
        assert info.duration_s == pytest.approx(3.0, abs=0.05)

    @pytest.mark.parametrize("size", [(360, 640), (480, 480)])
    @pytest.mark.parametrize("fit", [True, False])
    def test_portrait_and_square_sources(
        self, tmp_path: Path, size: tuple[int, int], fit: bool
    ) -> None:
        video = make_video(tmp_path / "in.mp4", size=f"{size[0]}x{size[1]}", duration_s=2)
        whole = CropSegment(0, 1, *size, [CropKeyframe(0, 0, 0)], fit=True)
        path = CropPath(*size, [whole]) if fit else centred(size, 1.0, "16:9")

        result = render(
            video, tmp_path / "out", start_s=0.5, end_s=1.5, crop_path=path, ratio="16:9"
        )

        info = ffmpeg.probe(result)
        assert (info.width, info.height) == (1920, 1080)
        assert info.duration_s == pytest.approx(1.0, abs=0.05)

    def test_sound_without_a_picture(self, tmp_path: Path) -> None:
        podcast = make_audio(tmp_path / "podcast.mp3")

        result = render(podcast, tmp_path, crop_path=CropPath(0, 0), words=words())

        frame = frame_at(result, 0.2)
        assert frame.shape == (1920, 1080, 3)
        assert abs(frame[100, 100] - np.array([0x14, 0x16, 0x1A])).max() < 6
        assert (frame.min(axis=2) > 200).any(), "no captions"

    def test_a_rotated_phone_video_is_upright(self, tmp_path: Path) -> None:
        # Left half red, right half blue; after a quarter turn one is above the other.
        flat, rotated = tmp_path / "flat.mp4", tmp_path / "rotated.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "color=red:s=320x360:d=2,pad=640:360:color=blue"),
            *("-f", "lavfi", "-i", "sine=duration=2", str(flat)),
        )
        run_ffmpeg("-display_rotation", "90", "-i", str(flat), "-c", "copy", str(rotated))

        result = render(rotated, tmp_path, start_s=0, end_s=1, crop_path=centred((360, 640), 1.0))

        frame = frame_at(result, 0.5)
        top, bottom = frame[300, 540], frame[1600, 540]
        assert {int(top.argmax()), int(bottom.argmax())} == {0, 2}

    def test_hdr_becomes_normal_video(self, tmp_path: Path) -> None:
        hdr = make_video(
            tmp_path / "hdr.mp4",
            size="320x180",
            duration_s=1,
            options=(
                *(
                    "-vf",
                    "format=yuv420p10le,setparams=color_primaries=bt2020:"
                    "color_trc=arib-std-b67:colorspace=bt2020nc",
                ),
                *("-pix_fmt", "yuv420p10le", "-c:v", "libx264", "-c:a", "aac"),
            ),
        )
        assert ffmpeg.probe(hdr).is_hdr

        result = render(hdr, tmp_path, start_s=0, end_s=0.5, crop_path=centred((320, 180), 0.5))

        info = ffmpeg.probe(result)
        assert (info.pixel_format, info.is_hdr) == ("yuv420p", False)

    @pytest.mark.parametrize("missing", ["color_primaries", "colorspace"])
    def test_hdr_with_missing_labels(self, tmp_path: Path, missing: str) -> None:
        labels = {
            "color_primaries": "bt2020",
            "color_trc": "arib-std-b67",
            "colorspace": "bt2020nc",
            missing: "unknown",
        }
        labelled = ":".join(f"{name}={value}" for name, value in labels.items())
        hdr = make_video(
            tmp_path / "hdr.mp4",
            size="320x180",
            duration_s=1,
            options=(
                *("-vf", f"format=yuv420p10le,setparams={labelled}", "-c:v", "libx264"),
                *("-pix_fmt", "yuv420p10le", "-c:a", "aac"),
            ),
        )
        assert ffmpeg.probe(hdr).is_hdr

        result = render(hdr, tmp_path, start_s=0, end_s=0.5, crop_path=centred((320, 180), 0.5))

        assert ffmpeg.probe(result).matrix == "bt709"

    @pytest.mark.parametrize(
        ("size", "pixels", "matrix", "span", "label"),
        [
            ("640x360", "yuv420p", "bt601", "tv", "unknown"),
            ("640x360", "yuv420p", "bt601", "tv", "smpte170m"),
            ("1280x720", "yuv420p", "bt709", "tv", "unknown"),
            ("1280x720", "yuv420p", "bt709", "pc", "bt709"),
            ("1280x720", "gbrp", None, None, None),
        ],
    )
    @pytest.mark.parametrize("fit", [True, False])
    def test_colours_stay_the_same(
        self,
        tmp_path: Path,
        size: str,
        pixels: str,
        matrix: str | None,
        span: str | None,
        label: str | None,
        fit: bool,
    ) -> None:
        colour = (200, 60, 90)
        convert = f"scale=out_color_matrix={matrix}:out_range={span}," if matrix else ""
        labels = (
            f",setparams=colorspace={label}:color_primaries=unknown:color_trc=unknown:range={span}"
            if matrix
            else ""
        )
        video = tmp_path / "plain.mkv"
        run_ffmpeg(
            *("-f", "lavfi", "-i", f"color=c=0x{bytes(colour).hex()}:s={size}:r=30:d=1"),
            *("-f", "lavfi", "-i", "sine=duration=1"),
            *("-vf", f"format=gbrp,{convert}format={pixels}{labels}"),
            *("-c:v", "libx264rgb" if pixels == "gbrp" else "libx264", "-qp", "0", str(video)),
        )
        width, height = (int(part) for part in size.split("x"))
        whole = CropSegment(0, 1, width, height, [CropKeyframe(0, 0, 0)], fit=True)
        path = CropPath(width, height, [whole]) if fit else centred((width, height), 1.0)

        result = render(video, tmp_path, start_s=0, end_s=0.5, crop_path=path)

        info = ffmpeg.probe(result)
        assert (info.matrix, info.primaries, info.transfer) == ("bt709", "bt709", "bt709")
        assert not info.full_range
        shown = run_ffmpeg(
            *("-i", str(result), "-frames:v", "1"),
            *(
                "-vf",
                "crop=2:2,scale=in_color_matrix=bt709:in_range=tv"
                ":flags=accurate_rnd+full_chroma_int,format=rgb24",
            ),
            *("-f", "rawvideo", "-"),
        )
        # The wrong matrix gives a difference of 10 to 15.
        assert tuple(shown[:3]) == pytest.approx(colour, abs=7)

    def test_noise_does_not_make_the_file_huge(self, tmp_path: Path, real_encoder: None) -> None:
        video = make_video(
            tmp_path / "noise.mp4",
            size="640x360",
            duration_s=4,
            options=("-vf", "noise=alls=100:allf=t", "-c:v", "libx264", "-c:a", "aac"),
        )

        result = render(video, tmp_path, start_s=0, end_s=4, crop_path=centred((640, 360), 4.0))

        megabits = result.stat().st_size * 8 / 4 / 1e6
        # The buffer lets a short clip go over the average for a while.
        assert megabits < 38

    def test_a_low_frame_rate_is_raised(self, tmp_path: Path) -> None:
        video = make_video(tmp_path / "slow.mp4", size="640x360", fps="10", duration_s=2)

        result = render(video, tmp_path, start_s=0, end_s=1, crop_path=centred((640, 360), 1.0))

        assert ffmpeg.probe(result).fps == pytest.approx(30)

    def test_metadata_of_the_source_is_dropped(self, source: Path, tmp_path: Path) -> None:
        tagged = tmp_path / "tagged.mp4"
        run_ffmpeg("-i", str(source), "-c", "copy", "-metadata", "title=SECRET", str(tagged))

        assert b"SECRET" not in render(tagged, tmp_path).read_bytes()


class TestCaptions:
    def rows(self, video: Path, seconds: float) -> np.ndarray:
        """The rows of a frame that differ from the plain picture."""
        frame = frame_at(video, seconds)
        return np.flatnonzero((abs(frame - frame[5, 5]).max(axis=2) > 60).any(axis=1))

    @pytest.mark.parametrize("style_id", list(captions.PRESETS))
    def test_are_where_the_style_puts_them(self, grey: Path, tmp_path: Path, style_id: str) -> None:
        style = captions.get_style(style_id)
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=2,
            words=words(0)[:2],
            style=style,
            crop_path=centred((640, 360), 2.0),
        )

        rows = self.rows(result, 0.2)

        assert rows.size, "no captions in the picture"
        bottom = 1920 * (1 - style.position)
        assert bottom - 1920 * style.size < rows.min() + 0.15 * 1920 * style.size
        assert rows.max() <= bottom + 0.13 * 1920 * style.size

    def test_the_lines_stay_where_they_are(self, grey: Path, tmp_path: Path) -> None:
        """This caption used to jump between one and two lines."""
        texts = ["Alle", "teksten", "in", "vertaalbestanden"]
        spoken = [Word(t, i * 0.5, i * 0.5 + 0.5) for i, t in enumerate(texts)]

        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=2,
            words=spoken,
            crop_path=centred((640, 360), 2.0),
        )

        rows = [self.rows(result, 0.25 + i * 0.5) for i in range(4)]
        assert {r.max() - r.min() > 150 for r in rows} == {True}, "not always two lines"
        assert max(r.max() for r in rows) - min(r.max() for r in rows) <= 2

    def test_a_long_word_stays_inside_the_picture(self, grey: Path, tmp_path: Path) -> None:
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=1,
            words=[Word("arbeidsongeschiktheidsverzekering", 0, 1)],
            crop_path=centred((640, 360), 1.0),
        )

        frame = frame_at(result, 0.5)
        columns = np.flatnonzero((abs(frame - frame[5, 5]).max(axis=2) > 60).any(axis=0))
        assert 45 < columns.min() < 70
        assert 45 < 1080 - columns.max() < 70

    @pytest.mark.skipif(
        ffmpeg._graph_option() != "-/filter_complex",
        reason="ffmpeg before version 7 always draws captions in BT.601",
    )
    def test_colours_are_exact(self, grey: Path, tmp_path: Path) -> None:
        style = captions.get_style("bold_pop").model_copy(
            update={"accent": "#FF4D4D", "outline_width": 0, "size": 0.2}
        )
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=1,
            words=[Word("HH", 0, 1)],
            style=style,
            crop_path=centred((640, 360), 1.0),
        )

        frame = frame_at(result, 0.5)
        letters = frame[frame[..., 0] > 200]
        assert np.median(letters, axis=0) == pytest.approx([0xFF, 0x4D, 0x4D], abs=6)

    def test_position_and_time(self, grey: Path, tmp_path: Path) -> None:
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=3,
            words=words(1.0)[:2],
            caption_position=0.8,
            crop_path=centred((640, 360), 3.0),
        )

        assert not self.rows(result, 0.8).size
        rows = self.rows(result, 1.2)
        assert 1920 * 0.13 < rows.min() < rows.max() < 1920 * 0.21
        assert not self.rows(result, 2.0).size

    def test_karaoke_fills_with_the_accent_colour(self, grey: Path, tmp_path: Path) -> None:
        spoken = [Word("HHHH", 0.0, 1.0), Word("HHHH", 1.0, 2.0)]
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=2,
            words=spoken,
            style=captions.get_style("karaoke_fill"),
            crop_path=centred((640, 360), 2.0),
        )

        def halves(seconds: float) -> list[str]:
            """The colour of the letters in the left and in the right word."""
            frame = frame_at(result, seconds)[1300:1480]
            green = (frame[..., 1] > 180) & (frame[..., 0] < 100)
            white = frame.min(axis=2) > 220
            return [
                "accent" if green[:, side].sum() > white[:, side].sum() else "primary"
                for side in (slice(0, 540), slice(540, 1080))
            ]

        assert halves(0.03) == ["primary", "primary"]
        assert halves(0.97) == ["accent", "primary"]
        assert halves(1.93) == ["accent", "accent"]

    @pytest.mark.parametrize("font", ["Anton", "Inter", "Archivo"])
    def test_css_font_scale_matches_libass(self, font: str, tmp_path: Path) -> None:
        """The capital H is as high as the font says it is at ``size * css_font_scale``."""
        from fontTools.ttLib import TTFont

        metrics = TTFont(captions.FONT_DIR / f"{font}-Regular.ttf")
        bounds = metrics["glyf"][metrics.getBestCmap()[ord("H")]]
        cap_height = (bounds.yMax - bounds.yMin) / metrics["head"].unitsPerEm
        style = captions.CaptionStyle(
            id="x", name="x", font=font, size=0.2, outline_width=0, animation="none"
        )
        captions.write_ass(tmp_path / "c.ass", [Word("H", 0, 1)], style, width=1080, height=1920)
        fonts = captions.stage_fonts(tmp_path)
        image = tmp_path / "frame.mp4"
        ffmpeg.run(
            [
                *("-f", "lavfi", "-i", "color=black:s=1080x1920:d=0.1"),
                *("-vf", f"ass=filename=c.ass:fontsdir={fonts}", "-qp", "0", str(image)),
            ],
            cwd=tmp_path,
        )

        rows = np.flatnonzero((frame_at(image, 0) > 128).any(axis=(1, 2)))

        expected = 0.2 * 1920 * style.css_font_scale * cap_height
        assert rows.max() - rows.min() + 1 == pytest.approx(expected, abs=1.5)

    def test_tags_in_a_word_are_shown_not_obeyed(self, grey: Path, tmp_path: Path) -> None:
        # Obeyed, this would move the caption to the top and hide everything else.
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=1,
            words=[Word("{\\an8\\alpha&HFF&}hi", 0, 1)],
            crop_path=centred((640, 360), 1.0),
        )

        assert self.rows(result, 0.5).min() > 1920 * 0.5

    def test_srt_next_to_the_clip(self, source: Path, tmp_path: Path) -> None:
        settings = SOFTWARE.model_copy(update={"write_srt": True})
        (tmp_path / "clip.srt").write_text("mine")

        result = render(source, tmp_path, words=words(), settings=settings)

        assert result.name == "clip (2).mp4"
        assert result.with_suffix(".srt").read_text().startswith("1\n00:00:00,000 -->")
        assert (tmp_path / "clip.srt").read_text() == "mine"


class TestFraming:
    def test_shots_switch_on_the_exact_frame(self, halves: Path, tmp_path: Path) -> None:
        # Starts between two frames of the source, the hardest case.
        path = CropPath(640, 360, [shot(0, 1, 340), shot(1, 1.5, 0, fit=True), shot(1.5, 2, 20)])

        result = render(halves, tmp_path, start_s=0.517, end_s=2.517, crop_path=path)

        def colour(t: float, x: int = 540) -> int:
            return int(frame_at(result, t)[960, x].argmax())

        assert (colour(0.1), colour(0.94)) == (2, 2)
        assert (colour(1.05, 100), colour(1.05, 980)) == (0, 2)
        assert (colour(1.44, 100), colour(1.44, 980)) == (0, 2)
        assert (colour(1.55, 100), colour(1.55, 980)) == (0, 0)

    def test_a_moving_crop_moves(self, halves: Path, tmp_path: Path) -> None:
        keyframes = [CropKeyframe(0, 0, 0), CropKeyframe(2, 438, 0)]
        path = CropPath(640, 360, [CropSegment(0, 2, 202, 360, keyframes)])

        result = render(halves, tmp_path, start_s=0, end_s=2, crop_path=path)

        # Halfway the edge between the colours is in the middle of the window.
        edge = np.flatnonzero(frame_at(result, 1.0)[960].argmax(axis=1) == 2)[0]
        assert edge == pytest.approx(540, abs=25)


class TestSound:
    @pytest.mark.parametrize(
        "sound",
        [
            "sine=frequency=440,volume=0.05",
            "anoisesrc=amplitude=0.9",
            # Speech-like: loud and quiet parts with high peaks.
            "sine=frequency=300,volume='0.02+0.9*lt(mod(t,2),0.3)':eval=frame",
        ],
    )
    def test_loudness(self, tmp_path: Path, sound: str) -> None:
        video = make_video(tmp_path / "in.mp4", size="320x180", duration_s=8, sound=sound)

        result = render(video, tmp_path, start_s=0, end_s=8, crop_path=centred((320, 180), 8.0))

        assert loudness_of(result) == pytest.approx(-14, abs=1.0)
        assert np.abs(samples_of(result)).max() <= 1.0

    @pytest.mark.parametrize(("default", "pitch"), [(0, 300), (1, 1000), (None, 300)])
    def test_transcript_and_export_use_the_same_track(
        self, tmp_path: Path, default: int | None, pitch: float
    ) -> None:
        # Matroska keeps "no default" as it is; mp4 makes the first track the default.
        video = two_tracks(tmp_path / "two.mkv", default=default)

        heard = prepare.extract_audio(video, tmp_path / "audio.wav")
        result = render(video, tmp_path, start_s=1, end_s=3, crop_path=centred((320, 180), 2.0))

        assert pitch_of(samples_of(heard)) == pytest.approx(pitch, abs=20)
        assert pitch_of(samples_of(result)) == pytest.approx(pitch, abs=20)

    def test_silence_stays_silent(self, tmp_path: Path) -> None:
        video = make_video(
            tmp_path / "in.mp4", size="320x180", duration_s=2, sound="anullsrc=r=48000"
        )

        result = render(video, tmp_path, start_s=0, end_s=1, crop_path=centred((320, 180), 1.0))

        assert np.abs(samples_of(result)).max() < 0.001


class TestSync:
    FLASHES = (1.0, 2.5, 4.0)

    @pytest.fixture(scope="class")
    def flashes(self, tmp_path_factory: pytest.TempPathFactory) -> Path:
        """A white flash with a beep at each of the given times (plus the clip start)."""
        lit = "+".join(f"between(t,{3.31 + t},{3.31 + t + 0.1})" for t in self.FLASHES)
        path = tmp_path_factory.mktemp("media") / "flash.mp4"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "color=black:s=640x360:r=30:d=9"),
            *("-f", "lavfi", "-i", f"sine=frequency=1000:d=9,volume='{lit}':eval=frame"),
            *("-vf", f"drawbox=color=white:t=fill:enable='{lit}'", "-pix_fmt", "yuv420p"),
            *("-g", "250", "-c:a", "aac", str(path)),
        )
        return path

    def measure(self, result: Path) -> tuple[list[float], list[float]]:
        """When the picture turns white and when the beep starts."""
        small = run_ffmpeg("-i", str(result), "-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-")
        light = np.frombuffer(small, dtype=np.uint8) > 100
        pictures = np.flatnonzero(light[1:] & ~light[:-1]) + 1
        fps = ffmpeg.probe(result).fps
        assert fps

        loud = np.abs(samples_of(result)) > 0.05
        blocks = loud[: loud.size // 240 * 240].reshape(-1, 240).any(axis=1)
        beeps = np.flatnonzero(blocks[1:] & ~blocks[:-1]) + 1
        return [float(i / fps) for i in pictures], [float(i * 0.005) for i in beeps]

    def check(self, result: Path) -> None:
        pictures, beeps = self.measure(result)
        assert len(pictures) == len(beeps) == len(self.FLASHES)
        for expected, picture, beep in zip(self.FLASHES, pictures, beeps, strict=True):
            assert abs(picture - beep) <= 0.080
            assert picture == pytest.approx(expected, abs=0.05)

    def test_picture_and_sound_stay_together_across_shots(
        self, flashes: Path, tmp_path: Path
    ) -> None:
        edges = [0, 0.7, 1.33, 1.9, 2.2, 3.05, 3.6, 4.4, 5]
        path = CropPath(
            640,
            360,
            [
                shot(a, b, 40.0 * i, fit=i % 3 == 1)
                for i, (a, b) in enumerate(zip(edges, edges[1:], strict=False))
            ],
        )

        self.check(render(flashes, tmp_path, start_s=3.31, end_s=8.31, crop_path=path))

    def test_with_a_variable_frame_rate(self, flashes: Path, tmp_path: Path) -> None:
        variable = tmp_path / "variable.mp4"
        run_ffmpeg(
            *("-i", str(flashes), "-vf", "select='if(lt(t,5),not(mod(n,2)),1)'"),
            *("-fps_mode", "vfr", "-c:a", "copy", str(variable)),
        )
        path = CropPath(640, 360, [shot(0, 2, 0), shot(2, 5, 300)])

        self.check(render(variable, tmp_path, start_s=3.31, end_s=8.31, crop_path=path))

    def test_when_the_sound_starts_late(self, flashes: Path, tmp_path: Path) -> None:
        late = tmp_path / "late.mkv"
        run_ffmpeg(
            *("-i", str(flashes), "-ss", "1", "-i", str(flashes)),
            *("-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "pcm_s16le"),
            *("-af", "asetpts=PTS+1/TB", str(late)),
        )

        self.check(
            render(late, tmp_path, start_s=3.31, end_s=8.31, crop_path=centred((640, 360), 5.0))
        )


class TestWithoutPauses:
    """A marked moment right before and right after every cut, seen and heard."""

    START, END = 1.013, 13.0
    CUTS = (Cut(2.107, 3.219), Cut(5.02, 5.41), Cut(6.5, 9.731), Cut(11.203, 11.9))
    #: In the source: some inside a cut, which must be gone.
    MARKS = (1.7, 1.98, 2.6, 3.27, 4.9, 5.46, 6.3, 8.0, 9.8, 11.05, 11.5, 11.95)

    @property
    def timeline(self) -> Timeline:
        return Timeline(self.START, self.END, self.CUTS)

    def make(self, folder: Path, rate: str = "60") -> Path:
        lit = "+".join(f"between(t,{mark},{mark + 0.09})" for mark in self.MARKS)
        path = folder / "marked.mkv"
        run_ffmpeg(
            *("-f", "lavfi", "-i", f"color=black:s=640x360:r={rate}:d=14"),
            *("-f", "lavfi", "-i", "sine=frequency=1000:d=14:samples_per_frame=48"),
            *("-vf", f"drawbox=color=white:t=fill:enable='{lit}'", "-pix_fmt", "yuv420p"),
            *("-af", f"volume='{lit}':eval=frame", "-g", "200", "-c:a", "pcm_s16le", str(path)),
        )
        return path

    def check(self, result: Path, rate: str = "60") -> None:
        assert ffmpeg.probe(result).duration_s == pytest.approx(self.timeline.duration_s, abs=0.05)
        pictures, beeps = TestSync().measure(result)
        kept = [m for m in self.MARKS if not any(c.start_s <= m < c.end_s for c in self.CUTS)]
        assert len(pictures) == len(beeps) == len(kept)
        fps = float(Fraction(rate))
        for mark, picture, beep in zip(kept, pictures, beeps, strict=True):
            # The source itself can only show a mark from its next frame on.
            late = math.ceil(mark * fps - 1e-6) / fps - mark
            assert abs(beep - self.timeline.to_clip(mark)) <= 0.010
            assert abs(picture - self.timeline.to_clip(mark + late)) <= 0.030
            assert abs(picture - beep - late) <= 0.040

    def render(self, video: Path, folder: Path, **changes) -> Path:
        options = {
            "start_s": self.START,
            "end_s": self.END,
            "cuts": self.CUTS,
            "crop_path": centred((640, 360), self.END - self.START),
            **changes,
        }
        return render(video, folder, **options)

    @pytest.mark.parametrize("rate", ["60", "30", "24000/1001"])
    def test_picture_and_sound_at_every_cut(self, tmp_path: Path, rate: str) -> None:
        self.check(self.render(self.make(tmp_path, rate), tmp_path), rate)

    def test_a_variable_frame_rate(self, tmp_path: Path) -> None:
        # Only the frames where something changes, plus one in seven.
        video = tmp_path / "in.mkv"
        changes = "+".join(f"between(t,{m - 0.01},{m + 0.11})" for m in self.MARKS)
        run_ffmpeg(
            *("-i", str(self.make(tmp_path)), "-vf", f"select='{changes}+not(mod(n,7))'"),
            *("-fps_mode", "vfr", "-c:a", "copy", str(video)),
        )

        self.check(self.render(video, tmp_path))

    def test_the_frame_after_a_cut_is_not_an_old_one(self, tmp_path: Path) -> None:
        """One picture every two seconds: red, then blue. Blue starts inside the cut."""
        video = tmp_path / "slides.mkv"
        run_ffmpeg(
            *("-f", "lavfi", "-i", "color=red:s=640x360:r=0.5:d=4,setsar=1"),
            *("-f", "lavfi", "-i", "color=blue:s=640x360:r=0.5:d=4,setsar=1"),
            *("-f", "lavfi", "-i", "sine=duration=8"),
            *("-filter_complex", "[0][1]concat=n=2,format=yuv420p[v]", "-map", "[v]"),
            *("-map", "2:a", "-c:v", "libx264", str(video)),
        )

        result = render(
            video,
            tmp_path,
            start_s=1,
            end_s=7,
            cuts=(Cut(3, 5),),
            crop_path=centred((640, 360), 6.0),
        )

        assert [int(frame_at(result, t)[960, 540].argmax()) for t in (1.9, 2.05, 3.5)] == [0, 2, 2]

    def test_the_crop_jumps_with_the_picture(self, halves: Path, tmp_path: Path) -> None:
        """The window pans during the cut: before it all red, right after it all blue."""
        keyframes = [CropKeyframe(t, x, 0) for t, x in ((0, 0), (1, 0), (2, 400), (3, 400))]
        path = CropPath(640, 360, [CropSegment(0, 3, 202, 360, keyframes)])

        result = render(
            halves, tmp_path, start_s=0, end_s=3, cuts=(Cut(0.95, 2.05),), crop_path=path
        )

        for t in np.arange(0.02, 1.88, 1 / 30):
            row = frame_at(result, float(t))[960, 30:1050].argmax(axis=1)
            assert len(set(row)) == 1, f"a pan is visible at {t}"
            if abs(t - 0.95) > 1 / 30:
                assert row[0] == (0 if t < 0.95 else 2)

    def test_captions_follow(self, grey: Path, tmp_path: Path) -> None:
        settings = SOFTWARE.model_copy(update={"write_srt": True})
        result = render(
            grey,
            tmp_path,
            start_s=0,
            end_s=4,
            cuts=(Cut(0.7, 2.4),),
            words=[Word("Een", 0.2, 0.5), Word("twee.", 2.5, 2.9), Word("Drie", 3.4, 3.8)],
            crop_path=centred((640, 360), 4.0),
            settings=settings,
        )

        shown = [bool(TestCaptions().rows(result, t).size) for t in (0.1, 0.3, 0.75, 1.1, 1.4, 1.8)]
        assert shown == [False, True, True, True, False, True]
        assert "00:00:00,200 --> 00:00:01,200\nEen twee." in result.with_suffix(".srt").read_text()

    def test_loudness_is_that_of_what_remains(self, tmp_path: Path) -> None:
        video = make_video(
            tmp_path / "in.mp4",
            size="320x180",
            duration_s=10,
            sound="anoisesrc=a=0.2,volume='if(between(t,3,7),0,1)':eval=frame",
        )

        result = render(
            video,
            tmp_path,
            start_s=0,
            end_s=10,
            cuts=(Cut(3.2, 6.9),),
            crop_path=centred((320, 180), 10.0),
        )

        assert loudness_of(result) == pytest.approx(-14, abs=1.0)
        assert ffmpeg.probe(result).duration_s == pytest.approx(6.3, abs=0.05)

    def test_sound_without_a_picture(self, tmp_path: Path) -> None:
        podcast = make_audio(tmp_path / "podcast.mp3")

        result = render(
            podcast, tmp_path, start_s=0, end_s=5, cuts=(Cut(1, 3),), crop_path=CropPath(0, 0)
        )

        assert ffmpeg.probe(result).duration_s == pytest.approx(3, abs=0.05)


class TestFailures:
    def files(self, folder: Path) -> list[str]:
        return sorted(p.name for p in folder.iterdir() if p.is_file())

    def test_a_failed_export_leaves_nothing(self, tmp_path: Path) -> None:
        broken = tmp_path / "broken.mp4"
        broken.write_bytes(b"not a video")
        folder = tmp_path / "out"

        with pytest.raises(export.ExportError) as error:
            render(broken, folder)

        assert error.value.code == "export_failed"
        assert self.files(folder) == []

    def test_a_missing_drive_is_not_created(self, source: Path, tmp_path: Path) -> None:
        with pytest.raises(export.ExportError) as error:
            render(source, tmp_path / "gone" / "clips")

        assert error.value.code == "folder_unavailable"
        assert not (tmp_path / "gone").exists()

    def test_a_full_disk_is_seen_beforehand(
        self, source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        usage = type("Usage", (), {"free": 1000})
        monkeypatch.setattr(export.shutil, "disk_usage", lambda _: usage)

        with pytest.raises(export.ExportError) as error:
            render(source, tmp_path)

        assert error.value.code == "disk_full"
        assert error.value.space is not None
        assert error.value.space.free_bytes == 1000
        assert error.value.space.needed_bytes > disk.RESERVE_BYTES

    def test_a_folder_on_another_drive(
        self, source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        real = os.replace

        def across_drives(a: Path, b: Path) -> None:
            if Path(a).parent != Path(b).parent:
                raise OSError(errno.EXDEV, "Invalid cross-device link")
            real(a, b)

        monkeypatch.setattr(os, "replace", across_drives)

        result = render(source, tmp_path)

        assert ffmpeg.probe(result).has_video
        assert self.files(tmp_path) == ["clip.mp4"]

    def test_a_hardware_encoder_that_gives_up_is_replaced(
        self, source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        broken = encoders.Encoder("no_such_encoder", ())
        monkeypatch.setattr(encoders, "hardware_encoder", lambda: broken)

        result = render(source, tmp_path, settings=ExportSettings())

        assert ffmpeg.probe(result).video_codec == "h264"


def test_a_listed_encoder_that_does_not_work_is_not_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    encoders.hardware_encoder.cache_clear()
    # A Mac only has one hardware encoder, so nothing to choose from.
    monkeypatch.setattr(encoders, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(encoders, "_NVENC", encoders.Encoder("no_such_encoder", ()))
    monkeypatch.setattr(encoders, "_QSV", encoders.Encoder("libx264", ("-crf", "{q}")))
    try:
        found = encoders.hardware_encoder()
        assert found is not None
        assert found.name == "libx264"
    finally:
        encoders.hardware_encoder.cache_clear()
