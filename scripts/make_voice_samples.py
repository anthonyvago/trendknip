"""Make the samples of the voices that come with the app, for before their set is downloaded.

    cd backend && uv run python ../scripts/make_voice_samples.py

The sets have to be there: download them in the app first. Run it again when a voice joins.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from trendknip.api.create_voices import SAMPLES, SAMPLES_FOLDER, shipped_sample
from trendknip.create.voices.local import SETS
from trendknip.pipeline import ffmpeg

#: Speech with one channel stays clear at this size.
SMALL = ["-af", "loudnorm=I=-16:TP=-1.5", "-ac", "1", "-ar", "24000", "-c:a", "aac", "-b:a", "40k"]


def main() -> int:
    SAMPLES_FOLDER.mkdir(exist_ok=True)
    made = set()
    with tempfile.TemporaryDirectory() as folder:
        said = Path(folder) / "said.wav"
        for one in SETS:
            for voice in one.voices():
                target = shipped_sample(voice)
                one.say(SAMPLES[voice.language], voice, said, lambda: False)
                plain = ["-map_metadata", "-1", "-movflags", "+faststart"]
                ffmpeg.run(["-y", "-i", str(said), *SMALL, *plain, str(target)])
                made.add(target)
            one.stop()
    for file in SAMPLES_FOLDER.glob("*.m4a"):
        if file not in made:
            file.unlink()
    size = sum(file.stat().st_size for file in made)
    print(f"{len(made)} samples, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
