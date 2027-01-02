# Choosing moments: how well does it work?

A clip needs an opening that makes people stay, one subject, and an ending that is worth it. This document describes the fixed set of texts we measure that with. The texts are in `backend/tests/moments/` and run in CI. Nobody can promise that a clip does well: this measures whether it is cut well.

**Real videos score much lower than the numbers for our own texts**, see [On real recordings](#on-real-recordings). We made nearly all of these texts ourselves, and by now the choices have been adjusted to all of them.

## On real recordings

In December 2026 we tested 12 real recordings with a free licence, 141 minutes, without AI. One judge marked the good moments before seeing the clips `[inference]`.

| Measure | Our own texts | Real recordings |
|---|---|---|
| Right as they were | 74% | **14%** (12 of 85) |
| Opens well | 86% | 20% (17 of 85) |
| Ends on the point | 86% | 27% (23 of 85) |

Another 12 clips were usable after moving an edge. About 17 variants of the rules did not make it better, so we stopped adjusting them. Rules cannot hear what a talk is about. A language model that chooses is the way forward, and has not been measured on these recordings yet. The recordings and what was said in them are not in the project.

## How we measure

There are 68 spoken texts, half in Dutch and half in English, with 65 good moments. They were made up for this set, so there are no real people in them. In front of and behind every good moment, somebody just chats. Every text says where the good moment starts and ends.

| Set | Texts | What it is |
|---|---|---|
| tuning, holdout | 32 | Neatly written: stories, late punchlines, lists, interviews, how-to, humour, two subjects, and only filler |
| review | 18 | By a reviewer who did not make the choices: longer, with dialect, restarts, and speech without punctuation |
| noisy | 18 | Half sentences, no punctuation, periods in the wrong places, wrong words, and talk about nothing |

Each text is measured twice. **Written** uses the text with made-up word times. **Spoken** uses what Whisper `small` heard when a computer voice read it, with all its mistakes. A mark may then be two words off. That takes long, so the result is kept in `backend/tests/moments/spoken.json`, and `tests/speak_moments.py` makes it again.

| Measure | Meaning | Target in CI, all texts together `[inference]` |
|---|---|---|
| Moments found | A clip has at least a part of the good moment | 90% |
| Opens well | The clip starts at a marked start | 80% |
| Ends on the point | The clip ends at a marked end | 80% |
| One subject | Nothing of the chatter or of another moment is in it | 75% |
| All three | The clip is right | 68% |
| Filler refused | No clip at all from talk about nothing | 80% |
| Title whole | At most 60 characters, not cut off, and not the ending | 95% |

Four imitated AIs show what the app does with their answers. The perfect one points at the right words. The sloppy one is up to six words off, quotes only one of the two sentences correctly, and gives titles that are too long. The wrong one invents places and quotes.

A fourth one, since 0.1.2, answers the shorter question that Ollama gets: it only knows the number of every line, and quotes the ending wrongly half of the time. The app loses nothing by that. What a real small model does with the shorter question is a different matter, see [below](#a-real-small-model).

## An independent measurement

A reviewer keeps 24 moments that nobody who works on the choices has seen. This is what they measured with a computer voice and Whisper `small`, without AI:

| Version | Moments found | Right clips | Opens well | Ends on the point | One subject |
|---|---|---|---|---|---|
| 0.1.0 | 24 of 24 | 2 | 32% | 19% | 19% |
| First version of this improvement (`abf85de`) | 19 of 24 | 11 | 43% | 53% | 63% |
| Second version (`77a0a6f`) | 19 | 14 | 55% | 58% | 71% |

The first version scored 100% on texts of our own that it was not adjusted to. The reviewer's numbers are what a new text really gives.

Of all clips the second version made there, 45% were right in all three ways. The word next to the score says something about that:

| Rating in the editor | Right clips |
|---|---|
| Strong | 2 of 2 |
| Good | 5 of 8 |
| Fair | 7 of 21 |

**The main weakness: without AI, the choice leans on a pause around a story.** The reviewer measured the same 24 moments as written text, with shorter and shorter pauses between the story and the talk around it:

| Pause | Right clips |
|---|---|
| 1.1 seconds | 19 of 24 |
| 0.4 seconds | 17 of 24 |
| None | 1 of 24 |

An AI that answers perfectly does not have this weakness: 24 of 24, measured with the pauses.

## Our own result

The first version of this improvement, and **the second**:

| Texts | Choice | Moments found | Opens well | Ends on the point | One subject | All three | Filler refused | Title whole |
|---|---|---|---|---|---|---|---|---|
| review, written | Without AI | 17 of 18 → **18 of 18** | 47% → **76%** | 68% → **76%** | 79% → **76%** | 26% → **62%** | 1 of 2 → **2 of 2** | 100% → **100%** |
| review, spoken | Without AI | 16 of 18 → **17 of 18** | 56% → **79%** | 81% → **79%** | 88% → **68%** | 44% → **68%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| noisy, written | Without AI | 16 of 16 → **16 of 16** | 68% → **100%** | 47% → **100%** | 53% → **86%** | 32% → **86%** | 1 of 4 → **4 of 4** | 100% → **93%** |
| noisy, spoken | Without AI | 11 of 16 → **16 of 16** | 50% → **81%** | 57% → **81%** | 50% → **75%** | 29% → **56%** | 0 of 4 → **3 of 4** | 100% → **94%** |
| tuning, written | Without AI | 15 of 15 → **14 of 15** | 88% → **93%** | 94% → **100%** | 100% → **93%** | 81% → **93%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| tuning, spoken | Without AI | 15 of 15 → **15 of 15** | 69% → **87%** | 94% → **100%** | 94% → **93%** | 62% → **87%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| holdout, written | Without AI | 14 of 16 → **16 of 16** | 100% → **100%** | 100% → **94%** | 100% → **100%** | 100% → **94%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| holdout, spoken | Without AI | 14 of 16 → **16 of 16** | 93% → **100%** | 93% → **88%** | 93% → **94%** | 86% → **88%** | 2 of 2 → **2 of 2** | 100% → **100%** |
| all in one video, nl | Without AI | 9 of 31 → **10 of 31** | 90% → **100%** | 70% → **100%** | 80% → **100%** | 70% → **100%** | n/a | 100% → **100%** |
| all in one video, en | Without AI | 10 of 34 → **10 of 34** | 90% → **100%** | 70% → **100%** | 100% → **100%** | 60% → **100%** | n/a | 100% → **100%** |
| all, written | Without AI | 62 of 65 → **64 of 65** | 74% → **91%** | 75% → **91%** | 81% → **88%** | 56% → **82%** | 6 of 10 → **10 of 10** | 100% → **98%** |
| all, written | Perfect AI | 65 of 65 → **65 of 65** | 97% → **98%** | 100% → **100%** | 100% → **100%** | 97% → **98%** | 10 of 10 → **10 of 10** | 100% → **100%** |
| all, written | Sloppy AI | 65 of 65 → **65 of 65** | 78% → **82%** | 75% → **82%** | 72% → **75%** | 54% → **63%** | 10 of 10 → **10 of 10** | 100% → **100%** |
| all, written | AI with a number per line (0.1.2) | **65 of 65** | **98%** | **100%** | **100%** | **98%** | **10 of 10** | **100%** |
| all, written | Wrong AI | 0 of 65 → **0 of 65** | no clips | no clips | no clips | no clips | 10 of 10 → **10 of 10** | no clips |
| all, spoken | Without AI | 56 of 65 → **64 of 65** | 67% → **86%** | 82% → **86%** | 82% → **82%** | 55% → **74%** | 6 of 10 → **9 of 10** | 100% → **98%** |

"All in one video" puts all texts of a language after each other. The app then makes at most 10 clips, so it cannot find every moment.

It got worse in some places. In the spoken **review** texts, more clips hold a bit of the talk around them (one subject 88% → 68%). In the written **holdout** texts, not every clip is right anymore (100% → 94%). And now and then a title is no longer a whole phrase, or gives the ending away.

## A real small model

One small measurement with a real model, for people who use Ollama on a computer without a graphics card: Gemma 3 4B (Q4_K_M), the first part of 4 minutes of the written texts in each language, asked once per question. That is far too little for percentages.

| Question | Tokens in the question | Dutch: moments touched | English: moments touched |
|---|---|---|---|
| 0.1.1, a number per word | about 4,700 | 0 of 4 | none usable |
| 0.1.2, a number per line | about 1,950 | 3 of 4 | 1 of 3 |

With the long question the model twice copied the example from the instructions, which the app refused. In the runs that were timed, the whole Dutch answer took half as long with the short question. The number of moments it finds changes from one wording of the question to the next.

**It still cut nearly every story off before its outcome.** None of these clips was right in all three ways. On these texts, choosing without AI does better than a model this small. A larger model was not measured.

## What the score means

The score should say how likely it is that a clip is right. It counted too much before: wrong clips scored 74 in the middle. Now, for the spoken texts:

| Score | Right clips | Wrong clips |
|---|---|---|
| 75 and higher | 14 | 0 |
| 65 to 74 | 9 | 2 |
| 50 to 64 | 26 | 15 |
| In the middle | 64 | 55 |

## What this does not measure

- **Real voices.** A computer voice never mumbles, laughs, or talks through somebody else.
- **Speakers who do not pause between subjects.** See above. Without AI, the app then finds almost nothing that is right.
- **Other hard patterns.** The reviewer also saw it go wrong with conversations in questions and answers, long stories that are cut at a quiet turning point, calm stories, jokes whose set-up sounds ordinary, and speech without punctuation.
- **Whether people like it.** Nobody can measure that beforehand.
- **A real AI.** That depends on the model. The app can only check and repair its answer. Only one small model was tried, see [above](#a-real-small-model).
- **Other languages.** The choice without AI knows words in Dutch and English. In other languages it mostly has questions, numbers, and pauses to go on.

To measure again yourself: `cd backend && uv run python tests/moment_set.py`. With `--clips review` it also shows what was chosen in that set.
