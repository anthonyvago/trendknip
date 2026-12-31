# TrendKnip privacy policy

Version of 30 December 2026. [Nederlandse versie](PRIVACY.nl.md)

> This is not legal advice. No lawyer has checked this text.

## In short

- TrendKnip runs on your own computer. There is no TrendKnip account and no TrendKnip server.
- TrendKnip does not track what you do and never sends an error report by itself.
- Two components from other makers do send technical usage data to Google and Microsoft. This holds no picture, sound, or text of your videos. See [Components from other makers](#components-from-other-makers).
- Your videos stay on your computer until you send a clip through Postiz.
- If you choose an AI service, the text of what is said goes to that service. Picture and sound do not.
- The app looks for faces to keep people in the frame. It does not recognise who someone is.

## TrendKnip uses YouTube

TrendKnip uses the **YouTube API Services** to show videos under **Discover**. By using TrendKnip you agree to the [YouTube Terms of Service](https://www.youtube.com/t/terms). The [Google Privacy Policy](https://policies.google.com/privacy) explains how Google handles data.

The app does not ask for access to your Google or YouTube account. It only uses the key you create yourself, so it sees no private data from that account.

## What is stored on your computer

| What | Why | How long |
|---|---|---|
| Copies of your videos | To make clips | Once you have exported a clip, the app cleans up the copy when you have not used the video for 14 days. If you export nothing, it stays until you delete the project. You can change this under **Settings**, **Importing**. |
| Transcript, clips, titles, and positions of the frame | To edit | Until you delete the project |
| Exported clips | For you | Until you delete them yourself |
| Your choice per video: the right you have, your note, and the credit | To look up why you were allowed to use the video | Until you delete the project |
| Posts for Postiz: text, channel, time, status, and what you add yourself to the material of others | Calendar, and preventing duplicate posts | Until you delete the post |
| Data from YouTube about videos and channels | Discover | At most 30 days without a refresh, see [below](#data-from-youtube) |
| Settings, themes, speech models | To make the app work | Until you delete them |
| Log files | To find errors | New ones replace the oldest, about 8 MB at most in total |
| Backups of the database | Recovery when an update goes wrong | The last five |

All of this is in one folder:

- **Mac:** `~/Library/Application Support/TrendKnip`
- **Windows:** `%APPDATA%\TrendKnip`

If you export to another folder, your clips are there. The window of the app also keeps small data in a folder of its own, such as the volume and the colours of your theme. The YouTube player can store data there too.

The app does not write keys, transcripts, or titles to the log files. A filter removes keys that end up in an error message anyway.

## Where your keys are

Your keys are in the secure storage of your computer: **Keychain** on a Mac, **Credential Manager** on Windows. If that fails, the app tells you and does not store the key. The app never shows a stored key again. Each key only goes to the server you entered it for. If you fill in another address, the app does not send the stored key there. It asks for a new one. If a key cannot be removed, the app tells you.

## Which service receives what

Every service the app connects to sees your IP address. The table shows what else it receives.

| Service | When | What |
|---|---|---|
| **YouTube Data API** (Google) | Only with a YouTube key. When you test your key, when Discover updates, when you add a channel, and for the lists of countries and categories. | Your key, the country, the language, the category, your topics, and the channels you follow. Also the videos you save and the channels you hide, to refresh their data. |
| **YouTube thumbnails** (Google, `i.ytimg.com`) | When videos under Discover come into view | Which thumbnails the app loads |
| **YouTube player** (Google, `youtube-nocookie.com`) | When you open the page of a video | Which video you open, your language, and that you use TrendKnip. If you play the video, YouTube also collects data about viewing. YouTube can show ads and store data in the window, for example with cookies. |
| **YouTube, through yt-dlp** | Only if you turn on **Fetch videos with yt-dlp**, choose a right, and click **Find highlights** | Which video you download. Your key and your Google account are not included. |
| **AI service**: [Anthropic](https://www.anthropic.com/legal/privacy), [OpenAI](https://openai.com/policies/privacy-policy/), [Google](https://policies.google.com/privacy), or another service whose address you enter | The text is only sent once you have chosen that service, confirmed the notice for that server, and started an analysis. If you have stored a key for that service, or the address is in your own network, the app also requests the list of models. | Your key, the text of the transcript, your own wishes, and the clip length and number of clips you want. No picture, sound, or video title. |
| **Ollama** | If you choose it | The same as with an AI service, but to the Ollama program on your own computer. Ollama also offers [cloud models](https://docs.ollama.com/faq). TrendKnip does not use those. If you enter the address of another computer, the text goes there. The app warns you first, also when that computer is in your own network. |
| [**Hugging Face**](https://huggingface.co/privacy) | When you download a speech model, or when it is still missing during an analysis | Which model you download |
| **Google storage** (`storage.googleapis.com`) | When the app downloads the model that finds faces | Which file you download |
| [**PyPI**](https://policies.python.org/pypi.org/Privacy-Notice/) | Only if fetching with yt-dlp is on: when checking for and installing a new yt-dlp, automatically at most once a day. You can turn the automatic check off. | Which version the app requests |
| [**Postiz**](https://postiz.com/privacy-policy) or your own Postiz server | When you test the connection, load channels, send posts, and refresh the calendar | Your key, the clip, text, title, time, and channel settings, and an identifier per post. The app also retrieves the status of posts in Postiz. Postiz passes your post on to the channel you choose, such as TikTok or YouTube. |
| **Updates of TrendKnip**, through [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) | At the start and then daily, and when you check yourself. You can turn the automatic check off. If the app says that updates are not set up, it does not make this connection. | Which file the app requests |

If you click a link in the app, it opens in your own browser. The rules of that website apply there. During installation, Windows can download a component from Microsoft, WebView2, if it is missing.

The makers of TrendKnip receive none of this data.

### Components from other makers

| Component | When | What |
|---|---|---|
| **MediaPipe** by Google finds the position of faces | When the app chooses a frame | Google receives data about the use and speed of this component, such as how many times it has run and the kind of system. Google states that pictures stay on your computer. MediaPipe has no switch to turn this off. |
| **ONNX Runtime** by Microsoft finds silences before speech becomes text | When the app turns speech into text | By default this component is set to send usage data to Microsoft, with a random identifier of your computer. |

Picture, sound, transcripts, and titles are not included.

## Data from YouTube

- The app refreshes data from YouTube, or deletes it if that did not succeed within 30 days.
- A project you make from a YouTube video keeps the title, the link, your choice of rights, and the credit until you delete the project.
- Your own choices, such as which video you have hidden, stay with only the ID of the video or channel.
- The app leaves this data out of the backups of the database.

## Faces, voices, and consent

- **Faces:** a model on your computer looks for the position of a face and its mouth. The app uses this only to choose the frame. It does not build a profile of a face, compare faces, or look up a name for a person.
- **Voices:** the app turns speech into text on your computer. It does not recognise speakers.

**You are responsible for the consent of people who can be recognised by sight or voice.** Arrange it before you record, process, or publish.

Take extra care in these places:

- **Illinois (US)** has a separate law for [biometric data](https://ilga.gov/legislation/ilcs/ilcs3.asp?ActID=3004), including scans of face geometry. There is also a [law on recording private conversations](https://www.ilga.gov/Documents/legislation/ilcs/documents/072000050K14-2.htm), which can require the consent of everyone involved.
- **The EU** gives extra protection to biometric data used to identify someone ([Article 9 GDPR](https://gdpr-info.eu/art-9-gdpr/)). Picture and sound of recognisable people can be personal data even without identification.

Whether these laws apply to your video depends on your situation. Ask a lawyer when in doubt.

## Deleting data

| What | How |
|---|---|
| A project | **Projects**, **Delete**. Exported clips stay. |
| Data from YouTube | **Settings**, **Trends**, **Delete all YouTube data**. This deletes the list, saved and hidden videos, and followed and hidden channels, also from the backups. Your topics, key, and projects stay. Nothing changes on YouTube itself. |
| A key | **Settings**, at the service, **Remove**. Then revoke it at the service as well. For YouTube you do that in [Google Cloud](https://console.cloud.google.com/apis/credentials). |
| A speech model | **Settings**, **Transcription**, **Delete** |
| Everything | Follow [the steps for removing TrendKnip](MANUAL.md#removing-trendknip) in the manual |

TrendKnip does not use a permission of your Google account. That is why you will not find the app on the [Google page with connected apps](https://security.google.com/settings/security/permissions).

What you have sent to an AI service, Postiz, or a channel, you delete there yourself. Their own rules apply.

## Error report

With **Create error report** the app saves a text file. It holds versions, your system, settings, and messages. Keys, transcripts, titles, and folder names are left out. Read the file before you share it. The app does not send it.

## Changes

If the app changes what it stores or sends, this text changes with it. The date is at the top.

<!-- OWNER: fill in the contact address for privacy questions here, before a public release. See DECISIONS.md. -->
