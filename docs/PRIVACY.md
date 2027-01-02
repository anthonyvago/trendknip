# TrendKnip privacy policy

Version of 2 January 2027. [Nederlandse versie](PRIVACY.nl.md)

> This is not legal advice. No lawyer has checked this text.

## In short

- TrendKnip runs on your own computer. There is no TrendKnip account and no TrendKnip server.
- TrendKnip does not track what you do and never sends an error report by itself.
- The components from other makers in the app send no usage data either. See [Components from other makers](#components-from-other-makers).
- Your videos stay on your computer until you send a clip through Postiz.
- No AI company gets anything of you. If you choose Ollama on another computer, the text of what is said goes to that computer, together with what you filled in about your channel and your wishes. Sound does not, and pictures only of the examples you give under Inspiration, after you agreed to that separately.
- For a video from a prompt, your prompt, your wishes, the names of your characters, and the stories of the other videos of that prompt go to the AI that you chose. The voice that reads the story runs on your own computer, so the text stays there.
- From the first start on the app gets the voices for videos from Hugging Face, without a question. You can switch that off. Hugging Face then sees your IP address, and nothing of your videos or texts.
- If you have a video made from a text, your description goes to the ComfyUI program that you set up in your own network.
- The app looks for faces to keep people in the frame. It does not recognise who someone is.

## TrendKnip uses YouTube

TrendKnip uses the **YouTube API Services** to show videos under **Discover**. By using TrendKnip you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). The [Google Privacy Policy](https://policies.google.com/privacy) explains how Google handles data.

The app does not ask for access to your Google or YouTube account. It only uses the key you create yourself, so it sees no private data from that account.

## What is stored on your computer

| What | Why | How long |
|---|---|---|
| Copies of your videos | To make clips | Until you delete the project. Once you have exported a clip, the app deletes the copy earlier: when you have not used the video for 14 days. Choosing or fetching the video, an analysis, and an export all count as use. You can change this under **Settings**, **Importing**. |
| Transcript, clips, titles, and positions of the frame | To edit | Until you delete the project |
| Descriptions of videos you have made, and your own styles with their examples | To make them, and to use them again | Until you delete the project or the style. Both are removed from the backups too. |
| Exported clips | For you | Until you delete them yourself |
| Prompts, stories, voices, and pictures of videos from a prompt | Making the video and changing it later | Until you delete the prompt. The project with the clips stays |
| Recordings of your own voice, and the text of what you say | To put them in a clip, with captions | Until you delete the project. A recording that no clip uses goes at the next start of the app, once it is a day old. |
| A copy of your logo | To put it in your clips | Until you remove or replace it |
| Your choice per video: the right you have, your note, the credit, and what you add yourself | To look up why you were allowed to use the video | Until you delete the project |
| Posts, also those you say you posted yourself: text, channel, time, status, and what you add yourself to the material of others | Calendar, and preventing duplicate posts | Until you delete the post |
| Texts you changed for posting a clip yourself | Copying them again | Until you go back to the suggestion or delete the project |
| Figures from YouTube Studio that you fill in yourself, and what the clip was like | Comparing your own clips | Until you empty the fields or delete the project |
| Data from YouTube about videos and channels | Discover | At most 30 days without a refresh, see [below](#data-from-youtube) |
| Links you paste, with the title, maker, length, and licence | To show what a link leads to, and to make a project of it | A day if you make no project of it. Otherwise the project keeps the title, link, your choice of rights, and the credit until you delete it, and the rest for 30 days at most. Never in a backup. |
| Videos from a prompt: your prompt, the stories, and where your own footage is. Your footage itself is not copied. | To make the videos, and to change them later | Until you delete them |
| Free videos of Pexels and Pixabay | To use them again without fetching them again | 30 days without use, and at most 3 GB. Answers to searches a day. |
| Pictures an AI made for you | Only from earlier versions: the app no longer makes these | As long as a video uses them |
| Videos an AI made for you | Only from earlier versions: the app no longer makes these | As long as a video uses them |
| Settings, themes, speech models | To make the app work | Until you delete them |
| Log files | To find errors | New ones replace the oldest, about 8 MB at most in total |
| Backups of the database | Recovery when an update goes wrong. They hold your projects, choices, and posts. | The last five. A project you delete is removed from the backups too. A post you delete can stay in a backup until newer backups replace it. |

All of this is in one folder:

- **Mac:** `~/Library/Application Support/TrendKnip`
- **Windows:** `%APPDATA%\TrendKnip`

If you export to another folder, your clips are there. The window of the app also keeps small data in a folder of its own, such as the volume and the colours of your theme. The YouTube player can store data there too.

The app does not write keys, transcripts, or titles to the log files. A filter removes keys, names of files and folders, and the text of unexpected errors that would end up there anyway.

## Where your keys are

Your keys are in the secure storage of your computer: **Keychain** on a Mac, **Credential Manager** on Windows. If that fails, the app tells you and does not store the key. The app never shows a stored key again. Each key only goes to the server you entered it for. If you fill in another address, the app does not send the stored key there. It asks for a new one. If a key cannot be removed, the app tells you.

## Which service receives what

Every service the app connects to sees your IP address. The table shows what else it receives.

| Service | When | What |
|---|---|---|
| **YouTube Data API** (Google) | Only with a YouTube key. When you test your key, when Discover updates, when you add a channel, and for the lists of countries and categories. | Your key, the country, the language, the category, your topics, and the channels you follow. Also the videos you save and the channels you hide, to refresh their data. |
| **YouTube thumbnails** (Google, `i.ytimg.com`) | When videos under Discover come into view | Which thumbnails the app loads |
| **YouTube player** (Google, `youtube-nocookie.com`) | When you open the page of a video | Which video you open, your language, and that you use TrendKnip. If you play the video, YouTube also collects data about viewing. YouTube can show ads and store data in the window, for example with cookies. |
| **YouTube, through yt-dlp** | Only if you turn on **Fetch videos with yt-dlp**. When you look up a YouTube link that Discover does not know, and when you have chosen a right and click **Find highlights** | Which video you look up or download. Your key and your Google account are not included. |
| **The website of a link you paste** | Only if you turn on **Fetch videos with yt-dlp**. When you look up the link, and when you have chosen a right and click **Find highlights** | The address you pasted, and which video you download. The app connects to that website itself and to the servers it gets its video from, which can belong to others. The app sends no cookies from your browser and no login. The privacy rules of that website apply. |
| [**Pexels**](https://www.pexels.com/privacy-policy/) and [**Pixabay**](https://pixabay.com/service/privacy/) | Only with a key of that website, and when you allow it as a source of pictures for a video from a prompt | Your key, at most five words about each picture, and which video the app fetches. Not the story, your prompt, or your own footage. |
| **Ollama**, a program on your own computer or on another one of yours | If you choose it. The text is only sent once you have started an analysis, or a video from a prompt. Is Ollama on another computer, then the app first says so and names that server. It also asks Ollama for the list of models. | The text of the transcript, what your channel is about, your own wishes, and the clip length and number of clips you want, or your prompt. No sound or video title. For an example under Inspiration: one small picture with at most four moments of it, and to another computer only after you agreed to that. People in it can be recognisable. Ollama also offers [cloud models](https://docs.ollama.com/faq). TrendKnip does not use those. |
| **The website of a link under Inspiration** | When you add the link. Not for YouTube: of a YouTube link the app only opens the player | The address. The app fetches the page and the picture that the page offers for previews, without cookies or a login |
| **ComfyUI** | Only if you enter its address. When you test the connection, and when you have a video or the examples of a style made | The description of the video and of the style. The app only accepts an address on your own computer or in your own network. ComfyUI keeps a copy of the description and the video in its own folder. TrendKnip does not delete those. |
| [**Hugging Face**](https://huggingface.co/privacy) | From the first start on, without a question: the app gets the voices for videos from there. You can switch that off under **Settings**, **Videos from a prompt**. Also when you download a speech model, or when one is still missing during an analysis | Your IP address and which files you get. The files can come from `huggingface.co` and its servers for large files (`*.hf.co`). Never your text |
| **Google storage** (`storage.googleapis.com`) | When the app downloads the model that finds faces | Which file you download |
| [**PyPI**](https://policies.python.org/pypi.org/Privacy-Notice/) | Only if fetching with yt-dlp is on: when checking for and installing a new yt-dlp, automatically at most once a day. You can turn the automatic check off. | Which version the app requests |
| **The Postiz server** whose address you enter | When you test the connection, load channels, send posts, and refresh the calendar | Your key, the clip, text, title, time, and channel settings, and an identifier per post. The app also retrieves the status of posts in Postiz. Postiz passes your post on to the channel you choose, such as TikTok or YouTube. |
| **Updates of TrendKnip**, through [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) | At the start and then daily, and when you check yourself. You can turn the automatic check off. If the app says that updates are not set up, it does not make this connection. | Which file the app requests |

If you click a link in the app, it opens in your own browser. The rules of that website apply there. During installation, Windows can download a component from Microsoft, WebView2, if it is missing.

The makers of TrendKnip receive none of this data.

### Components from other makers

The components in the app send no usage data. One of them, ONNX Runtime by Microsoft, does so by default, so TrendKnip turns that off every time it starts. The app looks for faces on your own computer, only to choose the frame. It does not recognise who someone is.

## Data from YouTube

- The app refreshes data from YouTube, or deletes it if that did not succeed within 30 days.
- A project you make from a YouTube video keeps the title, the link, your choice of rights, and the credit until you delete the project. The credit can hold the name of the channel. The project shows the channel only as long as Discover knows the video, or for 30 days at most if you pasted a link.
- Your own choices, such as which video you have hidden, stay with only the ID of the video or channel.
- The backups of the database do not hold this data, except what a project keeps.

## Faces, voices, and consent

- **Faces:** a model on your computer looks for the position of a face and its mouth. The app uses this only to choose the frame. It does not build a profile of a face, compare faces, or look up a name for a person.
- **Voices:** the app turns speech into text on your computer. It does not recognise speakers.
- **Your own voice:** you can record yourself for a clip. The microphone is only on between **Record** and **Stop and keep** or **Cancel**, and the app shows that. The recording and its text stay on your computer. Your voice only leaves it in a clip that you export and share. Only record yourself, or someone who agreed to it.

**You are responsible for the consent of people who can be recognised by sight or voice.** Arrange it before you record, process, or publish.

Take extra care in these places:

- **Illinois (US)** has a separate law for [biometric data](https://ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004), including scans of face geometry. There is also a [law on recording private conversations](https://www.ilga.gov/Documents/legislation/ilcs/documents/072000050K14-2.htm), which can require the consent of everyone involved.
- **The EU** gives extra protection to biometric data used to identify someone ([Article 9 GDPR](https://gdpr-info.eu/art-9-gdpr/)). Picture and sound of recognisable people can be personal data even without identification.

Whether these laws apply to your video depends on your situation. Ask a lawyer when in doubt.

## Deleting data

| What | How |
|---|---|
| A project | **Projects**, **Delete**. This deletes the copy of the video, the transcript, the clips, the figures you filled in, recordings of your voice, and your choice of rights, also from the backups. Exported clips and posts for Postiz stay. |
| Data from YouTube | **Settings**, **Trends**, **Delete all YouTube data**. This deletes the list, saved and hidden videos, followed and hidden channels, and the channel name in your projects, also from the backups. Your topics, key, and projects stay, with the title, link, and credit. Nothing changes on YouTube itself. |
| A key | **Settings**, at the service, **Remove**. Then revoke it at the service as well. For YouTube you do that in [Google Cloud](https://console.cloud.google.com/apis/credentials). |
| A video you had made | **Projects**, **Delete**. This deletes the description too. If making it failed: **Create**, **With your graphics card**, **Remove**. Delete the copy of ComfyUI in its own folder `output`. |
| A style of your own | **Create**, **With your graphics card**, at the style, **Delete** |
| A speech model | **Settings**, **Transcription**, **Delete** |
| A post for Postiz | **Publish**, at the post, **Delete** |
| Log files | They are in the folder `logs` within the TrendKnip folder. Quit the app before you delete them. |
| Everything | See [Deleting everything](#deleting-everything) |

### Deleting everything

If you only remove the app, your data stays on your computer. Do this in the given order:

- **Clips:** move the clips you want to keep to another folder. If you did not choose a folder, they are in the folder `exports` within the TrendKnip folder.
- **Keys:** open **Settings** and click **Remove** at every key: the YouTube key, Pexels, Pixabay, Postiz, and under **Choosing highlights** any keys that the app no longer uses. Then revoke the keys on the websites where you made them.
- **Quit:** quit TrendKnip. If the icon is still in the menu bar or the system tray, choose **Quit TrendKnip** there.

**On a Mac**

- Drag TrendKnip from the Applications folder to the Trash.
- Open Finder, choose "Go", "Go to Folder", and enter `~/Library/Application Support`. Delete the folder `TrendKnip` there.
- Do the same in `~/Library/WebKit` and `~/Library/Caches`. If you see a folder `app.trendknip.desktop` there, delete it.
- Empty the Trash.
- Forgot a key? Search for "TrendKnip" in the app "Keychain Access" and delete what you find.

**On Windows**

- Open "Settings", "Apps", "Installed apps". Find TrendKnip and choose "Uninstall". Tick "Delete the application data".
- Open File Explorer, type `%APPDATA%` in the address bar, and press Enter. Delete the folder `TrendKnip` there.
- Type `%LOCALAPPDATA%` in the address bar and press Enter. If you see a folder `app.trendknip.desktop` there, delete it.
- Empty the Recycle Bin.
- Forgot a key? Open "Credential Manager", "Windows Credentials", search for "TrendKnip", and delete what you find.

Clips and error reports that you saved in another folder, you delete there.

TrendKnip does not use a permission of your Google account. That is why you will not find the app on the [Google page with connected apps](https://security.google.com/settings/security/permissions).

What you have sent to Postiz, a channel, or, with an earlier version, an AI service, you delete there yourself. Their own rules apply.

## Error report

With **Create error report** the app saves a text file. It holds versions, your system, settings, and messages. Keys, transcripts, titles, and folder names are left out. Read the file before you share it. The app does not send it.

## Changes

If the app changes what it stores or sends, this text changes with it. The date is at the top.

<!-- OWNER: fill in the contact address for privacy questions here, before a public release. See DECISIONS.md. -->
