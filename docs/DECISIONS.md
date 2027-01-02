# Decisions

Updated on 2 January 2027. The background is in [SPECIFICATION.md, chapter 15](../SPECIFICATION.md#15-decisions).

For your own use you can go on with these decisions. **Before a public release you first have to settle the [open points](#to-settle-before-a-public-release).**

## Decisions made

| No. | Decision | Date | Made by | Reason |
|---|---|---|---|---|
| **B1** | The app fetches a YouTube video with yt-dlp, after a choice of rights per video. This is off by default. Choosing your own file is always possible. | 30 December 2026 | Owner | The easiest to use. Known and accepted: this conflicts with the terms of YouTube, also for Creative Commons, and can cost the API access `[inference]`. |
| **B2** | The repository is public. Before, it was private. | 31 December 2026 | Owner | Building installers is free now, and the app can fetch updates from the releases of this repository. It cannot really be undone: others may have a copy by now. |
| **B3** | No signing by Apple or Microsoft. | 30 December 2026 | Following the advice in 15.2; the owner can still change this | For your own use this is enough, and it costs nothing. Consequence: both systems give a warning at the first start. Some Windows 11 PCs block the app completely, see [chapter 4.3](../SPECIFICATION.md#43-signing). |
| **B4** | Postiz only on an own server. | 1 January 2027 | Follows from B6 | The service of Postiz itself is a subscription. With your own server you need your own apps at TikTok and Google. As long as TikTok has not reviewed yours, posts stay private. |
| **B5** | The name is TrendKnip. | 30 December 2026 | Owner | A search for the name found no GitHub repositories. Domains and trademarks have not been checked. |
| **B6** | Only what is free. Nothing in the app can lead to a bill, and no screen speaks of prices or plans. | 1 January 2027 | Owner | "I am going to pay 0 dollars." Out went: Anthropic and OpenAI, voices of ElevenLabs, voices from a description, and pictures and video made by an AI. |
| **B8** | 48 natural voices on the computer itself, all offered when the video is finished, with the same story. The app gets them by itself at its first start. See [the voice](#the-voice-for-videos-from-a-prompt). | 1 January 2027 | Owner | "can we just add all voices", after listening to them, "a story doesnt need to be regenerated", and "set the voices by default in the program". |
| **B9** | The app can create a video from a text, with ComfyUI on a computer in the user's own network. First the user chooses one of four fixed styles, or makes one with AI. | 2 January 2027 | Owner | Free per video, and nothing goes to a service. How fast and how good it is on the card of the owner (AMD Radeon RX 6950 XT) has not been measured yet. |
| **B7** | Google is out as well, for text and for voices. AI is now Ollama or nothing. | 1 January 2027 | Owner | The owner does not like the voices. It also settles an open point: see [why Google is out](#why-google-is-out). |

**B3 is still open in chapter 15.2 of the specification.** It follows its advice, and the owner can still change it. Signing costs money, so it does not fit B6 as it is now.

### Other choices

| Choice | Date | Reason |
|---|---|---|
| An own app on a small base, instead of using or forking AutoClip Desktop | 30 December 2026 | Clear and fully adaptable. See [chapter 1.1](../SPECIFICATION.md#11-existing-alternatives). |
| The code is under the MIT licence | 30 December 2026 | This was the proposal in the README. The code taken from others is MIT too. |
| Figures from YouTube Studio are typed in by hand | 31 December 2026 | The useful percentages need a login with Google, and the rules of YouTube forbid new figures made from API data. See [chapter 9.7](../SPECIFICATION.md#97-learning-from-results). |
| A look is not made from a YouTube video of somebody else | 31 December 2026 | See [below](#examples-from-youtube). |
| The style with blocks is called "Block world" and not "Roblox" | 2 January 2027 | The owner asked for a Roblox style. Roblox is a trademark of another company `[unverified]`, so the app describes the look without the name. |
| The examples of 2D animation and block world are drawings made with code. Those of 90s and modern are photos from the WordPress Photo Directory | 2 January 2027 | The owner wants lifelike pictures for these two, and for the 90s a romantic fashion look with much grain instead of a home video. The photos are CC0 and show no faces, and nothing had to be paid. |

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
| **YouTube: made with AI** | [A mark](https://support.google.com/youtube/answer/14328491) is needed for realistic things that did not happen, not for animation, what is clearly unreal, or a script by an AI | Drawings and real footage need none. Videos of before B6 with pictures of an AI do |
| **YouTube: mass-produced** | [No money](https://support.google.com/youtube/answer/1311392) for videos that look made with a template, slideshows with little story, or AI videos that give the impression of mass production | Every video gets its own story, places, colours, and people. The app says it once in plain words. Whether YouTube sees it that way is up to YouTube |

### Why Google is out

Read at the source on 1 January 2027. Some models of Gemini, and one for voices, [have a free tier](https://aistudio.google.com/docs/pricing), on which Google uses the text to improve its products. But its [terms](https://aistudio.google.com/docs/terms) of 23 March 2026 say: "You may use only Paid Services when making API Clients available to users in the European Economic Area, Switzerland, or the United Kingdom." So a free Google does not fit an app that is offered in the Netherlands `[inference]`, and a paid one does not fit B6. The owner also does not like the voices. With B7 there is nothing left to decide here.

The key for YouTube is another service of Google. It is free, and Discover still uses it.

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

So a model of less than 10 billion parameters is not asked when the app can tell the story. A larger model writes its own, with one plot as an example of how a good one is built. The limit of 10 billion is our estimate; no larger model was tried.

Two users can get the same story. The app never repeats one within the last 20 prompts as long as there are others, and says once that a change of your own makes the story yours.

### The voice for videos from a prompt

**Three sets, 32 voices for English and 16 for Dutch.** The owner heard all of them on 1 January 2027. They run on the computer of the user, without a graphics card, in about a fifth of the time that the speech lasts (4 cores of a server, measured).

| Set | English | Dutch | Licence | Download |
|---|---|---|---|---|
| [Kitten TTS 2 Mini](https://huggingface.co/KittenML/kitten-tts-2-mini), the recommended one | 11 | 5 | Apache-2.0 | 98 MB |
| [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) | 10 | 10 | Code MIT, model OpenRAIL-M | 401 MB |
| [Pokka 1.1](https://huggingface.co/bgub/pokka) | 11 | 1 | Apache-2.0, voices CC BY 4.0 or CC0 | 492 MB |

**Why Kitten is recommended:** the smallest and the fastest to load, good in both languages, and a licence without rules for users.

**Text to sounds for Kitten.** Its own package needs PyTorch and spaCy for English, and espeak-ng (GPL) for Dutch. Neither is in the app.
- English: the rules and the dictionary of misaki, a small table for the kind of a word, and the small model for unknown words in NumPy. On 1,039 sentences 99.5% of the 10,746 words get the same sounds as with the original.
- Dutch: rules of our own in `create/voices/dutch.py`. The speech recognition misheard 11 of 543 words, and 16 with espeak-ng, which was only used for this comparison.

**What the licence of Supertonic asks.** It is allowed for commercial videos, and its makers claim no rights to the sound. But: "You shall require all of Your users who use the Model or a Derivative of the Model to comply with the terms of this paragraph (paragraph 5)." So the app shows those rules before the first use, and the licence comes along with the model. Does it have to be before the download? We read it as no: paragraph 5 is about using the model, and the rules of paragraph 4 are for who hands the model out. That is Hugging Face here, where the maker put it `[inference]`. Somebody who sees the app as the one that hands it out can point to 4a, "You shall give notice to subsequent users You Distribute to"; the rules in the settings and the licence next to the files are that notice. Ask a lawyer before a public release. One rule forbids content "without expressly and intelligibly disclaiming that the information and/or content is machine generated". So the description of such a video says that a computer made the voice. This is our reading, not legal advice `[inference]`.

**Not in the installer.** With the voices it would be 1 GB larger, and so would every update. So the app gets them at the first start, and keeps them when it is updated.

**Voices of real people.** The voices of Pokka are made after recordings that people gave for this, or under CC BY 4.0. Their makers are in `THIRD_PARTY_NOTICES.md`. The names in the app are made up, except those of Kitten. The app cannot copy a voice.

Looked at and not taken: [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) has no Dutch, and [Piper](https://huggingface.co/rhasspy/piper-voices) needs espeak-ng (GPL).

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

## Adding a decision

Put the decision in the table with a number, date, and reason. If it changes the specification, change that document in the same pull request.
