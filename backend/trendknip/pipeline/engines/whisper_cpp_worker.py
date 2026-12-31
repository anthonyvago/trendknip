"""Runs whisper.cpp in a process of its own (see ``whisper_cpp.py``).

An error in whisper.cpp or in the driver of the graphics chip ends the whole process, so
it may not run inside the app. Nothing of ``trendknip`` is imported here.

Reads samples (16 kHz, mono, 16 bits) from stdin until the end. Writes one JSON object
per line to stdout: ``{"progress": 0..1}`` now and then, and at the end
``{"language", "segments": [[[text, start, end], ...], ...]}`` with times in seconds.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import traceback
import unicodedata
from typing import Any

import _pywhispercpp as whisper
import numpy as np

SAMPLE_RATE = 16_000

#: These languages do not put a space between words.
NO_SPACES = {"zh", "ja", "th", "lo", "my", "yue"}

#: The first line of a backend for a graphics chip in the log, such as "using MTL0 backend".
GPU_IN_USE = re.compile(r"whisper_backend_init_gpu: using \S+ backend")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("--heads", required=True, help="the model's name in WHISPER_AHEADS_*")
    parser.add_argument("--language", default="auto")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--allow-cpu", action="store_true")
    options = parser.parse_args()

    log: list[str] = []
    whisper.whisper_log_set(lambda _level, text: log.append(text))
    context = _load(options.model, options.heads)
    if not options.allow_cpu and not GPU_IN_USE.search("".join(log)):
        raise RuntimeError("whisper.cpp cannot use the graphics chip.")

    samples = np.frombuffer(sys.stdin.buffer.read(), dtype="<i2").astype(np.float32) / 32768
    params = _params(options.language, options.threads)

    def report(context: Any, *_: Any) -> None:
        last = whisper.whisper_full_n_segments(context) - 1
        position = whisper.whisper_full_get_segment_t1(context, last) / 100
        _send({"progress": min(1.0, position * SAMPLE_RATE / len(samples))})

    whisper.assign_new_segment_callback(params, report)
    if whisper.whisper_full(context, params, samples, len(samples)) != 0:
        raise RuntimeError("whisper.cpp stopped with an error.")

    language = whisper.whisper_lang_str(whisper.whisper_full_lang_id(context))
    _send({"language": language, "segments": _segments(context, language)})


def _load(model: str, heads: str) -> Any:
    params = whisper.whisper_context_default_params()
    # Times per word come from the attention of a few parts of the network, for which the
    # faster "flash" version of that calculation has no numbers.
    params.flash_attn = False
    params.dtw_token_timestamps = True
    params.dtw_aheads_preset = getattr(whisper, f"WHISPER_AHEADS_{heads}")
    params.dtw_mem_size = 512 * 1024 * 1024
    context = whisper.whisper_init_from_file_with_params(model, params)
    if not context:
        raise RuntimeError("whisper.cpp cannot load the model.")
    return context


def _params(language: str, threads: int) -> Any:
    # The same search as faster-whisper: five candidates at a time.
    params = whisper.whisper_full_default_params(whisper.WHISPER_SAMPLING_BEAM_SEARCH)
    params.beam_search = {"beam_size": 5, "patience": -1.0}
    params.language = language
    params.n_threads = threads
    params.print_progress = False
    params.print_realtime = False
    params.print_timestamps = False
    return params


def _segments(context: Any, language: str) -> list[list[tuple[str, float, float]]]:
    end_of_text = whisper.whisper_token_eot(context)
    segments = []
    position = 0
    for segment in range(whisper.whisper_full_n_segments(context)):
        # In hundredths of a second. A word starts where the one before it ends.
        position = max(position, whisper.whisper_full_get_segment_t0(context, segment))
        tokens = []
        for index in range(whisper.whisper_full_n_tokens(context, segment)):
            token = whisper.whisper_full_get_token_data(context, segment, index)
            if token.id >= end_of_text:
                continue
            end = max(position, token.t_dtw)
            text = whisper.whisper_full_get_token_text(context, segment, index)
            tokens.append((text, position / 100, end / 100))
            position = end
        if words := join_tokens(tokens, spaces=language not in NO_SPACES):
            segments.append(words)
    return segments


def join_tokens(
    tokens: list[tuple[bytes, float, float]], *, spaces: bool
) -> list[tuple[str, float, float]]:
    """Make words of tokens, which are pieces of words and even pieces of characters.

    Punctuation belongs to a word but not to its time: a pause is often counted with it.
    """
    words: list[tuple[str, float, float]] = []
    opening = ""  # such as a quotation mark, for the word that comes next
    pending = b""
    start = 0.0
    for piece, token_start, end in tokens:
        start = start if pending else token_start
        pending += piece
        try:
            text = pending.decode()
        except UnicodeDecodeError:
            continue
        pending = b""
        new = text[:1].isspace() or not words or not spaces
        if not any(character.isalnum() for character in text):
            if words and not (new and _opens(text)):
                previous, *times = words[-1]
                words[-1] = (previous + text.strip(), times[0], times[1])
            else:
                opening += text.strip()
        elif new or opening:
            words.append((opening + text.strip(), start, end))
            opening = ""
        else:
            previous, word_start, _ = words[-1]
            words[-1] = (previous + text, word_start, end)
    return words


def _opens(text: str) -> bool:
    mark = text.strip()[:1]
    return mark in {'"', "'", "-"} or unicodedata.category(mark or " ") in {"Ps", "Pi"}


def _send(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    except BaseException:
        traceback.print_exc()
    # Without the usual cleaning up, in which the callbacks can crash.
    sys.stderr.flush()
    os._exit(code)
