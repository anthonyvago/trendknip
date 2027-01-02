"""The outside world for interface tests, so the real routes and pipeline can run.

``install()`` replaces only what needs a key, the internet, or a lot of time:

- The AI services and Ollama are a local server that speaks their protocols. A key
  with "wrong" in it is refused, and a key with "limit" has no credit left. Every
  analysis gets clips spread over the video. Ollama cannot fetch ``bestaat-niet``.
- Speech and face models are small files with real checksums, a thousand times
  smaller than the originals. The real downloader fetches them, a little slowly.
- Speech recognition returns a scripted Dutch talk, cut to the length of the video.
- Nobody is found in the picture, so automatic framing uses the centre.

Projects, jobs, clips, and exports are the real thing.
"""

from __future__ import annotations

import json
import re
import time
import wave
from collections.abc import Callable, Iterator
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Any

from fake_http import Reply, Request, serve

from trendknip import config, models
from trendknip.errors import JobCancelled
from trendknip.pipeline import reframe
from trendknip.pipeline.engines.faster_whisper import FasterWhisperEngine
from trendknip.pipeline.transcript import Segment, Transcript, Word

SHRINK = 1000
BYTES_PER_S = 400_000
PIECE = 16_384

#: About three and a half minutes of speech. An empty line is a longer pause.
SPEECH = """
Welkom bij de keukentafel, de podcast waarin we eerlijk praten over ondernemen. Vandaag vertel
ik hoe ik mijn bakkerij van bijna failliet naar drie winkels bracht. Pak er een kop koffie bij.

Weet je wat het gekste is? Ik kon helemaal niet bakken. Mijn eerste brood was zo hard dat mijn
buurman er een spijker mee in de muur sloeg. Dat is geen grap, het gat zit er nog steeds.
Toch kwam hij de week daarna terug, omdat hij het zo'n goed verhaal vond.

In 2019 had ik nog 312 euro op de rekening en een oven die twee keer per dag uitviel. Iedereen
zei dat ik moest stoppen. Mijn boekhouder, mijn moeder, zelfs de man van de oven. Maar ik wilde
nog één ding proberen voordat ik de sleutel zou inleveren.

Waarom staan mensen eigenlijk in de rij voor brood? Niet omdat het goedkoop is. Ze staan daar
omdat het naar vroeger ruikt. Dus zette ik de deur open en bakte ik om acht uur in plaats van
om vier uur. De hele straat rook het. Binnen een week was ik elke dag om elf uur uitverkocht.

Dat is de belangrijkste les die ik je kan geven. Verkoop nooit alleen het product, verkoop het
moment eromheen. Niemand vertelt dat op school, en het heeft me vijf jaar gekost om erachter
te komen. Vijf jaar! Als ik dat eerder had geweten, had ik een hoop slapeloze nachten bespaard.

Natuurlijk ging er daarna ook van alles mis. We openden de tweede winkel veel te snel. Ik had
geen personeel, geen planning en geen idee. Op de eerste zaterdag stond ik alleen achter de
kassa met veertig mensen in de rij. Toen heb ik iets gedaan wat niemand verwachtte.

Ik vroeg aan de rij wie er even wilde helpen. En weet je wat er gebeurde? Drie klanten kwamen
achter de toonbank staan. Eén van hen, Samira, werkt nu al zes jaar bij ons en leidt alle drie
de winkels. Soms is hulp vragen gewoon het slimste wat je kunt doen.

Mijn advies voor iedereen die nu begint? Begin klein, vraag hulp en gooi je slechte brood niet
weg. Er zit altijd een verhaal in. Bedankt voor het luisteren, en tot de volgende keer.
"""


def scripted_words() -> list[Word]:
    words: list[Word] = []
    now = 0.8
    for paragraph in SPEECH.strip().split("\n\n"):
        for text in paragraph.split():
            length = 0.18 + 0.05 * len(text)
            words.append(Word(text, round(now, 3), round(now + length, 3)))
            now += length + (0.6 if text[-1] in ".!?" else 0.05)
        now += 1.5
    return words


