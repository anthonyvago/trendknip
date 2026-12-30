# Decisions

Updated on 30 December 2026. The background is in [SPECIFICATION.md, chapter 15](../SPECIFICATION.md#15-decisions).

For your own use you can go on with these decisions. **Before a public release you first have to settle the [open points](#to-settle-before-a-public-release).**

## Decisions made

| No. | Decision | Date | Made by | Reason |
|---|---|---|---|---|
| **B1** | The app fetches a YouTube video with yt-dlp, after a choice of rights per video. This is off by default. Choosing your own file is always possible. | 30 December 2026 | Owner | The easiest to use. Known and accepted: this conflicts with the terms of YouTube, also for Creative Commons, and can cost the API access `[inference]`. |
| **B2** | The repository is private. This is provisional. | 30 December 2026 | Owner | Private can become public later, the other way around is harder. Updates do need a public place. |
| **B3** | No signing by Apple or Microsoft. | 30 December 2026 | Following the advice in 15.2; the owner can still change this | For your own use this is enough, and it costs nothing. Consequence: both systems give a warning at the first start. Some Windows 11 PCs block the app completely, see [chapter 4.3](../SPECIFICATION.md#43-signing). |
| **B4** | Postiz Cloud is the default choice. Your own server is possible too. | 30 December 2026 | Following the advice in 15.2; the owner can still change this | With your own server you need your own apps at TikTok and Google. As long as TikTok has not reviewed yours, posts stay private. |
| **B5** | The name is TrendKnip. | 30 December 2026 | Owner | A search for the name found no GitHub repositories. Domains and trademarks have not been checked. |

**B3 and B4 are still open in chapter 15.2 of the specification.** They follow its advice, and the owner can still change them. B3 costs money as soon as you do sign. B4 is a setting in the app, so every user can choose. You take out a Postiz subscription yourself. Check the price first.

### Other choices

| Choice | Date | Reason |
|---|---|---|
| An own app on a small base, instead of using or forking AutoClip Desktop | 30 December 2026 | Clear and fully adaptable. See [chapter 1.1](../SPECIFICATION.md#11-existing-alternatives). |
| The code is under the MIT licence | 30 December 2026 | This was the proposal in the README. The code taken from others is MIT too. |

## To settle before a public release

Public means: as soon as someone outside your own household or company can download the app `[inference]`.

### Solve in the app first

| | Point | Why | What to do |
|---|---|---|---|
| ☐ | **Telemetry of bundled components** | The specification demands "no telemetry" (13.3). MediaPipe 1.5.0 sends usage data to Google. This was measured on Linux on 30 December 2026: after looking for faces it connected to `play.googleapis.com`. Google [asks the maker of the app](https://developers.google.com/edge/mediapipe/solutions/privacy) to arrange consent from users and [does not want to add a switch](https://github.com/google-ai-edge/mediapipe/issues/6291). ONNX Runtime 1.32.0 has telemetry to Microsoft on by default. Sending was not seen there, but creating the upload queue and an identifier was. | ONNX Runtime: set `ORT_DISABLE_TELEMETRY=1` when the backend starts. MediaPipe: choose a version without telemetry, an own build, another component, or ask for consent. Then change the privacy policy in both languages. |
| ☐ | **Lowest version of macOS** | The app can be installed from macOS 13. The pinned components were made for macOS 14 (onnxruntime, av) and 15 (opencv). On an older Mac the processing probably does not start `[inference]`. That is why the manual says macOS 15. | Set the minimum in the app to 15, or choose older versions of these components. |

### Must be done

| | Point | Why | What to do |
|---|---|---|---|
| ☐ | **Reconsider yt-dlp (B1)** | YouTube forbids API clients to [download videos without written approval](https://developers.google.com/youtube/terms/developer-policies) (III.E.1). You may not encourage or enable others to do so either. In a public app this affects all users. | Choose: remove the module, or ask YouTube for approval. Advice `[inference]`: remove the module from the public version. Choosing a file keeps working. |
| ☐ | **Ask YouTube about "one project per client"** | The rules demand [exactly one API project per API client](https://developers.google.com/youtube/terms/developer-policies) (III.D.1). With TrendKnip every user makes a project and key of their own. Read literally, that does not fit `[inference]`. One shared key may not be in an open source project either. | Present the setup to YouTube in writing and keep the answer. |
| ☐ | **Public place for updates (B2)** | The app fetches updates without logging in. That is not possible from a private repository. | Make a separate public repository for releases, or make this repository public. See [BUILDING.md](BUILDING.md#set-up-once). Making it public cannot really be undone: others may have a copy by then. |
| ☐ | **Key pair for updates** | Without a valid signature the app installs no update. If you lose the key, existing users get no more updates `[inference]`. | Make the key pair and keep a backup in your password manager. |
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
