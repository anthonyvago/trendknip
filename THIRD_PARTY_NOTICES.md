# Third-party notices

TrendKnip contains code copied from other projects and ships with other software.
This file lists the copied code, the bundled assets, and the main dependencies.

## 1. Copied code

### artbyjazi/autoclip (MIT)

- Source: https://github.com/artbyjazi/autoclip
- Commit: `5d0eac36fa615b79dd2104083bf273a96f8d68bb`
- Changes: package renamed from `autoclip` to `trendknip`; other changes are in the Git history.

| Original | Here |
|---|---|
| `backend/autoclip/pipeline/` | `backend/trendknip/pipeline/` |
| `backend/autoclip/providers/` | `backend/trendknip/providers/` |
| `backend/autoclip/prompts/` | `backend/trendknip/prompts/` |
| `backend/autoclip/jobs/` | `backend/trendknip/jobs/` |
| `backend/autoclip/db/` | `backend/trendknip/db/` |
| `backend/autoclip/api/` | `backend/trendknip/api/` |
| `backend/autoclip/{app,config,cuda,models,paths,system}.py` | `backend/trendknip/` |
| `frontend/src/components/ClipPlayer.tsx` | `frontend/src/features/editor/{Player,Transport}.tsx`, `framing.ts`, `captions/` |
| `frontend/src/components/TrimBar.tsx` | `frontend/src/features/editor/Timeline.tsx` |
| `frontend/src/components/CaptionEditor.tsx` | `frontend/src/features/editor/Transcript.tsx` |
| `tests/` | `backend/tests/` |

Not copied: the command line tool, the Docker files, the YouTube download with browser
cookies, the plaintext storage of keys, and speaker diarization.

```
MIT License

Copyright (c) 2026 Jad Ghazi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### zhouxiaoka/autoclip (MIT)

- Source: https://github.com/zhouxiaoka/autoclip
- Commit: `3cb261f`

| Original | Here |
|---|---|
| `src-tauri/src/windows_job.rs` | `src-tauri/src/process_tree.rs` (Windows part) |
| `src-tauri/windows/installer-hooks.nsh` | `src-tauri/windows/hooks.nsh` |

The approach for the portable Python build and the order of the macOS packaging steps also
come from this project. No other code was copied.

```
MIT License

Copyright (c) 2024 AutoClip Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### OKLab, by Björn Ottosson (public domain)

The two matrices in `backend/trendknip/create/inspiration/measure.py` come from [A perceptual color space for image processing](https://bottosson.github.io/posts/oklab/), whose code is in the public domain.

## 2. Bundled fonts (SIL Open Font License 1.1)

| Font | Files | License text |
|---|---|---|
| Anton | `Anton-Regular.ttf` | `backend/trendknip/assets/fonts/Anton-OFL.txt` |
| Inter | `Inter-Variable.ttf`, and `Inter-Regular.ttf` and `Inter-Bold.ttf` cut from it | `backend/trendknip/assets/fonts/Inter-OFL.txt` |
| Archivo | `Archivo-Variable.ttf`, and `Archivo-Regular.ttf` and `Archivo-Bold.ttf` cut from it | `frontend/src/fonts/Archivo-OFL.txt` |

`scripts/make_caption_fonts.py` makes the static files.

## 3. Bundled programs

FFmpeg and ffprobe run as separate programs. The builds contain libx264 and are licensed
under GPL-3.0. See `scripts/licenses/`.

yt-dlp is used as a Python package. Its ready-made programs are GPL-3.0 and are not used.
`mutagen`, a GPL package yt-dlp can use for thumbnails in audio files, is left out.

## 4. Licence texts in the installed app

The app comes with the full licence texts of everything in it, in this folder:

- macOS: `/Applications/TrendKnip.app/Contents/Resources/resources/licenses`. In the
  Finder: right-click TrendKnip, Show Package Contents.
- Windows: `%LOCALAPPDATA%\TrendKnip\resources\licenses`

| File | Contents |
|---|---|
| `python-packages.txt` | The Python packages, including yt-dlp and Deno |
| `npm-packages.txt` | The npm packages in the interface, such as React |
| `rust-crates.txt` | The Rust crates in the desktop shell, such as Tauri |
| `rust-standard-library.html` | The Rust standard library |
| `FFmpeg-GPL-3.0.txt`, `FFmpeg-SOURCE.txt` | FFmpeg, with the address of its source code |

The build makes the lists from the lock files (`scripts/collect_licenses.py` for npm and
Rust) and stops at an npm or Rust licence that has not been approved.

One crate is under the Mozilla Public License 2.0: `option-ext`, unchanged. Its source
code is at https://crates.io/crates/option-ext. The crates `cssparser`, `cssparser-macros`,
`dtoa-short`, and `selectors`, also MPL-2.0, only help to build the app and are not in it.

## 5. Main dependencies

Exact versions are in `backend/uv.lock`, `frontend/package-lock.json`, and
`src-tauri/Cargo.lock`.

| Component | License | Use |
|---|---|---|
| FastAPI, Uvicorn, Pydantic, HTTPX | MIT / BSD-3-Clause | Local API |
| faster-whisper, CTranslate2 | MIT | Transcription. PyAV, which faster-whisper asks for, is left out: it contains libx264 and libx265 (GPL) |
| Whisper models in CTranslate2 format (Systran, dropbox-dash) | MIT | Speech models, downloaded by the app |
| ONNX Runtime | MIT | Runs the face models and finds speech. Its usage reports are switched off |
| MediaPipe Face Landmarker models (Google) | Apache-2.0 | Face landmarks, downloaded by the app and converted to ONNX on the computer of the user. MediaPipe itself is not shipped |
| pysubs2, fontTools | MIT | Subtitles |
| certifi (Mozilla) | MPL-2.0 | The list of trusted certificates for secure connections, unchanged |
| skia-python, with Skia (Google) | BSD-3-Clause | Draws the pictures of videos from a prompt. Holds FreeType (FreeType Project License), HarfBuzz and Expat (MIT), ICU (Unicode), libjpeg-turbo (IJG, BSD-3-Clause, zlib), libpng, zlib, libwebp (BSD-3-Clause), and Wuffs (Apache-2.0 or MIT). On macOS also Adobe's DNG SDK (its own licence) and Piex (Apache-2.0), which the app does not use. The texts are in `scripts/license_texts_python/skia-python.txt` |
| yt-dlp, yt-dlp-ejs | Unlicense (yt-dlp-ejs also contains MIT and ISC code) | Optional import of a video |
| Deno | MIT | JavaScript runtime for yt-dlp, a separate program |
| React, Vite, Tailwind CSS, TanStack Query | MIT | Interface |
| Tauri and plugins | MIT or Apache-2.0 | Desktop shell |
| python-build-standalone | MPL-2.0 (build), PSF-2.0 (Python) | Bundled Python |