def _transcribe(
    self: FasterWhisperEngine,
    audio: Path,
    model: Path,
    settings: config.WhisperSettings,
    *,
    on_progress: Callable[[float], None],
    cancelled: Callable[[], bool],
) -> Transcript:
    for step in range(1, 9):
        if cancelled():
            raise JobCancelled("Transcription cancelled.")
        time.sleep(0.1)
        on_progress(step / 8)

    with wave.open(str(audio)) as sound:
        duration_s = sound.getnframes() / sound.getframerate()
    transcript = Transcript(language=settings.language or "nl", model=model.name)
    transcript.words = [word for word in scripted_words() if word.end <= duration_s]
    first = 0
    for index, word in enumerate(transcript.words):
        if word.ends_sentence or index == len(transcript.words) - 1:
            sentence = transcript.words[first : index + 1]
            text = " ".join(item.text for item in sentence)
            transcript.segments.append(Segment(text, sentence[0].start, word.end, first, index))
            first = index + 1
    return transcript


# --------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------

_files: dict[str, bytes] = {}


def _shrink_models(url: str) -> None:
    def smaller(spec: models.ModelSpec) -> models.ModelSpec:
        files = []
        for file in spec.files:
            path = f"/files/{spec.id}/{file.name}"
            size = max(1, file.size // SHRINK)
            data = (path.encode() * (size // len(path) + 1))[:size]
            _files[path] = data
            files.append(replace(file, url=url + path, size=size, sha256=sha256(data).hexdigest()))
        return replace(spec, files=tuple(files))

    models.SPEECH_MODELS = tuple(smaller(spec) for spec in models.SPEECH_MODELS)
    models.FACE_LANDMARKER = smaller(models.FACE_LANDMARKER)
    models.MODELS.update((s.id, s) for s in (*models.SPEECH_MODELS, models.FACE_LANDMARKER))
    # Small steps, or a small file would jump from nothing to done.
    models._CHUNK = PIECE
    # The advice should not depend on the computer that runs the tests.
    models.recommend = lambda **_: "small"  # type: ignore[assignment]


def _send_file(request: Request) -> Reply:
    data = _files[request.path]
    resume = re.fullmatch(r"bytes=(\d+)-", request.headers.get("range", ""))
    if resume:
        data = data[int(resume[1]) :]

    def slowly() -> Iterator[bytes]:
        for start in range(0, len(data), PIECE):
            yield data[start : start + PIECE]
            time.sleep(PIECE / BYTES_PER_S)

    return Reply(206 if resume else 200, slowly())


# --------------------------------------------------------------------------
# AI services
# --------------------------------------------------------------------------

_CLOUD_MODELS = ("voorbeeld-groot", "voorbeeld-snel")
_ollama_models = ["klein:1b"]

#: Words per clip: around forty seconds of the scripted speech.
_CLIP_WORDS = 80


def _clips(prompt: str) -> str:
    """An answer that fits the schema, with clips spread over the words in the prompt."""
    found = re.search(r"words (\d+) to (\d+)", prompt)
    assert found, "The prompt no longer says which words it holds."
    first, last = int(found[1]), int(found[2])
    # The tags are gone from what a quote shows, as the prompt asks.
    words = {int(index): word for index, word in re.findall(r"\[(\d+)\](\S+)", prompt)}

    def quote(start: int) -> str:
        return " ".join(words.get(index, "") for index in range(start, start + 5))

    clips = [
        {
            "start_word_index": start,
            "hook": quote(start),
            "payoff_word_index": min(start + _CLIP_WORDS, last),
            "payoff": quote(min(start + _CLIP_WORDS, last) - 4),
            "titles": [f"Fragment {number}", f"Titel {number}b", f"Titel {number}c"],
            "opening_text": "Kijk tot het einde",
            "description": "Waar dit stukje over gaat.",
            "hashtags": ["ondernemen", "bakkerij"],
            "score": max(50, 95 - 7 * number),
            "reason": "Een afgerond verhaal met een duidelijke les.",
        }
        for number, start in enumerate(range(first, last - _CLIP_WORDS // 2, _CLIP_WORDS), 1)
    ]
    return json.dumps({"clips": clips})


def _refusal(request: Request) -> Reply | None:
    # Which header holds the key differs per service, and per version of an SDK.
    key = " ".join(
        request.headers.get(name, "") for name in ("authorization", "x-api-key", "x-goog-api-key")
    )
    status = 401 if "wrong" in key else 429 if "limit" in key else None
    if status is None:
        return None
    body = {"error": {"type": "error", "code": status, "message": "refused"}}
    # Otherwise the SDKs keep trying for a while.
    return Reply(status, body, {"x-should-retry": "false"})


def _anthropic(request: Request) -> Reply:
    if refusal := _refusal(request):
        return refusal
    if request.method == "GET":
        listed = [
            {
                "type": "model",
                "id": name,
                "display_name": name.replace("-", " ").capitalize(),
                "created_at": "2026-01-01T00:00:00Z",
                "lifecycle": "active",
                "capabilities": None,
            }
            for name in _CLOUD_MODELS
        ]
        return Reply(body={"data": listed, "has_more": False})
    text = _clips(request.body["messages"][0]["content"])
    return Reply(
        body={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": request.body["model"],
            "content": [{"type": "text", "text": text}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }
    )


def _openai(request: Request) -> Reply:
    if refusal := _refusal(request):
        return refusal
    if request.method == "GET":
        listed = [{"id": name, "object": "model"} for name in _CLOUD_MODELS]
        return Reply(body={"object": "list", "data": listed})
    text = _clips(request.body["messages"][-1]["content"])
    message = {"role": "assistant", "content": text, "refusal": None}
    return Reply(
        body={
            "id": "c",
            "object": "chat.completion",
            "created": 1,
            "model": request.body["model"],
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        }
    )


def _gemini(request: Request) -> Reply:
    if refusal := _refusal(request):
        return refusal
    if request.method == "GET":
        actions = ["generateContent"]
        listed = [
            {"name": f"models/{name}", "supportedGenerationMethods": actions}
            for name in _CLOUD_MODELS
        ]
        return Reply(body={"models": listed})
    text = _clips(json.dumps(request.body["contents"]))
    content = {"role": "model", "parts": [{"text": text}]}
    return Reply(body={"candidates": [{"content": content, "finishReason": "STOP"}]})


STYLE = {"name": "Waterverf", "look": "loose watercolour on rough paper, soft edges, pale colours"}


def _ollama(request: Request) -> Reply:
    if request.path.endswith("/api/tags"):
        listed = [{"name": name} for name in _ollama_models]
        cloud = {"name": "groot:120b-cloud", "remote_host": "https://ollama.com"}
        return Reply(body={"models": [*listed, cloud]})
    if request.path.endswith("/api/pull"):
        return Reply(body=_pull(request.body["model"]))
    if "look" in request.body["format"]["properties"]:  # a style for a video
        answer = {"message": {"content": json.dumps(STYLE)}, "done_reason": "stop"}
        return Reply(body=answer)
    text = _clips(request.body["messages"][-1]["content"])
    message = {"role": "assistant", "content": text}
    return Reply(body={"message": message, "done_reason": "stop"})


def _pull(model: str) -> Iterator[bytes]:
    def line(**update: Any) -> bytes:
        return json.dumps(update).encode() + b"\n"

    yield line(status="pulling manifest")
    if model == "bestaat-niet":
        yield line(error="pull model manifest: file does not exist")
        return
    total = 2_000_000_000
    for part in range(1, 6):
        time.sleep(0.2)
        yield line(status="pulling", total=total, completed=total * part // 5)
    if model not in _ollama_models:
        _ollama_models.append(model)
    yield line(status="success")


_SERVICES: dict[str, Callable[[Request], Reply]] = {
    "files": _send_file,
    "anthropic": _anthropic,
    "openai": _openai,
    "gemini": _gemini,
    "ollama": _ollama,
}

# One server each, because keys and agreements belong to a server. They stop when their
# context manager is cleaned up, so hold on to those.
_servers = {
    name: serve(lambda request: _SERVICES[request.path.split("/")[1]](request))
    for name in _SERVICES
}


def install() -> None:
    urls = {name: server.__enter__().url for name, server in _servers.items()}
    # Unlike an address in the settings, this leaves them cloud services for the rest of
    # the app.
    config.DEFAULT_ADDRESSES["anthropic"] = f"{urls['anthropic']}/anthropic"
    config.DEFAULT_ADDRESSES["openai"] = f"{urls['openai']}/openai/v1"
    config.DEFAULT_ADDRESSES["gemini"] = f"{urls['gemini']}/gemini"
    settings = config.load()
    settings.provider("ollama").base_url = f"{urls['ollama']}/ollama"
    config.save(settings)

    _shrink_models(urls["files"])
    FasterWhisperEngine.transcribe = _transcribe  # type: ignore[method-assign]
    reframe.sample_faces = lambda *_, **__: []  # type: ignore[assignment]
