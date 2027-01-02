# Test plan

Use this list to test TrendKnip on a real Mac and a real Windows PC. The app was built on Linux. What is not ticked here has not been proven on macOS and Windows.

## How to use it

- Go through the list from top to bottom on both computers. In the columns Mac and Win, fill in ✓ when it is right and ✗ when it goes wrong.
- For every ✗, write down what you saw and add an error report (**Settings** → **About** → **Create error report**).
- The column Automatic names the test that already covers this part. "No" means that only you can check it.

Most automatic tests run on Linux, with imitated answers of YouTube, Postiz, and Ollama. Nothing has been tested with a real YouTube or Postiz account.

## Preparation

| | Mac | Windows |
|---|---|---|
| Date | | |
| Version of TrendKnip | | |
| Model and processor | | |
| Version of the system | | |
| NVIDIA graphics card | n/a | |

You need:

- A Mac with an Apple chip and macOS 14 or newer. A PC with Windows 11. Test Windows 10 22H2 separately if you want to support it.
- A user on the computer who has never had TrendKnip
- The installer of this version. For the update test also a newer version. See [BUILDING.md](BUILDING.md).
- A video of your own of 5 to 15 minutes, with one or two speakers and at least one change of camera. Have someone visibly clap their hands at the start.
- A YouTube key, a Postiz account with a test channel, and possibly Ollama on another computer

Only use videos you have the rights to. If others can be recognised in them, ask for their consent beforehand. In the EU and Illinois the rules for recordings and biometric data are strict.

## Phase 0: foundation

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 0.1 | On GitHub, open the latest run of CI for this version. | All checks are green: lint, type checks, tests, vulnerabilities, and leaked keys. | `ci.yml` | n/a | n/a |
| 0.2 | Open **Settings** → **About** → **View licences**. | You see the origin of the code taken from others, with its licence. | No | | |

## Phase 1: installing, starting, updating, and uninstalling

