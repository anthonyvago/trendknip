"""The logo and the title: the file, the place, the picture, and the choices per clip."""

from __future__ import annotations

import contextlib
import json
import random
import struct
import tracemalloc
import zlib
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from helpers import make_client
from media_files import frame_at, make_video

from trendknip import app as app_module
from trendknip import config, logo, paths
from trendknip.config import ExportSettings
from trendknip.db import store
from trendknip.db.models import Clip, ClipEdit, Job, Source, TitleCard, new_id
from trendknip.jobs.exports import Look, branding_for, fingerprint
from trendknip.pipeline import captions, encoders, export
from trendknip.pipeline.brand_layout import (
    TITLE_LINES,
    LogoLook,
    TitleLook,
    place_logo,
    place_title,
    safe_area,
)
from trendknip.pipeline.branding import Branding, Logo
from trendknip.pipeline.caption_layout import Box, font_metrics, lay_out
from trendknip.pipeline.framing import RATIOS
from trendknip.pipeline.pauses import Pause
from trendknip.pipeline.reframe.croppath import centre_crop
from trendknip.pipeline.timeline import Cut, Timeline
from trendknip.pipeline.transcript import Word

CASES = json.loads((Path(__file__).parent / "data/brand_cases.json").read_text("utf-8"))
FRAMES = list(RATIOS.values())
PINK = (255, 32, 128)


