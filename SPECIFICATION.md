# TrendKnip specification

| | |
|---|---|
| Version | 1.3, draft |
| Date | 2 January 2027 |
| Status | Ready to build from phase 0. Decision B1 has been taken: import with yt-dlp after the rights choice (chapter 15). |
| Purpose of this document | A developer or AI session can use it to continue building independently. |

**How to read this.** Facts have a source number, such as [1]. The sources are in chapter 17. `[inference]` is our own conclusion or design choice. `[unverified]` has not been checked against a source, and you must check it before you build on it. "Must" is mandatory, "may" is optional.

**Contents**

1. [Summary and feasibility](#1-summary-and-feasibility)
2. [Goal, user and scope](#2-goal-user-and-scope)
3. [Legal and platform limits](#3-legal-and-platform-limits)
4. [Platforms and installers](#4-platforms-and-installers)
5. [Architecture](#5-architecture)
6. [Discover: the trending feed](#6-discover-the-trending-feed)
7. [Importing and analysing](#7-importing-and-analysing)
8. [Editing and exporting clips](#8-editing-and-exporting-clips)
9. [Publishing through Postiz](#9-publishing-through-postiz)
10. [Interface and themes](#10-interface-and-themes)
11. [Updates](#11-updates)
12. [Data model, API and settings](#12-data-model-api-and-settings)
13. [Security, privacy and quality](#13-security-privacy-and-quality)
14. [Build plan](#14-build-plan)
15. [Decisions](#15-decisions)
16. [Risks](#16-risks)
17. [Sources](#17-sources)

---

## 1. Summary and feasibility

TrendKnip is a desktop app for macOS and Windows. The user sees a feed of popular YouTube videos, chooses a video, has highlights found, edits vertical clips with captions and schedules them. Everything goes through the interface.

**Conclusion: technically feasible, with one hard limitation.** YouTube does not allow an app that uses its API to download videos. On 30 December 2026 the owner nevertheless chose import with yt-dlp, after a mandatory rights choice per video (decision B1). The conflict with the terms therefore remains and is a knowingly accepted risk.

| Part | Feasible? | Explanation |
|---|---|---|
| Trending feed that updates itself | Yes, with a limitation | There is no general trending list any more. The official list contains music, films and games [1]. Your own topics add to that. |
| Finding highlights | Yes | Existing open code already does this, locally [2]. |
| Vertical clips with captions | Yes | Same [2]. |
| Importing a trending video with yt-dlp | Technically often, according to the rules no | YouTube refuses many anonymous downloads [2]. See 3.1, 7.2 and decision B1. |
| Publishing through Postiz | Yes | TikTok posts through your own app that has not been approved stay private [3]. |
| One app for macOS and Windows | Yes | A comparable project already ships such an app [4]. |
| Installing without a warning | Only with paid or approved signing | See chapter 4. |

### 1.1 Existing alternatives

`zhouxiaoka/autoclip` is already a desktop app with installers for Apple Silicon Macs and Windows 10/11, vertical clips, captions and a publishing calendar [4]. The source code contains a Dutch translation. A search of the source code found no trending feed and no Postiz connection.

| Option | Advantage | Disadvantage |
|---|---|---|
| A. Use AutoClip Desktop | Usable today, nothing to build | No trending feed, no Postiz, less customisable |
| B. Fork AutoClip Desktop | Many features present right away | About 387,000 lines of code, its own release process, telemetry you have to remove |
| **C. Own app on a small base (chosen)** | Easy to survey, fully customisable, exactly the desired flow | More building work of our own |

**Decision: C** `[inference]`. The processing comes from `artbyjazi/autoclip`: about 16,000 lines of Python, TypeScript and CSS, under the MIT licence. The approach for installers comes from `zhouxiaoka/autoclip`, also MIT. **Recommendation:** try AutoClip Desktop for an hour before phase 1. If that is good enough, building is not necessary.

---

## 2. Goal, user and scope

**User.** One person on their own computer, without technical knowledge. There is no server, no account and no team feature.

**Main flow**

1. The user opens the app and sees new videos in the feed.
2. The user clicks a video and sees the player, the figures and the licence.
3. The user states which right they have to the video. The app fetches the video. If that fails, the user chooses a file themselves.
4. The app transcribes, finds highlights and shows a ranked list.
5. The user adjusts clips and approves them.
6. The app exports the clips or puts them in Postiz.

**Free**

TrendKnip only uses what is free. Nothing in the app can lead to a bill, and no screen speaks of prices, plans, or paying. (Decision B6.) In practice:

- A service is only used when its own pages say that it is free for exactly what the app asks. For AI that leaves Ollama, on a computer of the user. Nothing of the user goes to an AI company.
- When a service stops being free, it goes out of the app, and a choice for it becomes the free one in silence: without AI, a voice of the computer, or free stock videos. Finished videos keep the voice and the pictures they have.
- Keys of services that are gone are not used and not deleted in silence. The settings show them, with a button to remove them.

**Not in version 1**

- Mobile apps, a web version and working together with several users
- Synchronising between computers. "Synchronising" here means that the feed updates itself.
- Fully automatic publishing without approval
- A full timeline editor and copies of someone's voice. Generated video was on this list until decision B9, see 7.6.
- Circumventing DRM, paywalls or access restrictions. This will not come later either.

---

## 3. Legal and platform limits

This is a technical translation of the terms, not legal advice.

### 3.1 YouTube rules

| Rule | Consequence for TrendKnip |
|---|---|
| Downloading, reproducing or altering is only allowed if the service expressly permits it, or with prior written permission from YouTube and, where applicable, the rights holder [5]. | The import module deviates from this (B1). It is off by default and asks for a rights choice per video. |
| An API client may not download, store or cache copies of YouTube videos without prior written approval [6]. | The feed and the import touch each other here. Separation in the code does not resolve this conflict `[inference]`. |
| Scraping is not allowed, and neither is using scraped YouTube data [6]. | The feed only uses the official API. Transcripts and "most replayed" graphs are not scraped. |
| You may not keep API data longer than 30 days without refreshing it [6]. | The cache refreshes or deletes records within 30 days. |
| Creating new or derived statistics from API data is not allowed. Figures you calculate yourself in any case require a clear statement that they do not come from YouTube [6]. | **No score such as "views per hour" in version 1.** Sorting uses YouTube's own sort order. My videos are the exception: those without clips first, and then by date. That is not a score. |
| It must be clear that YouTube is the source, according to the branding guidelines [6]. | Attribution on every card and detail page. |
| Users must agree to a privacy policy. It refers to Google's policy, and the app refers to YouTube's terms [6]. | Part of the first start. |
| One API project per client. You may not share API keys or include them in an open source project [6]. | Never a key in the repo. The user enters their own key. Whether that fits "one project per client" is unclear. Ask YouTube about this before a public release. |

### 3.2 Reusing clips from others

- On 1 October 2026 YouTube announced that channels that mainly repost videos from others, without substantial change, get less reach in Shorts [7].
- Reused videos can cost revenue for the whole channel. Edits with a clear contribution of your own, such as a critical review, are allowed [8].
- Meta takes comparable measures on Facebook [9].

**Design consequence:** the app encourages the user's own contribution. For material from others, the publishing screen shows the question "What do you add yourself?" and a field for the credit.

The app therefore puts the user's own channel first: the view **My videos**, with the videos that have no clips yet on top. Popular videos and topics are **Ideas** to react to. Whoever uses a video of someone else is asked once what they add: their voice, an introduction, or their own footage or opinion. The answer comes back as a reminder in the editor and next to the question in the publishing screen, where one click uses it. The app gives no score and never promises that a clip will do well.

### 3.3 Rights choice per video

Without a rights choice, no analysis starts. The choice is stored with the source, with its date.

| Choice | Required | Credit in the post |
|---|---|---|
| Own video | Confirmation | Not needed |
| Permission from the maker | Note that says where the proof is | As agreed |
| Creative Commons | YouTube or the other website reports a Creative Commons licence that allows clips: CC BY, CC BY-SA or CC0. Not a licence with "NC" or "ND", because a clip is an adaptation and can earn money `[inference]` | Filled in automatically and mandatory |
| None or unknown | n/a | Analysis blocked, with an explanation |

For a video from the feed, the YouTube API reports the licence. For a pasted link (7.2) that the feed does not know, yt-dlp reads it from the page.

A Creative Commons licence covers the reuse of the video. It does not give permission to use every method of downloading `[inference]`.

### 3.4 Software licences

| Component | Licence | Agreement |
|---|---|---|
| `artbyjazi/autoclip`, `zhouxiaoka/autoclip` | MIT | Keep the copyright notice in `THIRD_PARTY_NOTICES.md` |
| Postiz | AGPL-3.0 [10] | Only through the API. Do not take over any source code. |
| yt-dlp | Unlicense. The ready-made PyInstaller files are GPLv3+ [11]. | Only use the Python package |
| FFmpeg with libx264 | GPL `[unverified]` | Call it as a separate program, and ship the licence text and a reference to the source code |
| Fonts Anton and Inter | SIL Open Font License [2] | Ship the licence file |

---

## 4. Platforms and installers

### 4.1 Supported systems

| System | Version 1 | Reason |
|---|---|---|
| macOS on Apple Silicon | Yes, from macOS 14 | ONNX Runtime 1.32 and NumPy 2.6 require macOS 14 [12]. Older versions get no security updates `[inference]`. The build checks this |
| macOS on Intel | No | ONNX Runtime 1.32 has no version for Intel Macs [12] |
| Windows 11, x64 | Yes | |
| Windows 10 22H2, x64 | Yes | WebView2 is in Windows 10 since the April 2018 update [13] |
| Windows on ARM | No, look into it later | ONNX Runtime is available for it [12], the rest of the chain has not been checked |

Windows 10 has had no regular support since 14 October 2025. Consumers who sign up get security updates until 12 October 2027 [14]. **Reconsider Windows 10 support on that date.**

### 4.2 Packaging

| | macOS | Windows |
|---|---|---|
| File | `TrendKnip_<version>_aarch64.dmg` | `TrendKnip_<version>_x64-setup.exe` (NSIS) |
| Permissions | Drag to Applications | Installation per user, without an administrator [13] |
| WebView | WKWebView of macOS | WebView2, `downloadBootstrapper` |
| User data | `~/Library/Application Support/TrendKnip` | `%APPDATA%\TrendKnip` |

**Python is bundled with `python-build-standalone`, not with PyInstaller.** `zhouxiaoka/autoclip` reports that its PyInstaller workflows never produced a working, installable app. With a bundled Python plus static FFmpeg it did succeed [4].

**Rules for the build**

- All downloads have a pinned version and a SHA-256 check. If there is a mismatch, the build stops.
- FFmpeg and ffprobe are static builds with `libass` and `libx264`. Candidates are `ffmpeg.martin-riedl.de` for macOS arm64 and the Gyan builds for Windows [4]. The build tests both filters.
- The installer first stops the background processes. Then it deletes the old folders `backend` and `python`. Without that step, old files stay behind and version conflicts arise [4].
- The bytecode of all Python code is bundled, because the app may not write it later: that would break the signature on macOS. Paths in the runtime have at most 180 characters, so they fit on Windows. If one is longer, the build stops.
- The licence texts of all bundled packages are in the installer. The build stops at an npm or Rust licence that has not been approved.
- Uninstalling on Windows keeps the user data, unless the user ticks "Delete the application data". Then the data folder and the keys are deleted too, but never a folder the user chose elsewhere.
- There is a known report that Tauri with NSIS can keep an old sidecar file during an update [15]. Therefore always test an update over an existing installation.
- Speech models are not in the installer. The app downloads them at the first start.

### 4.3 Signing

| Platform | Without signing | With signing |
|---|---|---|
| macOS | macOS blocks the app. The user has to go to System Settings, Privacy & Security, Open Anyway [16]. | Developer ID plus notarisation. Requires the Apple Developer Program, $99 per year [17]. |
| Windows | SmartScreen warns. The user chooses More info, Run anyway [4]. On Windows 11, Smart App Control can block the app completely, see below. | See below |

**Smart App Control.** This part of Windows 11 blocks files without a signature, unless they have a good reputation [37]. The user cannot make an exception for one app. They can only turn Smart App Control off completely, and turning it back on does not work on every PC [38]. On such a PC "Run anyway" therefore does not work `[inference]`. The manual explains this.

**Options for Windows**

| Option | Cost | Suitable? |
|---|---|---|
| Azure Artifact Signing | From $9.99 per month | Individuals only in the US and Canada, organisations also in the EU. New files still give warnings until there is a reputation [18]. |
| SignPath Foundation | Free for open source | Application needed. `zhouxiaoka/autoclip` is itself still waiting for this [4]. |
| Microsoft Store (MSIX) | Free | No warnings, but a different package format [18] |

**Proposal** `[inference]`: build and test without signing first, because that is enough for your own use. Arrange Apple signing as soon as others use the app. The update signature of Tauri (chapter 11) is mandatory from the first release, however. It is separate from signing for macOS and Windows.

### 4.4 Building with GitHub Actions

You build a macOS app on a Mac and a Windows installer on Windows. A cloud session runs on Linux [19] and therefore cannot test the end products. That is why GitHub Actions builds them.

| Task | Runner |
|---|---|
| Lint, tests, frontend build | `ubuntu-latest` |
| macOS installer | `macos-15` |
| Windows installer | `windows-latest` |

Standard runners are free for public repos, and this repo has been public since 31 December 2026 (B2). If it ever becomes private again, macOS costs $0.062 and Windows $0.010 per minute after the credit [20].

Installers are only built when someone starts the workflow. There are three choices: installers to try out, a draft release, and a test in which the installed app updates itself. A version tag starts nothing, because publishing a release makes that tag.

---

## 5. Architecture

### 5.1 Overview

```
┌──────────────────────────── TrendKnip.app / TrendKnip.exe ────────────────────────────┐
│                                                                                       │
│  Tauri 2 (Rust)                         React + TypeScript (in the WebView)           │
│  · window, menu, system tray            · Discover, Projects, Edit,                   │
│  · starts and stops the backend           Publish, Settings                           │
│  · app updates                                         │                              │
│         │ starts, passes session token                 │ HTTP + SSE on 127.0.0.1      │
│         ▼                                              ▼                              │
│  ┌──────────────────────── Python 3.12, FastAPI ───────────────────────────────┐      │
│  │ discover/    feed, topics, quota           → YouTube Data API               │      │
│  │ importers/   file, (optional) yt-dlp                                        │      │
│  │ pipeline/    prepare → transcribe → highlights → reframe → captions → export│      │
│  │ publish/     Postiz client                 → Postiz (cloud or self-hosted)  │      │
│  │ jobs/        queue, progress, recovery                                      │      │
│  │ updates/     components and models                                          │      │
│  └──────────────┬──────────────────────────────┬───────────────────────────────┘      │
│                 ▼                              ▼                                      │
│        SQLite + media folder          FFmpeg / ffprobe (separate program)             │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Technical choices

| Choice | Chosen | Rejected, and why `[inference]` |
|---|---|---|
| Desktop shell | Tauri 2 | Electron ships its own browser and is larger. pywebview has no built-in updater. |
| Interface | React 18, TypeScript, Vite, Tailwind 4 | Fits the base code |
| Backend | Python 3.12, FastAPI | The AI and video libraries are available in Python. Rust would require doing everything again. |
| Database | SQLite in WAL mode | A database server is unnecessary for one user |
| Transcription | faster-whisper | See 7.3 for speed on the Mac |
| Framing | The face models of MediaPipe in ONNX Runtime, and FFmpeg's scene change detection | MediaPipe itself reports every use to Google and has no off switch, so the app does not ship it. ONNX Runtime is already included for speech. PySceneDetect found no scene changes in our tests, and FFmpeg gives the exact time |
| Progress | Server-Sent Events | WebSockets are not needed here |

Python stays at 3.12, because the base code requires `>=3.11,<3.13` [2].

### 5.3 Reuse from `artbyjazi/autoclip`

Pinned to commit `5d0eac36fa615b79dd2104083bf273a96f8d68bb`. Copy the code to our own repo and state the origin.

| Existing module | Action |
|---|---|
| `pipeline/` (transcribe, highlights, boundaries, captions, export, reframe, runner) | Take over |
| `providers/` (Ollama) | Take over, without the AI companies (B6, B7) |
| `jobs/`, `db/`, `config.py`, `paths.py` | Take over and extend, `paths.py` with the folders from 4.2 |
| `pipeline/ingest.py` | Split: take over file import, YouTube part to the optional module from 7.2 |
| `frontend/` | `ClipPlayer`, `TrimBar` and `CaptionEditor` as a base, design the rest anew |
| `cli.py` | Not taken over. Development and tests use the API and `PipelineRunner` directly. |
| Speaker recognition with WhisperX | Not taken over in version 1. This requires PyTorch and a separate account. |

**Keep these design choices from the base code** [2]:

- The AI model returns word numbers, not times. The app looks up the times itself.
- Every step writes its result to disk. A restart continues at the step that failed.
- The frame jumps at a new scene and does not slide across a cut.
- The app runs one video at a time.

**Still to be verified.** The base code calls itself pre-1.0 and has not checked the quality of the framing against a fixed test set [2]. For this specification the code was read, not run. The framing was replaced in phase 2 and is measured with a fixed test set, see [docs/FRAMING.md](docs/FRAMING.md). Since 0.1.2 automatic framing shows a slide as a whole when the frame would cut through it, and treats a fade as a cut. A clip keeps the frame of an older version until its range changes or the user chooses **Automatic** again.

### 5.4 Folder layout

```
trendknip/
├── README.md  SPECIFICATION.md  CLAUDE.md  LICENSE  THIRD_PARTY_NOTICES.md
├── backend/
│   ├── pyproject.toml
│   ├── trendknip/{api,discover,importers,pipeline,providers,publish,jobs,db,updates}/
│   └── tests/
├── frontend/
│   └── src/{app,pages,components,features,themes,i18n,api}/
├── src-tauri/                 # Rust shell, installer configuration, icons
├── scripts/                   # build_macos.sh, build_windows.sh, pins.env, checks
├── docs/                      # decisions, privacy policy, manual
└── .github/workflows/         # ci.yml, desktop.yml
```

### 5.5 Closing the app

Closing the window, **Quit** in the system tray, and Cmd+Q on a Mac all follow the same rule:

- Nothing is running: the app closes at once.
- A video is being added or still waits for that, an analysis, export, model download, update of yt-dlp, or post is running, or a recording of the user is being written down: the app says what is running and what happens to it, and offers **Keep working in the background**, **Close anyway** and **Cancel**. An analysis resumes by itself at the next start. An export stops, and the user has to start it again.
- **Keep working in the background** hides the window and shows the icon in the system tray. The app closes by itself once the work is done, unless the user opened the window again. If the backend stops for good before that, the window comes back with the error.
- With "Stay active in the background" on, closing the window only hides it, without a question. Quitting from the tray does ask.
- The shell gives the interface 5 seconds to react. If the interface or the backend does not answer, the app closes anyway, so nobody gets stuck.
- Installing an update does not ask: that already waits until nothing is running (chapter 11).

**Quit** in the menu of the Dock, logging out, and shutting down the computer close the app without a question. Tauri cannot hold those back `[inference]`.

### 5.6 Several videos at once

Asked for by the owner on 31 December 2026: a video that waits should already do everything that does not need the busy part. Every video therefore goes from lane to lane. While it waits it holds nothing.

| Lane | At the same time |
|---|---|
| Downloading | One per website, three in all. See 7.2 for the rest between downloads and after a refusal |
| Preparing: sound and silences | Two |
| The whole computer: speech recognition, framing, and an AI model on this computer | One |
| An AI server at another address | One video. It runs next to the speech recognition here |
| Framing the clips ahead of time | One clip, in the same place as speech recognition. See below |
| Creating a video with ComfyUI on another computer (7.6) | One video. It has a queue of its own and holds up nothing else |
| Ready answers: subtitles instead of transcribing, "without AI", results of an earlier attempt | No limit |

- **Order:** per lane, the video that was started first goes first. For the whole computer, a video that is nearly done goes before a new speech recognition: first the framing of its clips, then an AI model on this computer. The amount of work stays the same, and the first clips are ready sooner. Without AI the framing follows within seconds, so the computer waits for it, at most 15 seconds. **Do this first** puts a waiting video before all others. What is running is not interrupted. The app remembers this order when it closes.
- **A project opens as soon as its clips exist.** Then it is done: the user gets the message that it is ready, and can watch, trim, approve, export, and post. The framing follows, per clip, when somebody needs it. The clip that is open goes first, also next to a speech recognition, and until its framing is there the user sees the centre and a line that says so. An export makes the framing of its own clip first, so "Export all" and posts wait for nothing else.
- **The other clips are framed in the background,** one by one and before the next speech recognition. They give way to a clip that is opened or exported. Rejected clips are skipped. The list of projects and the menu say how many are left. Closing the app and installing an update do not wait for this, because nothing gets lost: it goes on at the next start. Deleting the project stops it.
- **A crash while the app looks for faces** is blamed on that clip and not on a video that is being worked on. After two crashes in the same clip it keeps the centre, and the editor says so, until there is a new version.
- **Exports** have a queue of their own, next to all this (chapter 8).
- **What the user sees:** a waiting video says its place in line and which video is busy. The menu shows on every screen how many videos are being worked on and how far they are.
- **Cancelling** works in every lane, also while waiting, within about a second. Speech recognition stops at the end of the sentence it is in.
- **Closing the app** stops all videos. Each goes on at the next start with the step it was in.
- **After a crash** it is not known which of the running videos caused it. Those that were working become suspects, and those that only waited do not. A download is a suspect only when nothing else was working, because it runs in a program of its own. A suspect works without other videos next to it, apart from downloads. If the app then stops again, one video is left to blame, and the app does not start that one again. A video that happened to be there is never given up. A video counts as working only while it has a place in a lane, so not between two steps.
- **Disk space:** before something large is written, the room that running downloads and exports still need counts as used. Whoever asked first goes first. The app also keeps 500 MB free. Every message about a full disk says how much is needed, those 500 MB included, and how much is free, with a button to **Storage**.
- **Rights and settings** of the import module are checked when the turn of a download comes, not only when the user clicks.
- **The same video twice:** when a second analysis of a video waits for its download, it goes on as soon as the first one has the file. The app never downloads it twice. Pasting the link of a video that is being worked on opens that project.
- **Subtitles** that the user adds while a video downloads or waits still replace the transcribing.
- **A website that is left alone** after a refusal (7.2) can take an hour. A video that only waits for that does not keep the app from closing or from installing an update.
- **An update of yt-dlp** waits until no video is being worked on, and downloads wait for the update. An update of the app waits until everything is ready (chapter 11).

---

## 6. Discover: the trending feed

### 6.1 Sources

| Source | API call | Provides | Cost [21] |
|---|---|---|---|
| **Popular** | `videos.list`, `chart=mostPopular`, with `regionCode` and `videoCategoryId` [22] | Trending music, films and games [1], at most 4 pages of 50 | 1 unit per page |
| **Topics** | `search.list`, with `type=video`, `q`, `order=viewCount`, `publishedAfter` (7 days back), `regionCode` and `relevanceLanguage` [28] | The 50 most viewed recent videos about your own topic | 1 of 100 searches per day |
| **Channels** | `channels.list` (`id`, `forHandle` or `forUsername`) and `playlistItems.list` of the uploads list [29] | The latest 50 videos of chosen channels, including your own channel | 1 unit per call |
| **Details** | `videos.list` with at most 50 IDs [22] | Duration, statistics and licence | 1 unit |
| **Countries** | `i18nRegions.list` | Countries to choose from. Without a key the app uses its own list `[unverified]` | 1 unit |
| **Categories** | `videoCategories.list` with `regionCode` [30] | Names for the filter. Also used to test the key | 1 unit |

The other calls share 10,000 units per day. The quota starts again at midnight Pacific Time. Every next page and also an invalid call costs at least 1 unit [21]. All lists return at most 50 results per page [31].

- The key is sent in the header `x-goog-api-key`. Google recommends that, because a key in the address can leak [32].
- A region or category without a list gives the error `videoChartNotFound` [33]. The app shows that at the source in question.
- An old address of the form `youtube.com/c/name` cannot be looked up through the API. The app then asks for the name with `@`.
- At first use, one source is ready: **Popular**, for the country from the settings.

### 6.2 Quota planning

There are 100 searches per day [21]. Reserve 20 of them for refreshing manually. That leaves 80 for automatic synchronisation.

| Interval | Times per day | Maximum number of topics |
|---|---|---|
| 2 hours | 12 | 6 |
| **3 hours (default)** | **8** | **10** |
| 4 hours | 6 | 13 |
| 6 hours | 4 | 20 |

The settings show this maximum. The app refuses a combination that exceeds the quota and suggests a longer interval. If the topics still do not fit the interval, the app updates them less often.

The app counts every call before sending it, because Google also charges for failed calls [21]. Only if no connection with Google was made does the count lapse. Automatic updating stops at 80 searches per day, even if nothing was used manually.

If the quota is used up, the app tries that source again as soon as the quota starts again. The message then disappears by itself. The day comes from the clock of the computer. If the date is wrong, the app starts counting again too early. Google also keeps its own count and then refuses, which the app treats as an ordinary day on which the quota is used up.

### 6.3 Synchronisation

- The app updates the feed during use, when it opens if the last time was too long ago, and through the button "Update now".
- With "Stay active in the background" the feed also updates when the window is closed. This is off by default.
- New videos get the label "New" until the user has seen them. The list does not jump while reading: a bar shows "12 new videos".
- Every source remembers when it was last tried. After sleep mode or a changed clock there is therefore one synchronisation and not a series. Without internet the app tries again after 5 minutes.
- One synchronisation at a time. A source that fails does not hold up the others.
- A list belongs to the question it was the answer to. With a different search term, category or country, the list of that source therefore starts empty.
- If the backend stops unexpectedly, the app restarts it at most twice, after 2 and 10 seconds. If it runs well for 5 minutes, that count starts from zero again. If it does not succeed, the window shows a message. If the window is closed, the icon in the system tray gets a red dot and a line in the menu.
- After 30 days a record is refreshed or deleted. The app refreshes saved and hidden videos after 20 days, even if all sources are paused. Expired data is never shown, not even if the app was closed for weeks. The user's choices (saved, hidden, seen) stay. The same rule applies to names of channels. Existing projects only keep the title, the link, the rights choice and the credit that the user stored. Have it checked whether that falls within the storage rules `[inference]`.
- On a network error the last feed stays visible, with the time of the last successful synchronisation.

### 6.4 Filters and actions

- **Views:** My videos (channels the user marked as their own), Ideas (everything else), Saved, and Hidden. The app opens with My videos once there is an own channel.
- **Order:** that of YouTube, without our own score. Several sources are merged in turn: first the number 1 of every source, then all numbers 2, with **Popular** first. If a video is in several lists, the best position counts. Everything comes from YouTube, because search results may not be mixed with those of others [6].
- **Filters:** source, country, category, period, minimum duration, language and licence ("Only Creative Commons")
- **Hidden by default:** live streams, scheduled broadcasts and videos shorter than 3 minutes `[inference]`
- **Actions:** open, save, hide, "Follow channel" and "Hide channel"
- **Card:** thumbnail, title, channel, duration, number of views, date, licence and YouTube attribution

### 6.5 Detail page

The player is on a small page of the local server. YouTube refuses playback with error 153 if the page does not identify itself with the `Referer` header [34], and a page of the app itself (`tauri://`) does not send it `[inference]`. The local page only sends `http://127.0.0.1:<port>` and the app ID. A test on 30 December 2026 gave error 153 without `Referer` and a playable video with this address. The player is at least 200 by 200 pixels, gets nothing placed over it and does not start by itself [34]. The app uses `youtube-nocookie.com`, so that watching has no influence on recommendations [35]. Links in the player open in the regular browser, only to `https://www.youtube.com`.

The detail page shows the official embedded player, YouTube's figures, the licence and the rights choice. The **Find highlights** button becomes active as soon as the rights choice has been made. One click then fetches the video and starts the analysis. If the import module is off, the button asks for a file.

### 6.6 Setting up an API key

A step-by-step screen in the app explains how to create a key in Google Cloud, with a button that opens the right page. The app tests a key as soon as it is saved, and again with the "Test key" button: one cheap call, with an understandable message. A key that is refused, or that could not be tested, never blocks the user, and the app never calls it set up. Without a key, file import, editing and exporting simply work.

---

## 7. Importing and analysing

### 7.1 Sources for video

All sources follow the same interface. That way the YouTube import can fail or disappear without the rest of the app stopping.

```python
class SourceImporter(Protocol):
    id: str
    def can_handle(self, request: ImportRequest) -> bool: ...
    async def run(self, request: ImportRequest, progress: ProgressFn) -> Source: ...
```

| Importer | Version 1 | Description |
|---|---|---|
| `local_file` | Yes | Drag or choose: mp4, mov, mkv, webm, m4v, mp3, wav, m4a |
| `linked_file` | Yes | Link a file to a video from the feed, so that title and credit come along |
| `youtube_ytdlp` | Yes, from phase 4 | A video from the feed, or from a link that the user pastes. See 7.2 |

**Several files at once** (31 December 2026): the user can choose or drop several files, on every screen. One list for the whole app copies them one by one, and shows which one it is and how far. Leaving a screen changes nothing, and files that arrive meanwhile join the list. A file that is in the app already is not added again without asking. Afterwards the app asks once for the right: the same answer for all videos, or one per video. Nothing is filled in beforehand.

### 7.2 Import module `youtube_ytdlp`

Chosen in decision B1. The module conflicts with the terms from 3.1. The app explains that and never presents the module as approved by YouTube.

**Turning it on**

- The module is off by default. The user turns it on once, after a short explanation of the terms and the risk to their API access.
- After that, the rights choice from 3.3 applies per video. Only "Own video", "Permission" and "Creative Commons" give access. The backend enforces this.
- "Creative Commons" can only be chosen if the API reports that licence for the video, or the website of a pasted link does (3.3).
- The app refuses a Creative Commons choice when YouTube reports another licence before the file is there. It checks rights and settings again right before the download.

**Sequence**

1. The user clicks **Find highlights** and makes the rights choice.
2. The app shows duration, estimated size and free disk space. Above 3 hours or 5 GB it asks for confirmation `[inference]`.
3. The download runs as its own step in the queue, with progress and a cancel button.
4. The app checks the file with ffprobe and starts the analysis.

**Technique**

- Use `yt-dlp[default]` as a Python package, with `yt-dlp-ejs`. Bundle Deno, version 2.3.0 or newer [23], with a pinned version and hash check. The component `mutagen` is left out: it is GPL and only needed for thumbnails in audio files.
- Picture quality: at most 1080p, measured along the short side, so also for vertical videos. Merged into mp4. Only single videos, no playlists.
- One download at a time per website and at most three together, each only after a click by the user. The feed never downloads in the background.
- Between two downloads from the same website the app rests for 10 seconds `[inference]`.
- Source files are by default deleted 14 days after the last use: an export, an analysis, or choosing or fetching the file again. This is adjustable. Without an export the file stays.
- The module updates separately from the app (chapter 11).

**Pasting a link** (asked for by the owner on 31 December 2026)

The user can paste a link to a video on YouTube or on another website that yt-dlp supports, instead of choosing a video from the feed. This works without a YouTube API key. The module must be on, and everything above stays in force: a rights choice per video, one download at a time per website, the same limits, and **Choose file** after a refusal.

1. The user pastes a link and clicks. Only then does the app look up the title, maker, duration, size and licence. It downloads no video yet.
2. The user makes the rights choice. After that, the sequence above applies.

- **YouTube:** every usual form of link (`watch`, `youtu.be`, `shorts`, `live`, `embed`, `m.`, `music.`) becomes one video ID. If the feed knows the video, the app uses that and does not contact YouTube. Otherwise it asks once, as the same single player and with the same stop at the first refusal as a download. Looking up and downloading are two clicks, so two questions.
- **Other websites:** the terms of that website apply. The app says so in one sentence. It uses no cookies of its own, logins, `netrc`, geo or age workarounds, and imitates no browser. It makes one attempt and stops at the first refusal. It prefers mp4 when the website does not name the codecs, and keeps the original container for codecs that do not fit in mp4. Videos marked for 18 years and older and videos with DRM are refused. A YouTube video inside another website is refused as well: for that, the user pastes the YouTube link.
- **Unknown size:** if the website does not say how large a video is, the app checks during the download. It stops above 5 GB without confirmation, and when the disk gets full.
- **Licence:** only complete, known names and addresses of CC BY, CC BY-SA and CC0 count. If the user chose Creative Commons, the app checks the licence of the page again right before it fetches the video.
- **Single videos only.** A playlist, channel or page with several videos is refused.
- **Only `https` links to public internet addresses,** without a name and password and without another port. The process with yt-dlp checks every connection at the moment it is made, so also after a redirect and after a changed DNS answer. It refuses private, loopback, link-local and other non-public addresses.
- For other websites the app connects directly and skips a configured proxy, because the check cannot see behind a proxy. For YouTube the proxy stays possible.
- Only yt-dlp itself makes connections. FFmpeg may only read local files, external download programs are off, and Deno runs without network access.
- The self-test of a new yt-dlp version also proves the rules for links.
- **Storage:** the app forgets a link that led to nothing after a day. For a project it keeps the title, link, rights and credit. It forgets the name of the maker and other details after 30 days, as with data from YouTube.

**When the module is off**, the app asks for the file. It says which file it means: the original of the user, or what the maker gave. It says that fetching is off, with a link to the setting, and does not recommend turning it on. The user can go back to the rights choice.

**When YouTube refuses**

The base code reports that in 2026 YouTube blocks most anonymous downloads with a bot check [2]. So count on this happening regularly.

- The app does not circumvent bot checks, login walls, DRM or other protection. Therefore do not take over the setting `cookies_from_browser` from the base code.
- By default yt-dlp requests a video as several kinds of YouTube players, and tries more of them at a login wall or age check. The app allows one kind of player and stops at the first refusal, even if that is already on the web page. As a result, fewer videos succeed than with yt-dlp itself.
- By default yt-dlp itself confirms age and content warnings and the cookie question. The app leaves that out. Videos with such a warning can therefore not be fetched.
- A new version of yt-dlp is only used once the self-test proves that these rules also work in it.
- On a refusal the app stops after one attempt. It shows the reason and offers **Choose file**. The rights choice and the data of the video stay in place.
- After such a refusal, other videos that wait for YouTube do not try right away. The app leaves YouTube alone for 5 minutes, and twice as long after every next refusal, up to an hour `[inference]`. The project says at what time it goes on. A download that succeeds ends this. The app remembers the rest when it closes, and a clock that is set back does not make it longer. After a day without a refusal it starts at 5 minutes again. Looking up a pasted YouTube link waits for the same moment, says at what time that is, and offers **Choose file**. A project that waits offers that too. Other websites that refuse are treated the same way, each on its own. A message about one video, such as "private", changes nothing for the others.
- Private videos, videos for members and deleted videos each give their own message.

### 7.3 Transcription

| | Version 1 | Later |
|---|---|---|
| Windows with NVIDIA | faster-whisper on the graphics card | |
| Windows without NVIDIA | faster-whisper on the processor | |
| Apple Silicon | faster-whisper on the processor, and as an experimental option on the graphics chip | The graphics chip by default, once CTranslate2 no longer calls it experimental and it is measured on real Macs |

Every engine follows the `TranscriptionEngine` interface. Requirement for every engine: reliable times per word, because the captions depend on them.

**The graphics chip of a Mac.** CTranslate2, the library under faster-whisper, can use it since version 4.9, with the same model files. The option is off by default. After it is turned on, the first recording of 5 minutes or more starts with a trial: the processor and the chip both transcribe the same minute. The app only uses the chip if it is at least 1.25 times as fast and hears at least 90% the same words at the same times. The settings show the answer, which the app remembers per model, version, and computer. The chip works in a process of its own. After an error, empty text, or repetition the processor does the work.

Measured with `scripts/measure_speech.py` on a GitHub computer, with 10 minutes of English and 5 minutes of Dutch. That is an M1 with 3 cores and a virtual graphics chip, so the speed says little about a real Mac.

| On the chip | Speed against the processor | Words and times |
|---|---|---|
| CTranslate2 4.9.5, `small` | 0.7 to 0.8 times | 95 to 99% the same words. Times differ 0 ms (median) and at most 40 ms (95th percentile) |
| CTranslate2 4.9.5, `large-v3-turbo` | Not known | Stops with an error in a full recording, so the app does not try this model |
| whisper.cpp 1.8.5, `small` and `large-v3-turbo` [24] | 0.4 to 0.6 times | 86 to 97% the same words. Times are as close to the truth as those of faster-whisper |

whisper.cpp was not taken over: it was slower here, needs its own model files, and adds a package.

**In pieces.** The app cuts a recording into pieces of at most 30 seconds with speech, at a breath or a silence, and hears them one by one. Each piece is a stretch of the recording as it is, so a word cannot end up on the wrong side of a long silence. Each also stands by itself, because Whisper otherwise keeps the style of the piece before: a text without periods stays without. A piece that repeats itself, or that the model is not sure of, is heard again in Whisper's slower way. This happens in a process of its own. Cancelling therefore works within a second or two, and when an NVIDIA card fails, the processor goes on from there.

Measured on two real recordings with `small`, on the processor:

| | Before | In pieces |
|---|---|---|
| Processor time, Dutch, 6 minutes | 141 s | 101 s |
| Memory | 1.1 GB | 0.8 to 0.9 GB |
| Sentence ends in an English podcast of 21 minutes | 14 | 196 |
| Words before a gap in that podcast that were placed in silence | 15 of 32 gaps | 0 of 36 gaps |

Hearing 4 or 8 pieces at once saved another 10%, but took 1.7 to 2.0 GB and made the first words come later. So the app does not do that. Transcripts that exist already do not change.

The default model is `small`. The app recommends a model based on the computer and shows the download size in advance. Without an NVIDIA card it recommends `large-v3-turbo` from 16 GB of memory and 8 processor threads. In two Dutch recordings `small` differed from it in 8 and 16% of the words, and most differences that were read were mistakes of `small`. It takes about 2.5 times as long and 2.3 GB. The choice of the user never changes by itself. Supplying an `.srt` file is also allowed. That skips the transcription, with less precise word times.

### 7.4 Highlights

| Method | Cost | Quality `[inference]` | Data leaving the computer |
|---|---|---|---|
| Ollama, on a computer of the user | Free | Depends on the model | Nothing, or only transcript text to that other computer |
| Quick selection without AI | Free | Lowest, but usable right away | Nothing |

- **AI models:** the app fetches the list of models from Ollama. Do not fix model names in the code.
- **Ollama:** runs on this computer or on another one in the user's network. The app adds `http://` and port 11434 to an address, tells what answers there, and can download a model with a button.
- **Ollama on a processor is slow**, so its questions are shorter: one number per sentence instead of per word, at most 3 clips per part, and no description. A question with a part of 4 minutes went from about 5,000 to 1,900 tokens (measured with the tokenizer of Gemma 3). The app reads the answer while it is written. It gives up when the first word takes 15 minutes or the next one 3 minutes, and after about a minute when that computer no longer answers at all `[inference]`.
- **Check before the start:** the screen that starts an analysis says when the chosen AI does not work, and offers to do without it once. It never waits for that check.
- **A clip ends with its point.** The end is the last word of the sentence that is the punchline, the answer or the advice, plus a short breath. A clip is never made longer to reach a length, and an ending is never cut off. A moment that is too long starts later, at a good sentence. If that is not possible, or if it is too short, it is left out.
- **Quick selection:** choose stretches of whole sentences with a strong opening (a question, a number, a contrast, something at stake), one subject, and an end where the subject ends. Greetings, talk about the channel and sentences that lean on what was said before are no opening. Label the result clearly as "Without AI".
- **Nothing strong, no clips.** A stretch that scores below 50 is not offered. If nothing is left, the app says that no strong moment was found and what the user can try.
- **Output per clip:** start word and last word of the point, three titles, opening text, description, at most three hashtags, opening sentence, score from 0 to 100 and a reason in one sentence. All texts are whole phrases in the language of the video and do not give the ending away. Without AI the titles are the speaker's own phrases, and there are no hashtags.
- **Default settings:** 8 to 90 seconds, at most 10 clips. The shortest length was 20 seconds. That made good moments of 10 seconds disappear, or filled them up with chatter. An update replaces a saved 20, because older versions wrote every default down as if it was chosen. Other values stay.
- **What the channel is about:** a few optional words, asked at the first start and changeable in the settings. They go along as context for the choice, also to an Ollama on another computer. The notice says so.
- **Prompt:** the text is in a separate file with a version number. Answers to an older version are used again when an analysis goes on after an update. The user can give extra instructions, such as "Mostly look for funny moments".
- **Repairing answers:** the AI also quotes the first and last words. Those correct wrong word numbers. A missing or unusable text is replaced, and never loses a clip. A moment of which neither quote was said is refused.
- **Quality:** a fixed set of 68 texts in Dutch and English measures the choices, see [docs/MOMENTS.md](docs/MOMENTS.md). Targets run in CI.
- **Transcript text is untrusted input.** Instructions in a transcript are never carried out. The app only accepts JSON that complies with the schema.
- **Addresses:** AI requests do not follow redirects. Addresses on the internet need `https`. Addresses in the user's own network are never reached through a proxy, and a server there needs no key.

### 7.5 Progress and errors

Steps: prepare, transcribe, highlights, captions, ready. The framing follows after that (5.6). Every step shows the progress. It shows a percentage, and about how long the step still takes once that can be estimated: after 20 seconds and 5% of the step, or after the first part for an AI `[inference]`. While an AI thinks, the app names the model, the computer, and the part of the video, and how long it has been busy. A video that waits says what it waits for, such as "Waiting for speech recognition". Several videos can be busy at once (5.6), and each has its own bar. Cancelling and resuming is always possible. Every error message says what went wrong and what the user can do.

### 7.6 Footage from the user's own graphics card

Asked for by the owner on 2 January 2027 (B9). This is the second tab of **Create**, next to the videos from a prompt (8.8). That one makes a finished video with a story and a voice, and this one makes loose footage of a few seconds. The two do not use each other yet: footage of this tab can be a source of pictures for 8.8 later. The user first chooses a style, then describes a video, and a model makes the footage. The model runs on a computer in the user's own network that has a suitable graphics card, and not on the computer with TrendKnip. That works like the connection with Ollama in 7.4, but with another program: **ComfyUI** [48]. The app only calls its HTTP API. ComfyUI is GPL-3.0, and none of its code is taken over or shipped.

**Connection**

- Off until the user fills in an address in the settings. Without `http://` the app adds it, and without a port it adds 8188, the default of ComfyUI.
- Only addresses on this computer or in the user's own network. ComfyUI has no password `[inference]`, so the app refuses an address on the internet, also with `https`. No proxy, and no redirects.
- **Test connection** asks for the version, the graphics card, and the model files, and names every file that is missing.
- ComfyUI only accepts connections from its own computer until the user starts it with `--listen`. The manual explains that, and says to let only the computer with TrendKnip through the firewall.

**First the style**

The screen starts with the styles, each with three example pictures. Only after choosing one can the user describe the video. The app puts the text of the style before the description.

| Fixed style | What the model is told `[inference]` |
|---|---|
| 2D animation | A drawn cartoon with clean outlines and flat, bright colours |
| Block world | A game world of blocks, with square figures like plastic toys. Asked for as "Roblox style". The app does not use that name, because it is a trademark of somebody else |
| 90s | Lifelike footage, as a fashion magazine of that time on analogue film: much grain, a romantic mood, soft golden light, and warm, faded colours |
| Modern | Lifelike footage of today: sharp, with natural light and true colours |

- The examples show the same kind of subjects in every style: a person, a street, and an animal. The 90s have a rose instead of the animal. Those of 2D animation and block world are drawn for TrendKnip. Those of 90s and modern are photos under CC0 without faces, from the WordPress Photo Directory [51]. Those of the 90s got the grain, glow, and colours of analogue film. They come with the app, so they are there before ComfyUI is connected. `scripts/style_pictures/` makes them again. The screen says that they are drawings and photos, and that the result of the model can differ.
- **Own examples:** for every style the user can have the three pictures made by their own model. Those replace the ones of the app, and the user can go back.

**A style made with AI**

1. The user types an idea, such as "watercolour picture book". The AI that chooses highlights (7.4) turns it into a name and a description in English. It gets only the idea. The same consent as in 13.3 counts.
2. ComfyUI makes the three example pictures with that description. That is the video model with a single frame, so no other model file is needed.
3. The style stands next to the fixed ones. The user can change its name and description, have new pictures made, or delete it.

Without an AI, or when it fails, the app uses the words of the user as they are, and says so. Ollama is asked to release its memory at once, because it can share the graphics card with ComfyUI.

**Model and settings**

- Wan 2.2 TI2V 5B, with the nodes and values of the template that ComfyUI itself supplies [49]: 20 steps, cfg 5, `uni_pc`, shift 8, 24 frames per second. What works there by hand then works from the app `[inference]`. One thing differs: the template tells the model to avoid "style", "artwork" and "painting". The app leaves those words out, because they work against a style `[inference]`. The licence is Apache 2.0 [49].
- Three files: `wan2.2_ti2v_5B`, `umt5_xxl`, and `wan2.2_vae`. The app takes the names as ComfyUI lists them, so another precision or a subfolder is fine. The user downloads them in ComfyUI. TrendKnip downloads nothing.
- The user chooses the shape (9:16, 16:9, 1:1), the length (2 to 5 seconds), and the quality:

| Quality | 9:16 | 16:9 | 1:1 |
|---|---|---|---|
| Draft, to try out a text | 480 × 832 | 832 × 480 | 640 × 640 |
| Full | 704 × 1280 | 1280 × 704 | 960 × 960 |

**Sequence**

1. The user chooses a style, types a description, and clicks **Create video**. Each video gets a new random start number, so the same text gives another video.
2. The app makes one thing at a time, a video or the pictures of a style. Others wait in its own queue.
3. The app shows what is happening and for how long. ComfyUI's API for jobs gives no percentage, so there is none.
4. The app fetches the file, checks it with ffprobe, and adds a silent sound track, because the model makes no sound and the rest of the app expects one.
5. The result is a project with one clip, which opens in the editor.

**Nothing twice, nothing lost**

- The app chooses the ID of the job itself and stores it before it sends the job. When the answer never came, it first asks ComfyUI whether it knows that ID.
- Closing TrendKnip does not stop the other computer. At the next start the app goes on with the same job. So this does not hold up closing or an app update (5.5, chapter 11).
- When the other computer stops answering, the app keeps trying for 10 minutes `[inference]`. After that the user can click **Try again**, and a video that was finished meanwhile is still fetched.
- **Cancel** stops only the job of TrendKnip, and not other work in ComfyUI.
- When nothing is waiting any more, the app asks ComfyUI to release the memory of the graphics card, so Ollama on the same card has room again. ComfyUI loads the model again for the next video.

**In the editor**

- There is no speech, so the transcript, the check of the first 3 seconds, pauses, and choosing a part are left out, and the clip always is the whole video. The user's own voice, text on screen, logo, framing, and export work as with every clip.
- The clip has no score. Nobody compared it with others.
- The file is not cleaned up after 14 days (7.2), because there is no original elsewhere.

**Rights and honesty**

- The basis of the project is "made with TrendKnip", as in 8.8. Whether somebody has copyright on a generated video differs per country and is not settled `[unverified]`.
- YouTube wants the user to tell viewers about realistic content that is made with AI [50]. The publishing screen reminds the user of that.
- The screen says not to show real, recognisable people without their consent.

---

## 8. Editing and exporting clips

### 8.1 Editor

- Ranked list with score, a rating in plain words, title, duration, reason and status (new, approved, rejected, exported)
- Player in 9:16 with a live preview of frame and captions
- Trimming at word level through the transcript, or with handles on the timeline
- Frame: automatic, fixed centre, moving it manually, or fitted with a blurred background
- Captions: correct text per word, choose style and position. After a correction the editor says in how many other clips the same word stands, and corrects it everywhere with one click and as one step to undo. A name gets its capital everywhere, and every place keeps its own punctuation. The editor does not offer this for short words, for words that were left out, or when only a capital was removed
- Pauses: leave them, remove the long ones, or remove all, and remove filler words, see 8.4
- Logo and text on screen: on or off per clip, see 8.5
- The first 3 seconds, choosing a title, and choosing a part yourself: see 8.6
- The user's own voice: an introduction before the clip and comments over it, see 8.7
- Undo and redo, with automatic saving
- The choices are in sections that fold, in this order: what a viewer hears (the first 3 seconds, the user's own voice, pauses), what they see (captions, logo and text on screen, frame), and the title that goes with it. A folded section shows what is chosen, and the app remembers which ones the user opened. At first only the first 3 seconds are open, and in a low window all are folded, so everything stays in view.
- After approving or rejecting a new clip, the editor opens the next new one and says "Approved. Undo". The user can turn that off in the window with the keys. When no new clip is left, it says so and offers to export the approved ones
- What takes longer than 300 ms to load says so, instead of an empty screen. When a removed video comes back, the app makes its sound right away, so the project opens without that wait
- With more than 10 clips the list can show only the new, the approved, or the exported ones. For the keyboard the list is one stop: the arrow keys go through it, and S selects the open clip
- One hint at a time, so a first clip does not start with a pile of notes. First that apps cover the captions of this clip, then once that the app removes pauses by itself, and then what the user wanted to add to a video of someone else. That last one leads to the section for the voice, and goes away once the clip has the user's voice.

### 8.2 Caption styles

The four basic styles from the base code are the starting point. The user can duplicate and adjust them: font, size, colours, outline, background box, capitals, position, words per line and animation. Styles can be exported and imported as `.trendknip-style`, a JSON file.

The user's own styles are JSON files in the folder `styles` of the data folder. When saving and importing, the backend checks every field: only known fields with valid values, and at most 64 kB. If something is wrong, the app adds nothing and shows a list of what is wrong. An import never replaces an existing style. Clips with a deleted style get the default style.

The preview in the app and the export must match. A test therefore compares images from both.

**Out of the way of the apps.** Apps put their own buttons and texts over an upright video. In 9:16 the basic styles therefore keep out of the areas in 8.5:

- The whole block, all lines and the outline included, stands 1% above the 35% at the bottom. It leaves 20% free on both sides, so it is clear of the buttons on the right and stays in the middle. More captions get a second line because of that.
- If that covers a face, the captions go above the face when there is room below the area at the top. One place for the whole clip, chosen by where the faces are for most of it. The chin may be touched by 10% of the height of the face. This uses what automatic framing already found, so it does not work with another frame, or with a video that is upright itself. If the clip shows a title, the title gets that place and the captions stay below.
- When automatic framing shows the whole picture small, for most of the clip, that picture counts as a face: the captions go above it. Below it is where the apps put their own texts.
- A height that the user chooses always counts.
- The user's own styles keep their place and width. The style editor and the editor say so when a caption is in a covered area, and the editor can move it with one click.
- Clips and exports from before version 0.1.1 keep their place, with the same hint.
- The preview can show the covered areas, on request.

A strongest word in a colour of its own was tried and left out: next to the spoken word, which already changes colour, it made it harder to see which word is spoken.

### 8.3 Export

| Setting | Default |
|---|---|
| Format | 1080 × 1920, H.264, AAC, mp4 |
| Loudness | −14 LUFS |
| Encoding | Hardware if a real test encoding succeeds, otherwise `libx264` |
| Extra | Optional `.srt` |
| File name | Adjustable pattern, safe for macOS and Windows |
| Folder | `TrendKnip` in the folder for videos, or your own choice, with the button "Show in Finder" or "Show in Explorer" |

1:1 and 16:9 are also possible.

**The folder.** The app asks the system where the folder for videos is, because people move it to OneDrive or another drive. On a Mac it is `~/Movies`. Without such a folder, clips go to `exports` in the data folder. That was the only default before version 0.1.2, and it is hidden on both systems. Existing users keep it, and get the offer once to put new clips with their videos. Clips that are already there do not move. Settings, the export options, and **Publish** show the full path. A trial with a data folder of its own never writes to the folders of the user.

**An export that fails** says that the video and the edits are safe. It does not blame the file: other clips from it may have worked.

**Encoding without a hardware encoder.** Measured with parts of 8 seconds of real videos, with libx264 from FFmpeg 9.1. The table shows the averages of four videos:

| Preset | Processor time | SSIM | Megabits per second |
|---|---|---|---|
| `veryfast`, CRF 18, until version 0.1.1 | 100% | 0.9900 | 7.1 |
| `superfast`, CRF 19, from version 0.1.2 | 58% | 0.9904 | 9.3 |
| `superfast`, CRF 20 | 56% | 0.9893 | 8.0 |

A whole export, with captions, a moving frame, and sound, takes 30 to 38% less processor time. In enlarged pictures there is no visible difference `[inference]`. The files are 30 to 70% larger. That costs time when uploading, but the platforms encode them again. Scaling only the part of the picture that is needed saves another 5% at most, and was left out because it makes the moving frame harder to keep smooth. Hardware encoders keep their settings: they were not measured.

**Several clips at once.** The user can select several clips in the ranked list, with the mouse or the keyboard, and approve or reject them together. That is one step to undo. "Export all approved clips" exports the approved clips of a project one after another:

- Clips whose last export still matches are skipped. Pauses, logo, and title count too.
- All clips get the settings and the logo of the moment the user clicked, also when those change while the exports wait.
- The app checks beforehand whether all of them fit on the disk, with their length after the pauses are removed.
- There is one overall progress and one button to cancel everything. An export that a post waits for as well goes on for that post.
- If one clip fails, the rest goes on. At the end the app says how many succeeded, which ones failed, and offers the folder.

### 8.4 Removing pauses

A clip plays tighter without its long silences. By default new clips lose the long ones. The user chooses it per clip, and in the settings for new clips. Existing clips do not change. The editor explains it once. Settings from before version 0.1.1 that say "leave them" also get the new default, because the app wrote that down without anyone choosing it. "Remove all" and "remove long" stay.

| Choice | Removes `[inference]` |
|---|---|
| Leave them | Nothing |
| Remove long | Silences of 1 second or longer |
| Remove all | Silences of 0.5 seconds or longer |

- **What counts as a pause:** a place between two words of the clip where nothing else is heard. The app compares the sound there with the recording itself, so it works the same for loud and soft recordings. A pause meets all of these conditions `[inference]`:
  - at least 20 dB below the speech;
  - at its softest at most 10 dB above the background noise of the recording, such as hiss or a fan;
  - no more than breathing in, or a creak, goes above that by 12 dB: one sound, or one per second in a long pause, and together at most 40% of the time. It is at least 24 dB below the speech, or shorter than 0.15 seconds. A click shorter than 0.1 seconds may be louder;
  - no tones, except the hum of the mains (50 or 60 Hz and multiples);
  - a silence shorter than 1 second runs from word to word, with at most 0.4 seconds to each. A rest between two bursts of laughter is not a pause;
  - at most 2 minutes between the two words.
- **Where a word ends:** speech recognition sometimes counts the silence after a sentence as a part of its last word, up to more than a second. When the last 0.3 seconds or more of a word are at least 20 dB below the speech, the pause begins where the sound stops. A word without any sound keeps its times.
- **When in doubt, it stays:** laughter and music that can be heard above the background noise stay. Two limits remain. A sound that is about as soft as the background noise can disappear with the pause. And in a recording with loud hum, above roughly 25 dB below the speech, pauses can stay.
- **Measured on 11 real recordings** (2 hours and 20 minutes, Dutch and English, from halls and studios): the first rules, which asked for one steady stretch, took hardly anything out of a recording in a room. These rules take out more than twice as much. A sound classifier (YAMNet) heard no laughter, applause, or music in any of the cuts, and with music under the speech nothing goes. Most of what stays holds a sound, such as somebody in the audience.
- **Older projects keep their pauses.** A clip that somebody already watched or exported does not get shorter by an update. Choosing highlights again in the same video uses the new rules.
- **When it is measured:** the first time a clip needs it, from the sound that the analysis keeps. So it works for older projects without a new transcription. The result is saved, and stays in use after the clean-up of 7.2 and after an update: a finished clip never changes because the sound is gone. Without the sound and without a saved result the app removes nothing.
- **What stays of a pause:** 0.18 seconds after the last word and 0.12 seconds before the next, like a normal breath.
- **Exceptions:** the user sees how many seconds disappear, can listen to every pause, and can keep a single one.
- **Range:** the start and end of the clip stay where they are. Trimming keeps working on words.
- **Picture:** jumps at the join. The frame is at once where it belongs, without a pan.
- **Sound:** both sides overlap for 20 milliseconds, so there is no click. The loudness is measured after the pauses are gone.
- **Captions and `.srt`:** follow the shorter clip. Captions may run on across a removed pause.
- **Preview:** skips the same pauses while playing. A short hitch at the jump is normal there; the exported clip has none.
- **Accuracy:** picture and sound differ at most 40 milliseconds from their place, at every join. Nothing adds up over a clip.

**Filler words.** Off by default, per clip. The app offers to cut out:

- "um", "uh", "eh", "ehm" and the like, in Dutch and English;
- the first of a word said twice when someone starts again, such as "I, I" or "en, en", also with an "um" in between. Only for a short list of words that nobody doubles on purpose. "Ja ja", "that that", and "als je je" stay.

It only offers a word when the sound drops at least 20 dB below the speech for 0.06 seconds or longer on both sides, at most 0.15 seconds from where the transcript puts it `[inference]`. The cut is always inside that drop. The silence around the word goes too, except for the same breath as at a pause. The word also disappears from the captions and the `.srt`. The first and last word of a clip never go. The user sees every word, can listen to it, and can keep a single one.

**What it cannot do:** Whisper often leaves "um" out of the text, most with the small models. Such a word is not found and stays audible. In a recording with much noise nothing is offered. The app says so and does not promise more.

One mapping from the time of the source to the time of the clip is used for everything. It exists once in the backend and once in the interface, and both are tested with the same examples.

### 8.5 Your own look: logo and title

**Logo**

- One logo for all clips, chosen in Settings: a PNG, preferably with transparency. Other kinds, such as SVG, are refused.
- The app keeps its own copy. It checks the file first: at most 10 MB and 25 million pixels, read before anything is unpacked. Only the picture itself is kept, no texts or profiles in the file. The logo only leaves the computer inside an exported clip.
- Adjustable: size, corner, opacity, and distance to the edge. Whether clips have the logo is on by default, and can be switched per clip.

**Title**

- Off by default. Per clip: never, during the first 4 seconds of the clip as it is exported, or during the whole clip.
- It shows the title of the clip or an own text, in the font and colours of the caption style, without movement.
- A long title gets up to three lines, then smaller letters, and is then cut with an ellipsis.

**Where they stand**

- In 9:16 the logo stays out of the areas where apps put their own buttons and texts: 15% at the top, 35% at the bottom, 18% on the right, and 6% on the left. Google gives 288, 672, 192, and 48 pixels of 1080 × 1920 for vertical video ads on YouTube [40]. The 6% on the left comes from guides for Reels, which mention 14%, 35%, and 6%, and guides for TikTok mention less. No official page was found for either `[unverified]`. Using one set for all apps is a choice `[inference]`.
- The title starts below the area at the top. It can be wider than the logo area, because the buttons on the right stand lower `[inference]`.
- In 1:1 and 16:9 the whole picture is free.
- Neither ever covers a caption of the clip. They move above or below the captions, and a logo gets smaller or is left out if there is no room.

The preview in the app and the export follow one set of rules, described in `docs/API.md`. Tests compare pictures of both in all three shapes. A change to the logo or the title makes an earlier export outdated. Theme and style files do not contain them.

### 8.6 The start, the title, and a part of your own

The app never promises that a clip does well. It shows what a viewer notices first, and offers a way to improve it.

**The first 3 seconds**

- The editor shows the words that are heard in the first 3 seconds, and one plain sentence when something is weak: a run-up, silence, a start in the middle of a story, or a slow start.
- "Start at the next strong sentence" moves the start to the sentence the backend suggests. It says how the clip then begins, and it can be undone.
- When the clip stops before the sentence that makes the point, the app says so and offers to end after it.
- The first and the last 3 seconds of the finished clip can be played on their own.
- With an introduction in the user's own voice, a viewer hears that first. The block then shows those words and how long it takes, and says that the app does not judge it. A weak start of the video is no longer called the start of the clip, and "weak start" does not count for the rating. The better sentence is still offered, for what comes after the introduction.
- When a comment of the user lies over the sentence with the point, the app says that a viewer can hardly hear it.

**Rating**

| Rating | When `[inference]` |
|---|---|
| Weak start | Something about the start is weak, whatever the score |
| Strong | Score 75 or higher |
| Good | Score 65 or higher |
| Fair | A lower score |
| Your own choice | The user chose the part. There is no score. |

**Title**

- The user chooses one of the suggestions, or types a title.
- The app shows the length and warns about a title that seems cut off, gives away the ending, or has more than 60 characters. A title gives away the ending when it holds telling words that are said only in the sentence with the point. This is a comparison of words, so it can be wrong `[inference]`.

**Text at the start**

The suggested text for the screen can be shown during the first 4 seconds with one click, with the title of 8.5. It is off by default, also for new clips: in test pictures a text that repeats the speech stood above captions with the same words and looked like a mistake. The app says so when most of its words are said in those seconds. With an introduction the 4 seconds start with the introduction. The captions then stay below, so the text has its own place.

**A part of your own**

- The user marks a start and an end in the whole transcript, which can be searched, and gets a clip that works like any other. This is for when the choice of the app is wrong.
- The first mark takes the rest of the sentence along, so there is something to listen to at once.
- The app says so when the part is longer than 3 minutes, because YouTube then does not count it as a Short.

**Nothing found**

When the search finds no part, the app says that no strong moment was found and offers three ways on: choose a part yourself, try another method, or change the length of clips. After choosing a part the project counts as finished. When the user set a shortest length above 8 seconds, the app says that shorter moments were left out, and offers one click to set it to 8 and choose again.

### 8.7 Your own voice

Since 1 October 2026 YouTube gives less distribution to channels that mainly upload videos of others again without significant changes. Own commentary counts as a contribution; templates and technical edits do not [44]. The app therefore lets the user speak in a clip, and promises no result.

| Kind | Where | Sound of the clip |
|---|---|---|
| Introduction, at most one | Before the clip. The first picture of the clip stands still meanwhile, so the clip gets longer | Starts after it |
| Comment, up to twenty | Over the clip, from a moment of the video | 18 dB softer while it lasts, going down and up in 0.25 seconds `[inference]` |

- **Recording:** the user reads a text of their own from the screen. It starts with the opening the analysis suggested, if there is one. For a comment, the clip plays along without sound. Listening, recording again, moving, and removing are possible afterwards, and all of them can be undone.
- **An audio file** always works too, also without a microphone or without permission.
- **What is kept:** the app makes its own copy, brings it to −14 LUFS, and cuts the silence off both ends. At most 2 minutes per recording. A recording in which nothing can be heard is refused.
- **Captions:** the same speech recognition as for the video writes down what is said, on this computer. Words can be corrected. During a comment only the comment has captions, and a caption never holds words of both. If the recognition fails, the voice stays, without captions, and the user can try again.
- **Places:** a comment is tied to its moment of the video, so removed pauses and trimming move it along. It starts earlier when the clip would end before the comment does. Comments follow each other when they would overlap. A comment whose moment is no longer in the clip is not heard, and comes back when it is.
- **One length for everything:** captions, `.srt`, the title of the first 4 seconds, the logo, the check of the disk, and the length on the screen all count the introduction. The loudness is measured over the whole.
- **The preview** follows the same rules, tested with the same examples. It plays the clip as loud as the video is, where the export first brings it to the chosen loudness. So the voice can be louder or softer next to the clip than in the export.
- **Earlier exports** stay up to date, until something of the voice in the clip changes.

**Microphone**

- The page records, with `getUserMedia` and `MediaRecorder` of the webview. This needs no extra library, and the systems guard it: `tauri://localhost` (macOS) and `http://tauri.localhost` (Windows) count as safe pages [45]. The shell gives the page the microphone and refuses the camera, the screen, and the location. The YouTube player does not get the microphone.
- macOS asks the user once, with the reason in Dutch or English. That needs `NSMicrophoneUsageDescription`, and with the hardened runtime also the entitlement `com.apple.security.device.audio-input`. Only the app itself gets that one, not Python and the other programs in it. Without a Developer ID macOS can ask again after every update, because it does not recognise the app `[inference]`.
- Windows does not ask. There the user can block all desktop apps in the privacy settings. The app then says where.
- The microphone is on from **Record** until **Stop and keep** or **Cancel**. Meanwhile there is a frame with a warning colour, a text, the time, and a level meter. Choosing another clip, folding the section, or leaving the screen turns it off and forgets the sound.
- One sentence at the button says to record only yourself or someone who agreed, and that the recording stays on this computer.

**Storage:** in the work folder of the project, so recordings go away together with the project. One that no clip uses is removed at the next start, once it is a day old. Until then undo can bring it back.

### 8.8 Videos from a prompt

The user types what they want, such as "5 short videos based on Roblox stories, all different". The app writes the stories, reads them out, puts pictures behind them, and makes a normal project of it with one clip per video. Everything in this document about clips then counts for them: editing, captions, title, export, publishing, and results. The app promises no views.

**Understanding the prompt.** The prompt decides everything it mentions. How many, how long, which language, and which tone is read by rules in Dutch and English, so it also works without an AI and is the same every time. The rest of the sentence is the subject. What the prompt does not mention gets a default: **one** video, about 35 seconds, in the language of the prompt. A number in the subject is not a number of videos: "5 tips for sleeping" is one video. "Come up with a story yourself" is not a question that is still open, but a story that the user does give is followed, and a text after "use this story:" is used word for word. A word such as "viral" is about the style, and never comes back in a video. `backend/tests/data/prompts.json` holds the examples that this is measured with. The app shows what it understood, and the user can change all of it: 1 to 10 videos, 15 to 90 seconds, the language, the voice, the style, and the pictures. What the prompt does not say gets the form that is known to hold viewers (`docs/MOMENTS.md`): it opens on the strange thing, has one subject, builds up, and stops at the point.

**The stories.** Written by the AI the user chose for highlights; it gets the prompt and never anything else of the user. One question per video. That question names a kind of story that the app picks, another one each time, and the main character, place, and ending of the videos that are there already. The app checks every answer: whole sentences, long enough for the wanted length, an opening sentence that is short, no lesson or call at the end, suitable for children, and not like the others in its characters, its place, or its words. Otherwise it asks again, at most twice, and says what was wrong. The user can also type or paste the stories.

A model on the computer of the user is often too small to write a whole answer well, and it cannot think of a plot. So the app has plots of its own (`backend/trendknip/prompts/plots_en_v1.txt` and `plots_nl_v1.txt`), written for it: a promise in the first line, a want, an obstacle, a clue that is planted early, a turn, and a last line that answers the first. Every video gets another one, which fits the subject, the tone, and the length, and was not used in the last twenty prompts. The app also picks the names. **Without an AI** the app tells the plot itself, in Dutch or English: names and details are filled in, and lines that the story can do without are left out until it fits the length. That needs a prompt that a plot is an answer to: "a Roblox video, come up with a story", "a funny story", or a subject that is in a plot, such as a lighthouse. For any other subject the app says that it needs an AI, or a story of the user. A small model on the user's computer is not asked when the app can tell the story; the plot is better than what it makes of it. Otherwise a small model retells the plot in the world of the prompt, one field per part, and the schema says how long each part is at least. When the user says what happens, that is the plot. Rules then check that the clue comes back, that the story plays in the world of the prompt, that no thing appears without a use, and the punctuation and the language. These rules can be wrong, so after three attempts the app tells the plot itself, or takes the last story that only these rules refused. A larger model gets one plot as an example of how a good story is built, and makes its own. What is drawn follows from the sentences, and a second short question describes the pictures only when stock videos were chosen.

Tips, facts, and history can be wrong when an AI writes them. The app then says that the user has to check them before posting.

**Ads, invitations, and announcements.** When the prompt asks for one, or names something of the user, such as "my new company called X", the app reads the facts out of it by rules: the name, what it does, for whom, the offer, the place, the time, a website or telephone number, and proof such as "since 1998". What is missing it asks for in one line; without a name, or without what it does, it makes nothing. The app writes the text itself, in Dutch and English, in one of eight shapes: a problem that people recognise, what that costs them, the turn with the name, what they get, the offer, and what to do now with the name once more. The problems are about the viewer, for sixteen trades (`create/ads.py`). Nothing about the company is made up: no prices, numbers, customers, or results. The name is said at least twice. In a drawn ad it stands on a title card at the start and on signs, and in a realistic one as clean text over the picture where it is said first, and at the end with where to go. An ad is about 25 seconds unless the prompt says otherwise. A larger or cloud model writes its own; the same rules then check the name, every fact, the call to act, empty phrases, and claims that the user did not make, and after three times, or when the answer cannot be read, the app's own text is used. Pictures show no logo and no look of a known app.

**The voice.** Made on this computer, or by the user (8.7). No text goes to a company for it. A voice is a replaceable part (`create/voices/`): allowed for commercial use, offered for this by its maker, Dutch or English. No cloning, and no voices of famous people. There are 32 natural voices for English and 16 for Dutch, in three sets that the app downloads: Kitten (98 MB), Supertonic (401 MB), and Pokka (492 MB). The voices of Windows and macOS sound like a machine and come last. Why these three, and what their licences ask, is in `docs/DECISIONS.md`.

*Downloading.* The app gets all three sets by itself from its first start on, 990 MB together: the owner wants the voices to be in the program without a question or a button. They are not in the installer, because every update would then be that much larger. Each has a fixed version, is checked, and stays when the app is updated.
- **Order:** a set that a video waits for, then the one of a voice that the user chose, then Kitten, Supertonic, and Pokka. One at a time. Speech and face models go first.
- **Quietly:** one line in the menu with a percentage, and nothing to click away. It goes on where it was after the app closed, so closing the app and an app update do not wait for it. Without internet it tries again by itself, after 15 seconds and then less and less often, up to every 5 minutes. For a video that waits that is every 30 seconds.
- **Space:** a set is skipped when less than 3 GB would stay free, and the screen says how much to free up. A set that a video needs may use more, up to what the app always leaves free.
- **A video that is made meanwhile** waits for its voice and shows how far that is. A voice whose set is still coming plays its sample.
- **In the settings:** the size in use, delete for each set, and a switch "Get all voices automatically", on by default. A set that the user deleted stays away until they ask for it again. With the switch off, the app asks for each set as it comes, with the size next to the button.

*The rules of Supertonic.* Its licence passes rules on to everybody who uses the model. Getting the files needs no click. The app shows the rules next to the button before the first use of such a voice, and that click accepts them. Until then no story is read with it, also not in the background. They can always be read in the settings. A video with such a voice says in its description that a computer made the voice.

*Choosing.* The user does not have to. The app takes the voice that fits the tone of the prompt, by rule: friendly and clear for an ad, low and calm for something scary. When the videos of a prompt are different stories, they get different voices. One line in the plan says which voice it is and can change it. Once the video is there, the card and the editor show all voices of that language: the one in use and the recommended one first and marked, then favourites, women, men, other accents, and those of the system. What the user chooses becomes a favourite; the recommendation stays visible.

*Listening.* A voice whose set is there reads the story of the user. Of another set a short sample is heard that comes with the app.

*Reading ahead.* When a video is finished, the other voices read the same story in the background, sentence by sentence: the recommended set first, then the other sets that are there and whose rules were accepted. It waits while the app does anything else or the computer runs on its battery, ends when the app closes, and goes on later. A voice that the user plays goes first. This sound is kept next to the video, without loss and compressed, 400 MB for all videos together. Above that the oldest videos lose it, except the voice they have. It goes with the video, counts in the used space, and stays away when less than 3 GB of the disk is free.

*Numbers, addresses, and names.* The app writes out what a voice cannot read, such as "030-1234567", "www.loods12.nl", "7 am", and "20%". The captions keep what was written. The times of the words come from the voice where it gives them, and otherwise from the speech recognition.

*What was said is kept* by voice and sentence, so a sentence that did not change is not made again. When a voice fails, the app says so and does not take another one halfway.

*Another voice afterwards.* For one video, or for all of a prompt. Every voice reads exactly the same text. The story is not written, checked, or changed, no AI is asked, and no other picture is looked for or drawn. Only the speech, the captions, and the lengths of the pictures change: a piece of the video is cut shorter, or goes on with the same clip or its last picture. So a voice that is ready takes seconds. The title, style, logo, corrected words, comments, and trim stay too. Undo goes back to the voice before, which was kept. After a changed sentence only that sentence is read again, for the voice in use first.

**Realistic or drawn.** The prompt decides, by the same kind of rules. A game, a cartoon, or an animation is drawn. An ad, an explanation, tips, and facts are about real things, so they are realistic: real people and real things. A made-up story that says nothing about it goes by the settings. The screen shows the style, and one click changes it for this video; that choice wins over everything else. A realistic video never becomes a drawn one in silence. Without a source of real pictures the app stops before it makes anything, and offers in the same place: a free key of Pexels or Pixabay, the user's own footage, or to draw it anyway. When nothing is found for a scene, the app searches in other words, then takes something from the search of a scene close by, and then shows the words on a plain card in the colours of the video.

**The pictures.** Per scene the text says what is to be seen, and a source of pictures delivers it. For drawing, the writer chooses from fixed lists: the place, who is there, what they do, with which things, the time of day, and the view. So the picture shows what is said: the first picture belongs to the first sentence, the place stays the same unless the story moves, and a view without anybody comes at most once and never first. Free words go along for sources that understand them. The sources are replaceable parts too: drawn by the app, the user's own footage, and free stock videos. Drawn by the app always works, without a key and without internet, and is only for videos that may be drawn. Footage of the user is only read, never copied, moved, or changed; when it is gone later, the finished video stays.

*Drawn by the app.* A scene is put together from the words above: a place, at most two things, people, and what they do. The colours follow the mood or the look the user chose, and the people are the same in the whole video. Rules in Dutch and English read the same from the text when no AI filled it in, and check it otherwise: what is said wins, a thing that is gone is not drawn, a lamp that goes out goes out, and the faces follow the words. What the app has no drawing of shows as a surprised face. The important things stay above the captions. Drawing happens in processes of their own with a low priority, on at most four cores, and one core stays free. The library for it is [Skia](https://skia.org).

*Your own footage.* The files stay where they are. Every scene gets another part, without its sound; parts that were in no video yet go first.

*Free stock videos.* Pexels and Pixabay, each with the user's own free key. At most five words about the picture go there. Answers are kept for a day and files for 30 days without use, at most 3 GB. Of what is found, the app takes what the address of the page says the same words about, upright and by daylight when it can, and no clip twice in one creation. Ads have a concrete wish for every scene, for sixteen trades (`create/ad_scenes.py`), so this works without an AI. A mild warm tone brings clips of different makers closer together. The app says once that the people in the clips do not know the company, so a video may not look as if they recommend it. The maker and the link go into the description. The app only fetches from the servers of these websites, follows no redirect, and checks every file like one of the user. The terms are in `docs/DECISIONS.md`.

A story about a brand gets no logos, characters, or music of that brand.

**Putting it together.** 1080 × 1920, 30 pictures per second. A scene lasts as long as its sentence, plus a short breath. The finished video is at most 15% shorter or longer than was asked, measured on the voice; the app speaks a little faster or slower for that, and otherwise has the story written again. Still pictures move slowly. The only text in the picture is the name in a realistic ad and a card without a picture, both changeable per scene; captions stay adjustable in the editor. The text is known, so the captions never contain a word that was heard wrong; only its times are measured. The voice is at −14 LUFS.

**The project.** All videos of one prompt are one project. Its file grows: every finished video is added at the end, also when it is made again. What was already there keeps its place, so the changes the user made to other clips stay right. The clip then points at the new part. Trimming stays within the part of the clip. The project's basis is "made with TrendKnip": nobody has to claim a right, and it says that the app made it.

**Several at once and stopping.** Each video goes through story, voice, pictures, and video, and says which of those it is at. One that fails does not stop the others. Everything can be cancelled, per creation. What is finished stays. After closing the app, the work goes on where it was.

**Changing.** Texts, picture wishes, and chosen pictures can be changed per scene, and a story can be written again. Only what depends on it is made again.

**Honest and safe**

- What is made up is not presented as true: no "true story" in the text, title, or description.
- Nothing sexual, no violence that is shown, no real private persons, nothing dangerous to copy. The app checks this with rules, and the question to the AI says it. Neither is perfect, so the user reads the story before posting; the screen says that once.
- YouTube wants a mark at realistic pictures or sound that were made or changed. It names animation, what is clearly unreal, a script by an AI, and a clone of the own voice as cases without a mark [46]. It does not name a computer voice that is nobody's. So the app answers yes for a video with a picture that an AI made, because that can look real, and no for one with only drawn pictures or real footage. The user can change the answer. Its rules for earning money leave out videos that are mass-produced or nearly the same [47]. The app explains both in plain words with a link, and prepares the choice at posting.

### 8.9 Inspiration, looks, and characters

Under the prompt the user can give examples: links, videos, pictures, and texts. The app makes a **look** of them: colours, light, kinds of places, camera, pace, place of the captions, and tone. If an AI that can see finds people in the example, it also proposes figures with clothes in the same colours. The user sees all of it as a card and can change every part, save it under **My looks**, and use it again.

- **It is a look, not a copy.** A look has only words from fixed lists, colours, numbers, and one sentence. No picture, sound, name, logo, or text of the example gets into a video.
- **Characters** are figures the user puts together: skin, hair or something on the head, face, clothes, backpack, and colours. Saved under **My characters**, one keeps its appearance in every video. The shapes are fixed and generic, so a known character cannot be copied.

**Without an AI**, everything happens on the computer. The app measures up to 24 moments of a video, or the picture itself: the colours that a person would name, with their place (sky, horizon, ground, light, and what stands out), brightness, contrast, detail, the time between cuts, and where captions stand. Black bars, title cards, the empty page around a screenshot, and buttons or watermarks that stand still are left out. A text gives places, weather, light, mood, and tone, by lists of Dutch and English words.

**With an AI that can see**, it gets one small picture with four moments next to each other, and a fixed question whose answer has to come from the same lists. It decides on places, light, weather, mood, tone, camera, and figures; the colours and the pace stay measured. The sentence it writes is kept without quotes and words with a capital. For Ollama the app asks the model first whether it can see. Sending pictures needs its own agreement, apart from the one for text (13.3). If there is no usable answer, the measured look is used.

**Links**

| Link | What the app does |
|---|---|
| A video that the user has in the app, with a choice of rights | Measures the file |
| Another YouTube video | Reads and sends nothing. It keeps the address, shows the official player, and asks for a screenshot or an own recording. The rules of YouTube forbid more, see [the decisions](docs/DECISIONS.md) |
| Another website | One request for the page and one for the picture that the page offers for previews (Open Graph), only over `https`, without cookies or scripts, through the guarded connections of 7.2 |

**Attachments**: mp4, mov, mkv, webm, m4v, png, jpg, webp, bmp, gif, txt, md, and srt. A file is opened where it is, never as a playlist, up to 50 million pixels and 200 kB of text. What stays is at most four pictures of 320 pixels, made anew, and the words and colours. An example goes with the last creation that uses it, or after a day when none does.

---

## 9. Publishing through Postiz

Checked on 30 December 2026 in the documentation [25] and in the source code of Postiz, commit `ac644b1` [10]. Nothing has been tested with a real Postiz account.

### 9.1 Connection

Postiz is open source, and the app works with a server of the user or of somebody they know. The service that Postiz itself offers is left out, because that is a subscription. Without Postiz the user posts by hand (9.4). The user fills in the address and pastes an API key. The app tests the connection and shows the channels.

| | Value |
|---|---|
| Base address | `https://<server>/api/public/v1` [25]. With a separate address for the backend: `https://<backend>/public/v1` [10]. The Postiz node for n8n asks for the part up to and including `/api` [26]. The app finds the right address itself. |
| Encryption | `https` is mandatory. Only on the user's own computer and in the home network is `http` allowed, and then never through a proxy: it could read the key. IP addresses in a different notation, such as `127.1`, are refused. An address without a scheme gets `https`. The user has to type `http://` for a server at home. |
| Logging in | Key in the header `Authorization`, without "Bearer" [25] |
| Limit | Only on `POST /posts`: 90 per hour [25]. The supplied `docker-compose.yaml` sets `API_LIMIT` to 30 [10]. The app therefore follows the headers `X-RateLimit-Remaining`, `X-RateLimit-Reset` and `Retry-After`, and does not calculate with a fixed number. |
| Uploading | Only mp4, up to 1 GB per video [10] |

**Calls used**

| Call | Purpose |
|---|---|
| `GET /is-connected` | Test the connection. Returns `{"connected": true}`. An unknown key returns 401 with an explanation in `msg`. |
| `GET /integrations` | Fetch channels, with among other things `id`, `name`, `identifier`, `picture`, `disabled` and `refreshNeeded` |
| `POST /upload` | Upload a clip as `multipart/form-data`, field `file`. Returns `id` and `path`. |
| `POST /posts` | Create a post with type `draft`, `schedule` or `now`. Returns `[{"postId", "integration"}]`. |
| `GET /posts` | Update the status and find posts again. `startDate` and `endDate` are mandatory. Returns per post `id`, `content`, `publishDate`, `state` (`DRAFT`, `QUEUE`, `PUBLISHED`, `ERROR`), `error`, `releaseURL`, `settings` and `integration`, and with `includeAttachments=true` also `attachments`. Posts of a deleted channel are missing. |
| `DELETE /posts/{id}` | Delete a post. A post that is already gone returns 404 or 500 [25]. |

### 9.2 Example of a post

```json
{
  "type": "schedule",
  "date": "2027-01-15T17:00:00.000Z",
  "shortLink": false,
  "tags": [],
  "posts": [
    {
      "integration": { "id": "CHANNEL_ID" },
      "value": [
        { "content": "<p>Text with the clip</p>", "image": [{ "id": "MEDIA_ID", "path": "MEDIA_PATH" }] }
      ],
      "settings": { "__type": "youtube", "title": "Title of at most 100 characters", "type": "public" }
    }
  ]
}
```

- **`content` is HTML.** Every line becomes its own `<p>`, with `&`, `<` and `>` as code. Without `<p>`, Postiz posts an `&` as `&amp;` [10].
- **A date in the past** is posted by Postiz immediately [10]. The app therefore refuses it.
- **A draft too** must have valid settings [10].

**Limits and mandatory settings per channel** [10] (`settings.__type` is the `identifier` of the channel):

| Channel | Text | Mandatory fields |
|---|---|---|
| `youtube` | 5,000 | `title` (1 to 100 characters), `type`: `public`, `private` or `unlisted`. YouTube refuses `<` and `>` in title and description [36]. |
| `instagram`, `instagram-standalone` | 2,200 | `post_type`: `post` or `story` |
| `tiktok` | 2,000 | `privacy_level`: `PUBLIC_TO_EVERYONE`, `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR` or `SELF_ONLY`. `duet`, `stitch`, `comment`, `brand_content_toggle` and `brand_organic_toggle`: `true` or `false`. `autoAddMusic`: `yes` or `no`, only works with photos. `content_posting_method`: `DIRECT_POST` or `UPLOAD`. |
| `tiktok-business` | 2,200 | Same as `tiktok` |
| `facebook` | 63,206 | None |
| `linkedin`, `linkedin-page` | 3,000 | None |

Postiz counts the text in UTF-16 units: most emoji therefore count as two. In the YouTube title an emoji counts as one.

The app shows other channels as "not supported" `[inference]`. Each has its own rules for video. A guess would only go wrong at the moment of posting.

### 9.3 Limitations per platform

- **TikTok:** as long as your own TikTok app has not passed the review, posts are only visible privately. At most 5 users per 24 hours can then post, with accounts that are set to private [3]. Anyone who hosts Postiz themselves has to deal with this. The app shows this explanation.
- **TikTok with `UPLOAD`:** the video arrives in the inbox of the TikTok app, without text and settings. The user finishes it there within 24 hours [10].
- **YouTube:** for self-hosted Postiz you need your own Google project with OAuth [27].
- **Own server:** Instagram fetches the video through the address in `path` [10]. A server that can only be reached at home therefore does not work there `[inference]`.

### 9.4 Flow

1. The user chooses one or more approved clips.
2. The app suggests a title, text and hashtags, adjustable per channel. They come from the texts of the clip (title, description, at most 3 hashtags). The user can also take one of the other suggested titles. Where a platform has no title, the title opens the text. A clip without hashtags gets none, and the app never adds `#Shorts`: YouTube decides by shape (square or vertical) and length (at most 3 minutes) what a Short is [41][42], and its documentation does not ask for the hashtag.
3. The user chooses **Draft** (default), **Schedule** or **Post now**. "Post now" needs an extra confirmation.
4. The app checks character limits, rights and credit before uploading. The credit that was stored with the rights choice must be in the text literally. The app stores it without `<` and `>`, because YouTube refuses those. An Instagram story and TikTok with `UPLOAD` do not show the text and are therefore not possible in that case. Scheduling is possible up to a year ahead.
5. If one channel fails, the others stay in place. Trying again does not create duplicate posts.
6. Deleting also removes a draft or scheduled post from Postiz. If the post is already online, the app deletes nothing and reports that. "Remove from this list only" does not contact Postiz.
7. A draft, a scheduled post and a failed post can be edited, with the text, settings and date as they were. The public API of Postiz has no documented call to change a post. The app therefore deletes the old post and creates a new one, see 9.5. The clip and the channel stay the same.
8. A draft is finished in Postiz. The app links to the calendar of Postiz (`/launches` [10]), because there is no address for the editor of one post. If the user schedules the draft there, the app takes over the moment.
9. After "Post now" the app only says that Postiz accepted the post. For 5 minutes it asks Postiz every 10 seconds whether the post is online.
10. With several clips the user can choose the order and spread them: one per day, one every two days, or on chosen weekdays, at the same local time. All dates are in view before anything is sent, and each can be changed. Every clip then has its own `scheduled_at`. Optionally the app adds "Part 1 of 3" to the title, or to the first line where there is no title. With more than 30 posts at once the app warns about the hourly limit of 9.1. What Postiz refuses stays in the list, to be sent with **Try again**.
11. For a clip on YouTube the app explains how to link to the full video with "Related video" in YouTube Studio [43]. The API of Postiz has no field for it `[inference]`.

**Posting without Postiz.** Without Postiz this comes first under **Publish**, and connecting Postiz is optional. With Postiz it is a view of its own, **Post yourself**.

- For every approved clip: show the file, copy the title, and copy the text with the credit and the hashtags. A choice of platform (YouTube, TikTok, Instagram, Facebook, LinkedIn) sets the shape and the limits, as in 9.2. The user can change the texts. The app remembers them per clip and platform, and can go back to its suggestion. If the required credit is gone from the text, the app says so.
- Copying puts text on the clipboard only after a click. The app never reads the clipboard. If the window lacks the modern way to copy, the app uses the older one, and if that fails too it says so.
- **I have posted it** stores the platform and the day. The app sends nothing. The clip then appears in the calendar, and a clip on YouTube also with its date in 9.7. The app takes the newest export of that moment as the file that was posted. Saying it again for the same file and platform corrects the day.
- If a clip looks or sounds different now than in a post that is planned or online, the app says so at the clip and in the calendar.

### 9.5 Never posting twice

Postiz has no protection against duplicate posts: calling `POST /posts` twice gives two posts [10]. The app takes care of that itself.

- Every publication is in the database before the first call. Every step (uploading, creating the post) is stored before the next one starts. Trying again continues at the step that failed.
- Right before `POST /posts` the app records that the post is being created. If the connection then breaks, or the app stops, the outcome is unknown (`unknown_outcome`).
- With an unknown outcome the app first looks for the post in Postiz, through `GET /posts`:
  1. by `trendknip_id`, a marker of our own in `settings`. Postiz keeps unknown settings and returns them [10].
  2. if that is missing, for example after a change in Postiz: by channel and the ID of the uploaded video.
  3. if an older server returns neither: by channel, text and time.
- Only when the post is certainly missing does the app create it again. Within 2 minutes after the interrupted call, "not found" does not count as certain, because the server may still be busy `[inference]`. If the channel is no longer in the account, there is no certainty either.
- The app searches from 2 days before creation to more than a year ahead, because the user can move a post in Postiz.
- If doubt remains, the app says so and the user decides. That also applies if the platform did not confirm the posting: Postiz then gives an error without an explanation, or the text that the channel must be reconnected. Postiz also uses that text when the platform had already accepted the post [10].
- Every risk is its own question. Someone who accepts that a post may appear twice has not yet accepted that it now goes online immediately.
- If the same clip is already prepared in another way for the same channel, the failed publication cannot be tried again.
- Editing first checks the new version. Then the app looks up the old post and deletes it. Only when it is certainly gone does the app create the new one. A post that is online, that goes online within 2 minutes, or that was sent with "Post now" cannot be edited any more.
- Trying again checks the clip, the rights and the channel once more. It only sends the video the user chose: if that is gone, or if the clip has been changed since, the app refuses.
- After a restart nothing continues by itself. "Post now" from more than 10 minutes ago asks for a new confirmation.

### 9.6 A slow or odd server

A call takes at most 30 seconds in total, or 60 when creating a post. Uploading may take longer, depending on the size. An answer larger than 16 MB is cut off. Calls to Postiz have their own threads, so that the rest of the app keeps working `[inference]`.

### 9.7 Learning from results

Under **Publish**, **Results**, the user fills in what YouTube Studio shows per clip: views, engaged views, the percentage that viewed instead of swiping away, and the average percentage viewed. The list has clips that are online on YouTube through Postiz, and exported clips that the user may have uploaded themselves. The figures stay on this computer and go away with the project.

**Why by hand:** the percentages are not in the public data of the YouTube Data API. They need the YouTube Analytics API and a login with Google `[inference]`. The public views and likes could be fetched with the user's key, but API data may not be used "to create new or derived data or metrics" (III.E.4.h) and must be refreshed or deleted within 30 days [6]. Comparing them with a score of our own is what that rule forbids `[inference]`. So nothing is fetched.

**Comparison:** per channel, and only between the user's own clips, on seven traits: opening with a question, an opening without a warning of the app, text on screen, the user's own voice, pauses cut out, length, and the score of the app.

**What people saw:** the traits are stored with every export, because a clip can change after publishing. The figures of a post belong to the export that was sent. For a clip uploaded by hand the app takes the export of the day the user says they posted it, or else the latest one before the figures were first filled in. An export of an older version has no traits. If the clip did not change since, the app takes them from the clip. Otherwise only the score is certain, and the rest does not count.

A clip does not count for a trait that says nothing about it:

- a clip that the user marked has no score;
- with an introduction the clip opens with the user, whom the app does not judge;
- "pauses cut out" is about what happened, not about the setting. A clip without any pause does not count, and a clip in which nothing was cut counts as one that kept its pauses.

**Against wrong conclusions:**

- Fewer than 20 clips with the figure, or fewer than 6 in one of the two groups: "too little to say".
- The app compares at 20, 30, 40 ... clips and uses the clips that got figures first. In between nothing changes when a clip is added, because looking again and again finds a difference by chance sooner or later.
- The groups are compared by rank (Mann-Whitney U test), so one clip that did very well does not decide. The app calls a difference clear at p <= 0.001. This is strict because seven traits at many moments are many chances.
- Simulated with traits that make no difference: 2% of the channels ever see a clear difference by 100 clips, and 4 to 5% by 200 clips `[inference]`. The price is that the app misses small differences, and it says so. Figures that the user changes later were not simulated.
- If one group is older in at least 75% of all pairs, the app says that something else may have changed in the meantime. That happens for example when a new version cuts pauses by itself.
- The app always says that this does not show a cause. It never predicts how a clip will do.

---

## 10. Interface and themes

### 10.1 Principles

- Language: Dutch and English, all texts in translation files
- The video is the centre of attention. The controls around it stay calm.
- One main action per screen. Buttons say what happens: "Find highlights", not "Start".
- Empty screens tell what the next step is.
- Everything can be operated with the keyboard. Contrast is at least 4.5:1 for text.
- The system setting "Reduce motion" is followed.

### 10.2 Screens

| Screen | Content |
|---|---|
| First start | Language, privacy and terms, YouTube key, your channel (own channel and what it is about), AI method, download model. Every step can be skipped, except the agreement. |
| Discover | Feed, filters, managing topics, status of the synchronisation |
| Video detail | Player, data, rights choice, source, "Find highlights" |
| Create | Videos from a prompt: one field, how the app understood it, inspiration, and the videos while they are made. One video gets the screen to itself (8.8). On a second tab, footage from the user's own graphics card: style, description, and the videos that are being made (7.6) |
| Projects | All videos with progress and results |
| Edit | Ranked list, player, transcript, style |
| Publish | Clips, texts per channel, calendar |
| Settings | App: appearance, storage, updates, about. Finding videos: trends, importing. Making clips: choosing highlights, videos from a prompt, graphics card, transcription, clips, captions, logo, exporting. Publishing: Postiz. |

```
Discover
┌──────────┬───────────────────────────────────────────────────────────────┐
│ TrendKnip│  Discover                        Updated 14:05  [Update now]  │
│          │  [All] [Popular] [AI] [Business] [+ Topic]                    │
│ Discover │  Netherlands ▾   Last 7 days ▾   Licence ▾                    │
│ Projects │ ┌───────────────┐ ┌───────────────┐ ┌───────────────┐         │
│ Publish  │ │   thumbnail   │ │   thumbnail   │ │   thumbnail   │         │
│          │ │         18:42 │ │       1:04:10 │ │         32:07 │         │
│          │ ├───────────────┤ ├───────────────┤ ├───────────────┤         │
│          │ │ Title         │ │ Title         │ │ Title         │         │
│ Settings │ │ Channel, views│ │ Channel, views│ │ Channel, views│         │
└──────────┴─┴───────────────┴─┴───────────────┴─┴───────────────┴─────────┘

Edit
┌──────────┬───────────────────┬──────────────────┬────────────────────────┐
│          │ 10 clips          │   ┌──────────┐   │ Transcript             │
│          │ 91  Title   0:42  │   │          │   │ words, clickable       │
│          │ 86  Title   0:31  │   │   9:16   │   │                        │
│          │ 78  Title   0:58  │   │  player  │   │ Captions               │
│          │ 74  Title   0:25  │   │          │   │ style, colour, position│
│          │                   │   └──────────┘   │                        │
│          │                   │  ├──[====]────┤  │ [Approve][Export]      │
└──────────┴───────────────────┴──────────────────┴────────────────────────┘
```

### 10.3 Theme system

A theme is a JSON file with tokens. The interface uses only these tokens, never separate colour codes. Themes switch immediately, without a restart.

```json
{
  "id": "montage",
  "name": "Montage",
  "mode": "dark",
  "colors": {
    "bg": "#1B2430", "surface": "#253142", "text": "#F2F5F8", "muted": "#A9B7C6",
    "accent": "#FFC94A", "onAccent": "#1B2430", "good": "#6FD3A0", "bad": "#FF8E84"
  },
  "shape": { "radius": 6 },
  "type": { "scale": 1.0 },
  "density": "comfortable"
}
```

| Bundled theme | bg | surface | text | muted | accent | onAccent | good | bad |
|---|---|---|---|---|---|---|---|---|
| Montage (dark) | `#1B2430` | `#253142` | `#F2F5F8` | `#A9B7C6` | `#FFC94A` | `#1B2430` | `#6FD3A0` | `#FF8E84` |
| Daylight (light) | `#F3F6F9` | `#FFFFFF` | `#17212C` | `#526171` | `#1F5FBF` | `#FFFFFF` | `#1B7547` | `#B3322A` |
| High contrast | `#000000` | `#000000` | `#FFFFFF` | `#E0E0E0` | `#FFE600` | `#000000` | `#5CFFA1` | `#FF9C94` |

All text and status colours above have been calculated and reach at least 4.5:1 on `bg` and `surface`.

**The user can**

- follow the system theme, or choose a fixed light or dark theme
- duplicate a theme and adjust colours, corners, font size and density, with an immediate preview
- get a warning and a suggested colour if the contrast is too low
- export, import and restore themes

An imported theme may only contain known tokens with valid values. Custom CSS is not allowed.

**Limits for contrast**

- Below 4.5:1 the editor shows a warning with the measured value and a suggested colour. Saving is allowed.
- If the normal text on `bg` or `surface` does not reach 2.5:1, the theme cannot be chosen and cannot be saved in the editor. Otherwise the user can no longer read the way back `[inference]`.

---

## 11. Updates

There are three kinds of updates, together on one screen.

| Kind | How | Rolling back |
|---|---|---|
| **App** | Tauri updater, with `latest.json` and signed files on GitHub Releases | Install the previous installer again. This only works if the newer version did not change the database, see below. |
| **yt-dlp** (if the module is on) | New version in its own folder, test first, only then switch over | Button "Previous version" |
| **Speech models** | Download and delete, with size and hash check | Choose another model |

**Settings:** look for updates automatically (on by default), download updates in advance (off by default), and channel Stable or Beta. The app never installs an update during a running task.

- The app looks for a new version of itself at every start and then once a day. For yt-dlp that happens at most once a day, and only if the module is on.
- As soon as there is a newer version, and only then, a bar at the top of every screen has a button on the right: "Download update 0.1.2". The bar takes its own space, so it covers nothing.
- That button opens a pop-up and starts the download. The pop-up shows the current and the new version, the progress, and what is new. Closing it does not stop the download, "Cancel download" does. The button in the bar shows the progress and opens the pop-up again.
- After downloading and checking the signature, both say "Install update". The app then closes, installs, and opens again. With "Later" the button stays.
- If something is running, the pop-up says what. The user can choose to install as soon as that is finished. Without that choice nothing happens by itself.
- Errors are explained in the pop-up, with "Try again". An update that is ready is not downloaded again.
- The menu always shows the version of the app. It leads to the update screen, where the user can look for updates. The first start of a new version says once that the app was updated, and what is new.
- An update of the app is only installed when the user chooses it. With "Download updates in advance", yt-dlp is updated by itself as soon as nothing is running.
- Running tasks are an analysis, an export, writing down a recording, sending a post, a model download and an update of yt-dlp. There can be several at once. If the app cannot determine whether something is running, it does not install.
- After "Previous version" the abandoned version of yt-dlp does not come back by itself.

**Requirements**

- Every app update has a valid Tauri signature. The private key is only in GitHub Secrets, with a backup in a safe place. Without that key, existing installations can no longer get updates `[inference]`.
- A release build stops before it begins if the key is missing or the private and public key do not belong together. The first version could otherwise never update itself.
- The updater fetches the files without logging in, over https, from the releases of this public repo. The app reads `latest.json` in the release `stable` or `beta`, depending on the channel. That file points to the files of a version, in the release `v<version>`.
- A release starts as a draft. Once the owner publishes it, a workflow checks the files and signatures and puts `latest.json` in the channels. A normal release goes to `stable` and `beta`, a pre-release only to `beta`. A channel never goes back to a lower version.
- Before the first release, a test on a real Mac and Windows computer shows that the installed app refuses a damaged update, installs the right one, starts the new version, and keeps the data. The test uses its own key, and an address and remote control that may not be in any other build. The build checks that.
- Before a database change the app makes a backup. It contains no data from YouTube, because a backup stays longer than 30 days. "Delete all YouTube data" also cleans up existing backups.
- An older version cannot read a database that a newer version has changed. It then does not start, says that the newer version has to be installed again, and shows where the backup from before the change is. It does not put the backup back by itself, because newer work would be lost.
- For yt-dlp the design follows the pattern of `zhouxiaoka/autoclip`: folders per version, a trial import in a separate process and then one change of the reference [4].

---

## 12. Data model, API and settings

### 12.1 New tables

The base code already has `sources`, `jobs`, `transcripts`, `clips`, `clip_edits` and `exports`. Add these with a new migration. Never change existing migrations.

```sql
CREATE TABLE feed_sources (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('popular','topic','channel')),
  label TEXT NOT NULL,                -- empty for the default source, the interface provides the name
  params_json TEXT NOT NULL,          -- region, category, search term, channel, own
  enabled INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  last_attempt_at TEXT,               -- determines when it is the source's turn again
  last_synced_at TEXT,                -- last time it succeeded
  last_error TEXT
);

CREATE TABLE feed_videos (
  video_id TEXT PRIMARY KEY,          -- YouTube ID
  title TEXT NOT NULL,
  channel_id TEXT NOT NULL, channel_title TEXT NOT NULL,
  category_id TEXT,
  thumbnail_url TEXT NOT NULL, published_at TEXT NOT NULL,
  duration_s INTEGER NOT NULL, view_count INTEGER,
  license TEXT NOT NULL,              -- 'youtube' or 'creativeCommon'
  live_state TEXT NOT NULL,           -- 'none', 'live' or 'upcoming'
  language TEXT,
  first_seen_at TEXT NOT NULL,
  refreshed_at TEXT NOT NULL          -- refresh or delete within 30 days
);

CREATE TABLE feed_items (             -- YouTube's answer per synchronisation
  feed_source_id TEXT NOT NULL REFERENCES feed_sources(id) ON DELETE CASCADE,
  synced_at TEXT NOT NULL,            -- earlier lists stay for 2 days, so that nothing jumps
  video_id TEXT NOT NULL REFERENCES feed_videos(video_id) ON DELETE CASCADE,
  position INTEGER NOT NULL,
  PRIMARY KEY (feed_source_id, synced_at, video_id)
);

CREATE TABLE feed_marks (             -- choice of the user, stays
  video_id TEXT PRIMARY KEY,
  state TEXT NOT NULL CHECK (state IN ('seen','saved','hidden')),
  updated_at TEXT NOT NULL
);

CREATE TABLE feed_hidden_channels (   -- choice of the user, stays
  channel_id TEXT PRIMARY KEY,
  channel_title TEXT,                 -- empty if the name is older than 30 days
  refreshed_at TEXT NOT NULL,
  hidden_at TEXT NOT NULL
);

CREATE TABLE source_rights (
  source_id TEXT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
  basis TEXT NOT NULL CHECK (basis IN ('own','permission','creative_commons')),
  note TEXT, attribution TEXT,
  confirmed_at TEXT NOT NULL
);
ALTER TABLE source_rights ADD COLUMN contribution TEXT;  -- JSON list: 'voice', 'intro', 'own_material'. NULL: did not say, see 3.2
ALTER TABLE sources ADD COLUMN file_changed_at TEXT NOT NULL DEFAULT '';  -- file chosen, fetched or deleted
ALTER TABLE sources ADD COLUMN large_confirmed INTEGER NOT NULL DEFAULT 0;  -- confirmation from 7.2

CREATE TABLE links (                     -- pasted links that were looked up, see 7.2; never in a backup
  id TEXT PRIMARY KEY,
  url TEXT NOT NULL UNIQUE,
  video_id TEXT,                         -- YouTube ID, or NULL for another website
  title TEXT, channel TEXT,              -- title NULL: the feed knows this video
  duration_s REAL, estimated_bytes INTEGER,
  license TEXT,                          -- 'CC BY' and the like, only when it allows clips
  checked_at TEXT NOT NULL
);

ALTER TABLE clip_edits ADD COLUMN pauses TEXT NOT NULL DEFAULT 'keep';          -- 'keep', 'long' or 'all', see 8.4
ALTER TABLE clip_edits ADD COLUMN kept_pauses_json TEXT NOT NULL DEFAULT '[]';  -- exceptions, by the word after the pause
ALTER TABLE clips ADD COLUMN clear_captions INTEGER NOT NULL DEFAULT 0;         -- captions keep out of the covered areas, see 8.2
ALTER TABLE clip_edits ADD COLUMN cut_fillers INTEGER NOT NULL DEFAULT 0;       -- filler words are cut out, see 8.4
ALTER TABLE clip_edits ADD COLUMN kept_fillers_json TEXT NOT NULL DEFAULT '[]'; -- exceptions, by the first word of each
ALTER TABLE exports ADD COLUMN traits_json TEXT NOT NULL DEFAULT '{}';         -- what the clip was like, see 9.7; '{}' is not known

CREATE TABLE quota_usage (
  day_pacific TEXT NOT NULL,
  bucket TEXT NOT NULL CHECK (bucket IN ('search','general')),
  used INTEGER NOT NULL DEFAULT 0,
  manual INTEGER NOT NULL DEFAULT 0,  -- part of used that the user asked for
  PRIMARY KEY (day_pacific, bucket)
);

CREATE TABLE clip_results (              -- typed in by the user, see 9.7
  clip_id TEXT NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
  channel_id TEXT NOT NULL,           -- channel in Postiz, empty for a clip uploaded by hand
  views INTEGER, engaged_views INTEGER, viewed_percent REAL, average_percent REAL,
  traits_json TEXT NOT NULL,          -- what the published export was like, as far as known; copied from exports
  updated_at TEXT NOT NULL,
  PRIMARY KEY (clip_id, channel_id)
);

CREATE TABLE post_texts (                -- only what the user changed for posting without Postiz, see 9.4
  clip_id TEXT NOT NULL REFERENCES clips(id) ON DELETE CASCADE,
  platform TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
  PRIMARY KEY (clip_id, platform)
);

CREATE TABLE publications (              -- no references: stays when clip and export are gone
  id TEXT PRIMARY KEY,                -- also the marker by which the app recognises the post in Postiz
  batch_id TEXT NOT NULL,             -- publications from one request share the upload
  clip_id TEXT NOT NULL, clip_title TEXT NOT NULL,
  export_id TEXT NOT NULL,
  integration_id TEXT NOT NULL, channel_name TEXT NOT NULL, provider TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('draft','schedule','now')),
  content TEXT NOT NULL, title TEXT NOT NULL, settings_json TEXT NOT NULL,
  own_contribution TEXT NOT NULL,     -- answer to "What do you add yourself?"
  scheduled_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending','uploaded','draft','scheduled','published','failed')),
  media_id TEXT, media_path TEXT,
  create_started_at TEXT,             -- set before creating the post, see 9.5
  remote_post_id TEXT, remote_url TEXT,
  error_code TEXT, error TEXT, retry_at TEXT, failed_at TEXT,
  created_at TEXT NOT NULL
);
```

```sql
-- clip_edits, see 8.5
ALTER TABLE clip_edits ADD COLUMN logo INTEGER;                  -- NULL follows the settings
ALTER TABLE clip_edits ADD COLUMN title_card_json TEXT NOT NULL  -- {"show": "never"|"start"|"always", "text"}
  DEFAULT '{"show": "never", "text": null}';
```

```sql
-- clips, see 7.4. Empty for clips of older versions.
ALTER TABLE clips ADD COLUMN titles_json TEXT NOT NULL DEFAULT '[]';     -- at most 3 suggestions
ALTER TABLE clips ADD COLUMN opening_text TEXT NOT NULL DEFAULT '';
ALTER TABLE clips ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE clips ADD COLUMN hashtags_json TEXT NOT NULL DEFAULT '[]';   -- without #
ALTER TABLE clips ADD COLUMN payoff_word INTEGER;                        -- last word of the point
```

The logo is a file in the folder `logo` of the data folder.

```sql
-- clip_edits, see 8.7
ALTER TABLE clip_edits ADD COLUMN voice_json TEXT NOT NULL  -- {"parts": [{"recording", "place": "before"|"over",
  DEFAULT '{"parts": [], "script": null}';                  --   "duration_s", "at_s", "word_edits"}], "script"}
```

A recording is a sound file with a JSON file of its words, in the folder `voice` of the analysis in the work folder.

```sql
CREATE TABLE video_styles (              -- styles of the user, see 7.6. The fixed ones are in the code
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  idea TEXT NOT NULL,                 -- what the user typed
  look TEXT NOT NULL,                 -- what the model is told. Empty: the AI still has to answer
  written_by TEXT NOT NULL CHECK (written_by IN ('ai','user','failed')),
  created_at TEXT NOT NULL
);

CREATE TABLE generations (               -- what ComfyUI makes, see 7.6
  id TEXT PRIMARY KEY,                -- also the id of the source that is made of it
  kind TEXT NOT NULL CHECK (kind IN ('video','pictures')),  -- pictures: the examples of a style
  style_id TEXT NOT NULL,             -- of a fixed style or one of the user
  look TEXT NOT NULL,                 -- the text of the style when it was asked for
  prompt TEXT NOT NULL,
  ratio TEXT NOT NULL, seconds INTEGER NOT NULL, quality TEXT NOT NULL,
  seed INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('queued','running','done','failed','cancelled')),
  server TEXT,                        -- where it was sent
  remote_id TEXT,                     -- ID of the job in ComfyUI, stored before sending
  error_code TEXT,
  source_id TEXT REFERENCES sources(id) ON DELETE CASCADE,  -- filled in when it is done
  created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT
);
```

The example pictures that ComfyUI made are in the folder `video_styles` of the data folder, without the texts that ComfyUI writes in its files.

The user's themes and caption styles are JSON files in the data folder, so that they are easy to share.

```sql
-- Videos from a prompt, see 8.8
CREATE TABLE creations (
  id TEXT PRIMARY KEY,
  prompt TEXT NOT NULL,
  plan_json TEXT NOT NULL,            -- what the app understood, with the changes of the user
  options_json TEXT NOT NULL,         -- voice, pictures, background sound
  status TEXT NOT NULL CHECK (status IN ('working','asks','done','cancelled')),
  cost_json TEXT,                     -- not used any more, like the status 'asks'
  allowed_json TEXT NOT NULL DEFAULT '{}',  -- not used any more
  job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,   -- the project, from the first finished video on
  created_at TEXT NOT NULL
);
CREATE TABLE creation_videos (
  id TEXT PRIMARY KEY,
  creation_id TEXT NOT NULL REFERENCES creations(id) ON DELETE CASCADE,
  position INTEGER NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('waiting','working','needs_voice','done','failed','cancelled')),
  step TEXT NOT NULL DEFAULT '',      -- '', 'download', 'story', 'voice', 'pictures' or 'video'
  step_done INTEGER NOT NULL DEFAULT 0, step_of INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  outdated INTEGER NOT NULL DEFAULT 0,  -- changed since it was made
  story_json TEXT,                    -- texts, scenes with their pictures and times
  wish TEXT NOT NULL DEFAULT '',      -- what the next story has to do differently
  clip_id TEXT REFERENCES clips(id) ON DELETE SET NULL
);

CREATE TABLE looks (id TEXT PRIMARY KEY, look_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE characters (id TEXT PRIMARY KEY, character_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE inspirations (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,             -- link | video | picture | text
  name TEXT NOT NULL, url TEXT,
  status TEXT NOT NULL,           -- reading | ready | failed
  error_code TEXT, limited INTEGER NOT NULL, seen_by_ai INTEGER NOT NULL,
  finding_json TEXT,              -- only words, colours, and numbers
  created_at TEXT NOT NULL
);
```

`source_rights.basis` also takes `made`. Sound and pictures of a creation are files in the folder `creations` of the data folder, and the small pictures of examples in `inspiration`.

### 12.2 Internal API

All routes are under `/api` and require the session token.

| Route | Purpose |
|---|---|
| `GET /discover/feed` | Feed with filters and pagination |
| `POST /discover/sync` | Update now |
| `GET, POST, PATCH, DELETE /discover/sources` | Manage topics and channels |
| `PUT /discover/videos/{id}/mark` | Save, hide or mark as seen |
| `GET /discover/quota` | Usage and remaining quota |
| `POST /links/check`, `POST /links/{id}/source` | Look up a pasted link, and make a source of it with the rights choice |
| `POST /sources/upload` | Import a file |
| `PUT /sources/{id}/rights` | Store the rights choice |
| `POST /jobs`, `GET /jobs/{id}/events` | Start an analysis and follow its progress (SSE) |
| `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` | Cancel and resume |
| `GET, PATCH /clips/{id}` | Read and edit a clip |
| `POST /clips/{id}/export` | Export |
| `GET /publish/channels`, `POST /publish`, `GET /publish/calendar` | Postiz, in full in [docs/API.md](docs/API.md) |
| `GET, POST /generate`, `POST /generate/test` | Create a video from a text, and test the connection with ComfyUI |
| `GET, POST /generate/styles`, `PATCH, DELETE /generate/styles/{id}` | Styles for a video |
| `GET, PUT /settings`, `PUT, DELETE /settings/secrets/{name}` | Settings, keys are write-only |
| `GET /updates`, `POST /updates/ytdlp` | Update yt-dlp. The shell updates the app itself |

`POST /jobs` returns the error `409 rights_required` if the rights choice is missing. The check is therefore in the backend too, not only in the button.

### 12.3 Keys

`youtube_api_key`, `postiz_api_key`, `pexels_api_key`, and `pixabay_api_key` are in Keychain (macOS) or Credential Manager (Windows). The interface only shows whether a key has been set. If storing or removing it there fails, the app reports that. It never silently stores the key as readable text.

A key belongs to the server it was entered for: scheme, host and port. The app never sends it to another server. When the address changes, the app says which server the stored key belongs to and asks for a new one. A new key replaces the stored one. A key from an older version belongs to the address in the settings, or else to the service itself.

Keys of services that the app used before (`anthropic`, `openai`, `gemini`, `elevenlabs_api_key`, and a key for the service of Postiz itself) are never used or deleted in silence. The settings list them while they are there, with a button to remove them. The uninstaller for Windows removes those too.

---

## 13. Security, privacy and quality

### 13.1 Local server

A website in the user's browser can try to reach the local server. Therefore:

- the server only listens on `127.0.0.1`, on a random free port
- Tauri creates a new secret token at every start, mandatory for every call
- the server checks `Host` and `Origin`, and only allows CORS for the app itself
- videos in the player get a temporary, signed link, because a video player cannot send its own headers
- the server validates file paths, so that nobody can read outside the data folder

### 13.2 Other measures

- Tauri only gets the permissions that are needed. The interface may not start arbitrary commands.
- The window only loads the interface of the app and the YouTube player in it. Nothing in the player can replace the app.
- FFmpeg is called with a list of arguments, never through a shell.
- Titles, descriptions and transcripts are always shown as text, never as HTML.
- The backend refuses addresses with a name or password, IP addresses in another notation, and `http` outside the user's own network.
- Log files contain no keys, transcripts, titles, paths or texts of unknown errors.
- Dependencies are pinned in lockfiles. CI checks for known vulnerabilities and leaked keys.

### 13.3 Privacy

- No telemetry, also not from bundled libraries. ONNX Runtime reports its use to Microsoft unless `ORT_DISABLE_TELEMETRY` is set. The app sets it before every start. A test checks that transcribing and framing make no connection at all.
- The description of a video to create goes to the ComfyUI server in the user's own network, and nowhere else. The screen names that server. ComfyUI keeps its own copy of the description and the video.
- "Create error report" saves a file that the user can view and send themselves.
- Before the first use of an AI on another computer the app states that transcript text goes there, and names the server. Consent counts for that server only: another address asks again, also in the user's own network. Only a server on the computer itself needs no notice. Above every button that starts an analysis it says which method is used, and whether text leaves the computer.
- Pictures of an example (8.9) go to an AI on another computer only after a consent of their own, which names the server and says that pictures go there.
- "Delete all YouTube data" also removes channel names from projects. Deleted data also leaves the write-ahead log and the backups. A backup that cannot be cleaned is deleted.
- "Delete all YouTube data" deletes the feed, the cache, saved and hidden videos and followed channels. The user's own topics and projects stay. After that, the feed only fills again at the next synchronisation.
- Recordings of the user's own voice stay on the computer, see 8.7. They only leave it as part of an exported clip.
- For videos of recognisable people the app reminds the user that consent may be needed.

### 13.4 Quality goals `[inference]`

| Goal | Value |
|---|---|
| Window visible | Within 3 seconds |
| Backend ready | Within 10 seconds, with a visible loading status |
| Feed from the cache | Within 1 second |
| Installer | At most 500 MB, without speech models |
| Deviation between picture and sound | At most 80 milliseconds |
| Recovery after a crash | Task continues at the last completed step |

### 13.5 Tests

| Kind | Covers |
|---|---|
| Unit | Quota, 30-day rule, filters, clip boundaries, captions, theme validation |
| API | All routes, also without a token, without a rights choice and with a wrong `Origin`. Import with simulated answers: succeeded, refused and cancelled. |
| Contract | YouTube and Postiz with simulated answers. No real posts in CI. |
| Picture | Real export of a video we generated ourselves, check of format, captions and sound |
| Interface | Playwright: first start, feed, analysis, editing, switching theme |
| Installation | macOS and Windows: install, start, make a sample clip, update, uninstall |

---

## 14. Build plan

One cloud session works out all phases one after another. Every phase is its own pull request, or a few small ones. The order tackles the greatest technical risks first: an installable app on two systems, and only then features.

| Phase | Result | Done when |
|---|---|---|
| **0. Foundation** | Folder layout, lint, tests, CI, licence files | CI is green. Code that was taken over has a statement of origin. |
| **1. Installable app** | Tauri starts Python, shows one screen and has an updater | Installing, starting, closing and updating works on macOS and Windows. No processes or old files stay behind. |
| **2. Clips from your own files** | Import, transcription, highlights, frame, captions, export | A test video produces playable 9:16 clips with readable captions, on both systems. Resuming after closing works. |
| **3. Discover** | Feed, topics, channels, synchronisation, detail page | The feed updates itself within the quota. Old records disappear after 30 days. |
| **4. From trend to clip** | Rights choice, import module from 7.2 and fallback to your own file | One click after the rights choice produces highlights. Analysis without a rights choice is impossible, also through the API. If YouTube refuses, **Choose file** works without starting over. |
| **5. Publish** | Postiz connection, texts per channel, calendar | A draft appears in a test account. Trying again gives no duplicate posts. |
| **6. Customise** | Theme editor, caption styles, languages, update screen | A theme can be made, exported and imported. Contrast is guarded. |
| **7. Release 1.0** | Manual, privacy policy, signing according to B3 | All tests from 13.5 have passed on real computers. |

### 14.1 Starting in a Claude cloud session

**Environment**

- The session runs on Ubuntu 24.04 (x86-64) with about 4 processor cores, 16 GB of memory and 30 GB of disk space [19]. Python, Node and Rust are present.
- Set network access to **Limited** with **Allow package managers** on. That covers npm, PyPI, crates.io and GitHub [19].
- Under **Allowed domains** add: `huggingface.co` and `*.huggingface.co` for speech models, and `ffmpeg.martin-riedl.de` if you want to test the download script. These are not in the default list. Model files may go through extra domains `[unverified]`.
- An installation script that takes longer than about five minutes is not cached [19]. So install heavy components separately.
- You build and test installers through GitHub Actions, not in the session.

**First instruction to paste**

> Read CLAUDE.md, README.md and SPECIFICATION.md completely. Then work out the whole program according to the build plan in chapter 14, phase by phase, with a separate branch and pull request per phase. Follow the working method in CLAUDE.md. Start with phase 0.

The working agreements for the session are in [CLAUDE.md](CLAUDE.md). A cloud session reads that file from the repo [19].

---

## 15. Decisions

### 15.1 Taken

| No. | Decision | Date | Consideration |
|---|---|---|---|
| **B1** | A trending video gets into the app through import with yt-dlp, after a rights choice per video. Choosing your own file always remains possible. | 30 December 2026 | The easiest to use. Known and accepted: this conflicts with the terms from 3.1, also with Creative Commons, and can cost API access `[inference]`. Reconsider this before a public release. |
| **B2** | The repo is public. Until then it was private. | 31 December 2026 | Building installers is free, and apps can fetch updates from the releases of this repo. It cannot really be undone: others may have a copy. |
| **B9** | The app can create a video from a text, with ComfyUI on a computer in the user's own network. | 2 January 2027 | Free per video, and nothing goes to a service. Expected to be slow on the card of the owner, an AMD Radeon RX 6950 XT, and not measured yet. It fits B6: nothing has to be paid. |
| **B8** | 48 natural voices that run on the computer, offered when the video is finished. All of them read the same story, and the app sets the one that fits. The app gets them by itself at the first start, without a question. | 1 January 2027 | The owner heard them, wants all of them, and wants them in the program by default. Cost: 990 MB of traffic and disk for every user, who can switch it off. |
| **B7** | Google is out as well, for text and for voices. | 1 January 2027 | The owner does not like the voices. It also settles the question whether the terms of Google allow its free tier in an app for users in Europe, see `docs/DECISIONS.md`. Given up: an AI for who has no Ollama. YouTube's own free key for Discover is another service, and stays. |
| **B6** | Only what is free. Services that cost money are not in the app, and no screen speaks of prices or plans. | 1 January 2027 | The owner wants to pay nothing. Given up: Claude, OpenAI, and services like it, voices of ElevenLabs, voices from a description, and pictures and video made by an AI. |
| **B4** | Postiz only on an own server. | 1 January 2027 | Follows from B6: the service of Postiz is a subscription. The user needs their own apps at TikTok and Google then. Posting by hand always works. |
| **B5** | The name is TrendKnip. | 30 December 2026 | Searching by name gave no GitHub repos. Domains and trademarks have not been checked. |

### 15.2 Open

| No. | Decision | Options | Advice `[inference]` | Needed before |
|---|---|---|---|---|
| **B3** | Signing | None, only Apple, or both | None for your own use. Apple as soon as others install the app. | Phase 7 |

---

## 16. Risks

| Risk | Likelihood | Consequence | Measure |
|---|---|---|---|
| Downloading conflicts with YouTube's rules | High | API access lost, claims | Rights choice in the backend, module off by default, reconsider before a public release |
| A pasted link breaks the terms of another website | Medium | Claims, blocked address | Rights choice, module off by default, one sentence about the terms, no workarounds |
| A pasted link reaches a device in the user's own network | Low | Data leaks, devices misused | Check of every connection in the process with yt-dlp, tested with redirects |
| YouTube refuses downloads | High | Import does not work | Choose your own file, update yt-dlp separately |
| Reposted clips get little reach | High | Little result for the user | Encourage the user's own contribution, own channel as a source |
| Trending contains mainly music, films and games | Certain | Feed less relevant | Topics and channels |
| Packaging Python causes problems | Medium | Delay | Phase 1 first, follow a proven approach |
| Old files stay behind after an update | Medium | App does not start | Clean up in the installer, update test |
| Transcription on the Mac is slow | Medium | Long wait | Small model by default, the graphics chip as an option |
| Framing follows the wrong person | Medium | Unusable clip | Manual frame, fixed test set |
| APIs of YouTube, Postiz or TikTok change | Medium | Part stops working | Separate modules, contract tests, updates |
| WebView2 on Windows blocks requests to 127.0.0.1 [39] | Medium `[inference]` | App does not get past the start screen, also in installed copies, because WebView2 updates itself | Test with the check turned on (test plan, E3), follow the announcements, grant the permission in the shell once Tauri offers it by name |
| The model does not run, or runs too slowly, on the user's graphics card | Medium | Creating a video does not work | First try it in ComfyUI itself, draft quality, a clear message when memory runs out |
| ComfyUI changes its API or its nodes | Medium | Creating a video stops working | Separate module, test of the connection, the nodes of its own template |
| Base code is no longer maintained | Medium | Maintaining it ourselves | Code is in our own repo, small enough |

---

## 17. Sources

Consulted on 30 December 2026, unless stated otherwise. A few pages came from an earlier saved copy. Check rules and prices again before a release.

1. YouTube Data API, changes: [revision history](https://developers.google.com/youtube/v3/revision_history)
2. Source code and documentation of [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip), commit `5d0eac3`
3. TikTok: [Content Sharing Guidelines](https://developers.tiktok.com/docs/en/content-sharing-guidelines) and [Direct Post](https://developers.tiktok.com/doc/content-posting-api-get-started)
4. Source code and documentation of [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip), commit `3cb261f`, in particular `desktop-build.yml`, `docs/CODE_SIGNING.md`, `installer-hooks.nsh` and `ytdlp_runtime.py`
5. [YouTube Terms of Service](https://www.youtube.com/static?template=terms), copy of 15 October 2026
6. [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies), in particular III.A, III.D.1, III.E.1, III.E.4, III.E.6 and III.F.2
7. PPC Land: [Re-uploaded Shorts lose reach](https://ppc.land/re-uploaded-shorts-lose-reach-as-youtube-favours-original-clips/)
8. YouTube Help: [policies for monetised channels](https://support.google.com/youtube/answer/1311392)
9. TechCrunch: [Meta and unoriginal content](https://techcrunch.com/2025/07/14/following-youtube-meta-announces-crackdown-on-unoriginal-facebook-content)
10. [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app), licence and source code, commit `ac644b1`
11. [yt-dlp README](https://github.com/yt-dlp/yt-dlp)
12. PyPI: [onnxruntime](https://pypi.org/project/onnxruntime/) and [numpy](https://pypi.org/project/numpy/)
13. Tauri: [Windows Installer](https://v2.tauri.app/distribute/windows-installer/)
14. BleepingComputer: [Windows 10 ESU until October 2027](https://www.bleepingcomputer.com/news/microsoft/microsoft-quietly-extends-free-windows-10-esu-support-to-october-2027/amp/)
15. Tauri issue [#15134](https://github.com/tauri-apps/tauri/issues/15134)
16. Apple: [runtime protection in macOS Sequoia](https://developer.apple.com/news/?id=saqachfa) and [Gatekeeper](https://support.apple.com/en-kz/guide/platform-support/review-gatekeeper-security-technology-runtime-supbb8762b42/26/web/28)
17. Flavio Copes: [avoiding Open Anyway](https://flaviocopes.com/macos-open-anyway/)
18. Microsoft Learn: [Code signing options](https://learn.microsoft.com/windows/apps/package-and-deploy/code-signing-options)
19. Claude Code: [cloud sessions](https://code.claude.com/docs/en/claude-code-on-the-web) and [cloud environments](https://code.claude.com/docs/en/cloud-environments.md)
20. GitHub: [billing for Actions](https://docs.github.com/billing/managing-billing-for-your-products/managing-billing-for-github-actions)
21. YouTube Data API: [quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)
22. YouTube Data API: [videos.list](https://developers.google.com/youtube/v3/docs/videos/list)
23. yt-dlp wiki: [EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS)
24. Codersera: [faster-whisper and whisper.cpp compared](https://codersera.com/blog/faster-whisper-vs-whisper-cpp-speech-to-text-2026/)
25. Postiz: [Public API](https://docs.postiz.com/public-api), [OpenAPI](https://docs.postiz.com/public-api/openapi.json) and [known issues](https://docs.postiz.com/general/troubleshooting/known-issues)
26. [gitroomhq/postiz-n8n](https://github.com/gitroomhq/postiz-n8n)
27. Postiz: [setting up YouTube](https://docs.postiz.com/providers/youtube)
28. YouTube Data API: [search.list](https://developers.google.com/youtube/v3/docs/search/list)
29. YouTube Data API: [channels.list](https://developers.google.com/youtube/v3/docs/channels/list) and [playlistItems.list](https://developers.google.com/youtube/v3/docs/playlistItems/list)
30. YouTube Data API: [videoCategories.list](https://developers.google.com/youtube/v3/docs/videoCategories/list)
31. YouTube Data API: [machine-readable description](https://www.googleapis.com/discovery/v1/apis/youtube/v3/rest), revision 20261222. The page of `search.list` does not mention the maximum, this description does.
32. Google Cloud: [using API keys](https://docs.cloud.google.com/docs/authentication/api-keys-use)
33. YouTube Data API: [error messages](https://developers.google.com/youtube/v3/docs/errors)
34. YouTube: [Required Minimum Functionality](https://developers.google.com/youtube/terms/required-minimum-functionality) and [IFrame API, error 153](https://developers.google.com/youtube/iframe_api_reference)
35. YouTube Help: [embedding videos](https://support.google.com/youtube/answer/171780)
36. YouTube Data API: [videos](https://developers.google.com/youtube/v3/docs/videos), `snippet.title` and `snippet.description`
37. Microsoft Learn: [SmartScreen reputation](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)
38. Microsoft Support: [Smart App Control, frequently asked questions](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003)
39. Microsoft: [permissions for the local network in WebView2](https://learn.microsoft.com/en-us/microsoft-edge/webview2/release-notes/sdk/1-0-4392-prerelease) and the [announcement](https://github.com/MicrosoftEdge/WebView2Announcements/issues/126)
40. Google: [Universal Video Ad Safe Zones](https://services.google.com/fh/files/helpcenter/ytadsafezones.pdf), consulted on 31 December 2026
41. YouTube Help: [upload Shorts](https://support.google.com/youtube/answer/12779649?hl=en), consulted on 31 December 2026
42. YouTube Help: [three-minute Shorts](https://support.google.com/youtube/answer/15424877?hl=en), consulted on 31 December 2026
43. YouTube Help: [add a related video to a Short](https://support.google.com/youtube/answer/14075157?hl=en), consulted on 31 December 2026
44. YouTube: [prioritizing original content on Shorts](https://support.google.com/youtube/blog/470890423/prioritizing-original-content-on-shorts), 1 October 2026
45. WebKit: [which pages count as secure](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/page/SecurityOrigin.cpp), Tauri: [`on_permission_request`](https://docs.rs/tauri/2.13.1/tauri/webview/struct.WebviewWindowBuilder.html#method.on_permission_request), consulted on 31 December 2026
46. YouTube Help: [disclosing altered or synthetic content](https://support.google.com/youtube/answer/14328491?hl=en), consulted on 31 December 2026
47. YouTube Help: [channel monetization policies, inauthentic content](https://support.google.com/youtube/answer/1311392?hl=en), consulted on 31 December 2026
48. [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI), commit `756a14f` (version 0.50.0): `server.py`, `LICENSE`, and `docs/installation.md`, consulted and run on 2 January 2027
49. ComfyUI: [Wan 2.2](https://docs.comfy.org/tutorials/video/wan/wan2_2), and the template `video_wan2_2_5B_ti2v` in the package `comfyui-workflow-templates` 0.11.145, consulted on 2 January 2027
50. YouTube Help: [disclosing use of GenAI content](https://support.google.com/youtube/answer/14328491), consulted on 2 January 2027
51. [WordPress Photo Directory](https://wordpress.org/photos/): [licence](https://wordpress.org/photos/license/) and [guidelines](https://wordpress.org/photos/guidelines/), consulted on 2 January 2027. The photos used are in `scripts/style_pictures/photos.json`
