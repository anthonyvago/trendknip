# TrendKnip

**From trending video to vertical clip with captions, in one desktop app for macOS and Windows.**

TrendKnip keeps a feed of popular YouTube videos, finds the strongest moments in a video, and turns them into 9:16 clips with captions that follow the speech. You schedule approved clips on your social channels through Postiz. Everything goes through the interface, you do not need a terminal.

> **Status: all parts have been built, there is no release yet.** The app has only been tested on Linux, with imitated answers of YouTube, Postiz, and Ollama. No build has been tested on macOS or Windows yet. The installers are not signed, so both systems give a warning or block the app at the first start (decision B3 in [DECISIONS.md](docs/DECISIONS.md)).

| Document | For |
|---|---|
| [Manual](docs/MANUAL.md) | Installing and using the app |
| [Privacy policy](docs/PRIVACY.md) ([Nederlands](docs/PRIVACY.nl.md)) | What stays on your computer and what goes to which service |
| [Progress](docs/PROGRESS.md) | What is done, what was tested, and what the owner has to do |
| [Test plan](docs/TESTPLAN.md) | Checking the app on a real Mac and Windows PC |
| [Decisions](docs/DECISIONS.md) | Choices made and what must happen before a public release |
| [Building](docs/BUILDING.md) | Making installers and releasing a version |
| [Framing](docs/FRAMING.md) | How the app chooses who is in the frame, with measurements |
| [Internal API](docs/API.md) | The contract between the interface and the backend |
| [Specification](SPECIFICATION.md) | Design and build plan |

## What the app does

| Part | What you do with it |
|---|---|
| **Discover** | Look at popular videos by country, category, or topics of your own. The feed updates itself. |
| **Analyse** | Click a video, confirm your rights, and have the best moments found, with a score and an explanation for each. |
| **Create** | Type what you want and get a finished video with a story and a voice. Or choose a style and have your own graphics card make the footage. |
| **Edit** | Trim clips, adjust the frame, correct captions, and choose a style. |
| **Publish** | Save clips as a file, or prepare them as a draft or schedule them through Postiz. |
| **Customise** | Manage themes, colours, caption styles, language, and updates from the settings. |

The interface is in Dutch and English.

## System requirements

| | macOS | Windows |
|---|---|---|
| Version | macOS 14 or newer | Windows 11, or Windows 10 22H2 |
| Processor | Apple Silicon (M1 or newer) | 64-bit Intel or AMD |
| Installer | `.dmg` | `-setup.exe`, without administrator rights |

Macs with an Intel processor are not supported in version 1. The reason is in [SPECIFICATION.md, chapter 4](SPECIFICATION.md#4-platforms-and-installers).

## Technology

- **Interface:** TypeScript and React
- **Desktop shell:** Tauri 2
- **Processing:** Python 3.12 with FastAPI, FFmpeg, faster-whisper, and ONNX Runtime
- **Storage:** SQLite, locally on your computer
- **Publishing:** Postiz, through its public API

## Privacy and rights

- Your videos stay on your computer until you publish something yourself. No AI company gets anything. If you choose Ollama on another computer of yours, the text of the transcript goes there.
- The app and its components send no usage data. A test checks this. See the [privacy policy](docs/PRIVACY.md).
- Only use videos that are yours or that you have permission for. Fetching from YouTube is off by default, because it conflicts with the terms of YouTube. The details are in [SPECIFICATION.md, chapter 3](SPECIFICATION.md#3-legal-and-platform-limits).

## Contributing

1. Read all of [CLAUDE.md](CLAUDE.md) and [SPECIFICATION.md](SPECIFICATION.md), and start at chapter 14 (build plan).
2. Work in a separate branch for each phase and open a pull request for it.
3. A phase is done when all acceptance criteria are met and the tests pass.

### Development

You need [uv](https://docs.astral.sh/uv/), Node 22, and FFmpeg with `libass` and `libx264`. uv fetches Python 3.12 itself.

```bash
cd backend
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy trendknip
uv run pytest -n auto
```

```bash
cd frontend
npm ci
npm run lint && npm run typecheck && npm test
npm run dev
```

## Builds on

- [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip) (MIT): the base for transcription, highlights, framing, and captions
- [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip) (MIT): example for packaging with Tauri
- [Postiz](https://github.com/gitroomhq/postiz-app) (AGPL-3.0): publishing, only through its API
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense): importing videos, once the import module is turned on
- [FFmpeg](https://ffmpeg.org), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [ONNX Runtime](https://onnxruntime.ai), and the face models of [MediaPipe](https://github.com/google-ai-edge/mediapipe)

## Licence

[MIT](LICENSE). Code taken from others keeps its own copyright notice. All third-party licences are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
