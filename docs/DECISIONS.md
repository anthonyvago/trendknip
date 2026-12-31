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
