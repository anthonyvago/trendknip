# Choosing moments: how well does it work?

A clip needs an opening that makes people stay, one subject, and an ending that is worth it. This document describes the fixed set of texts we measure that with. The texts are in `backend/tests/moments/` and run in CI. Nobody can promise that a clip does well: this measures whether it is cut well.

## How we measure

There are 32 spoken texts, 16 in Dutch and 16 in English. They were made up for this set, so there are no real people in them. The kinds are: story, late punchline, list, interview with a question and an answer, weak start, only filler, two subjects, long pause, humour, how-to, and claim. In front of and behind every good moment, somebody just chats. Every text says where the good moment starts and ends. Some have more than one good start or end.

| Measure | Meaning | Target `[inference]` |
|---|---|---|
| Moments found | A clip has at least a part of the good moment | 80%, and 70% in one long video |
| Opens well | The clip starts at a marked start, to the word | 80% |
| Ends on the point | The clip ends at a marked end, to the word | 70% |
| One subject | Nothing of the chatter or of another moment is in it | 95% |
| Filler refused | No clip at all from a text with only filler | All |
| Title whole | At most 60 characters, not cut off, and not the ending | All |

Half of the texts are for working on the choices (**tuning**). The other half (**holdout**) shows how the app does with texts it was not adjusted to. For the choice without AI, only the totals of that half were looked at. For the imitated AI, one text of it showed a real mistake: "Zo krijg je…" was taken for a filler word. That was repaired.

Three imitated AIs show what the app does with their answers. The perfect one points at the right words. The sloppy one is up to six words off, quotes only one of the two sentences correctly, and gives titles that are too long. The wrong one invents places and quotes. Before the improvement the app did not ask for quotes yet, so there the sloppy one only miscounts words.

## Result

Before and **after** the improvement for version 0.1.1.

| Set | Choice | Moments found | Opens well | Ends on the point | One subject | Filler refused | Title whole |
|---|---|---|---|---|---|---|---|
| tuning | Without AI | 15 of 15 → **15 of 15** | 62% → **88%** | 12% → **94%** | 6% → **100%** | 0 of 2 → **2 of 2** | 69% → **100%** |
| tuning | Perfect AI | 14 of 15 → **15 of 15** | 100% → **100%** | 79% → **100%** | 79% → **100%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| tuning | Sloppy AI | 14 of 15 → **15 of 15** | 57% → **73%** | 43% → **73%** | 43% → **73%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| tuning | Wrong AI | 8 of 15 → **0 of 15** | 0% → **no clips** | 0% → **no clips** | 0% → **no clips** | 1 of 2 → **2 of 2** | 100% → **no clips** |
| tuning | Without AI, long video (nl) | 7 of 7 → **7 of 7** | 43% → **86%** | 29% → **100%** | 0% → **100%** | n/a | 57% → **100%** |
| tuning | Without AI, long video (en) | 8 of 8 → **8 of 8** | 71% → **89%** | 29% → **89%** | 14% → **100%** | n/a | 71% → **100%** |
| holdout | Without AI | 16 of 16 → **14 of 16** | 62% → **100%** | 6% → **100%** | 6% → **100%** | 0 of 2 → **2 of 2** | 69% → **100%** |
| holdout | Perfect AI | 15 of 16 → **16 of 16** | 100% → **100%** | 60% → **100%** | 60% → **100%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| holdout | Sloppy AI | 14 of 16 → **16 of 16** | 64% → **81%** | 43% → **88%** | 29% → **75%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| holdout | Wrong AI | 5 of 16 → **0 of 16** | 0% → **no clips** | 0% → **no clips** | 0% → **no clips** | 0 of 2 → **2 of 2** | 100% → **no clips** |
| holdout | Without AI, long video (nl) | 8 of 8 → **6 of 8** | 57% → **100%** | 0% → **100%** | 0% → **100%** | n/a | 57% → **100%** |
| holdout | Without AI, long video (en) | 8 of 8 → **8 of 8** | 86% → **100%** | 0% → **100%** | 0% → **100%** | n/a | 100% → **100%** |

"Long video" is all texts of one language after each other, so the moments compete.

## What this does not measure

- **Real speech.** The texts are written, with perfect punctuation. A check with computer voices and real speech recognition gave the same kind of choices. In that check, two long stories lost their beginning, or were split into two clips.
- **Whether people like it.** The texts and the marks come from the same maker as the choices of the app. So a real video gives lower numbers `[inference]`.
- **A real AI.** That depends on the model. The app can only check and repair its answer.
- **Other languages.** The choice without AI knows words in Dutch and English. In other languages it mostly has questions, numbers, and pauses to go on, and finds less.

To measure again yourself: `cd backend && uv run python tests/moment_set.py`. With `--clips` it also shows what was chosen in the tuning half.
