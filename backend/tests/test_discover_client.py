"""Contract with the YouTube Data API, with answers in the shape of the real one."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fake_youtube import MUSIC_CHANNEL, OWN_CHANNEL, FakeYouTube, error, example, video

from trendknip.db import feed_store
from trendknip.discover.planning import Budget
from trendknip.discover.youtube import YouTube, YouTubeError, parse_channel_reference, parse_video

NOW = datetime(2026, 6, 1, 12, tzinfo=UTC)
KEY = "AIza-test-key-0123456789"


@pytest.fixture
def fake(initialised_db: int) -> FakeYouTube:
    return example(lambda: NOW)


@pytest.fixture
def client(fake: FakeYouTube) -> YouTube:
    return YouTube(fake.client(), KEY, Budget(True, lambda: NOW))


def used() -> dict[str, int]:
    return feed_store.quota_used("2026-06-01")


async def test_the_key_is_a_header_and_never_in_an_address_or_log(
    fake: FakeYouTube, client: YouTube, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    await client.categories("NL", "nl")
    fake.interfere = lambda *_: error(400, "badRequest", "API_KEY_INVALID")
    with pytest.raises(YouTubeError):
        await client.categories("NL", "nl")
    request = fake.requests[0]
    assert request.url.host == "youtube.googleapis.com"
    assert request.headers["X-Goog-Api-Key"] == KEY
    assert KEY not in str(request.url)
    assert KEY not in caplog.text


async def test_popular_reads_all_pages(fake: FakeYouTube, client: YouTube) -> None:
    fake.popular["NL"] = [video(f"p{n}", NOW) for n in range(120)]
    videos = await client.popular("NL", None)
    assert [v.title for v in videos] == [f"p{n}" for n in range(120)]
    assert used() == {"search": 0, "general": 3}


async def test_details_come_in_batches_of_fifty(fake: FakeYouTube, client: YouTube) -> None:
    fake.topics["x"] = [video(f"x{n}", NOW) for n in range(101)]
    ids = [item["id"] for item in fake.topics["x"]]
    assert [v.video_id for v in await client.videos(ids)] == ids
    assert fake.calls["videos"] == 3


async def test_search_uses_its_own_quota(fake: FakeYouTube, client: YouTube) -> None:
    ids = await client.search("AI", "NL", "nl", NOW - timedelta(days=7))
    assert len(ids) == 12
    assert used() == {"search": 1, "general": 0}
    params = fake.requests[0].url.params
    assert params["publishedAfter"] == "2026-05-25T12:00:00Z"
    assert (params["regionCode"], params["relevanceLanguage"]) == ("NL", "nl")


async def test_channel_uploads(client: YouTube) -> None:
    channel = await client.find_channel({"forHandle": "@eigenkanaal"})
    assert (channel.channel_id, channel.title) == (OWN_CHANNEL, "Eigen kanaal")
    assert len(await client.uploads(channel.uploads or "")) == 5
    assert await client.uploads("UU" + MUSIC_CHANNEL) == []  # no videos: 404 from YouTube
    with pytest.raises(YouTubeError, match="channel_not_found"):
        await client.find_channel({"forHandle": "@unknown"})


async def test_only_categories_with_videos(client: YouTube) -> None:
    assert [c.id for c in await client.categories("NL", "nl")] == ["1", "10", "20"]


class TestErrors:
    @pytest.mark.parametrize(
        ("answer", "code"),
        [
            (error(400, "badRequest", "API_KEY_INVALID"), "key_invalid"),
            (error(400, "keyInvalid"), "key_invalid"),
            (error(403, "forbidden", "API_KEY_IP_ADDRESS_BLOCKED"), "key_invalid"),
            (error(403, "accessNotConfigured", "SERVICE_DISABLED"), "api_not_enabled"),
            (error(403, "forbidden", "API_KEY_SERVICE_BLOCKED"), "api_not_enabled"),
            (error(403, "quotaExceeded"), "quota_exceeded"),
            (error(429, "rateLimitExceeded", "RATE_LIMIT_EXCEEDED"), "quota_exceeded"),
            (error(400, "videoChartNotFound"), "chart_not_found"),
            (error(503, "backendError"), "youtube_error"),
            (httpx.Response(502, text="<html>Bad gateway</html>"), "youtube_error"),
            (httpx.Response(200, text="<html>Log in to this Wi-Fi</html>"), "youtube_error"),
            (httpx.Response(200, json=["unexpected"]), "youtube_error"),
            (httpx.Response(200, json={"items": "unexpected"}), "youtube_error"),
            (httpx.Response(403, json={"error": "unexpected"}), "youtube_error"),
        ],
    )
    async def test_refused_calls_count_too(
        self, fake: FakeYouTube, client: YouTube, answer: httpx.Response, code: str
    ) -> None:
        fake.interfere = lambda *_: answer
        with pytest.raises(YouTubeError) as caught:
            await client.videos(["aaaaaaaaaaa"])
        assert caught.value.code == code
        assert used()["general"] == 1

    @pytest.mark.parametrize(
        ("failure", "charged"),
        [
            (httpx.ConnectError("no route"), 0),
            (httpx.ConnectTimeout("slow"), 0),
            # The question may have arrived, so it may have been charged.
            (httpx.ReadTimeout("slow"), 1),
        ],
    )
    async def test_offline(
        self, fake: FakeYouTube, client: YouTube, failure: Exception, charged: int
    ) -> None:
        def fail(*_: Any) -> None:
            raise failure

        fake.interfere = fail
        with pytest.raises(YouTubeError, match="offline"):
            await client.search("AI", "NL", None, NOW)
        assert used()["search"] == charged

    async def test_no_call_without_quota(
        self, fake: FakeYouTube, client: YouTube, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(Budget, "take", lambda *_: None)
        with pytest.raises(YouTubeError, match="quota_exceeded"):
            await client.videos(["aaaaaaaaaaa"])
        assert not fake.requests

    def test_a_key_that_cannot_be_a_header(self) -> None:
        with pytest.raises(YouTubeError, match="key_invalid"):
            YouTube(httpx.AsyncClient(), "clé\n", Budget(True))


class TestParsing:
    def test_a_complete_video(self) -> None:
        item = video("a", NOW, duration="P1DT2H3M4S", license="creativeCommon", language="nl-NL")
        parsed = parse_video(item)
        assert parsed.duration_s == 93_784
        assert parsed.published_at == "2026-06-01T12:00:00.000+00:00"
        assert (parsed.license, parsed.language, parsed.view_count) == (
            "creativeCommon",
            "nl-NL",
            1000,
        )

    def test_hidden_views_and_no_duration(self) -> None:
        parsed = parse_video(video("a", NOW, views=None, duration="", live="upcoming"))
        assert (parsed.view_count, parsed.duration_s, parsed.live_state) == (None, 0, "upcoming")

    def test_only_images_from_youtube(self) -> None:
        item = video("a", NOW)
        item["snippet"]["thumbnails"] = {"medium": {"url": "https://evil.example/x.jpg"}}
        assert parse_video(item).thumbnail_url == ""

    async def test_broken_items_are_skipped(self, fake: FakeYouTube, client: YouTube) -> None:
        good = video("good", NOW)
        broken: list[Any] = [None, "text", {}, {"id": good["id"]}]
        for change in (
            {"id": "../../etc"},
            {"snippet": good["snippet"] | {"title": "  "}},
            {"snippet": good["snippet"] | {"publishedAt": "yesterday"}},
            {"snippet": good["snippet"] | {"channelId": 5}},
            {"statistics": {"viewCount": "many"}},
        ):
            broken.append(json.loads(json.dumps(good)) | change)
        fake.interfere = lambda *_: httpx.Response(200, json={"items": [*broken, good]})
        assert [v.title for v in await client.videos(["x" * 11])] == ["good"]


@pytest.mark.parametrize(
    ("text", "criteria"),
    [
        (OWN_CHANNEL, {"id": OWN_CHANNEL}),
        ("@Eigenkanaal", {"forHandle": "@Eigenkanaal"}),
        (" eigenkanaal ", {"forHandle": "eigenkanaal"}),
        ("https://www.youtube.com/@eigenkanaal/videos?x=1", {"forHandle": "@eigenkanaal"}),
        ("youtube.com/@eigenkanaal", {"forHandle": "@eigenkanaal"}),
        ("https://m.youtube.com/@caf%C3%A9", {"forHandle": "@café"}),
        (f"https://youtube.com/channel/{OWN_CHANNEL}", {"id": OWN_CHANNEL}),
        ("https://www.youtube.com/user/google", {"forUsername": "google"}),
        ("https://www.youtube.com/c/OldName", None),
        ("https://www.youtube.com/channel/nonsense", None),
        ("https://www.youtube.com/watch?v=aaaaaaaaaaa", None),
        ("https://www.youtube.com.evil.example/@name", None),
        ("https://youtube.com/", None),
        ("https://[youtube.com/@naam", None),
        ("two words", None),
        ("", None),
    ],
)
def test_channel_references(text: str, criteria: dict[str, str] | None) -> None:
    assert parse_channel_reference(text) == criteria
