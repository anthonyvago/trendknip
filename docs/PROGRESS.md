# Progress

Updated with every phase. The build plan is in [SPECIFICATION.md, chapter 14](../SPECIFICATION.md#14-build-plan).

| Phase | Status | Branch |
|---|---|---|
| 0. Foundation | Ready for review | `claude/fase-0-basis` |
| 1. Installable app | Ready for review, still to be tested on macOS and Windows | `claude/fase-1-installeerbare-app` |
| 2. Clips from your own files | Ready for review, still to be tested on macOS and Windows | `claude/fase-2-clips` |
| 3. Discover | Ready for review, still to be tested with a real YouTube key | `claude/fase-3-ontdekken` |
| 4. From trend to clip | Ready for review, still to be tested with the real YouTube | `claude/fase-4-van-trend-naar-clip` |
| 5. Publish | Ready for review, still to be tested with a real Postiz account | `claude/fase-5-publiceren` |
| 6. Customise | Ready for review, still to be tested on macOS and Windows | `claude/fase-6-aanpassen` |
| 7. Release 1.0 | Documents ready for review. The release itself waits for tests on macOS and Windows. | `claude/fase-7-release` |

## Phase 0: foundation

**Done**

- Folder structure as in chapter 5.4
- Processing code from `artbyjazi/autoclip`, pinned to commit `5d0eac3`, with tests and its origin in `THIRD_PARTY_NOTICES.md`
- Lint, type checks, and tests for Python and TypeScript
- CI with checks for vulnerabilities and leaked keys
- MIT licence, as proposed in the README

**Left out on purpose**

- Downloading with browser cookies (chapter 7.2 forbids this)
- Storing keys as readable text when the keychain is missing (chapter 12.3)
- Command line program, Docker, and speaker recognition with WhisperX. The last one needs PyTorch and a separate account.

## Phase 1: installable app

**Done**

- Tauri starts the Python backend with a new session token, watches it, and cleans up all processes when the app closes
- Secured local server as in chapter 13.1
- Updater that checks the signature and the version number
- Bundled Python and FFmpeg with fixed versions and hash checks. Compressed about 290 MB for Windows and 210 MB for macOS, measured on Linux with the files for those systems `[inference]`. The limit is 500 MB.
- Build scripts, installation tests, and the workflow `Desktop installers`

**Tested on Linux:** starting, quitting, a hard stop, finding and downloading an update, and refusing a forged update. The Windows installer was checked under Wine with empty test files.

**Not tested:** building and installing on a real Mac and on Windows, and an update from within the app on those systems.

## Phase 2: clips from your own files

**Done**

- Adding a video with a button or by dragging, optionally with an `.srt` file
- Analysis in steps: prepare, transcribe, highlights, framing, captions. After a crash or quitting it goes on at the last finished step.
- Highlights without AI, or with Ollama
- Editor with a ranked list, live preview, trimming by word, captions, frame, undo, and automatic saving
- Export in 9:16, 1:1, and 16:9, at -14 LUFS, with safe file names
- First start and settings, in Dutch and English

**Tested on Linux:** a spoken video from upload to exported clip with real speech recognition, resuming after `kill -9` in every step, picture and sound within 80 ms, and captions in the app compared with the export.

**Not tested:** macOS, Windows, a real AI service, an NVIDIA card, and Dutch speech of a real voice.

## Phase 3: discover

**Done**

- Feed with popular videos, own topics, and followed channels, with filters, saving, and hiding
- Updating within the quota of YouTube: at most 80 automatic searches a day, 20 for "Update now"
- Data from YouTube is deleted or refreshed within 30 days, also in backups and an open window
- Video page with the official player
- Working on in the background through the system tray, with automatic recovery when the processing stops

**Tested on Linux:** with an imitation of YouTube, also over months of simulated time, around the change to daylight saving time, and with a crashed backend.

**Not tested:** the real YouTube service and player, the system tray on macOS and Windows.

## Phase 4: from trend to clip

**Done**

- A required choice of rights for every video, also for own files and also through the API
- Fetching a video with yt-dlp as in chapter 7.2: after the choice of rights, without cookies, and stopping at the first refusal
- **Choose file** when YouTube refuses. The same analysis then goes on.
- Confirmation for large videos, with estimated size and free space
- Credit: fixed for Creative Commons, filled in by the user for permission
- By default source files disappear 14 days after they were last used. Clips, texts, and the thumbnail stay.
- Updating yt-dlp separately, with a hash check, self-test, and rollback

**Tested on Linux:** with an imitation of yt-dlp and YouTube, through the real routes and screens. The bundled Python starts yt-dlp and Deno.

**Not tested:** fetching from the real YouTube, macOS and Windows.

## Phase 5: publish

**Done**

- Connection with Postiz, in the cloud or on an own server
- Preparing clips for several channels, with a suggestion for title, text, and hashtags, adjustable per channel
- Draft, schedule, or post now. "Post now" first asks for a confirmation that names the channels.
- Safe defaults: a draft, and on YouTube and TikTok only visible to yourself
- Checks of length, rights, and credit before anything is sent
- Trying again without duplicate posts. If the outcome is uncertain, the app first looks in Postiz and then the user decides.
- Calendar with a month and a week view
- Without Postiz every clip can still be saved as a file

**Tested on Linux:** with an imitation of Postiz, from the screen to the post: draft, schedule, post now, one channel that fails, the hourly limit, a wrong key, and a connection that drops while sending.

**Not tested:** a real Postiz account and real channels, macOS and Windows.

## Phase 6: customise

**Done**

- Making, copying, exporting, and importing themes, with a direct preview in the whole app
- Guarding the contrast, with the measured value and a suggested colour
- Own caption styles, with a preview that uses the same drawing as the editor
- One screen for updates of the app, yt-dlp, and speech models. Installing is not possible while something is running.
- Error report without keys, titles, transcripts, file names, and folders
- The settings screen also works in a narrow window

**Tested on Linux:** making, exporting, deleting, and importing a theme again, hostile files, contrast over hundreds of colours, a real export with an own style, and updating and rolling back yt-dlp with an imitation of PyPI.

**Not tested:** macOS and Windows, a real app update, and updating from the real PyPI.

## Phase 7: release 1.0

**Done**

- Manual, with pictures from the running app
- Privacy policy in English and Dutch, checked against the code. The app shows all of it at the first start and under **About**, in the language of the interface.
- Test plan with steps and expected results for a real Mac and a real Windows PC
- Overview of decisions and of what must happen before a public release
- Licence texts of all bundled packages in the installer
- An older version says what to do when a newer one has changed the data
- Updates from the releases of this repository. A release is made as a draft, and publishing it offers it to the installed apps.
- A test in which the installed app updates itself, for Linux in CI and for macOS and Windows by hand
- A test that checks whether every bold text in the manual and the test plan is literally in the app

**Not done yet**

- **There is no release 1.0.** The version number stays 0.1.0 until the test plan is finished on both systems.

**Not tested:** macOS and Windows. Nobody has followed the manual on a real computer yet, and no lawyer has read the privacy policy.

## After version 0.1: your own link, and updates

**Done**

- **Paste a link** in Projects and Discover: a YouTube link or a link to a video on another website. The choice of rights stays mandatory, and the app does not get around logins, age checks, or protection.
- Updating from within the app, from the public releases of this repository. A published release is offered to installed apps by itself.
- The installers were built and tested on real Windows and macOS computers of GitHub: install, start, quit, crash, replace, and remove. All backend tests run there too.

**Not tested:** a real YouTube link, most other websites, and a real release with the key of the owner.

## After version 0.1: better clips, and more at once

Branch `claude/all-features`. It brings together the branches for removing pauses, the logo and title, and several clips at once.

**Done**

- **Pauses:** removing long pauses or all pauses from a clip, with exceptions, and a default for new clips. Preview, captions, `.srt`, framing, loudness, and length all follow the shorter clip. What counts as a pause is measured against the speech and the background noise of the recording, so soft laughter and music stay. Tested with generated sounds only, not with real laughter or music.
- **Logo:** an own PNG in every clip, with size, corner, opacity, and distance to the edge. It stays out of the areas where Shorts, Reels, and TikTok put their buttons, and can be switched per clip.
- **Title:** at the top of the picture, for the first 4 seconds or the whole clip, in the look of the captions. Neither the logo nor the title ever covers a caption.
- **Several clips at once:** approving or rejecting a selection as one step to undo, and exporting all approved clips with one progress bar, one cancel button, and a summary. Only clips that changed are exported again.
- **Editor:** the choices on the right fold, so they fit in a small window.
- **Closing:** a question before the app closes while something is running, with going on in the background

**Tested on Linux:** picture and sound at every join in rendered files, a spoken video that is transcribed again after the export, pictures of the preview against the export, damaged and hostile logo files, and all of it together in one project (`batch.spec.ts`).

**Not tested:** the new parts by hand on macOS and Windows, such as how smoothly the preview jumps over a pause, Cmd+Q, and quitting from the icon. Nobody has judged with real recordings whether the chosen lengths of pauses sound natural, or looked at a clip inside the apps of TikTok, Instagram, and YouTube. See 2.13 to 2.18 and 6.10 in the [test plan](TESTPLAN.md).

## After version 0.1: speech on the graphics chip of a Mac

**Done:** an experimental option, off by default, that first tries out on your own Mac whether the graphics chip is faster and as good. Numbers are in [chapter 7.3](../SPECIFICATION.md#73-transcription).

**Not tested:** a real Mac. GitHub only has a virtual graphics chip, on which the chip was slower.

## Version 0.1.1: clips that hold viewers

The app promises nothing about results. It builds on what YouTube itself says, and on what the user can judge.

**Better moments**

- A clip ends with its point. It is never filled up to reach a length, and its ending is never cut off. The default shortest length went from 20 to 8 seconds.
- Without AI, the app chooses by the opening, by one subject, and by where that ends. If nothing stands out, it says so and offers ways on.
- A new question for the AI, with quotes to check its answer, three titles, a text for the start, a description, and hashtags
- A test set of 68 texts in Dutch and English, written and as speech recognition hears them, with targets in CI. See [MOMENTS.md](MOMENTS.md) for the numbers.

**A better start, and your own choice**

- **The first 3 seconds:** what a viewer hears, what is weak about it, and one click to a better start or to an end after the point. It also counts with an introduction in your own voice.
- **Title:** choosing from suggestions, with a warning about titles that are cut off, long, or give away the ending
- **Text at the start:** a suggestion per clip, off by default
- **Rating:** a plain word next to the score, where a weak start counts for more than the number
- **A part of your own:** marking a start and an end in the whole transcript, also when the app found nothing

**Your own voice**

- An introduction before the clip and comments over it, recorded in the app or from an audio file, with a text to read out. The clip gets softer during a comment. What you say is written down on the computer and gets captions that can be corrected.
- Length, captions, `.srt`, loudness, pauses, text on screen, logo, undo, saving, earlier exports, and exporting several clips all count with it.
- The microphone is on only while recording, with a clear sign. The shell gives the page nothing but the microphone.

**Captions and pace**

- In 9:16 the captions stand above the area where apps put their buttons and texts, and above a face if there is room. Existing clips keep their place.
- New clips lose silences of a second or longer. "Um" and doubled words can be cut out where there is silence around them, off by default.

**Posting and learning**

- Texts for a post come from the clip. Several clips can be spread over days, optionally as "Part 1 of 3".
- An explanation of "Related video" in YouTube Studio
- Results: figures from YouTube Studio, typed in by hand, and an honest comparison of the user's own clips as they were exported, from 20 clips on, also with and without your own voice

**Several videos at once** ([chapter 5.6](../SPECIFICATION.md#56-several-videos-at-once))

- Videos no longer wait for each other as a whole. Downloads from different websites, preparing, one speech recognition, and AI services on the internet or elsewhere in the home network run next to each other.
- Every project says what it does or what it waits for, and **Do this first** puts it before the others.
- After a refusal by YouTube, the other videos that wait for YouTube leave it alone for a while.
- After a crash only the video that causes it is given up, also when several were running.
- **Tested on Linux:** the limits, order, cancelling, deleting, closing, resuming, and a real crash with several videos, with imitated downloads and speech recognition. **Not tested:** several real downloads from YouTube at a time, a real Ollama on another computer, and a laptop with 8 GB.

**Own content first**

- The app asks what you add to a video of someone else, and reminds you of it in the editor and when posting. Your own channel can come first in Discover.

**Tested on Linux:** the sound and picture of rendered files, with voice, text, captions, and a face in one picture; recordings in the formats that the windows of macOS and Windows make; and all screens in Chromium, with an imitated microphone.

**Not tested:** macOS and Windows, a real microphone, a real AI service, a real Postiz account, videos of real people, and whether the covered areas and the explanation of YouTube Studio match the current apps. Nobody can say beforehand whether a clip will do well; the limits of the ratings are estimates. See 2.20 and further, and E5 to E9, in the [test plan](TESTPLAN.md).

**For a next version**

1. **Choosing without AI leans on a pause around a story.** With a pause of 1.1 seconds it got 19 of 24 written moments right, and without a pause 1 of 24. See [MOMENTS.md](MOMENTS.md#an-independent-measurement).
2. Other patterns that often go wrong without AI: conversations in questions and answers, long stories that are cut at a quiet turning point, calm stories, jokes whose set-up sounds ordinary, and speech without punctuation.

## Version 0.1.2: posting by hand

**Done**

- Without Postiz, every clip has its file, title, and text with credit and hashtags ready to copy. Your changes are remembered per platform.
- **I have posted it** puts a clip in the calendar and gives it a date in Results.
- The app says when a clip changed after it was posted
- No broken picture in Publish when a video has no thumbnail any more

**Not tested:** copying in the windows of the installed app on macOS and Windows. The library for those windows describes that it works after a click, and there is a second way if it does not.

## Version 0.1.2: exporting

- The list of projects no longer fetches every picture again while something runs.
- An export that fails no longer blames the file. A full disk comes with what is needed and what is free, and a button to **Storage**.
- New installations put clips in `TrendKnip` in the folder for videos. Existing users get the offer once. The full path is always shown.
- Exporting without a hardware encoder takes about a third less time, for larger files. See [chapter 8.3](../SPECIFICATION.md#83-export).
- **Not tested:** asking Windows for the folder for videos, on a real Windows computer.

## Version 0.1.2: the editor and the order of the work

- After approving or rejecting, the next new clip opens, with "Undo" at hand. The app says when all clips are checked and offers the export.
- A corrected word can be corrected everywhere in the clips of a project, as one step to undo.
- A long list can show only the new, approved, or exported clips, and is one stop for the keyboard.
- One click plays the new ending after **End after the point**. Loading says what is loading. No summary is cut off in a narrow window.
- A video that is nearly done gets the computer before a new speech recognition, so the first clips are ready sooner.
- A project opens as soon as its clips exist. The app frames the clip that is open first, and the others in the background.
- Pauses are now also removed in recordings from a real room, where somebody breathes or a chair creaks. Projects you already have keep their clips as they are.
- **Left out for now:** framing next to speech recognition. That needs a measurement on a quiet computer.

## Version 0.1.2: what a newcomer ran into

**Adding and following videos** (`next/adding`)

- Several videos at once, chosen or dropped on any screen, in one list with real progress. One question about the rights, and a warning for a file that is there already
- Running work in the menu of every screen, and the place in line of a video that waits
- Trying again from the list, one or all that stopped together. The settings lead back to the project
- Search and filters from eight projects. The first start ends with the first video
- Not tested: dragging files in the real app on macOS and Windows

## Version 0.1.2: your own AI on another computer

- **Where Ollama runs** is the first choice. An address such as `homeserver` or `192.168.1.20` is enough, and the answer is right below it: connected, another program, only without https, or a short list of what to check.
- **Before the start**, the app says when the chosen AI does not work. You then solve it, or do without AI once.
- **During the work** you see a percentage, about how long a step still takes, and what the AI is thinking about.
- **Shorter questions to Ollama:** about 1,900 instead of 5,000 tokens per part. The app also notices within about a minute that the other computer was turned off.
- **Gemma 3 4B, a small model, still ends most clips too early.** Choosing without AI did better on our texts ([figures](MOMENTS.md#a-real-small-model)).
- **Tested on Linux** with imitated Ollama servers. **Not tested:** a real Ollama on another computer, and an https address with a certificate of its own.

## Version 0.1.2: framing on real recordings

- Slides and screens as a whole, fades as cuts, no jumping to a helper or to a face in a photo, and the speaker kept behind a hand. About half the processor time. Measured in [FRAMING.md](FRAMING.md#slides-fades-and-helpers-012).
- Captions go above a picture that is shown small.
- Existing clips keep their frame until the user chooses **Automatic** again.
- Choosing without AI scored 14% on real recordings, see [MOMENTS.md](MOMENTS.md#on-real-recordings).
- Not tested: macOS and Windows, other languages than Dutch for the framing, and a whole export of a real recording.

## Version 0.1.2: speech recognition

- **In pieces of at most 30 seconds**, each by itself: about 28% less processor time, periods and capitals stay, and words are no longer placed seconds too early around a long silence ([figures](../SPECIFICATION.md#73-transcription))
- **Cancelling** stops the speech recognition at once, also in the middle of a piece
- "Dr.", "prof.", "d.w.z.", and initials no longer end a sentence. This also counts for projects that exist already.
- **Settings** recommends the model "Extra large, faster" on a computer with 16 GB and 8 processor threads
- **Not tested:** an NVIDIA card, Windows, and the graphics chip of a Mac. The trial of that chip is done once more, because the processor became faster.

## Only what is free

- Out of the app, with their screens, texts, and packages: Anthropic, OpenAI and services like it, Google Gemini for text and voices, ElevenLabs, voices from a description, pictures and video made by an AI, Postiz Cloud, and everything that asked for a yes to costs
- Settings and videos of earlier versions still load. Old keys are shown with a button to remove them
- The question about the terms of Google in Europe is settled by that, see [why Google is out](DECISIONS.md#why-google-is-out)
- **Not tested:** an update from an installed version on Windows and macOS

## Videos from a prompt: ads

- The app reads the facts out of a prompt for an ad, invitation, or announcement, asks for what is missing, and writes the text itself in Dutch or English
- Tried on eleven prompts of small businesses. Not tried: a larger or cloud model that writes the ad

## Videos from a prompt: the voices

- 48 natural voices on the computer itself, in three sets, and a recommended one that fits the prompt. See [the voice](DECISIONS.md#the-voice-for-videos-from-a-prompt)
- The app gets all three sets by itself from the first start on. It makes way for other downloads, goes on after closing, and tries again without internet. One switch and delete per set in the settings
- Every voice reads a finished story in the background. Changing the voice uses the same text and the same pictures
- **Measured here** (4 cores, without a graphics card) with an ad of 24 seconds: 5 to 7 seconds for a voice that is ready, and 14 for one that still has to read it. All 32 English voices had read it after 4 minutes, in 22 MB
- The installer grows by about 8 MB
- **The real download** of all three sets ran here through the app's own code, closed halfway once: 990 MB in 56 seconds, and the second start went on at 50%
- **Not tested:** macOS and Windows, and how the voices sound to somebody else than the owner. The smoke test in GitHub Actions makes a video with a downloaded voice, and changes it
- To do by the owner: V1 and the last six of the V series in the [test plan](TESTPLAN.md)

## Videos from a prompt: from prompt to clips

- The app understands the prompt by rules, in English and Dutch, tells one of its own 37 stories or lets the AI of the user write one, reads it out, finds a picture per scene, and puts it together as a normal project. The user can also type or paste the stories
- Tested on Linux with a robot voice, which is not in the app. Not tested: the voices of macOS and Windows, real cloud services, and how a viewer likes the result

## Videos from a prompt: the screen

- One field, how the app understood it, and the videos while they are made. Inspiration, looks, and characters. Settings for the voice and the pictures
- Tested on Linux, with imitated answers and with the real routes up to a finished video in the editor (own story, own voice). Not yet with a real AI and a computer voice, nor on macOS and Windows

## Videos from a prompt: the pictures

- Drawn by the app: 16 places, 25 things, and people who do what the text says, in the colours of the mood or the look
- The user's own footage, and free videos of Pexels and Pixabay with the user's own key
- Tested on Linux. The websites and AI services only as imitations, because we have no keys. Not tested: drawing on macOS and Windows, and whether a real story fits its pictures often enough
- Realistic or drawn follows from the prompt: an ad shows real people and real things, and never becomes a drawing by itself.
- To test by the owner: an ad with a real key of Pexels, and whether the clips fit the words
- AI pictures made on the computer itself are left out, see [the decision](DECISIONS.md#pictures-for-videos-from-a-prompt)

## Videos from a prompt: inspiration

- Examples become a look: colours, light, pace, and place of the captions are measured on the computer. An AI that can see adds places, mood, and figures
- Of a YouTube video of somebody else the app reads nothing, because the rules forbid it. See [the decision](DECISIONS.md#examples-from-youtube)
- Tested on Linux with free films and recordings, and with imitated AI services and websites. Not tested: real cloud services, real websites, macOS, and Windows

## Footage from the user's own graphics card

Asked for by the owner on 2 January 2027, see [chapter 7.6](../SPECIFICATION.md#76-footage-from-the-users-own-graphics-card). Branch `claude/epic-mccarthy-jnh07k`.

**Done**

- **First the style:** four fixed styles (2D animation, block world, 90s, and modern), each with three example pictures. Those of 90s and modern are real photos (CC0), and both styles ask for lifelike footage. The 90s look like a romantic fashion magazine on grainy film. The user can have the examples made by their own model as well.
- **A style made with AI:** an idea in a few words becomes a name and a description, by the AI that also chooses highlights, and then three examples. The user can change and delete it. Without an AI the words of the user count.
- **Then the video:** a description, shape, length, and quality. ComfyUI makes it on another computer in the user's own network, with Wan 2.2 5B.
- It becomes a project with one clip, for the user's own voice, text, logo, export, and posting, with a reminder to say that it was made with AI.
- Nothing is made twice or lost when one of the two computers stops or restarts.

**Tested on Linux:** with an imitation of ComfyUI, from the screen to the exported file, and what can go wrong in between. Also with the real ComfyUI 0.50.0, without a graphics card and with empty model files. It accepted both workflows, and the connection, fetching, an error, and cancelling worked.

**Not tested:** the model itself. Nobody has made a real video or a real example with this app yet, so nothing is known about the quality, how well the styles come out, the speed, or whether it fits in the 16 GB of an AMD Radeon RX 6950 XT. Also not tested: macOS and Windows, a real AI that writes a style, and ComfyUI on another computer behind a firewall. See 4.10 to 4.16 in the [test plan](TESTPLAN.md).

## What the owner has to do

**Now**

- [ ] Have the installers built: **Actions**, **Desktop installers**, **Run workflow**. This is free, see [BUILDING.md](BUILDING.md#having-installers-built).

- [ ] Set up ComfyUI on the computer with the graphics card, and make one video there first. The steps are in the [manual](MANUAL.md#connecting-your-graphics-card-once).
- [ ] Then try it in TrendKnip: 4.10 to 4.16 in the [test plan](TESTPLAN.md)

**Testing on a Mac and a Windows PC**

- [ ] Go through all of the [test plan](TESTPLAN.md) on both computers. It includes these points, which need your accounts or your judgement:
  - process a Dutch video of your own, and judge the transcript, the clips, and the framing
  - remove the pauses from a clip of your own, and judge whether it sounds natural
  - set your logo, export all approved clips of a project, and look at one on your phone
  - make a YouTube key with the steps in the app, add your own channel under **My videos**, watch for a few days whether the feed updates itself, and try the player
  - fetch a YouTube video of your own, or use **Choose file** if YouTube refuses
  - fill in the figures of a few Shorts under **Results**, and check whether YouTube Studio looks as described
  - if you have a Postiz server: connect it, send a draft, and then post something only you can see.
  - make an own theme and caption style, and see whether the colour picker opens
- [ ] Have someone without technical knowledge follow the manual

**Before the first release**

- [ ] Run the workflow with `update test` for both systems. Both have to be green.
- [ ] Make the key for updates and give it to GitHub, see [BUILDING.md](BUILDING.md#the-key-for-updates)
- [ ] Test an update from within the app, from one version to the next

**Only if others get the app**

- [ ] Fill in a contact address at the marked place in [PRIVACY.md](PRIVACY.md) and [PRIVACY.nl.md](PRIVACY.nl.md)
- [ ] Settle the other points in [DECISIONS.md](DECISIONS.md#to-settle-before-a-public-release), such as yt-dlp, the question to YouTube, signing, trademark, and a lawyer