def chunk(name: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def make_png(
    width: int, height: int, colour: tuple[int, ...] = (*PINK, 255), *, extra: bytes = b""
) -> bytes:
    rows = (b"\0" + bytes(colour) * width) * height
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + extra
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def packed_png(width: int, height: int, depth: int, colour: int, unpacked: int) -> bytes:
    """A header, and that many zeros instead of rows."""
    packer = zlib.compressobj()
    zeros = bytes(1_000_000)
    rows = [packer.compress(zeros) for _ in range(unpacked // len(zeros))]
    rows += [packer.compress(zeros[: unpacked % len(zeros)]), packer.flush()]
    header = struct.pack(">IIBBBBB", width, height, depth, colour, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", b"".join(rows))
        + chunk(b"IEND", b"")
    )


@pytest.fixture
def client(trendknip_home: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv(app_module.ENV_NO_WORKER, "1")
    with make_client() as test_client:
        yield test_client


class TestFile:
    def send(self, client: TestClient, folder: Path, content: bytes, name: str = "a.png") -> Any:
        file = folder / name
        file.write_bytes(content)
        return client.post("/api/branding/logo", json={"path": str(file)})

    def test_keeps_a_copy_and_serves_it(self, client: TestClient, tmp_path: Path) -> None:
        assert client.get("/api/branding/logo").json() is None
        answer = self.send(client, tmp_path, make_png(300, 120))
        assert answer.status_code == 201
        (tmp_path / "a.png").unlink()

        shown = client.get("/api/branding/logo").json()
        assert (shown["width"], shown["height"]) == (300, 120)
        picture = client.get(shown["url"])
        assert picture.headers["content-type"] == "image/png"
        assert picture.content.startswith(b"\x89PNG")
        assert client.get(shown["url"].split("?")[0]).status_code == 403

        self.send(client, tmp_path, make_png(50, 50))
        assert len(list((paths.root() / "logo").iterdir())) == 1
        assert client.delete("/api/branding/logo").status_code == 204
        assert client.get("/api/branding/logo").json() is None
        assert list((paths.root() / "logo").iterdir()) == []

    def test_a_large_picture_gets_smaller(self, client: TestClient, tmp_path: Path) -> None:
        answer = self.send(client, tmp_path, make_png(4000, 1000)).json()
        assert (answer["width"], answer["height"]) == (1080, 270)

    def test_nothing_but_the_picture_gets_through(self, client: TestClient, tmp_path: Path) -> None:
        bomb = chunk(b"zTXt", b"note\0\0" + zlib.compress(b"\0" * 50_000_000))
        extra = bomb + chunk(b"tEXt", b"Author\0Secret Person")
        self.send(client, tmp_path, make_png(20, 20, extra=extra))
        (kept,) = (paths.root() / "logo").iterdir()
        assert b"Secret" not in kept.read_bytes()
        assert kept.stat().st_size < 1000

    @pytest.mark.parametrize(
        ("content", "code"),
        [
            (b"", "logo_not_png"),
            (b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>", "logo_not_png"),
            (b"\xff\xd8\xff\xe0" + b"\0" * 50, "logo_not_png"),
            (b"#EXTM3U\nfile:///etc/passwd", "logo_not_png"),
            (make_png(20, 20)[:-30], "logo_damaged"),
            (make_png(20, 20).replace(b"IDAT", b"IDAX"), "logo_damaged"),
            (b"\x89PNG\r\n\x1a\n" + chunk(b"IEND", b""), "logo_damaged"),
            # A few bytes that promise a picture of 60,000 by 60,000.
            (
                b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", 60_000, 60_000, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"\0" * 1000))
                + chunk(b"IEND", b""),
                "logo_too_large",
            ),
            # The right checksums, but less picture than promised.
            (
                b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", 100, 100, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"\0" * 1000))
                + chunk(b"IEND", b""),
                "logo_damaged",
            ),
            (b"\x89PNG\r\n\x1a\n" + b"\0" * logo.MAX_BYTES, "logo_too_large"),
        ],
        ids=["empty", "svg", "jpg", "playlist", "cut off", "renamed", "no picture", "bomb"]
        + ["short", "large file"],
    )
    def test_hostile_and_damaged_files(
        self, client: TestClient, tmp_path: Path, content: bytes, code: str
    ) -> None:
        good = self.send(client, tmp_path, make_png(30, 30)).json()["id"]
        answer = self.send(client, tmp_path, content)
        assert (answer.status_code, answer.json()["detail"]["code"]) == (422, code)
        assert client.get("/api/branding/logo").json()["id"] == good

    @pytest.mark.parametrize(
        ("colour", "depth"), [(6, 255), (6, 0), (6, 4), (2, 1), (3, 16), (4, 2), (0, 3), (5, 8)]
    )
    def test_only_the_depths_that_png_knows(self, colour: int, depth: int) -> None:
        with pytest.raises(logo.BadLogo) as refused:
            logo._only_picture(packed_png(10, 10, depth, colour, 10_000))
        assert refused.value.code == "logo_damaged"

    @pytest.mark.parametrize(
        ("size", "depth", "unpacked", "refused"),
        [
            (5000, 255, 5000 * 5000 * 128, True),
            (5000, 16, 5000 * (1 + 5000 * 8), False),
            # More than the header promises. It stops at the promise.
            (10, 8, 500_000_000, False),
        ],
        ids=["wrong depth", "large 16-bit", "bomb"],
    )
    def test_checking_takes_little_memory(
        self, size: int, depth: int, unpacked: int, refused: bool
    ) -> None:
        content = packed_png(size, size, depth, 6, unpacked)
        assert len(content) < 4_000_000
        tracemalloc.start()
        try:
            with pytest.raises(logo.BadLogo) if refused else contextlib.nullcontext():
                logo._only_picture(content)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert peak < 4 * len(content) + 1_000_000

    def test_only_a_file_changes_the_logo(self, client: TestClient, tmp_path: Path) -> None:
        good = self.send(client, tmp_path, make_png(30, 30)).json()["id"]
        fake = {"id": "0" * 32, "width": 1, "height": 1}
        for sent in (fake, None):
            answer = client.put("/api/settings", json={"branding": {"logo": sent}})
            assert answer.json()["branding"]["logo"]["id"] == good
        assert client.get("/media/logo/..%2Fconfig").status_code == 403
        missing = client.post("/api/branding/logo", json={"path": str(tmp_path / "no.png")})
        assert missing.json()["detail"]["code"] == "file_missing"


def box_of(case: dict[str, Any] | None) -> Box | None:
    return Box(**case) if case else None


class TestPlace:
    @pytest.mark.parametrize("case", CASES)
    def test_shared_cases(self, case: dict[str, Any]) -> None:
        """The same answers as frontend/src/features/editor/branding/layout.test.ts."""
        place = place_logo(LogoLook(**case["look"]), tuple(case["frame"]), box_of(case["captions"]))
        assert place == box_of(case["place"])

    @pytest.mark.parametrize("frame", FRAMES)
    def test_never_over_the_captions_or_outside_the_picture(self, frame: tuple[int, int]) -> None:
        choose = random.Random(5)
        width, height = frame
        for _ in range(3000):
            look = LogoLook(
                choose.choice([1, 3, 90, 1080]),
                choose.choice([1, 40, 1080]),
                choose.uniform(0.05, 0.5),
                choose.uniform(0, 0.15),
                choose.choice(["top-left", "top-right", "bottom-left", "bottom-right"]),
            )
            tall = choose.uniform(0.02, 0.9) * height
            wide = choose.uniform(0.1, 0.95) * width
            area = Box((width - wide) / 2, choose.uniform(0, height - tall), wide, tall)
            place = place_logo(look, frame, area)
            if place is None:
                assert max(area.y, height - area.y - tall) < 0.2 * min(frame)
                continue
            assert place.x >= 0 and place.x + place.width <= width
            assert place.y >= 0 and place.y + place.height <= height
            apart = (
                place.x + place.width <= area.x
                or area.x + area.width <= place.x
                or place.y + place.height <= area.y
                or area.y + area.height <= place.y
            )
            assert apart, (look, area, place)

    def test_stays_away_from_the_buttons_of_the_apps(self) -> None:
        frame = (1080, 1920)
        safe = safe_area(frame)
        for corner in ("top-left", "top-right", "bottom-left", "bottom-right"):
            place = place_logo(LogoLook(400, 400, 0.3, 0, corner), frame, None)
            assert place and place.x >= safe.left * 1080 - 1
            assert place.x + place.width <= (1 - safe.right) * 1080 + 1
            assert place.y >= safe.top * 1920 - 1
            assert place.y + place.height <= (1 - safe.bottom) * 1920 + 1

    @pytest.mark.parametrize("frame", FRAMES)
    @pytest.mark.parametrize("text", ["KORT", "EEN LANGE TITEL " * 18, "W" * 300, "שלום עולם"])
    @pytest.mark.parametrize("position", [0, 0.24, 0.5, 0.75, 1])
    def test_the_title_has_room(self, frame: tuple[int, int], text: str, position: float) -> None:
        metrics = font_metrics("Anton")
        words = [
            Word(w, i, i + 0.9) for i, w in enumerate(["dit", "is", "een", "zin", "over", "niets"])
        ]
        area = captions.captions_area(
            words, captions.PRESETS["bold_pop"], frame=frame, position=position
        )
        mark = place_logo(LogoLook(200, 200, 0.2, 0.02, "top-left"), frame, area)
        place = place_title(TitleLook(text, metrics, 0.062, 5), frame, area, mark)

        assert place and area and mark
        drawn = lay_out(
            place.words,
            metrics,
            frame=frame,
            size=place.size,
            position=place.position,
            grow=1,
            edge=5,
        )
        assert len(drawn.lines) <= TITLE_LINES
        assert drawn.box.y >= 0 and drawn.box.y + drawn.box.height <= frame[1]
        for other in (area, mark):
            assert (
                drawn.box.y + drawn.box.height <= other.y
                or other.y + other.height <= drawn.box.y
                or drawn.box.x + drawn.box.width <= other.x
                or other.x + other.width <= drawn.box.x
            )

    def test_a_title_that_never_fits_ends_in_dots(self) -> None:
        look = TitleLook("een heel verhaal " * 40, font_metrics("Inter"), 0.06, 0)
        place = place_title(look, (1080, 1080), None, None)
        assert place and place.words[-1].endswith("…")
        assert len(place.words) > 10


@pytest.mark.slow
class TestPicture:
    def render(
        self,
        folder: Path,
        branding: Branding,
        ratio: str,
        duration_s: float = 1,
        timeline: Timeline | None = None,
    ) -> Path:
        source = make_video(
            folder / "grey.mp4", size="640x360", duration_s=duration_s, video="color=0x505050"
        )
        wide, high = (int(side) for side in ratio.split(":"))
        return export.export_clip(
            export.ExportRequest(
                source=source,
                directory=folder,
                name="clip",
                timeline=timeline or Timeline(0, duration_s),
                crop_path=centre_crop(
                    640,
                    360,
                    duration_s,
                    aspect_w=int(ratio.split(":")[0]),
                    aspect_h=int(ratio.split(":")[1]),
                ),
                words=[],
                style=captions.PRESETS["clean_lower"],
                ratio=ratio,
                branding=branding,
            ),
            work_dir=folder / "work",
            settings=ExportSettings(prefer_hardware_encoder=False),
        )

    @pytest.fixture(autouse=True)
    def fast(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fast = encoders.Encoder("libx264", ("-preset", "ultrafast", "-crf", "{q}"))
        monkeypatch.setattr(encoders, "SOFTWARE", fast)

    @pytest.mark.parametrize("ratio", list(RATIOS))
    @pytest.mark.parametrize("opacity", [1, 0.5])
    def test_the_logo_is_where_it_belongs(self, tmp_path: Path, ratio: str, opacity: float) -> None:
        look = LogoLook(200, 100, 0.2, 0.02, "top-right")
        branding = Branding(Logo("x", look, opacity, make_png(200, 100)))
        frame = frame_at(self.render(tmp_path, branding, ratio), 0.5)

        place = place_logo(look, RATIOS[ratio], None)
        assert place
        found = np.argwhere(abs(frame - 0x50).max(axis=2) > 30)
        top, left = found.min(axis=0)
        bottom, right = found.max(axis=0) + 1
        assert abs(np.array([left, top]) - [place.x, place.y]).max() <= 2
        assert abs(np.array([right, bottom]) - [place.x + 216, place.y + 108]).max() <= 2
        expected = np.array(PINK) * opacity + 0x50 * (1 - opacity)
        middle = frame[int(place.y) + 54, int(place.x) + 108]
        assert abs(middle - expected).max() < 12

    def test_clear_edges_do_not_turn_dark(self, tmp_path: Path) -> None:
        # Clear pixels are often stored as black, which would show when they are averaged.
        rows = b"".join(
            b"\0"
            + b"".join(
                b"\xff\xff\xff\xff" if (x // 7 + y // 7) % 2 else b"\0" * 4 for x in range(210)
            )
            for y in range(210)
        )
        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 210, 210, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b"")
        )
        branding = Branding(Logo("x", LogoLook(210, 210, 0.1, 0, "top-left"), 1, png))
        frame = frame_at(self.render(tmp_path, branding, "1:1"), 0.5)
        assert frame.min() > 0x50 - 25

    def test_the_title_of_the_start_goes_away(self, tmp_path: Path) -> None:
        file = self.render(
            tmp_path, Branding(None, r"Wat {\b1} een: 100%, 'titel'", 1.0), "9:16", 2
        )
        assert (frame_at(file, 0.5) > 200).any()
        assert not (frame_at(file, 1.5) > 200).any()

    def test_the_title_counts_without_the_removed_pauses(self, tmp_path: Path) -> None:
        """A second of title, over a cut from 0.5 to 1.5 seconds of the video."""
        timeline = Timeline(0, 3, [Cut(0.5, 1.5)])
        file = self.render(tmp_path, Branding(None, "Titel", 1.0), "9:16", 3, timeline)
        assert (frame_at(file, 0.9) > 200).any()
        assert not (frame_at(file, 1.1) > 200).any()


class TestChoices:
    CLIP = Clip(
        id="c", job_id="j", start_s=0, end_s=5, title="Titel van de clip", clear_captions=False
    )
    STYLE = captions.PRESETS["bold_pop"]

    @pytest.fixture
    def settings(self, trendknip_home: Path, tmp_path: Path) -> config.Settings:
        (tmp_path / "logo.png").write_bytes(make_png(40, 20))
        logo.store(tmp_path / "logo.png")
        return config.load()

    def mark(self, edit: ClipEdit, settings: config.Settings) -> str:
        look = branding_for(self.CLIP, edit, Look.of(settings))
        return fingerprint(self.CLIP, edit, self.STYLE, -14, look)

    def test_the_clip_goes_before_the_settings(self, settings: config.Settings) -> None:
        edit = ClipEdit("c")
        assert branding_for(self.CLIP, edit, Look.of(settings)).logo
        assert not branding_for(self.CLIP, replace(edit, logo=False), Look.of(settings)).logo
        settings.branding.logo_default = False
        assert not branding_for(self.CLIP, edit, Look.of(settings)).logo
        assert branding_for(self.CLIP, replace(edit, logo=True), Look.of(settings)).logo

    def test_the_title(self, settings: config.Settings) -> None:
        def title(show: Any, text: str | None) -> tuple[str, float | None]:
            card = ClipEdit("c", title_card=TitleCard(show, text))
            look = branding_for(self.CLIP, card, Look.of(settings))
            return look.title, look.title_s

        assert title("never", "Eigen") == ("", None)
        assert title("always", None) == ("Titel van de clip", None)
        assert title("start", "Eigen") == ("Eigen", 4)

    def test_every_change_makes_an_export_outdated(self, settings: config.Settings) -> None:
        edit = ClipEdit("c", title_card=TitleCard("always"))
        marks = {self.mark(edit, settings)}
        for name, value in (
            ("logo_size", 0.3),
            ("logo_margin", 0.1),
            ("logo_corner", "bottom-left"),
            ("logo_opacity", 0.5),
        ):
            changed = settings.model_copy(deep=True)
            setattr(changed.branding, name, value)
            marks.add(self.mark(edit, changed))
        for card in (TitleCard("start"), TitleCard("always", "Anders"), TitleCard()):
            marks.add(self.mark(replace(edit, title_card=card), settings))
        marks.add(self.mark(replace(edit, logo=False), settings))
        assert len(marks) == 9

    def test_pauses_and_branding_both_count(
        self, settings: config.Settings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        pause = Pause(start_s=1, end_s=2, word=1, long=True)
        monkeypatch.setattr(
            "trendknip.pipeline.pauses.removed_from",
            lambda _clip, edit: [pause] if edit.pauses == "all" else [],
        )
        plain = ClipEdit("c", logo=False)
        title = replace(plain, title_card=TitleCard("always"))
        edits = (plain, title, replace(plain, pauses="all"), replace(title, pauses="all"))
        assert len({self.mark(edit, settings) for edit in edits}) == 4

    def test_both_are_saved(self, client: TestClient, tmp_path: Path) -> None:
        source = store.create_source(Source(id=new_id(), type="upload", path="a.mp4"))
        job = store.create_job(Job(id=new_id(), source_id=source.id, status="done"))
        store.replace_clips(job.id, [replace(self.CLIP, id="both", job_id=job.id)])
        card = {"show": "start", "text": "Eigen"}
        for sent in ({"title_card": card}, {"logo": False}, {"pauses": "long"}):
            assert client.patch("/api/clips/both", json=sent).status_code == 200
        shown = client.get("/api/clips/both").json()
        assert (shown["title_card"], shown["logo"], shown["pauses"]) == (card, False, "long")
        assert client.patch("/api/clips/both", json={"logo": None}).json()["logo"] is None

    def test_exports_from_before_this_existed_stay_current(self) -> None:
        # Made by the version before, for exactly this clip.
        old = "ee71233ce004a56a"
        now = fingerprint(self.CLIP, ClipEdit("c"), self.STYLE, -14)
        assert now == fingerprint(self.CLIP, ClipEdit("c", logo=True), self.STYLE, -14)
        assert now.startswith(old)
