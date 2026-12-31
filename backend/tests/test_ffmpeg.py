"""The wrappers around ffmpeg and ffprobe, against the real programs."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from media_files import make_audio, make_video, run_ffmpeg

from trendknip.pipeline import ffmpeg

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_video(tmp_path_factory.mktemp("media") / "video.mp4", size="640x360", duration_s=4)


class TestProbe:
    def test_describes_a_video(self, video: Path) -> None:
        info = ffmpeg.probe(video)

        assert (info.width, info.height) == (640, 360)
        assert info.fps == pytest.approx(30)
        assert info.duration_s == pytest.approx(4, abs=0.1)
        assert (info.has_video, info.has_audio) == (True, True)
        assert (info.video_codec, info.audio_codec) == ("h264", "aac")
        assert not info.is_hdr

    def test_a_rotated_phone_video_has_its_displayed_size(
        self, video: Path, tmp_path: Path
    ) -> None:
        rotated = tmp_path / "rotated.mp4"
        run_ffmpeg("-display_rotation", "90", "-i", str(video), "-c", "copy", str(rotated))

        info = ffmpeg.probe(rotated)

        assert (info.width, info.height) == (360, 640)

    def test_non_square_pixels_count_in_the_width(self, tmp_path: Path) -> None:
        video = tmp_path / "anamorphic.mp4"
        run_ffmpeg("-f", "lavfi", "-i", "testsrc2=s=720x576:d=1,setsar=16/11", str(video))

        assert ffmpeg.probe(video).width == round(720 * 16 / 11)

    def test_cover_art_is_not_video(self, tmp_path: Path) -> None:
        sound, cover = make_audio(tmp_path / "sound.mp3"), tmp_path / "cover.png"
        run_ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", "1", str(cover))
        song = tmp_path / "song.mp3"
        run_ffmpeg(
            "-i",
            str(sound),
            "-i",
            str(cover),
            "-map",
            "0",
            "-map",
            "1",
            "-c",
            "copy",
            "-disposition:v",
            "attached_pic",
            str(song),
        )

        info = ffmpeg.probe(song)

        assert (info.has_video, info.has_audio) == (False, True)

    def test_a_track_that_cannot_be_decoded_is_not_chosen(self) -> None:
        # Like the spatial audio next to the normal track in a video from a new iPhone.
        spatial = {"index": 2, "codec_type": "audio", "channels": 4, "disposition": {"default": 1}}
        normal = {"index": 1, "codec_type": "audio", "codec_name": "aac", "channels": 2}

        assert ffmpeg._choose_audio([normal, spatial]) == normal
        assert ffmpeg._choose_audio([spatial]) is None

    def test_other_formats_are_refused_whatever_the_name(self, video: Path, tmp_path: Path) -> None:
        # A playlist can point to any file or address, so it must not be opened.
        playlist = tmp_path / "innocent.mp4"
        playlist.write_text(
            "#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXTINF:4,\n" + str(video) + "\n#EXT-X-ENDLIST\n"
        )

        with pytest.raises(ffmpeg.FFmpegError):
            ffmpeg.probe(playlist, formats=("mov", "mp4"))
        assert ffmpeg.probe(video, formats=("mov", "mp4")).has_video


class TestRun:
    def test_reports_progress_on_the_calling_thread(self, video: Path) -> None:
        seen: list[tuple[float, int]] = []

        ffmpeg.run(
            ["-re", "-t", "1.5", "-i", str(video), "-f", "null", "-"],
            total_duration_s=1.5,
            on_progress=lambda value: seen.append((value, threading.get_ident())),
        )

        values = [value for value, _ in seen]
        assert len(values) > 2
        assert values == sorted(values)
        assert values[-1] == 1.0
        assert {thread for _, thread in seen} == {threading.get_ident()}

    @pytest.mark.parametrize("with_progress", [True, False])
    def test_cancelling_ends_the_process(self, video: Path, with_progress: bool) -> None:
        started = time.monotonic()

        with pytest.raises(ffmpeg.Cancelled):
            ffmpeg.run(
                ["-re", "-stream_loop", "-1", "-i", str(video), "-f", "null", "-"],
                total_duration_s=100,
                on_progress=(lambda _: None) if with_progress else None,
                cancelled=lambda: time.monotonic() - started > 0.5,
            )

        assert time.monotonic() - started < 3

    def test_a_failure_carries_the_reason(self, tmp_path: Path) -> None:
        with pytest.raises(ffmpeg.FFmpegError, match="No such file"):
            ffmpeg.run(["-i", str(tmp_path / "missing.mp4"), "-f", "null", "-"])

    def test_a_full_disk_is_recognised(self) -> None:
        error = ffmpeg.FFmpegError("x", command=[], stderr="av_write: No space left on device")

        assert error.disk_full

    def test_a_long_filtergraph_is_no_problem(self, video: Path, tmp_path: Path) -> None:
        # Longer than a command on Windows can be. Not with thousands of filters in a row:
        # FFmpeg visits those one inside the other, and on macOS its stack is too small.
        graph = "[0:v]" + ",".join(f"null@{'x' * 100}{i}" for i in range(400)) + "[out]"
        assert len(graph) > 40_000

        args = ffmpeg.graph_args(graph, tmp_path / "graph.txt")
        ffmpeg.run(["-i", str(video), *args, "-map", "[out]", "-frames:v", "1", "-f", "null", "-"])


class TestReadFrames:
    def test_yields_images_with_their_time(self, video: Path) -> None:
        frames = list(ffmpeg.read_frames(video, start_s=1, end_s=3, fps=5, width=320, height=180))

        assert [round(t, 2) for t, _ in frames[:3]] == [0.0, 0.2, 0.4]
        assert len(frames) == pytest.approx(10, abs=1)
        assert frames[0][1].shape == (180, 320, 3)


class TestFindProgram:
    def test_prefers_the_bundled_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(ffmpeg.ENV_FFMPEG_DIR, str(tmp_path))

        assert ffmpeg.find_program("ffmpeg") is None


class TestFrameRate:
    @pytest.mark.parametrize(
        ("rate", "expected"),
        [("30/1", 30.0), ("30000/1001", 30000 / 1001), ("25", 25.0)],
    )
    def test_fractions(self, rate: str, expected: float) -> None:
        assert ffmpeg._parse_fps(rate) == pytest.approx(expected)

    @pytest.mark.parametrize("rate", [None, "", "0/0", "not-a-rate"])
    def test_unknown(self, rate: str | None) -> None:
        assert ffmpeg._parse_fps(rate) is None
