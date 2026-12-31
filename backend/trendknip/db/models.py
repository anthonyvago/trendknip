"""Row models for the tables in :mod:`trendknip.db.schema`.

Plain dataclasses rather than Pydantic models: these mirror SQLite rows and are
constructed from trusted database output, so validation would be dead weight.
The API layer converts them to Pydantic response models at the boundary.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

SourceType = Literal["youtube", "upload"]
JobStatus = Literal["queued", "running", "failed", "done", "cancelled"]
ClipStatus = Literal["candidate", "kept", "discarded", "exported"]
FileState = Literal["present", "pending", "removed"]
PauseMode = Literal["keep", "long", "all"]
FramingMode = Literal["auto", "center", "manual", "fit"]


def new_id() -> str:
    """Generate a short, filesystem-safe, collision-resistant identifier."""
    return uuid.uuid4().hex[:16]


def utcnow() -> str:
    """Current UTC time as an ISO-8601 string — the storage format for all timestamps."""
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Source:
    id: str
    type: SourceType
    path: str
    title: str = ""
    url: str | None = None
    filename: str | None = None
    channel: str | None = None
    duration_s: float = 0.0
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    has_audio: bool = True
    has_video: bool = True
    created_at: str = field(default_factory=utcnow)
    #: YouTube ID, also for a chosen file that belongs to a feed video.
    video_id: str | None = None
    size_bytes: int = 0
    file_state: FileState = "present"
    #: An .srt supplied by the user, which replaces transcription.
    subtitles_path: str | None = None
    #: When the file was chosen, downloaded, or removed. Decides when it is cleaned up.
    file_changed_at: str = field(default_factory=utcnow)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Source:
        return cls(
            id=row["id"],
            type=row["type"],
            path=row["path"],
            title=row["title"],
            url=row["url"],
            filename=row["filename"],
            channel=row["channel"],
            duration_s=row["duration_s"],
            width=row["width"],
            height=row["height"],
            fps=row["fps"],
            has_audio=bool(row["has_audio"]),
            has_video=bool(row["has_video"]),
            created_at=row["created_at"],
            video_id=row["video_id"],
            size_bytes=row["size_bytes"],
            file_state=row["file_state"],
            subtitles_path=row["subtitles_path"],
            file_changed_at=row["file_changed_at"],
        )


@dataclass
class Job:
    id: str
    source_id: str
    status: JobStatus = "queued"
    current_stage: str = ""
    progress: float = 0.0
    error: str | None = None
    #: Stable code for the interface (docs/API.md); ``error`` is for logs.
    error_code: str | None = None
    provider: str = ""
    settings: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)
    started_at: str | None = None
    finished_at: str | None = None
    #: How often the app stopped without warning while this job was running.
    crashes: int = 0
    #: Above 0: the user put it before the others. The highest goes first.
    put_first: int = 0
    #: False while the app still looks for the faces in its clips.
    framed: bool = True
    #: With ``disk_full``: how much room it takes, and how much there was.
    needed_bytes: int | None = None
    free_bytes: int | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Job:
        return cls(
            id=row["id"],
            source_id=row["source_id"],
            status=row["status"],
            current_stage=row["current_stage"],
            progress=row["progress"],
            error=row["error"],
            error_code=row["error_code"],
            provider=row["provider"],
            settings=json.loads(row["settings_json"] or "{}"),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            crashes=row["crashes"],
            put_first=row["put_first"],
            framed=bool(row["framed"]),
            needed_bytes=row["needed_bytes"],
            free_bytes=row["free_bytes"],
        )


@dataclass
class Transcript:
    job_id: str
    json_path: str
    language: str = ""
    model: str = ""
    has_diarization: bool = False
    word_count: int = 0
    #: "whisper" or "youtube" — which path produced this transcript.
    source: str = "whisper"
    created_at: str = field(default_factory=utcnow)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Transcript:
        return cls(
            job_id=row["job_id"],
            json_path=row["json_path"],
            language=row["language"],
            model=row["model"],
            has_diarization=bool(row["has_diarization"]),
            word_count=row["word_count"],
            source=row["source"],
            created_at=row["created_at"],
        )


@dataclass
class Clip:
    id: str
    job_id: str
    start_s: float
    end_s: float
    rank: int = 0
    start_word: int = 0
    end_word: int = 0
    title: str = ""
    hook: str = ""
    score: int = 0
    reason: str = ""
    status: ClipStatus = "candidate"
    user_trimmed: bool = False
    created_at: str = field(default_factory=utcnow)
    #: What selected this clip: a provider name, or "quick" for no AI.
    provider: str = ""
    #: Where the analysis cut the clip, whatever the user did since.
    found_start_s: float | None = None
    found_end_s: float | None = None
    found_start_word: int | None = None
    found_end_word: int | None = None
    #: Suggestions for viewers. ``title`` starts as the first of ``titles``.
    titles: list[str] = field(default_factory=list)
    #: A few words to show at the start. May be empty.
    opening_text: str = ""
    description: str = ""
    #: Without the #.
    hashtags: list[str] = field(default_factory=list)
    #: Last word of the sentence that is the point of the clip.
    payoff_word: int | None = None
    #: Captions in a built-in style keep out of the areas that apps cover. Not for clips
    #: from before that existed.
    clear_captions: bool = True

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Clip:
        return cls(
            id=row["id"],
            job_id=row["job_id"],
            start_s=row["start_s"],
            end_s=row["end_s"],
            rank=row["rank"],
            start_word=row["start_word"],
            end_word=row["end_word"],
            title=row["title"],
            hook=row["hook"],
            score=row["score"],
            reason=row["reason"],
            status=row["status"],
            user_trimmed=bool(row["user_trimmed"]),
            created_at=row["created_at"],
            provider=row["provider"],
            found_start_s=row["found_start_s"],
            found_end_s=row["found_end_s"],
            found_start_word=row["found_start_word"],
            found_end_word=row["found_end_word"],
            titles=json.loads(row["titles_json"]),
            opening_text=row["opening_text"],
            description=row["description"],
            hashtags=json.loads(row["hashtags_json"]),
            payoff_word=row["payoff_word"],
            clear_captions=bool(row["clear_captions"]),
        )


@dataclass
class Framing:
    mode: FramingMode = "auto"
    #: Centre of the frame as a fraction of the room to move. Only for "manual".
    x: float = 0.5
    y: float = 0.5


TitleShow = Literal["never", "start", "always"]


@dataclass
class TitleCard:
    show: TitleShow = "never"
    #: None shows the title of the clip.
    text: str | None = None


VoicePlace = Literal["before", "over"]


@dataclass(frozen=True)
class VoicePart:
    """A recording of the user's own voice in a clip."""

    #: Id of the recording, see ``trendknip.recordings``.
    recording: str
    #: An introduction comes before the clip, a comment over it.
    place: VoicePlace
    #: Length of the recording.
    duration_s: float
    #: For a comment: where it starts, in the time of the source.
    at_s: float = 0.0
    #: Corrected text per word of the recording. An empty text leaves the word out.
    word_edits: dict[int, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Voice:
    parts: list[VoicePart] = field(default_factory=list)
    #: What the user wants to read out. None shows the opening the analysis suggested.
    script: str | None = None

    @classmethod
    def from_json(cls, text: str) -> Voice:
        data = json.loads(text)
        return cls(
            [
                VoicePart(**{**part, "word_edits": {int(i): t for i, t in edits.items()}})
                for part in data["parts"]
                for edits in [part["word_edits"]]
            ],
            data["script"],
        )


@dataclass
class ClipEdit:
    clip_id: str
    #: Corrected text per transcript word index. Keyed by index rather than
    #: stored as a list, so corrections survive trimming the clip.
    word_edits: dict[int, str] = field(default_factory=dict)
    caption_style: str = "bold_pop"
    ratio: str = "9:16"
    #: Distance from the bottom, 0..1. None uses the position of the style.
    caption_position: float | None = None
    framing: Framing = field(default_factory=Framing)
    #: Which pauses are cut out, and which of those stay after all: each by the index of
    #: the word after it.
    pauses: PauseMode = "keep"
    kept_pauses: list[int] = field(default_factory=list)
    #: Whether filler words are cut out, and which stay after all: each by the index of
    #: its first word.
    cut_fillers: bool = False
    kept_fillers: list[int] = field(default_factory=list)
    #: None follows the settings.
    logo: bool | None = None
    title_card: TitleCard = field(default_factory=TitleCard)
    voice: Voice = field(default_factory=Voice)
    updated_at: str = field(default_factory=utcnow)

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> ClipEdit:
        raw = row["edited_words_json"]
        return cls(
            clip_id=row["clip_id"],
            word_edits={int(index): text for index, text in json.loads(raw or "{}").items()},
            caption_style=row["caption_style"],
            ratio=row["ratio"],
            caption_position=row["caption_position"],
            framing=Framing(**json.loads(row["framing_json"])),
            pauses=row["pauses"],
            kept_pauses=json.loads(row["kept_pauses_json"]),
            cut_fillers=bool(row["cut_fillers"]),
            kept_fillers=json.loads(row["kept_fillers_json"]),
            logo=None if row["logo"] is None else bool(row["logo"]),
            title_card=TitleCard(**json.loads(row["title_card_json"])),
            voice=Voice.from_json(row["voice_json"]),
            updated_at=row["updated_at"],
        )


@dataclass(frozen=True)
class Traits:
    """What an exported clip is like, see ``jobs.traits``. None: not known, or it says nothing."""

    #: None with an introduction: the clip then opens with the user, whom nobody judged.
    opens_with_question: bool | None = None
    #: Without filler, silence, or anything else the app warns about.
    opens_well: bool | None = None
    duration_s: float | None = None
    #: None when there was no pause to cut.
    pauses_cut: bool | None = None
    text_on_screen: bool | None = None
    #: None for a clip the user marked: nobody judged it.
    score: int | None = None
    #: An introduction or a comment of the user.
    own_voice: bool | None = None
    #: When the export was made.
    made_at: str | None = None


@dataclass
class Export:
    id: str
    clip_id: str
    path: str
    ratio: str = "9:16"
    style: str = "bold_pop"
    size_bytes: int = 0
    created_at: str = field(default_factory=utcnow)
    #: See ``jobs.exports.is_current``.
    fingerprint: str = ""
    #: None for exports from before the app kept these.
    traits: Traits | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> Export:
        traits = json.loads(row["traits_json"])
        return cls(
            id=row["id"],
            clip_id=row["clip_id"],
            path=row["path"],
            ratio=row["ratio"],
            style=row["style"],
            size_bytes=row["size_bytes"],
            created_at=row["created_at"],
            fingerprint=row["fingerprint"],
            traits=Traits(**traits) if traits else None,
        )
