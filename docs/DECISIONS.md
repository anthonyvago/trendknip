# Decisions

Updated on 31 December 2026. The background is in [SPECIFICATION.md, chapter 15](../SPECIFICATION.md#15-decisions).

For your own use you can go on with these decisions. **Before a public release you first have to settle the [open points](#to-settle-before-a-public-release).**

## Decisions made

| No. | Decision | Date | Made by | Reason |
|---|---|---|---|---|
| **B1** | The app fetches a YouTube video with yt-dlp, after a choice of rights per video. This is off by default. Choosing your own file is always possible. | 30 December 2026 | Owner | The easiest to use. Known and accepted: this conflicts with the terms of YouTube, also for Creative Commons, and can cost the API access `[inference]`. |
| **B2** | The repository is public. Before, it was private. | 31 December 2026 | Owner | Building installers is free now, and the app can fetch updates from the releases of this repository. It cannot really be undone: others may have a copy by now. |
| **B3** | No signing by Apple or Microsoft. | 30 December 2026 | Following the advice in 15.2; the owner can still change this | For your own use this is enough, and it costs nothing. Consequence: both systems give a warning at the first start. Some Windows 11 PCs block the app completely, see [chapter 4.3](../SPECIFICATION.md#43-signing). |
| **B4** | Postiz Cloud is the default choice. Your own server is possible too. | 30 December 2026 | Following the advice in 15.2; the owner can still change this | With your own server you need your own apps at TikTok and Google. As long as TikTok has not reviewed yours, posts stay private. |
| **B5** | The name is TrendKnip. | 30 December 2026 | Owner | A search for the name found no GitHub repositories. Domains and trademarks have not been checked. |

**B3 and B4 are still open in chapter 15.2 of the specification.** They follow its advice, and the owner can still change them. B3 costs money as soon as you do sign. B4 is a setting in the app, so every user can choose. You take out a Postiz subscription yourself. Check the price first.

### Other choices

| Choice | Date | Reason |
|---|---|---|
| An own app on a small base, instead of using or forking AutoClip Desktop | 30 December 2026 | Clear and fully adaptable. See [chapter 1.1](../SPECIFICATION.md#11-existing-alternatives). |
| The code is under the MIT licence | 30 December 2026 | This was the proposal in the README. The code taken from others is MIT too. |
| Figures from YouTube Studio are typed in by hand | 31 December 2026 | The useful percentages need a login with Google, and the rules of YouTube forbid new figures made from API data. See [chapter 9.7](../SPECIFICATION.md#97-learning-from-results). |
| A look is not made from a YouTube video of somebody else | 31 December 2026 | See [below](#examples-from-youtube). |

### Examples from YouTube

The owner asked for a field in which a YouTube video of another maker serves as inspiration, and for the app to look it up. **This differs from that wish:** the app does not use the video, its title, or its pictures for a look. Read at the source on 31 December 2026:

| Source | Exact words |
|---|---|
| [Developer Policies](https://developers.google.com/youtube/terms/developer-policies), last updated 6 November 2026, III.E.4.h | "Your API Clients must not (i) replace API Data with similar, independently calculated data, or (ii) access or use API Data to create new or derived data or metrics." |
| The same, III.E.6 | "You and your API Clients must not, and must not encourage, enable, or require others to, directly or indirectly, scrape YouTube Applications or Google Applications, or obtain scraped YouTube data or content." |
| The same, III.E.1 | Forbidden is to "download, import, backup, cache, or store copies of YouTube audiovisual content without YouTube's prior written approval" |
| [Guide to the policies](https://developers.google.com/youtube/terms/developer-policies-guide), last updated 14 September 2026 | "In general, video metadata such as thumbnail and title must be visible to the viewer and unmodified. The video thumbnail must not be altered." |
| [Terms of YouTube](https://www.youtube.com/static?template=terms) | Not allowed is to "access the Service using any automated means (such as robots, botnets or scrapers) except (a) in the case of public search engines, in accordance with YouTube's robots.txt file; or (b) with YouTube's prior written permission" |

What follows from it `[inference]`: colours measured from a thumbnail, or what an AI says about it, are "new or derived data" made from API data. Reading the public page instead is an automated means. So the app does neither.

What the app does: it keeps only the address, shows the official player, and asks the user for a screenshot or an own recording. A video that the user fetched with a choice of rights (B1) can be used completely. If YouTube gives written permission, this can change.

## Pictures for videos from a prompt

Looked up on 31 December 2026. Terms and prices change, so look again before a release. What is marked `[inference]` is our own reading, not legal advice.

| Source | What the terms say | What the app does |
|---|---|---|
| **Pexels** | [API](https://www.pexels.com/api/documentation/): show a link to Pexels, credit the makers when possible, 200 requests an hour and 20,000 a month, and do not copy what Pexels itself does. [Terms](https://www.pexels.com/terms-of-service/): commercial use is allowed; no selling of the videos as they are, no bulk copying, nothing with trademarks or logos, and nothing immoral or illegal, above all with a recognisable person | The user's own free key. One search per scene, and only for a video the user asked for. The maker and link are in the description, and the settings link to Pexels. No screen to browse the collection |
| **Pixabay** | [API](https://pixabay.com/api/docs/): 100 requests a minute, keep answers for 24 hours, no systematic mass downloads, meant for real requests of people, show where videos come from. [Terms](https://pixabay.com/service/terms/): much the same as Pexels | The same. Answers are kept for a day. `safesearch` is on |
| **Is making ten videos at once "bulk"?** | Neither names a number | Ten videos of eight scenes is 80 searches and downloads, all used in a video. We think that is ordinary use `[inference]`. An app that makes videos by itself all day would not be |
| **People in stock videos** | Read on 1 January 2027. [Pexels](https://www.pexels.com/license/): recognisable people not in a bad light, and no suggestion that people or brands in the picture recommend your product. [Pixabay](https://pixabay.com/service/license-summary/): nothing immoral, illegal, or misleading, above all with recognisable people, no recognisable brands to sell something, and the user checks whether consent is needed. It says nothing about recommending | The app says it in one sentence next to the key and before posting. Ads show people who do something, without words in their mouth. The app cannot see what is in a clip, so the user has to look `[inference]` |
| **Games such as Roblox** | [Name and logo rules](https://en.help.roblox.com/hc/articles/115001708126): the logo is for chosen partners only. We could not open that page and only read parts of it in search results `[unverified]`. We found no rule about recorded gameplay on YouTube | No logos, pictures, sounds, or figures of a game. Generic figures of blocks, or the user's own recording. Brand names are taken out of searches |
| **YouTube: made with AI** | [A mark](https://support.google.com/youtube/answer/14328491) is needed for realistic things that did not happen, not for animation, what is clearly unreal, or a script by an AI | Drawings and real footage need none. AI pictures do as soon as they look real |
| **YouTube: mass-produced** | [No money](https://support.google.com/youtube/answer/1311392) for videos that look made with a template, slideshows with little story, or AI videos that give the impression of mass production | Every video gets its own story, places, colours, and people. The app says it once in plain words. Whether YouTube sees it that way is up to YouTube |

### AI pictures

Prices of 31 December 2026, in US dollars, for one upright picture. The app always says "about".

| Service | Model | Price | Rules |
|---|---|---|---|
| **OpenAI** | `gpt-image-2.5-flare`, medium, 864 x 1536 | [$0.0103](https://developers.openai.com/api/docs/guides/image-generation) for 1024 x 1536. The app counts $0.011, because the question costs a little as well | The account [may have to be verified](https://developers.openai.com/api/docs/guides/image-generation) first. Pictures hold [Content Credentials and a SynthID mark](https://help.openai.com/en/articles/8912793-c2pa-in-chatgpt-images). [Marks of AI may not be removed on purpose](https://openai.com/policies/service-terms/); we read that in the part about voices |
| **Google** | `gemini-3.1-flash-lite-image`, 1K | [$0.0336](https://aistudio.google.com/docs/pricing). There is no free use | [All pictures hold a SynthID mark](https://aistudio.google.com/docs/image-generation). [Google claims no ownership; you have to be 18, and the app may not be meant for people under 18](https://aistudio.google.com/docs/terms) |

Content Credentials are in the file of the picture, and making a video of it leaves them out. So the app says it in other ways: the description names the AI, and the mark at posting is on. Whether SynthID is still readable in the video was not tested.

### AI video

Looked up on 1 January 2027.

| | What we found | What the app does |
|---|---|---|
| **Google, `gemini-omni-1.2-flash`** | [Stable since 5 November 2026, without an end date](https://aistudio.google.com/docs/deprecations). [About $0.07 a second at 720p, $0.023 at 360p, and $0.104 at 1080p](https://aistudio.google.com/docs/models/gemini-omni-1.2-flash), only for paid use. [9:16, 3 to 15 seconds, always with sound](https://aistudio.google.com/docs/omni) | This one, at 720p: 360p is three times cheaper but has a ninth of the pixels of our video `[inference]`. An ad of 25 seconds costs about $2 to $3 `[inference]`, because every scene is rounded up to whole seconds |
| **Google, Veo** | [Veo 3.1 ended on 22 October 2026, and Veo 2 and 3 on 30 June 2026](https://aistudio.google.com/docs/deprecations) | Not used |
| **OpenAI** | [Its video API ended on 24 September 2026, without a replacement](https://developers.openai.com/api/docs/deprecations) | Not used |
| **Rules of Google** | [Invisible SynthID mark in every video. In the EEA, Switzerland, and the United Kingdom no uploading of pictures with minors, and nowhere of certain recognisable people](https://aistudio.google.com/docs/omni). [18 or older, and in those countries only paid use](https://aistudio.google.com/docs/terms) | Only words go there, no pictures, so those limits on uploading do not touch us `[inference]`. Every person is a made-up adult. The mark for made or changed content is on |

Not tried with a real key: how the videos look, whether the person really stays the same, and how long a request takes.

### Left out

| | Why |
|---|---|
| **AI pictures made on this computer** | A desktop processor from 2022 (Core i7-12700) [makes 512 x 512 in about 2 seconds](https://github.com/rupeshs/fastsdcpu) with SD Turbo and similar models. That is less than a quarter of the pixels we need, and some of these models are not for commercial use according to the same page. For newer models with a free licence we found no times without a graphics card. Not good enough for now `[inference]` |

### Who writes the stories

**For a general prompt the app tells a story of its own; for a subject of the user an AI writes.** Tried on 31 December 2026 with gemma3:4b, a model that fits on a laptop:

| Way of asking | What came out |
|---|---|
| One question for the whole story, with what to draw | Half of the words that were asked (26 of 52), and things to draw that were not in the sentence. Refused |
| One field per part of the story, with a least length | Right length and whole sentences at the first or second attempt, in 160 to 200 words of the model. But without a plot: nothing at stake, a "single blue feather" that is never used, an end that does not answer the beginning |
| The app brings the plot, and the model retells it | The way that is used when the user has a subject of their own |
| The app tells the plot itself | 37 stories, written for the app in Dutch and in English, with other names and details each time. No AI, no waiting |

So a model of less than 10 billion parameters is not asked when the app can tell the story. A larger model or a cloud service writes its own, with one plot as an example of how a good one is built. The limit of 10 billion is our estimate; no larger model was tried.

Two users can get the same story. The app never repeats one within the last 20 prompts as long as there are others, and says once that a change of your own makes the story yours.

### Voices of companies

**ElevenLabs and Google Gemini, with the user's own key.** The voices of Windows sound like a machine; the owner tried them. Read on 31 December 2026; nothing was tried with a real key.

| Service | Voices | Costs | Good to know |
|---|---|---|---|
| [ElevenLabs](https://elevenlabs.io/docs/api-reference/voices/voice-library/get-shared), `eleven_v4` | A library of voice actors, with language, age, accent, and style. Dutch too | [$0.08 for 1000 characters](https://elevenlabs.io/pricing/api): about 4 cents for a video of 35 seconds `[inference]` | The free plan has 10,000 characters a month, no voices of the library through the API, and [no commercial licence](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform). Voices with a price of their own are left out. A voice can be added to the list of the user at ElevenLabs when the service asks for that |
| [Google Gemini](https://aistudio.google.com/docs/speech-generation), `gemini-3.8-flash-tts` | Thirty voices, all in Dutch and English | [$18 for a million pieces of sound](https://aistudio.google.com/docs/pricing) from 1 January 2027: about 2 cents for a video of 35 seconds `[inference]` | There is a free tier, on which Google uses the text to improve its products. [In Europe an app may only be offered with the paid service](https://aistudio.google.com/docs/terms), and users have to be 18. Which voice is a man or a woman is `[unverified]` |
| OpenAI | Not built | | Its [speech models stop on 6 January 2027](https://developers.openai.com/api/docs/guides/text-to-speech). The successor is for live conversations |

**Voices from a description**, read on 1 January 2027:

- ElevenLabs [makes three voices each time and charges the characters of the preview text once](https://elevenlabs.io/docs/eleven-creative/voices/voice-design); that text has [100 to 1,000 characters](https://elevenlabs.io/docs/api-reference/text-to-voice/design). With $0.08 for 1000 characters that is about 1 cent `[inference]`. A plan has [places for 3 (Free), 10 (Starter), or 30 (Creator) voices](https://elevenlabs.io/docs/help-center/account/general/how-many-voice-slots-do-i-get-per-tier-and-how-can-i-increase-it.md). Whether the free plan may make voices through the API is not in the documentation that we read `[unverified]`.
- Google Gemini has [its own voice design](https://aistudio.google.com/docs/voice-design) since the 3.8 models: a new voice, not a variation of one of the thirty. A project keeps at most 200, and a voice that is not used for a year goes. The page names no price, and shows only English as the language; that Dutch works is `[unverified]`.

The app cannot see whether a Google key is free or paid, so it always asks before it sends anything.

### The voice for videos from a prompt

**No voice of our own is chosen yet.** The app uses the voices of macOS and Windows, or the recording of the user. A voice that the app downloads has a place in the code (`create/voices/`, `models.VOICE_MODELS`), so adding one is small. Comparing them by ear still has to be done; nothing below about how natural a voice sounds was measured by us.

What a voice of our own has to be: natural in English and good in Dutch, a licence for commercial videos, no GPL part in the installer, fast on the processor of a laptop, and not the voice of a recognisable person.

| Candidate, 31 December 2026 | Dutch | Licence | Size | What speaks for and against it |
|---|---|---|---|---|
| [Kitten TTS 2 Mini](https://huggingface.co/KittenML/kitten-tts-2-mini) | Five voices | Apache-2.0 | 83 MB plus 2.6 MB per language | Runs in ONNX Runtime, which the app has. Dutch goes through espeak-ng, which is GPL, and the package itself needs PyTorch |
| [Pokka 1.1](https://huggingface.co/bgub/pokka) | One voice | Apache-2.0, parts and voices CC BY 4.0 or CC0 | 497 MB; the small one of 162 MB has no Dutch | No GPL part. Ready for Windows x64 and macOS arm64. Very new, by one maker |
| [Supertonic 3](https://huggingface.co/supertone-oss-archive/supertonic-3) | Ten voices for all languages | OpenRAIL-M, with rules that go on to our users | 398 MB | Runs in ONNX Runtime and needs no phonemes. The maker has stopped; there will be no updates |
| [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) | No | Apache-2.0 | about 90 to 330 MB | English only for us |
| [Piper](https://huggingface.co/rhasspy/piper-voices) | Several voices | Per voice | about 60 MB per voice | Needs espeak-ng (GPL) |

What the systems offer:

| System | Voices for another program | Better ones |
|---|---|---|
| Windows 11 | English: David, Mark, Zira, George, Hazel, Susan. Dutch: Frank ([Microsoft](https://support.microsoft.com/en-us/windows/appendix-a-supported-languages-and-voices-4486e345-7730-53da-fcfe-55cc64300f01)). A language needs its speech package under "Time & language", "Speech" | The natural ones (Jenny, Aria, Guy) are for Narrator; [others report](https://github.com/gexgd0419/NaturalVoiceSAPIAdapter) that programs cannot use them. There is no natural Dutch one in Microsoft's list. If Windows gives them to programs one day, the app puts them first |
| macOS 14 and later | Everything that `say -v ?` lists, in English and Dutch | Under "Accessibility", "Read & Speak" the user can [download others](https://support.apple.com/guide/mac-help/change-the-voice-your-mac-uses-to-speak-text-mchlp2290/mac). Those with "Premium" or "Enhanced" in their name go first `[unverified]` |

## To settle before a public release

Public means: as soon as someone outside your own household or company can download the app `[inference]`.

### Must be done

| | Point | Why | What to do |
|---|---|---|---|
| ☐ | **Reconsider yt-dlp (B1)** | YouTube forbids API clients to [download videos without written approval](https://developers.google.com/youtube/terms/developer-policies) (III.E.1). You may not encourage or enable others to do so either. In a public app this affects all users. | Choose: remove the module, or ask YouTube for approval. Advice `[inference]`: remove the module from the public version. Choosing a file keeps working. |
| ☐ | **Ask YouTube about "one project per client"** | The rules demand [exactly one API project per API client](https://developers.google.com/youtube/terms/developer-policies) (III.D.1). With TrendKnip every user makes a project and key of their own. Read literally, that does not fit `[inference]`. One shared key may not be in an open source project either. | Present the setup to YouTube in writing and keep the answer. |
| ☐ | **Key pair for updates** | Without a valid signature the app installs no update. If you lose the key, existing users get no more updates `[inference]`. | Follow [the steps](BUILDING.md#the-key-for-updates) and keep a backup in your password manager. |
| ☐ | **Signing (B3)** | Others rightly trust an app with warnings less. Some Windows 11 PCs block the app completely. | Mac: Apple Developer Program, $99 a year. Windows: compare the options in [chapter 4.3](../SPECIFICATION.md#43-signing). This costs money, so the owner decides. |
| ☐ | **Check trademark and domain (B5)** | Only the name on GitHub was looked at. An existing trademark can force you to change the name. | Look up the name in the trademark registers of the countries where you offer the app, such as BOIP and EUIPO, and see whether the domain is free. If you find a match, ask a trademark adviser. |
| ☐ | **Have the privacy policy checked** | No lawyer has looked at the text. Two statements are our own conclusion `[inference]`: that the makers receive no data, because there is no server, and that picture and sound of recognisable people can be personal data even without identification. | Have [PRIVACY.md](PRIVACY.md) and [PRIVACY.nl.md](PRIVACY.nl.md) reviewed. |
| ☐ | **Contact address for privacy** | Users need somewhere to go with a question or complaint. YouTube demands a contact address as soon as the app uses account data (III.A.2). The app does not do that now. | Fill in the address at the marked place at the bottom of both files. Preferably do not use a private address. |
| ☐ | **Place for updates in the privacy policy** | The policy names GitHub. | Change this if you choose another place. |
| ☐ | **How long YouTube data is kept** | The rules say 30 days (III.E.4). The app refreshes or deletes data in time, also in backups. Only a project keeps the title and link longer. | Have it checked whether that is allowed. |
| ☐ | **Finish the test plan** | macOS and Windows were not tested on real computers during the build. | Go through all of [TESTPLAN.md](TESTPLAN.md) on a Mac and a Windows PC. |

### Look at again later

| When | Point |
|---|---|
| Before 12 October 2027 | Will Windows 10 still be supported? The extended security updates for consumers stop then. See [chapter 4.1](../SPECIFICATION.md#41-supported-systems). |
| With every release | Have the rules and prices of YouTube, Postiz, TikTok, Apple, and Microsoft changed? |
| If Postiz Cloud is not satisfactory | Is an own server (B4) worth the trouble, with own apps at TikTok and Google? |

## Adding a decision

Put the decision in the table with a number, date, and reason. If it changes the specification, change that document in the same pull request.