This is also the "Installation" row of [chapter 13.5](../SPECIFICATION.md#135-tests). `smoke_installed.py` runs in the workflow "Desktop installers" on real macOS and Windows runners. Check that this run is green for this version. If not, "Automatic" does not count here.

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 1.1 | Download the installer with a browser. Follow the [manual](MANUAL.md#what-you-need) literally. | The warnings and buttons are exactly as described. On Windows, installing works without an administrator. | Only the installing, not the warnings | | |
| 1.2 | Windows 11 only: see whether Smart App Control is on, and repeat 1.1 on such a PC. | Write down what happens. The expectation is that Windows blocks the app `[inference]`. | No | n/a | |
| 1.3 | Start the app. | The window first shows **Starting the app…** and then the first step. | `smoke_installed.py`, without looking at the screen | | |
| 1.4 | Go through the first start. Try to continue without ticking the box at the terms. | You cannot continue without agreeing. You can skip the other steps. | `onboarding.spec.ts` | | |
| 1.5 | Start the app a second time while it is already open. | The existing window comes to the front. There is no second one. | No | | |
| 1.6 | Close the app. Look for TrendKnip, python, ffmpeg, and deno in Activity Monitor (Mac) or Task Manager (Windows). | After 10 seconds at most, nothing of TrendKnip is running anymore. | `smoke_installed.py`, `process_tree.rs` | | |
| 1.7 | Start an analysis and force TrendKnip to quit. Then look again as in 1.6. | No process of TrendKnip stays behind. | `smoke_installed.py`, without a running analysis | | |
| 1.8 | Make a sample clip in the installed app. See 2.1 up to and including 2.6. | The clip plays. | No | | |
| 1.9 | With an older version, wait for the button in the top right corner and click it. Close the window while downloading, open it again, and click **Install update**. | Without an update there is no button. The button shows the progress. The app closes and opens again, says once that it was updated, and shows the new version at the bottom of the menu. Projects, settings, and keys are still there. | `update_test.py`, in the workflow "Desktop installers" with `update test`, without keys | | |
| 1.10 | Look for old files after 1.9. For this, put an empty file `old.py` in the folder of the app before the update. Windows: `%LOCALAPPDATA%\TrendKnip\resources\backend\trendknip`. Mac: `/Applications/TrendKnip.app/Contents/Resources/resources/backend/trendknip`. | That file is gone after the update. The app starts normally. | `smoke_installed.py`, when installing again | | |
| 1.11 | Install the same version once more over the existing one. | That works. Projects stay. | `smoke_installed.py` | | |
| 1.12 | Start an analysis and click **Install update** in the meantime. Then click **Install when finished**. | The app says that it is still finding highlights. It installs nothing until that is done, and then installs the update by itself. | `UpdatesProvider.test.tsx`, `updates.spec.ts` | | |
| 1.13 | Remove the app as described in the [manual](MANUAL.md#removing-trendknip), without deleting your data. Then install it again. | Your projects are still there. | `smoke_installed.py` | | |
| 1.14 | Store a key and export a clip to a folder of your own. Then remove the app and the data as described in the manual. On Windows, tick "Delete the application data". Search for "TrendKnip" in Finder or File Explorer and in the keychain. | Only the clip in your own folder is left. Write down folders the manual does not mention. | No | | |
| 1.15 | Turn off the internet while an update is downloading. Turn it on again and click **Try again**. | The app says that there is no connection. After that the download works. | `updates.spec.ts`, with an imitated error | | |

Do 1.13 and 1.14 last.

## Phase 2: clips from your own files

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 2.1 | Add your test video with **Add video**. Then drag two other videos to the window together, while you are in **Settings**. | A sign shows that you can let go. The files are copied one by one, with the progress in the menu, and the app asks for the right once. All videos are under **Projects**. | `projects.spec.ts` | | |
| 2.2 | Choose **It is my own video** and click **Find highlights**, with **Without AI**. | Every step shows progress. Then the clips appear, marked "Without AI". | `analysis.spec.ts`, `test_quick.py`, `test_pipeline_e2e.py` | | |
| 2.3 | Play three clips in the app. | The frame is 9:16. Captions follow the speech and are readable. At a change of camera the frame jumps and does not glide through it. | `test_framing.py`, `test_reframe.py`, `captions.spec.ts` | | |
| 2.4 | Change the start and end, correct a word, and choose another style. Click **Undo**. Close the project and open it again. | Everything works and was saved. | `editor.spec.ts` | | |
| 2.5 | Approve a clip and click **Export clip**. Click **Show in Finder** or **Show in Explorer**. | The folder opens with the file selected. | `editor.spec.ts`, without opening the folder | | |
| 2.6 | Play the file in QuickTime or Media Player, and on your phone. | The file plays in 1080 × 1920. Picture, frame, and captions are the same as the preview in the app. | `test_export_render.py`, `captions.spec.ts` | | |
| 2.7 | Export in 1:1 and 16:9 too, with **Also make a subtitle file** on. | Both formats are right. Next to every video there is an `.srt`. | `test_export_render.py`, `test_captions.py` | | |
| 2.8 | Start an analysis. Close the app during transcribing and open it again. | The job goes on. What was done is not done again. | `test_resume.py`, `test_pipeline_e2e.py` | | |
| 2.9 | Cancel an analysis and click **Continue**. | The job goes on at the step where you stopped. | `test_jobs.py` | | |
| 2.10 | Use a file with spaces, accents, and an emoji in its name. Export to a folder with a space in its name. | That works. | `test_filenames.py` | | |
| 2.11 | With NVIDIA only: compare an analysis with and without **Use the graphics card**. | Both work. With the graphics card it is faster. | No, only the fallback: `test_transcribe.py` | n/a | |
| 2.12 | Export with **Export faster with the graphics card** on and off. | Both files play. | `test_export_render.py`, without a real graphics card | | |
| 2.13 | Under **Pauses**, choose **Remove all** for a clip in which someone thinks for a moment. Clear one box. Play the clip and export it. | The clip gets shorter by the number of seconds shown. The pause without a tick stays. The export sounds natural, without clicks, and the captions are right. | `pauses.spec.ts`, `test_export_render.py`, `test_pipeline_e2e.py` | | |
| 2.14 | Tick a few clips in the list and click **Approve** above the list. Then click "Export all approved clips". | The clips are exported one after another, with one progress bar. At the end you can open the folder. | `batch.spec.ts`, `test_batches.py` | | |
| 2.15 | Start an export and close the window. Choose **Cancel**, then close it again and choose **Close anyway**. | The app asks both times. After the second time nothing of TrendKnip is running anymore. | `close_linux.py` | | |
| 2.16 | Start an export and close the window. Choose **Keep working in the background**. | The window disappears and the icon stays. The app closes by itself within two minutes after the export is ready. | `close_linux.py` | | |
| 2.17 | Start an export. Quit with Cmd+Q on a Mac, and with **Stay active in the background** on, from the icon with **Quit TrendKnip**. | The app asks what you want, in its window. | No, only the choice itself: `close.rs` | | |
| 2.18 | Export all approved clips. Change the pauses, the logo, or the title of one clip, and click "Export all approved clips" again. | Only the changed clip is exported again. | `batch.spec.ts`, `test_batches.py` | | |
| 2.19 | On a Mac: turn on **Use the graphics chip (experimental)** with the model `small`. Analyse a video of more than 5 minutes with much speech. Look at **Settings** → **Transcription** again. | The analysis works and the captions follow the speech. Below the switch you read whether the chip is faster on this Mac. Write down that sentence and the type of Mac. | `test_apple_gpu.py`, without the chip | | n/a |
| 2.20 | Choose a clip with **Weak start** and click **Start at the next strong sentence**. Listen with **First 3 seconds** and **Last 3 seconds**. | The new start is better, and the clip ends on its point. | `openings.spec.ts`, `test_openings.py`. Whether it is better is for you to judge. | | |
| 2.21 | Click **Choose a part yourself**, look for a word, mark a part, and click **Make clip**. | The clip is at the end of the list, and you can edit and export it. | `openings.spec.ts`, `test_clips_api.py` | | |
| 2.22 | Under **Title**, choose another suggestion. Click **Show at the start**, if there is a text, and export the clip. | The text is above the picture for 4 seconds and does not cover a face or a caption. | `openings.spec.ts`, not whether it covers a face | | |
| 2.23 | Make a new clip and tick **Show where apps put their buttons**. Export it, and look at it in the YouTube app as a private Short. | The captions are not behind buttons or texts of the app, and not over a face if there is room. | `test_safe_area.py`, `captions.spec.ts`, without the apps | | |
| 2.24 | Use a video in which you clearly say "um" a few times. Under **Pauses**, tick "Remove filler words" if you see it. Play the clip and export it. | The words in the list are gone from the sound and the captions, without a cut-off word. An "um" that is not in the transcript stays. | `test_fillers.py`, `pauses.spec.ts`, with a computer voice | | |
| 2.25 | Start four videos right after each other, with links from at least two websites if you can. Watch **Projects**. Click **Do this first** for the last one. | Several videos have a moving bar. Each video that waits says for what. One speech recognition runs at a time, and the last video is the next to get it. The computer stays usable. | `test_parallel_jobs.py`, `projects.spec.ts`, with imitated work | | |
| 2.26 | Close the app while several videos are busy, with **Close anyway**, and open it again. | All of them go on. What was done is not done again. | `test_parallel_jobs.py` | | |
| 2.27 | Install on a computer, or for a user, that never had TrendKnip, and export a clip. If you can, move the folder for videos to OneDrive or another drive first. Open **Publish** and click **Open folder**. | The clip is in `TrendKnip` in your folder for videos, wherever that is. The path on the screen is right. | `test_videos_folder.py`, on Windows only when the tests run there | | |
| 2.28 | Update from an older version with exported clips. Open **Publish**. | The path of the old folder is there, with an offer. **Put new clips with my videos** changes the path; the old clips stay where they are and still play. | `test_videos_folder.py`, `ExportFolder.test.tsx` | | |
| 2.29 | Approve and reject the clips of a project one after another with A and X. Undo one. | The next new clip opens every time. Undo goes back to the clip it is about. At the end the app offers the export. | `batch.spec.ts` | | |
| 2.30 | Correct a name that is in several clips, and click **Correct everywhere**. Look at the captions of another clip. | The name is right there too, with its capital and the right punctuation. | `batch.spec.ts`, `everywhere.test.ts` | | |

## Phase 3: discover

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 3.1 | Make a YouTube key with only the explanation in the app. Click **Test key**. | The explanation matches the screens of Google. The app says **The key works.** | Only with imitated answers: `test_discover_api.py`, `settings.spec.ts` | | |
| 3.2 | Open **Discover**. | The list fills up. Every card has a thumbnail, title, channel, length, views, date, licence, and mention of YouTube. | `test_discover_sync.py`, `discover.spec.ts` | | |
| 3.3 | Open a video and play it in the app. | The official player works, without an error. | The page is, really playing is not: `discover.spec.ts` | | |
| 3.4 | Add a topic and a channel. | Both lists get videos that fit. | `discover.spec.ts`, `test_discover_api.py` | | |
| 3.5 | Add more topics than fit with 3 hours (10). | The app refuses and suggests a longer interval. | `test_discover_planning.py`, `discover.spec.ts` | | |
| 3.6 | Leave the app open for more than 3 hours. Write down the time next to **Update now** before and after. | The list updated by itself. It does not jump while you are reading. | `test_discover_sync.py`, with an imitated clock | | |
| 3.7 | Let the computer sleep for a night and open it again. | The app updates once, not several times in a row. | `test_discover_sync.py`, with an imitated clock | | |
| 3.8 | After a day of use, click **+ Topic** and look at the number of searches. | It stays below 100. 20 are kept free for **Update now**. | `test_discover_planning.py`, `test_discover_sync.py` | | |
| 3.9 | Turn off the internet and open Discover. | The last list stays visible, with its time and a clear message. | `discover.spec.ts` | | |
| 3.10 | Old data disappears after 30 days. | Cannot be tested by hand without waiting a month. Check that the automatic test is green. | `test_discover_sync.py`, `test_retention.py` | n/a | n/a |
| 3.11 | Under **Settings** → **Trends**, turn on **Stay active in the background** and close the window. Open the app through the icon and then choose **Quit TrendKnip**. | The app keeps running, comes back, and stops completely. Check the stopping as in 1.6. | Only the switch: `settings.spec.ts` | | |
| 3.12 | In Discover, click **My videos** and add your own channel. Click **Make clips** below a video. | Your long videos appear, the ones without clips first. The question of rights opens with **It is my own video** at the top, not chosen yet. | `own-content.spec.ts`, `test_discover_api.py` | | |
| 3.13 | Make a YouTube key with only the steps in the app. | Google's form fits the description, and the key works. | None | | |

## Phase 4: from trend to clip

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 4.1 | Open a video from Discover and try to start without a choice. Then choose **No right, or I do not know**. | The button **Find highlights** does not work in either case. The app explains why. | `rights.spec.ts` | | |
| 4.2 | Analysis without a choice of rights, bypassing the screen. | Automatic only. The backend refuses with `rights_required`. | `test_rights.py`, `test_youtube_import.py` | n/a | n/a |
| 4.3 | At a video with the standard licence, look at the Creative Commons choice. | It cannot be chosen. | `test_rights.py`, `RightsForm.test.tsx` | | |
| 4.4 | Leave the import module off. For your own YouTube video, choose the right and click **Find highlights**. | The app asks for a file. Then the analysis starts, with title and choice kept. | `rights.spec.ts` | | |
| 4.5 | Turn on **Fetch videos with yt-dlp** under **Settings** → **Importing**. | The app gives a warning first. After **Leave it off** it stays off. | `settings.spec.ts` | | |
| 4.6 | Take another YouTube video of your own. Make the choice of rights and click **Find highlights** once. | The video is fetched and there are clips, or YouTube refuses (see 4.7). | With an imitated download: `test_youtube_import.py` | | |
| 4.7 | Does YouTube refuse? Click **Choose file**. If YouTube does not refuse, turn off the internet while fetching. | The reason is clear. After choosing, the same job goes on. Your choice and the details are still there. | `test_youtube_import.py`, `ImportProblem.test.tsx` | | |
| 4.8 | Cancel a running download. | The download stops. No half file or process stays behind. | `test_youtube_import.py` | | |
| 4.9 | Choose **I have permission** and answer **What do you add yourself?** | The answer shows above the editor, and next to the same question when you post. | `own-content.spec.ts`, `publish.spec.ts` | | |

### Footage from your graphics card

You need a computer in your own network with ComfyUI, set up as in the [manual](MANUAL.md#connecting-your-graphics-card-once).

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 4.10 | Under **Settings** → **Graphics card**, fill in the address and click **Test the connection**. | The app names your graphics card, or the files that are missing. | `generate.spec.ts`, `test_generate.py`, and by hand with a real ComfyUI without a graphics card | | |
| 4.11 | Under **Create** → **With your graphics card**, choose each fixed style in turn and create a **Draft** of 2 seconds with the same description. | You get four videos that differ in style as the examples suggest. **90s** and **Modern** look like real footage. Write down how long each takes, and the type of graphics card. | Not with a real model | | |
| 4.12 | Create a video of 5 seconds in **Full** quality. | It works, or the app says that the graphics card has too little memory. | Not with a real model | | |
| 4.13 | Create your own style with an AI, and then a video with it. | You get a name, a description, and three examples that fit your idea. | `generate.spec.ts`, with imitated answers | | |
| 4.14 | Close TrendKnip while the graphics card is working, and open it again after a few minutes. | The same video goes on or is ready. It was not made twice. | `test_generate.py` | | |
| 4.15 | Cancel a video while the graphics card is working. | ComfyUI stops too, within a few seconds. | `test_generate.py`, and by hand with a real ComfyUI | | |
| 4.16 | Click **Edit**, record an introduction, and export the clip. | Picture and voice are right. | `generate.spec.ts`, without the voice | | |

Only do 4.6 if you accept the risk of decision B1 in [DECISIONS.md](DECISIONS.md). The module conflicts with the terms of YouTube, also for your own videos.

## Phase 5: publish

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 5.1 | Connect Postiz and click **Test connection**. | **The connection works.** Your test channels are under **Publish**. | With imitated answers: `test_publish_client.py` | | |
| 5.2 | Prepare a clip as a **Draft**. Look in Postiz. | The draft is there once, with the right video, text, and channel. Nothing is online. | With imitated answers: `test_publish_sending.py`, `publish.spec.ts` | | |
| 5.3 | Prepare a clip and cut the internet during the upload. Restore it and click **Try again**. | The post is in Postiz exactly once. | `test_publish_sending.py` | | |
| 5.4 | Send two posts. Beforehand, turn off one channel in Postiz, after the list was loaded. | One fails with an explanation, the other succeeds. | `test_publish_sending.py`, `publish.spec.ts` | | |
| 5.5 | Schedule a post on the test channel in 15 minutes. Close TrendKnip. | The post comes online on time. The calendar shows the right local time and, after refreshing, **Published**. | The time zone: `publish.spec.ts`. Not really posting. | | |
| 5.6 | Choose **Post now** and then cancel. | Nothing is posted without an extra confirmation. | `test_publish_api.py`, `publish.spec.ts` | | |
| 5.7 | Prepare a clip of a Creative Commons video. | The credit is already in it, and you have to fill in what you add yourself. | `test_publish_validation.py` | | |
| 5.8 | Choose three clips and **Schedule**. Under **Order and spreading**, choose one per day and **This is a series**. | All dates are in view before sending. In Postiz each clip is on its own day at the same local time, with "Part 1 of 3" in the title. | With imitated answers: `test_publish_sending.py`, `publish.spec.ts` | | |
| 5.9 | Open YouTube Studio next to the app. Fill in the figures of a Short under **Publish**, **Results**. | The explanation matches what YouTube Studio shows. After a restart the figures are still there. | Without YouTube Studio: `test_results.py`, `publish.spec.ts` | | |
| 5.10 | Remove the Postiz key. Under **Publish**, click **Copy title** and **Copy text and hashtags**, and paste both in another app. | The button says **Copied**, and the right text is pasted, with its line breaks. | In a browser: `publish.spec.ts` | | |

Delete the test posts afterwards.

## Phase 6: customise

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 6.1 | Make a copy of a theme and change colours and corners. Save it and restart the app. | You see changes right away. After the restart the theme is still there. | `customise.spec.ts` | | |
| 6.2 | Export the theme, delete it, and import it again. | The theme is exactly the same. | `customise.spec.ts`, `test_customise.py` | | |
| 6.3 | Choose a text colour that is almost the same as the background. | The app gives a warning and suggests a readable colour. You cannot save an unreadable theme. | `customise.spec.ts`, `themes.test.ts` | | |
| 6.4 | Switch your computer from light to dark. | With **Follow your computer** the app changes along. | No | | |
| 6.5 | Go to **Settings** → **Captions**. Make, export, and import a caption style. Make a clip with it. | The clip has your style. | `customise.spec.ts`, `test_customise.py` | | |
| 6.6 | Set the language to Nederlands and go through all screens. Do the same with English. | All texts are in the chosen language and fit on the screen. | `i18n.test.ts` checks that all texts exist | | |
| 6.7 | Go through Discover, Projects, and Settings with only the keyboard. | Everything can be reached. You always see where you are. | `discover.spec.ts`, `publish.spec.ts`, partly | | |
| 6.8 | Turn on "Reduce motion" (Mac) or turn off "Animation effects" (Windows) in your system. | The app moves less. | `discover.spec.ts`, with an imitated setting | | |
| 6.9 | Open **Settings** → **Updates** with **Fetch videos with yt-dlp** on. Update yt-dlp and click **Previous version**. | Both succeed and the app shows the right version. | `test_ytdlp_updates.py`, `customise.spec.ts` | | |
| 6.10 | Go to **Settings** → **Logo** and choose your own logo. Turn on a title for one clip and export it in 9:16. Post it where only you can see it, on TikTok, Reels, and Shorts. | Logo and title are where the preview shows them. The buttons of the apps do not cover them. | `branding.spec.ts`, `test_branding.py`, without the apps | | |

## Videos from a prompt

You need an AI for the stories, such as Ollama.

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| V1 | Under **Settings**, **Videos from a prompt**, look at the list of voices and listen to one in English and one in Dutch. | You hear all of them, also before anything is downloaded. Those of Windows or macOS are at the bottom. | `test_local_voices.py`, `VoicePicker.test.tsx` | | |
| V2 | On a Mac, download a voice with "Premium" or "Enhanced" in its name under "Accessibility", "Read & Speak". Open the list again. | The voice is at the top. | No | | n/a |
| V3 | Create: "I want a Roblox video, a viral one, come up with a story yourself, make the video approximately 20 seconds". | One video of 17 to 23 seconds. The captions are exactly what is said, on time. The pictures belong to the story. | `test_create_api.py`, with imitated stories and a robot voice | | |
| V4 | Create: "generate me 5 short videos to post on YouTube Shorts based on Roblox stories. All 5 must be different stories." Meanwhile, close the app and open it again. | It goes on where it was. Five different stories in one project. | `test_create_api.py` | | |
| V5 | Choose your own voice, record the story, and make the video. | The scenes change with what you say. | `test_create_api.py`, with generated sound | | |
| V6 | Change one sentence and make the video again. In another clip of this project you had chosen another caption style. | Only this sentence is made again. The other clip stays as it was. | `test_create_api.py` | | |
| V7 | Start the app for the first time and make a video at once. | One line in the menu says how far the voices are. Nothing asks for anything. The video waits for its voice with a percentage, and is finished. | `test_voice_fetching.py`, `test_create_api.py`, and `smoke_installed.py` with the real download | | |
| V8 | Wait some minutes after a video is finished, click **Voice**, and play a voice with **Ready** and one without. Then **Use this voice**. | The same story, word for word. The video changes in some seconds, with the same pictures. | `test_create_api.py`, with imitated voices | | |
| V9 | Use a voice of Supertonic for the first time. Make the video and open the texts for posting. Then choose another voice of Supertonic. | The rules are shown the first time only. The description says that a computer made the voice. With a voice of Kitten that sentence is gone. | `test_create_api.py`, `create.spec.ts`; the description: no | | |
| V10 | Let an ad say a web address, a telephone number, a time, and a percentage, in Dutch and English. | Everything is said as you would say it. The captions show what you wrote. | `test_local_voices.py` | | |
| V11 | Close the app while the voices are coming, switch off the internet, start it, and switch the internet on again. | Closing asks nothing. The download goes on where it was, within 5 minutes, without a click. | `test_voice_fetching.py`, with an imitated server | | |
| V12 | Delete a group of voices under Settings and start the app again. | It stays away. **Download** there brings it back. | `test_voice_fetching.py` | | |

## Phase 7: documents and privacy

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| 7.1 | Have someone without technical knowledge make a clip with only the [manual](MANUAL.md). | That works without help. Write down where they get stuck. | No | | |
| 7.2 | Make an error report and read it. | It holds no keys, titles, transcript text, or folder names. | `test_reports.py` | | |
| 7.3 | Store a key. Search for it in the data folder of TrendKnip. | The key is only in Keychain or Credential Manager, not in a file. | `test_config.py`, with an imitated keychain | | |
| 7.4 | Choose Ollama on another computer for the first time. | The app says beforehand that the text leaves this computer, and names the other one. | `settings.spec.ts` | | |
| 7.5 | Under **Settings** → **Trends**, click **Delete all YouTube data**. | The list, saved videos, and followed channels are gone. Projects are still there. | `settings.spec.ts`, `test_discover_sync.py`, `test_backups.py` | | |

## Quality goals

See [chapter 13.4](../SPECIFICATION.md#134-quality-goals-inference). Fill in the measured value. Measure with a stopwatch, three times, and take the middle value. For K1 and K2 you do not have to restart the computer each time, but skip the first start after installing.

| No. | Steps | Goal | Automatic | Mac | Win |
|---|---|---|---|---|---|
| K1 | Double-click the app until you see the window. | At most 3 seconds | No | | |
| K2 | Double-click the app until you can click. | At most 10 seconds, with a visible loading state | `smoke_installed.py` measures this, but does not fail on it | | |
| K3 | Open Discover with a filled list, without internet. Loading thumbnails does not count. | At most 1 second | No | | |
| K4 | Look at the size of the installer. | At most 500 MB | The build stops when it is larger | | |
| K5 | Export a clip with the hand clap. Look at it frame by frame in a video editor with a sound wave. | Picture and sound differ by at most 80 milliseconds. That is just over 2 frames at 30 per second. | `test_export_render.py` | | |
| K6 | Open a project as soon as its clips are there, while the list still says that faces are being followed. Approve and export a clip. Force the app to quit and start it again. | The open clip gets its framing first. The export has the right frame. After the start the app goes on with the clips that are left, and transcribes nothing again. | `test_resume.py`, `test_pipeline_e2e.py` | | |

## What the automatic tests cover

| Kind in 13.5 | Where |
|---|---|
| Unit | `backend/tests/`, `frontend/src/**/*.test.ts(x)`, and the tests in `src-tauri/src/` |
| API | `test_security.py` goes through all routes without a token. `test_rights.py` covers the choice of rights, `test_youtube_import.py` success, refusal, and cancelling. |
| Contract | `test_discover_client.py` and `test_publish_client.py`, with imitated answers |
| Picture | `test_export_render.py`, with real exports of generated test videos |
| Interface | `frontend/e2e/`, in an ordinary browser and not in the window of macOS or Windows |
| Installation | `scripts/smoke_installed.py`, in the workflow "Desktop installers" |

## What a real computer has to show

These points came up when the code was checked and cannot be answered on Linux.

| No. | Steps | Expected | Automatic | Mac | Win |
|---|---|---|---|---|---|
| E1 | Install and start the app on a Mac with macOS 14, if you have one. Make a clip. | Everything works. On macOS 13 the system refuses to open the app. | No | | n/a |
| E2 | With a network monitor, such as LuLu or Wireshark, see which addresses the app looks up during an analysis without AI. | Only addresses from the [privacy policy](PRIVACY.md#which-service-receives-what). No connection to `play.googleapis.com` or `events.data.microsoft.com`. | No | | |
| E3 | Quit TrendKnip. In PowerShell, run: `$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--enable-features=LocalNetworkAccessChecks,msWebViewAllowLocalNetworkAccessChecks"` and then `& "$env:LOCALAPPDATA\TrendKnip\trendknip.exe"`. Go through the first start, open a video in Discover, and play a clip. | The app works as usual. If you get a question about access, or the app does not get past the start screen, write that down with the version of "Microsoft Edge WebView2 Runtime" under "Installed apps". Microsoft plans to turn this check on for everyone. | No | n/a | |
| E4 | Only if the newer of two versions changes the database: install the newer one, start it, and install the older one again. Start that. | The older one says that you have to install the newer version again, and where the copy of your data is. With the newer one, everything is still there. | `test_server.py`, `StartScreen.test.tsx` | | |
| E5 | Record an introduction in the installed app, for the first time on this computer. On a Mac, first answer that TrendKnip may not use the microphone. Click **Record** again, and then allow it in the privacy settings. | A Mac asks once, in the language of the system, and says why. After refusing, the app says where to allow it, and **Choose an audio file** works. Windows does not ask. | No: the computers of GitHub have no microphone. `update_test.py` checks that the window can record | | |
| E6 | Look at the sign of the system that the microphone is on (an orange dot on a Mac, a microphone in the taskbar on Windows) while you record, and after **Stop and keep**, **Cancel**, folding **Your own voice**, and choosing another clip. | It is only there while you record. | `voice.spec.ts`, with an imitated microphone | | |
| E7 | Record an introduction and a comment with a real microphone. Listen in the preview with headphones, export the clip, and compare. | You are easy to understand, without clicks. The captions are right and appear on time. The introduction and the comment are in the same place in both. | `test_voice.py`, with generated sound | | |
| E8 | Unplug the microphone while recording, or turn off your Bluetooth headset. | What you said until then is kept. | No | | |
| E9 | Only on a Mac: install an update of the app and record again. | It works. Write down whether macOS asks for the microphone again. | No | | n/a |

## Result

| | Mac | Windows |
|---|---|---|
| Everything approved | | |
| Points that went wrong | | |
| Tested by and on | | |

Version 1.0 is ready when all rows have a ✓ on both computers. If a row is not right and you accept that, write down the reason in [DECISIONS.md](DECISIONS.md).
