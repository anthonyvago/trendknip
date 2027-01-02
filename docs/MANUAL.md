# TrendKnip manual

TrendKnip cuts short vertical clips with captions out of long videos. This manual takes you from installing to posting. Words in bold are exactly as they are in the app. An arrow means: click the first, then the second.

- [What you need](#what-you-need)
- [Installing on a Mac](#installing-on-a-mac) or [on Windows](#installing-on-windows)
- [Starting the app for the first time](#starting-the-app-for-the-first-time)
- [Making a YouTube key](#making-a-youtube-key)
- [Finding a video](#finding-a-video)
- [Making a clip from your own video](#making-a-clip-from-your-own-video)
- [Making a clip from a video in Discover](#making-a-clip-from-a-video-in-discover)
- [Making a clip from a link](#making-a-clip-from-a-link)
- [Making a video from a prompt](#making-a-video-from-a-prompt)
- [Making footage with your graphics card](#making-footage-with-your-graphics-card)
- [Consent of people in the video](#consent-of-people-in-the-video)
- [Choosing and editing clips](#choosing-and-editing-clips)
- [Saving a clip as a file](#saving-a-clip-as-a-file)
- [Posting a clip through Postiz](#posting-a-clip-through-postiz)
- [Better highlights with AI](#better-highlights-with-ai)
- [Changing how the app looks](#changing-how-the-app-looks)
- [Making your own caption styles](#making-your-own-caption-styles)
- [Putting your logo in every clip](#putting-your-logo-in-every-clip)
- [Updating TrendKnip](#updating-trendknip)
- [Freeing up space](#freeing-up-space)
- [When something does not work](#when-something-does-not-work)
- [Removing TrendKnip](#removing-trendknip)

## What you need

| | Mac | Windows |
|---|---|---|
| Computer | A Mac with an Apple chip (M1 or newer) | A PC with an Intel or AMD processor, 64-bit |
| System | macOS 14 or newer | Windows 11, or Windows 10 version 22H2 |
| Does not work on | A Mac with an Intel processor | Windows on ARM |

Not sure about your Mac? Click the Apple logo in the top left corner and then "About This Mac". The chip should say "Apple".

You also need free space. The speech model is about 0.5 GB, and a larger one 1.6 GB. The app keeps a copy of every video you use.

## Installing on a Mac

TrendKnip has no signature from Apple. Your Mac therefore stops the app the first time. This is expected. Only continue if you got the file from someone you trust.

1. Open the file `TrendKnip_<version>_aarch64.dmg`.
2. Drag TrendKnip to the Applications folder.
3. Open the Applications folder and double-click TrendKnip. Your Mac says that it does not open the app. Close that message. Do not move the app to the Trash.
4. Open "System Settings" and click "Privacy & Security".
5. Scroll down and click "Open Anyway" next to TrendKnip. This button stays for [about an hour](https://support.apple.com/guide/mac-help/mh40616/mac). If it is gone, try to open the app again first.
6. Confirm that you want to open the app, and enter your password if your Mac asks for it.

After that, a double-click opens TrendKnip. If your work or school manages the Mac, [this choice may be missing](https://support.apple.com/en-us/102445). Ask the administrator.

## Installing on Windows

TrendKnip has no signature that Windows recognises. Windows therefore gives a warning. This is expected. Only continue if you got the file from someone you trust.

1. Double-click `TrendKnip_<version>_x64-setup.exe`.
2. Do you see a SmartScreen window? Click "More info" and then "Run anyway".
3. Follow the steps on the screen. You do not need an administrator.
4. Open TrendKnip from the Start menu.

### No "Run anyway" button?

Smart App Control may be stopping the app. This part of Windows 11 [cannot make an exception for one app](https://support.microsoft.com/en-us/windows/smart-app-control-frequently-asked-questions-285ea03d-fa88-4d56-882e-6698afdb7003). You find it in "Windows Security", "App & browser control", "Smart App Control settings".

You can turn it off, but then your whole PC is less protected. Not every PC lets you turn it back on. On a work PC, ask the administrator.

## Starting the app for the first time

The first start takes longer than usual. After that the app helps you in seven steps.

| Step | What you do |
|---|---|
| **Language** | Choose Nederlands or English and click **Next**. |
| **Privacy and terms** | Read the text, tick the box, and click **Agree and continue**. You cannot skip this step. |
| **YouTube key** | Only needed for Discover. Make the key [as described below](#making-a-youtube-key) or click **Skip for now**. |
| **Your channel** | Say in a few words what your channel is about and add the channel itself. Both can be skipped. |
| **Choosing highlights** | Leave **Without AI** selected to start right away. |
| **Speech model** | Click **Download**. You can continue in the meantime. If you skip this, the app downloads the model with your first video. |
| **Done** | See what is set up and click **Add your first video** or **Go to the app**. |

You can change everything later under **Settings**.

## Making a YouTube key

With a YouTube key the app shows the long videos of your own channel, and ideas from others. You make it for free at Google, the owner of YouTube. If you only work with your own videos, you do not need this. It takes about ten minutes.

1. Go to **Settings** → **Trends** and click **How do I get a key?**
2. Click **Open Google Cloud** and sign in with your Google account. Give the project a name, such as TrendKnip, and click "Create". You do not need a billing account.
3. In TrendKnip, click **Open YouTube Data API**. Check that your new project is shown at the top and click "Enable". Do this before you make the key: Google only lets you choose an API that is on. If you see "Manage" instead of "Enable", it is already on.
4. In TrendKnip, click **Open the page with keys**. At the top, click "Create credentials" and then "API key". A form opens.
5. Fill in the form. Google changes it a little now and then, so look for these parts:
   - Name: you can leave it as it is.
   - Which API the key is for ("API restrictions"): Google requires a choice. Choose only "YouTube Data API v3". Is it not in the list? Then do step 3 in the same project and reload the page.
   - Where the key may be used ("Application restrictions"): leave this on "None". The other choices are for websites, servers, and phones. With those, the key does not work in TrendKnip.
   - Do you see a warning about the "OAuth consent screen" or a text about a "service account"? You can ignore both. TrendKnip needs neither.

   Then click "Create".
6. Copy the key and paste it in TrendKnip under **YouTube key**. Click **Save**.
7. The app tests the key right away. If you see **The key works.**, you are done. With **Test key** you can do this again later.

Share your key with nobody, not even when you ask for help. If you did share it, delete it at Google and make a new one.

## Finding a video

![The Discover screen with your own videos, each with a button to make clips](images/discover.png)

Open **Discover**. It has four lists: **My videos**, **Ideas**, **Saved**, and **Hidden**.

### Your own videos

1. Click **My videos**.
2. Paste the link of your channel under **Your own channel**, or type the name that starts with @.
3. Click **Show my videos**.

You see your long videos. The ones without clips are at the top, the newest first. Click **Make clips** below a video, choose **It is my own video**, and click **Find highlights**.

Without a YouTube key, click **Use your own video** or **Paste a link**. Do you already follow your own channel? Click **+ Topic**, choose **Channels**, and click **Is mine**.

### Ideas from others

Under **Ideas** you find videos of others to react to. Since 1 October 2026, YouTube [gives less reach](https://support.google.com/youtube/blog/470890423/prioritizing-original-content-on-shorts) to channels that mainly repost videos of others. Your own commentary, storytelling, or editing counts as original. A template or a technical change does not.

The list **Popular** is already there. YouTube mostly fills it with music, films, and games. For other videos, add topics or channels yourself.

### Following a topic

1. Click **+ Topic**.
2. Enter a subject under **Search term**, such as gardening.
3. Click **Add topic**.

You see the most viewed videos of the last seven days about that topic.

### Following a channel

Click the three dots below a video and then **Follow channel**. Or click **+ Topic**, choose **Channels**, and paste the link of the channel.

### Making the list smaller

- Above the videos, choose a country, category, period, length, language, or licence. **Clear filters** shows everything again.
- **Only Creative Commons** shows videos you may reuse if you credit the maker.
- Click the bookmark to save a video. You find it again under **Saved**.
- Behind the three dots you also find **Hide** and **Hide channel**. You bring hidden videos back under **Hidden**.

By default you do not see livestreams and videos shorter than 3 minutes. Change that under **Settings** → **Trends**.

### Updating the list

The list updates itself every 3 hours while the app is open. If you do not want to wait, click **Update now**. When there are new videos, a button appears at the top. Click it to see them.

YouTube allows 100 searches a day. With an update every 3 hours, 10 topics fit. If you want more, the app suggests updating less often. You can also choose this yourself under **Settings** → **Trends** → **Update the list**.

### Updating while the window is closed

Turn on **Stay active in the background** under **Settings** → **Trends**. If you then close the window, TrendKnip keeps running. You see an icon at the top in the menu bar (Mac) or at the bottom right in the system tray (Windows). Click it, on Windows with the right mouse button, and choose **Open TrendKnip** or **Quit TrendKnip**.

### Closing the app while it is working

If you close TrendKnip during an analysis, an export, a download, or while a post is being sent, the app asks what you want:

- **Keep working in the background**: the window disappears and the icon stays. The app closes by itself when everything is done. If something goes wrong, the window comes back and says so.
- **Close anyway**: an analysis goes on by itself when you open the app again. An export stops, and you have to start it again yourself.
- **Cancel**: nothing changes.

The app cannot ask this when you shut down the computer, or when you choose Quit from the icon in the Dock on a Mac.

## Making a clip from your own video

![The window in which you say why you may use a video](images/rights.png)

1. Open **Projects** and click **Add video**. You can also drag files to the window, on any screen. Choose several files to add them one after the other: you can do something else meanwhile. Then the app asks once why you may use them, with the same answer for all videos or one per video. If a file is there already, the app asks before it adds it again. **Cancel** stops a copy, and **Skip this one** goes on with the next file. If you close the app meanwhile, it asks first.
2. Under **Why may you use this video?** choose **It is my own video**.
3. Do you already have a subtitle file? Add it under **Subtitle file (.srt)**. The app then does not have to write out the speech. The captions will follow the words a little less precisely.
4. Click **Find highlights**.

The app now goes through all steps, from **Preparing** to **Ready**. You can do something else in the meantime. The clips appear by themselves.

- This works with mp4, mov, mkv, webm, m4v, mp3, wav, and m4a.
- How long it takes depends on your computer and the length of the video. Without an NVIDIA graphics card, a long video can take a lot of time. On a Mac you can try **Use the graphics chip (experimental)** under **Settings** → **Transcription**.
- You can start several videos. The app downloads, prepares, and finds highlights for some of them at the same time. Work that needs your whole computer, such as speech recognition, happens for one video at a time. Every project shows what it is doing, or what it is waiting for.
- The menu shows on every screen how many videos the app is working on and how far they are. A video that waits shows its place in line.
- Did a video stop? Click **Try again** in the list, or **What can I do?** for the settings that help. If several stopped for the same reason, **Try all again** starts them together. If the AI is the problem, **Continue without AI** also works.
- With eight or more projects you can search, and show only what is busy, needs attention, or is ready.
- Is one video more important? Click **Do this first** in the list of projects.
- **Cancel** stops the work. **Continue** goes on later where it stopped. If you close the app during the search, it goes on by itself when you open it again.

## Making a clip from a video in Discover

1. Click the video. You see the YouTube player, the figures, and the licence.
2. Under **Why may you use this video?** choose what is true for you.
3. Click **Find highlights**.
4. When fetching videos is off, the app shows **Which file do you need?** It means the original file of your own video, or the file the maker gave you. You do not have to download the video from YouTube. Click **Choose file** to open the window with your files. Made the wrong choice before? Click **Choose the right again**.

### Which choice fits you?

| Choice | When | What the app asks |
|---|---|---|
| **It is my own video** | You made it yourself | Nothing more |
| **I have permission** | The maker agrees | What shows that, such as an email with a date |
| **The video is Creative Commons** | YouTube reports that licence | Nothing. The app fills in the credit. |
| **No right, or I do not know** | In all other cases | The app makes no clips. This is a normal answer: ask the maker, or click **My own videos** or **Creative Commons videos**. |

For a video of someone else the app also asks **What do you add yourself?** Choose your voice, your introduction, your own footage or opinion, or **Nothing yet**. You may leave it open. You see your answer again in the editor and when you post.

You are responsible for this choice. The app stores it with the date. If you have permission, also fill in the **Credit** in your project if you agreed on that with the maker.

### Letting the app fetch videos

The app can also fetch a video from YouTube or another website itself, with the program yt-dlp. This is off by default. YouTube has not approved it. Under the terms of YouTube you may only download when YouTube allows it. YouTube can block your key, and then Discover no longer works.

Do you want to use it anyway?

1. Go to **Settings** → **Importing**.
2. Turn on **Fetch videos with yt-dlp**.
3. Read the explanation and click **I understand, turn it on**.

After that, **Find highlights** fetches the video first. If the video is longer than 3 hours or larger than 5 GB, the app first asks whether you want that.

YouTube often refuses a download. The app tries once and does not work around anything. Click **Choose file** then. Your choice and the details of the video are kept. The app then leaves YouTube alone for 5 minutes, and longer if it refuses again. Other videos wait until the time you see. You can choose a file for those too.

## Making a clip from a link

Did you find a video yourself, on YouTube or on another website? You do not need Discover or a YouTube key for this.

1. Copy the link of the video in your browser.
2. Open **Projects** and click **Paste a link**. Or press Ctrl+V (Windows) or Cmd+V (Mac) on that screen. The button is also in **Discover**.
3. Click **Look up video**. You see the title, the maker, the length, and about how large the video is.
4. Under **Why may you use this video?** choose what is true for you. The table [above](#which-choice-fits-you) helps you choose.
5. Click **Find highlights**.

- Does the app ask you to read something first? Fetching videos is off by default. Read the explanation and click **I understand, turn it on**. Your link is kept. If you would rather not, click **Choose file**.
- Use the link of one video. A link of a playlist or a channel does not work. Open one video and copy that link.
- For another website the terms of that website apply. Not every website works, and videos behind a login or a payment never do.
- Not every website says how long or how large a video is. If it turns out larger than 5 GB, the app stops and asks you first.
- Is the video Creative Commons? The app shows the licence and fills in the credit. With CC BY-SA you have to share your clip under the same licence.
- Wrong link? **Cancel** stops the search, and you can paste another one right away.
- Does the website refuse? The app tries once and does not work around anything. Click **Choose file** and choose the video on your computer.

## Making a video from a prompt

1. Click **Create** and type what you want, such as "a video of 20 seconds about an old lighthouse". Say how many, how long, and in which language, or leave it out. Without a number you get one video.
2. Below the field you see how the app understood it. Click a part to change it: the number, length, language, voice, or pictures.
3. Click **Make video**, or press Ctrl+Enter (Windows) or Cmd+Enter (Mac).

You see the story, the voice, the pictures, and the video appear. You can do something else meanwhile. With **Change story** you change sentences and pictures, or ask for **A different story**. **Open in the editor** gives you captions, titles, and everything else you can do with a clip.

- For an ad, say the name between quotation marks, what the company does, and for whom: `an ad for my bakery "Sweet Corner" in Leeds, we bake fresh bread every morning`. An offer, a website, or a telephone number comes back in the ad. The app makes nothing up about the company, and needs no AI for this. An invitation needs a day too.
- For a general prompt, such as "a funny story" or "a Roblox video, come up with a story yourself", the app has stories of its own. Others can get the same one, so change something in it. For a subject of your own the app needs an AI: see [Better highlights with AI](#better-highlights-with-ai). Without one, click **Write or paste the story yourself**.
- Under **Inspiration** you give an example: a link, a file, or a pasted screenshot. YouTube does not allow the app to look at a video of someone else: play it there, make a screenshot, and paste it. The app takes colours, mood, and style from it, not the pictures or characters of someone else. You can change the look, make characters, and save both to use again.
- Read the story before you post it. Under **Good to know before you post** you see what YouTube asks about videos like this.
- The app chooses a voice that fits. It gets all voices by itself after you start it for the first time, 990 MB together, while you go on. The menu shows how far that is. Do you make a video before that? It waits for its voice. The voices work on your computer, so your text stays there.
- With **Voice** you hear every voice for a finished video, also in the editor under **Story voice**. All of them read exactly the same story. Behind a voice with **Ready** you hear all of it at once; the app prepares them while it has nothing else to do. Click **Use this voice** to change the video, which takes some seconds. **Swap with the previous voice** goes back.
- Is a voice still coming? You hear a short example. Choose it, and it goes before the others.
- Before you use a voice of Supertonic for the first time you see rules of its maker. You agree to them with your click. One of them: say that a computer made the voice. The app puts that in the description, so leave it there.
- Do you need space, or do you pay for your internet by the amount? Under **Settings** → **Videos from a prompt**, **Voices on your computer**, you switch off **Get all voices automatically** or delete voices. Deleted voices stay away until you download them again. Your videos stay as they are.
- You can also record your own voice: choose **I record it myself**.
- **Style** says whether a video is realistic or drawn. The app reads it from your prompt, and you change it with one click. Real pictures need a source once: a free key of Pixabay is enough. Pexels has given out no new keys since late 2026; one that you already have still works.
- Under **Settings** → **Videos from a prompt** you choose the voice and where pictures come from.

## Making footage with your graphics card

Under **Create**, on the tab **With your graphics card**, you have a short video made from a description, in a style you choose. Your own graphics card does the work, so it costs nothing per video. You get loose footage of a few seconds. For a finished video with a story and a voice, see [Making a video from a prompt](#making-a-video-from-a-prompt). You need a computer with a good graphics card in your own network. That can be another computer than the one with TrendKnip.

![The screen for creating a video, with the styles and their examples](images/graphics-card.png)

### Connecting your graphics card, once

The videos are made by ComfyUI, a free program.

1. On the computer with the graphics card, download ComfyUI from [its website](https://github.com/Comfy-Org/ComfyUI/releases/latest). For an AMD card on Windows that is `ComfyUI_windows_portable_amd.7z`. Unpack it.
2. Start `run_amd_gpu.bat`. Your browser opens ComfyUI. Look for the template "Wan 2.2 5B video generation" and open it. Download the files it asks for. They take about 20 GB `[unverified]`.
3. Make one video there. If that works, TrendKnip can do it too. Does it not work? Then TrendKnip cannot do it either, so solve that first.
4. Close ComfyUI. Open `run_amd_gpu.bat` with Notepad and put ` --listen` at the end of the first line. Save the file and start it again. If Windows asks whether ComfyUI may be reached in your network, allow that for private networks only.
5. Look up the address of that computer. On Windows, open the Command Prompt, type `ipconfig`, and look for "IPv4 Address", such as 192.168.1.20.
6. In TrendKnip, go to **Settings** → **Graphics card**, fill in that address under **Address of ComfyUI**, and click **Test the connection**. The app says which files are missing, if any.

ComfyUI asks for no password. Anyone in your network can use it while it runs with `--listen`. Never open its port to the internet.

### Choosing a style

There are four fixed styles: **2D animation**, **Block world**, **90s**, and **Modern**. The first two are drawn. The last two are lifelike, like real footage. The examples are drawings and photos that show the idea. Your model gives every style its own look. Click **Examples with my model** to see that. **Put the first examples back** undoes it.

### Creating your own style

1. Click **Create a style with AI** and type what it should look like, such as "a picture book in watercolour".
2. Did you choose an AI under **Choosing highlights**, such as Ollama? Then it works out your idea. Without an AI the app uses your own words. English works best for that.
3. Click **Create style**. After a while you see three examples, made by your own model.

Not happy? Click **Change** and adjust the description, and then **New examples**.

### Making the video

1. Choose a style.
2. Under **What is there to see?**, describe who or what is in the picture, what happens, and where. English usually works best.
3. Choose the shape, the length, and the quality. Start with **Draft**. That is faster.
4. Click **Create video**. This can take from minutes to much longer, depending on your graphics card. You can close TrendKnip in the meantime. The other computer goes on, and the app fetches the video when you open it again.
5. Click **Edit**. The video has no sound. Add your own voice, a text, or your logo, and save or post it like any other clip.

Does the graphics card have too little memory? Choose **Draft** or a shorter video. On an AMD card you can also start ComfyUI with `run_amd_gpu_enable_dynamic_vram.bat`, with the same ` --listen` in it. If Ollama runs on the same graphics card, wait until it is done: together they may not fit.

**This video was made with AI**: you see this reminder when you post it. YouTube wants you to tell viewers when realistic images were made with AI. Do not show real, recognisable people without their consent.

## Consent of people in the video

Can people be recognised by sight or voice? Then you may need their consent too, besides that of the maker. Ask for it beforehand: before you record, process, or post.

The rules differ per country. Take extra care in the EU and in the US state of Illinois. They have strict rules for data about faces and voices and for recording conversations. The [privacy policy](PRIVACY.md#faces-voices-and-consent) says more about this.

TrendKnip looks for the position of faces on your own computer, to keep people in the frame. The app does not recognise who someone is.

## Choosing and editing clips

![The screen for editing clips, with the clips on the left, the video in the middle, and the transcript and the choices on the right](images/edit.png)

Open your project. The clips are on the left, the best first. The number is a score from 0 to 100. If you chose **Without AI**, the score is about the opening sentence, where the subject ends, and words that often matter. The app does not understand the content then. So always watch and listen yourself.

Next to the number is a word: **Strong**, **Good**, **Fair**, or **Weak start**. It is an estimate, not a promise. Nobody can predict how a clip will do.

### Checking the start

Most people decide in a few seconds whether they keep watching. Under **The first 3 seconds** you read what they hear then.

- Is the start weak? The app says why. Click **Start at the next strong sentence** to skip it. You see beforehand how the clip then begins.
- Does the clip stop too early? Click **End after the point**.
- Click **First 3 seconds** or **Last 3 seconds** to hear only that part.
- Is there a **Text for the screen:**? Click **Show at the start** to put it above the picture for 4 seconds. Leave it out if the captions say the same.
- Did you record an introduction? A viewer then hears that first. The app does not judge your own words, so listen for yourself.

### Choosing a part yourself

Do you know a better part than the app found?

1. Click **Choose a part yourself**, below the list of clips.
2. Look for the place with **Search the text**, or scroll.
3. Click the first word and then **Start here**. Click the last word and then **End here**.
4. Click **Play your part** to listen, and then **Make clip**.

The new clip is at the end of the list. You can change it like any other clip.

If the app says **No strong moment found**, you can do the same there. Did you set a long shortest length? Then the app also offers to choose again from 8 seconds.

### Approving or rejecting

Click **Approve** if you want to use a clip, or **Reject** if you do not. You can only export after approving.

The next new clip then opens by itself. Did you make a mistake? Click **Undo**. Would you rather stay at the same clip? Click the question mark at the top and turn off **Open the next new clip after approving or rejecting**. When you have seen them all, the app offers to export the approved ones.

With more than 10 clips you can choose above the list which ones you see: **All**, **New**, **Approved**, or **Exported**.

To decide about several clips at once, tick the boxes in the list, or hold Shift and click the last one. Then click **Approve** or **Reject** above the list. **Undo** takes back all of them together.

### Changing the start and end

Drag the handles at the ends of the clip, below the video. Or click a word in the **Transcript** and choose **Start here** or **End here**.

### Opening and folding the choices

On the right, below the transcript, are **The first 3 seconds**, **Your own voice**, **Pauses**, **Captions**, **Logo and text on screen**, **Frame**, and **Title**. Click a name to open or fold it. When it is folded you see what you chose. The app remembers which ones you opened.

### Saying something yourself

Your own voice makes a clip more than a copy of someone else's video. Under **Your own voice** you choose where you speak:

- **Before the clip**: an introduction. The first picture of the clip stands still while you speak.
- **Over the clip**: a comment. It starts where the preview stands, so first go to the right place. The sound of the clip goes down while you speak.

![The section for your own voice, with an introduction that is already there and the place to record a comment](images/voice.png)

1. Type what you want to say under **Text to read out**. You can also leave this empty.
2. Click **Record**. The first time, a Mac asks whether TrendKnip can use the microphone. Allow it.
3. Read your text. You see that the microphone is on, and how loud you speak.
4. Click **Stop and keep**. The app writes down what you said, for the captions. This can take a moment.

Then click **Listen** to hear it in the clip. Not happy? Click **Record again**. Click a word below the recording to correct it. You move a comment by dragging its block below the video, or with **Move to here**.

No microphone, or do you have a recording already? Click **Choose an audio file**. A recording can be at most 2 minutes.

Only record yourself, or someone who agreed to it. Some places, such as Illinois and the EU, have strict rules for this.

The app does not hear the microphone?

- On a Mac: open "System Settings", "Privacy & Security", "Microphone", and turn on TrendKnip.
- On Windows: open "Settings", "Privacy & security", "Microphone", and turn on "Let desktop apps access your microphone".

### Taking out silences

The app takes silences of a second or longer out of new clips by itself. To change that, choose one of these buttons under **Pauses**:

- **Leave them**: the clip sounds like the video.
- **Remove long**: silences of a second or longer disappear.
- **Remove all**: silences from half a second disappear too.

A short breath always stays. The app says how much shorter the clip gets, and marks the places in the bar below the video. Clear a box to keep that pause. The arrow next to it plays the place, so you can hear whether it sounds right.

Laughter and music between the words stay, also in a soft recording. When the app is not sure that it hears a pause, it leaves it in. Only a sound that is about as soft as the background noise can disappear, so listen to the places if there is a lot of noise. With loud hum in the recording, some pauses may stay.

The preview can hitch for a moment at a pause; the exported clip does not. To choose something else for all new clips, go to **Settings** → **Exporting**.

### Taking out filler words

If the app finds words such as "um", or a double "I, I", you see "Remove filler words" under **Pauses**. Tick it, and clear a box in the list to keep a word. The arrow plays the place.

The app only offers words that have silence around them, and that are in the transcript. The speech model often leaves "um" out. Then the app does not find it, and you still hear it.

### Correcting a mistake in the captions

1. Double-click the word in the **Transcript**.
2. Type the right word and press Enter.

Does the same word stand in other clips too, such as a name? Then the app says so. Click **Correct everywhere** to correct them all. Clips you already exported are then out of date, so export them again.

If you leave the box empty, the word disappears from the captions. The sound does not change.

### Changing how the captions look

Choose a style under **Captions** and move the **Height** up or down. **Default** resets the height.

Shorts, Reels, and TikTok put their own buttons and text over your video. The captions of a new clip stand above that, and above the face, or above a picture that is shown small, if they would cover it. Tick **Show where apps put their buttons** to see those places in the preview; they are never in the exported clip. If a caption is in the wrong place, click **Move them above it**. A style of your own stays where you put it.

### Showing a logo or a text

Under **Logo and text on screen** you turn **Logo in this clip** on or off. Without a logo you see **Add a logo** there.

For a text at the top of the picture, choose **First 4 seconds** or **Whole clip**. You see the title of the clip, unless you type something else. The text and the logo never cover the captions.

### Framing someone better

Choose one of these buttons under **Frame**:

- The clips open as soon as they are found. The app then looks for the faces in each clip. Until that is done you see the centre of the picture. The clip you open goes first, and you can already approve and export it.
- **Automatic**: the frame follows whoever is speaking. If two people talk at the same time and do not fit in the frame together, you see the whole picture. You also see all of a slide, and of a wide shot in which it is not clear who is talking.
- **Centre**: the frame stays in the middle.
- **Choose**: drag the picture to the right place.
- **Whole picture**: everything fits in the clip, with a blurred background.

The app is sometimes wrong about who is speaking. Use **Choose** then. After an update of the app, a clip keeps the frame it had. For a new one, click **Centre** and then **Automatic**. Above these buttons you choose between vertical (9:16), square (1:1), and wide (16:9).

### Choosing a title

Under **Title** you choose one of the suggestions, or type your own title above the video. The app warns you if a title seems cut off, gives away the ending, or is long.

### Undoing a mistake

Click the curved arrows at the top to undo something or to do it again. The app saves everything by itself.

### Working faster with the keyboard

| Key | What happens |
|---|---|
| Space | **Play or pause** |
| ← and → | One second back or forward |
| ↑ and ↓ | Previous or next clip |
| Shift ↑ and Shift ↓ | Select several clips |
| Ctrl A, on a Mac ⌘ A | **Select all clips** |
| Esc | **Clear the selection** |
| I | **Start the clip here** |
| O | **End the clip here** |
| A | **Approve**, all selected clips if there are any |
| X | **Reject**, all selected clips if there are any |
| Ctrl Z, on a Mac ⌘ Z | **Undo** |
| Shift Ctrl Z, on a Mac Shift ⌘ Z | **Redo** |
| S | Select this clip, or not |
| ? | Show all shortcuts |

## Saving a clip as a file

1. Approve the clip.
2. Click **Export clip**.
3. When the clip is ready, click **Show in Finder** (Mac) or **Show in Explorer** (Windows).

Your clips are in the folder `TrendKnip` with your videos. **Publish** shows the full path at the top, with **Open folder**. Did you use TrendKnip before version 0.1.2? Then they are still in the hidden TrendKnip folder, and the app offers once to put new clips with your videos.

Under **Export options** you choose another folder. Turn on **Also make a subtitle file** there if you need the captions separately too. More choices, such as the file name and the sound level, are under **Settings** → **Exporting**.

If you change the clip later, click **Export again**. The old file stays.

### All approved clips at once

Click the button "Export all approved clips" below the list. The number shows how many clips it will export. Clips that you exported before and did not change are skipped. A change is also another logo, text on screen, choice for pauses, or recording of your voice. If one clip fails, the others go on. **Cancel all** stops everything that is not ready yet.

## Posting a clip yourself

You do not need another service for this.

1. Open **Publish**. If Postiz is connected, click **Post yourself** there.
2. Under **Texts for**, choose where you post the clip.
3. Click **Show file** and drag the file to the website or app of your channel.
4. Click **Copy title** and paste it. Do the same with **Copy text and hashtags**. The credit is already in it. Under **View or change the texts** you can write your own, and the app remembers that.
5. Click **I have posted it** and choose the day. The app only remembers this. The clip then appears under **Calendar**, and a clip on YouTube also with its date under **Results**.

If you change the clip after that, the app says that the clip online is the one from before the change.

## Posting a clip through Postiz

Postiz is a separate program that posts to your channels, such as YouTube, TikTok, and Instagram. It runs on a server of your own, or of someone you know. It is optional: you can also [post your clips yourself](#posting-a-clip-yourself).

### Connecting Postiz, once

1. Add your channels in Postiz.
2. In TrendKnip, go to **Settings** → **Postiz**.
3. Fill in the address of your Postiz under **Address**.
4. Copy the key in Postiz. You find it under "Settings", "Developers", "Public API".
5. Paste it under **Postiz key** and click **Save**.
6. Click **Test connection**.

### Preparing a post

![The Publish screen, with two clips, channels, and on the right when each clip goes online](images/publish.png)

1. Open **Publish** and choose one or more approved clips.
2. Under **Channels**, choose where they go.
3. Under **Texts**, check the title, text, and hashtags. The app fills in a suggestion, and you can choose another title below it. **Adjust** gives a channel its own text.
4. Do you use material from someone else? Then answer **What do you add yourself?** and check the credit.
5. Look at **Settings per channel**. For YouTube, **Only you (private)** is already selected.
6. Choose **Draft**, **Schedule**, or **Post now**, as in the table below.
7. Click the button below, such as **Prepare draft**. Leave the app open until everything is sent.

| Choice | What happens |
|---|---|
| **Draft** | The post is ready in Postiz. Nothing goes online. |
| **Schedule** | Postiz posts at the moment you choose. TrendKnip does not have to be open then. |
| **Post now** | The post goes online right away, after you confirm once more. |

Start with a draft. Then you can check in Postiz whether everything is right.

### Spreading several clips

Choose two or more clips and **Schedule**, with the date and time of the first clip. Under **Order and spreading** you choose:

- how far apart they go online: one per day, one every two days, or on the weekdays you choose;
- the order, with the arrows;
- **This is a series**, which puts "Part 1 of 3" after the title.

All dates are in view before you send anything. You can change each one.

### Sending viewers to your full video

Is the clip from a video on your own channel? In YouTube Studio, open the Short under "Content" and choose your full video under "Related video". You need the advanced features of YouTube for this.

### Learning from your results

Under **Publish**, click **Results** and fill in what YouTube Studio shows for each clip. The screen explains where to find the figures. Fill in what you know. Enter takes you to the next clip.

From 20 clips with figures, the app compares your own clips, for example those that open with a question and those that do not. It looks at each clip as it was when you exported it, also if you changed it later. After that it compares again with every 10 clips more.

The app is strict, because chance also gives differences. It often says that there is too little to say, or no clear difference. There can still be a small one. A clear difference does not prove a cause either.

The figures stay on your computer.

### Seeing what is planned

Under **Publish**, click **Calendar**. **Refresh status** asks Postiz what is online already.

### When one channel fails

The other posts are fine. Click **Try again** at the post that failed. The app first checks whether the post is in Postiz already. If it says **Unclear**, look in Postiz and on your channel yourself. Then choose what is right.

### TikTok and your server

Has TikTok not approved the app of your own Postiz server yet? Then your posts are only visible in private. At most 5 users can post per 24 hours, with accounts that are set to private.

### Why does the app ask what I add?

YouTube and Facebook give less reach to channels that mostly repost videos of others. An explanation, criticism, or your own reaction helps, but gives no guarantee.

## Better highlights with AI

Without AI the app looks at how a part opens, where its subject ends, and words that often matter. Expect to adjust or skip most clips then: in our test with 12 real recordings, 14% of the clips were right as they were. An AI looks at what is said, finds stories better, and writes titles. Both only offer parts that stand out. If there are none, the app says so. Then try a video with a story, a question, or clear advice. Without AI it works best when the speaker pauses between subjects. Otherwise use an AI, or choose a part yourself. Go to **Settings** → **Choosing highlights**. The top always shows what the next analysis uses.

| Choice | What leaves your computer |
|---|---|
| **Without AI** | Nothing |
| **Your own AI, at home (Ollama)** | Nothing with Ollama on this computer. With Ollama on another computer, the text goes to that one |

### Keys that the app no longer uses

Earlier versions could use other services. If a key for one of those is still stored, you see **Keys that the app no longer uses** at the top of **Choosing highlights**. Click **Remove** to delete it.

### Using Ollama

1. Choose **Your own AI, at home (Ollama)** and click **Get Ollama**.
2. Install and start Ollama. In TrendKnip, click **Check again**.
3. Click **Download another model** and enter the name of a model. Take one that is smaller than the memory of your computer.

Ollama can also run on another computer in your home, for example as an add-on of Home Assistant. Choose **On another computer in my network** and fill in its name or number, such as `homeserver` or `192.168.1.20`. The app adds the rest, and says right below it whether Ollama answers. The text of your video then goes to that computer. Ollama itself asks for no password, so only use it in your own network. If TrendKnip says that two settings of Ollama do not fit together, set `OLLAMA_FLASH_ATTENTION` to 1 there and start Ollama again.

While the AI works, the app says which part of the video it is thinking about. On a computer without a fast graphics card that can take minutes per part. If Ollama does not answer when you want to start, the app says so first. You then choose **Fix this** or **This time without AI**.

Ollama also offers models that run on its own servers. TrendKnip does not use those, because your text would leave your computer.

### Telling the AI what to look for

Go to **Settings** → **Clips**. Fill in **What is your channel about?** in a few words, and enter something under **What should the AI look for?** For example: mostly funny moments. Here you also choose how long clips may be and how many you get per video.

## Changing how the app looks

![The screen for editing a theme, with a preview](images/theme.png)

Go to **Settings** → **Appearance**. There you choose the language and a theme: **Montage**, **Daylight**, or **High contrast**. With **Follow your computer** the app changes between light and dark along with your computer.

### Making your own theme

1. Click **Edit a copy** at a theme.
2. Choose your colours, **Round corners**, and **Text size**. The whole app shows your changes right away.
3. Does the app report too little contrast? Click the suggested colour.
4. Click **Save theme**.

### Sharing a theme

Click **Export** at your own theme and send the file to someone else. They click **Import theme**. **Restore default themes** goes back to the themes of the app. Your own themes are kept.

## Making your own caption styles

There are four styles: **Big and bright**, **Karaoke**, **Calm at the bottom**, and **In a box**.

1. Go to **Settings** → **Captions**.
2. Click **Edit a copy** at a style.
3. Choose the font, the size, the colours, and how the spoken word stands out. You see a preview right away.
4. Click **Save style**.

The style you choose here is for new clips. You can always choose another one per clip. You share styles just like themes, with **Export** and **Import style**.

## Putting your logo in every clip

1. Go to **Settings** → **Logo**.
2. Click **Choose a logo** and choose a PNG file, preferably with a transparent background.
3. Choose the size, the corner, the opacity, and the distance to the edge. The example shows the edges where TikTok, Reels, and Shorts put their buttons. Your logo stays out of them.

Turn off **Logo in every clip** if you only want the logo in some clips. Clips you already exported do not change. To add the logo to all of them, open the project and click "Export all approved clips".

## Updating TrendKnip

At the bottom of the menu you see which version you have. Click it to open **Settings** → **Updates**.

The app looks for a new version when it starts and then once a day. If there is one, a button with the new version appears in the top right corner of every screen.

1. Click the button, for example "Download update 0.1.2". A window opens and the download starts. You also see what is new.
2. Click **Close** if you want to go on working. The download goes on, and the button in the corner shows how far it is. **Cancel download** stops it.
3. When the download is done, click **Install update**. TrendKnip closes, installs the update, and opens again. Click **Later** if it does not suit you now. The button stays.

If TrendKnip is still busy, it says with what. Click **Install when finished** if the update may be installed right after that. Your projects are kept.

Do you want to look yourself? Click **Look for updates** under **Settings** → **Updates**.

If you see **Updates are not set up in this version.**, you get a new version as a file. Install it over the old one. On a Mac, quit TrendKnip first and choose to replace it when you drag.

### Going back to an older version

Usually you can install an older version over the newer one. If the newer version changed your data, the older one says so when it starts. Then install the newer version again. Your projects are safe.

The app also shows where the copy of your data from before the update is. Only use it if you accept that you lose everything you did after the update:

1. Quit TrendKnip and open the TrendKnip folder. On a Mac: `~/Library/Application Support/TrendKnip`. On Windows: `%APPDATA%\TrendKnip`.
2. Move all files whose names start with `trendknip.db` to another folder, and keep them.
3. Copy the file the app named from the folder `backups` to the TrendKnip folder and rename it to `trendknip.db`.

### Updating the download program

If the app fetches videos from YouTube, the download program has its own updates on the same screen. If a new version of it does not work well, click **Previous version**.

## Freeing up space

**Settings** → **Storage** shows how much space the app uses.

- You delete a video under **Projects** with **Delete**. Your own file and the clips you exported stay.
- The app cleans up the copy of a video by itself, once you have exported a clip from it and then have not used it for 14 days. Your clips and texts are kept. Change this under **Settings** → **Importing**.
- The app never cleans up a video you created by itself, because there is no original elsewhere. ComfyUI keeps its own copy in its folder `output`, until you delete it there.
- You delete a speech model you do not use under **Settings** → **Transcription**.

Do you see **The video file was cleaned up**? Click **Choose file** and choose the same video again. Then you can watch and export again.

Do not delete files from the TrendKnip folder yourself. The app will no longer find them.

## When something does not work

| What happens | What you can do |
|---|---|
| The Mac does not open the app | Follow steps 3 to 6 of [Installing on a Mac](#installing-on-a-mac). |
| Windows blocks the app | See [Installing on Windows](#installing-on-windows). |
| **The part that processes video did not start.** | Click **Try again**. A virus scanner can slow down the first start. If it keeps failing, install TrendKnip again. |
| Discover stays empty | Click **Test key** under **Settings** → **Trends** and follow the message. Also check whether filters are on. |
| Today's searches are used up | Wait until the time the app mentions. Delete or pause topics if this happens more often. |
| YouTube does not release a video | Click **Choose file**. Also check under **Settings** → **Updates** whether there is a new version of the download program. |
| The app finds no clips | Choose a shorter length under **Settings** → **Clips**, or another way under **Choosing highlights**. In a video without speech the app finds nothing. |
| The search takes long | Choose a smaller model under **Settings** → **Transcription**. It does make more mistakes. |
| There are many mistakes in the text | Choose a larger model or set the **Spoken language**. You correct single words in the transcript. |
| The wrong person is in the frame | Under **Frame**, choose **Choose** or **Whole picture**. |
| Your key was not stored or removed | Unlock the keychain of your computer and try again. |
| The app asks for a key again | You changed the address. A key only goes to the server you entered it for. Paste the key for the new address, or go back to the old one. |
| Your computer has too little space | See [Freeing up space](#freeing-up-space). |
| ComfyUI cannot be reached | Check that the other computer is on and that ComfyUI was started with `--listen`. Also check the firewall of that computer, and the address under **Settings** → **Graphics card**. |
| Footage from your graphics card fails | Try the template Wan 2.2 5B in ComfyUI itself. Its window says what goes wrong. |
| Postiz cannot be reached | Check your internet connection. Check the address of your server. |
| You cannot choose a channel | Connect it again in Postiz and then refresh the list of channels. |

### Asking for help

Go to **Settings** → **About** and click **Create error report**. Read the file yourself first. It holds no keys, transcripts, or titles. You decide who gets it. The app sends nothing.

## Removing TrendKnip

The app and your data are separate. If you only remove the app, your projects are kept for later.

### First, if you also want to delete your data

1. Move clips you want to keep to another folder. Under **Settings** → **Exporting** you see where they are. If that is inside the TrendKnip folder, they would be deleted too.
2. Remove your keys under **Settings**, in **Trends**, **Choosing highlights**, and **Postiz**.
3. Also revoke the keys on the websites where you made them.
4. Under **Settings** → **Storage**, click **Show folder**. Then you know which folder you will delete.
5. Quit TrendKnip. If the icon is still in the menu bar or the system tray, choose **Quit TrendKnip** there.

### On a Mac

1. Drag TrendKnip from the Applications folder to the Trash.
2. Do you also want to delete your data? Open Finder, choose "Go", "Go to Folder", and enter: `~/Library/Application Support`. Delete the folder `TrendKnip` there.
3. Also look in `~/Library/WebKit`, `~/Library/Caches`, and `~/Library/Saved Application State`. Delete everything there with `app.trendknip.desktop` in its name. It holds small data of the window.
4. Delete your keys if you did not do that in the app, see below.

### On Windows

1. Open "Settings", "Apps", "Installed apps". Find TrendKnip and choose "Uninstall".
2. Only tick "Delete the application data" if you want to lose everything: your projects, settings, keys, and the clips in the TrendKnip folder. Clips you exported to a folder of your own stay.
3. Did you not tick it, and do you want to delete your data after all? Open File Explorer, type `%APPDATA%` in the address bar, and press Enter. Delete the folder `TrendKnip` there. Then delete your keys, see below.

### Forgot your keys?

Search for "TrendKnip" in the app "Keychain Access" (Mac) or under "Windows Credentials" in "Credential Manager" (Windows), and delete what you find.

What you have posted or prepared through Postiz, you delete in Postiz or on the channel itself.

## More information

- [Privacy policy](PRIVACY.md): what stays on your computer and what goes to which service. In the app you find it under **Settings** → **About**.
- [YouTube Terms of Service](https://www.youtube.com/t/terms)
