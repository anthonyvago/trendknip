# Automatic framing: how well does it work?

At every moment the app chooses who is in the frame, and it keeps the frame as still as possible. This document describes the fixed set of scenes we measure that with. The scenes are in `backend/tests/framing_scenes.py` and run in CI.

## How we measure

Every scene is simulated: the position of every face is known at every moment. The app gets what face detection would report, with noise and gaps. Then we compare the chosen frame with the real position, picture by picture. So the scenes test the choices of the app, not the face detection itself.

| Measure | Meaning | Goal `[inference]` |
|---|---|---|
| In frame | Share of the time in which the face of the speaker is completely in the frame | At least 98%, with the exceptions below |
| Starts | How often the frame starts to move from standing still | 0 for someone who sits, 1 for each walk |
| Acceleration | Highest acceleration, in frame widths per second² | At most 2.0 |
| Missed cuts | Shots that start with a wrong frame | 0 |
| Whole picture | Share of the time in which the whole picture is shown small in the clip | 0%, except when two people talk at the same time |

Exceptions:

- When two people take turns talking, the goal is 88%. The frame changes a few tenths of a second too early or too late.
- When a passer-by or someone in the background says something briefly, the frame stays with the main person. The goals there are 90% and 92%.

The exact limit for each scene is in the test set. Every scene runs with five different kinds of noise.

## Result

Before and **after** the improvement of December 2026.

| Scene | In frame | Starts | Acceleration | Missed cuts | Whole picture |
|---|---|---|---|---|---|
| Sits still | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |
| Sways lightly, 1080p | 100% → **100%** | 17 → **0** | 0.8 → **0.0** | 0 → **0** | 0% → **0%** |
| The same, 4K | 100% → **100%** | 29 → **0** | 0.6 → **0.0** | 0 → **0** | 0% → **0%** |
| The same, 720p | 100% → **100%** | 10 → **0** | 1.0 → **0.0** | 0 → **0** | 0% → **0%** |
| Leans to the side now and then | 100% → **100%** | 3 → **0** | 1.1 → **0.0** | 0 → **0** | 0% → **0%** |
| Walks, 1080p | 66% → **100%** | 1 → **1** | 1.3 → **0.5** | 0 → **0** | 0% → **0%** |
| Walks, 4K | 29% → **100%** | 1 → **1** | 1.1 → **0.5** | 0 → **0** | 0% → **0%** |
| Walks slowly, 4K | 40% → **100%** | 1 → **1** | 1.1 → **0.4** | 0 → **0** | 0% → **0%** |
| Walks, 720p | 100% → **100%** | 1 → **1** | 1.9 → **0.5** | 0 → **0** | 0% → **0%** |
| Walks back and forth | 73% → **100%** | 3 → **1** | 2.1 → **0.5** | 0 → **0** | 0% → **0%** |
| Runs | 41% → **99%** | 1 → **1** | 2.1 → **1.6** | 0 → **0** | 0% → **0%** |
| Runs, far away | 100% → **100%** | 0 → **1** | 0.0 → **1.4** | 0 → **0** | 100% → **0%** |
| Close-up | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |
| Two people take turns talking | 100% → **93%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 100% → **0%** |
| Two people talk at the same time | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 100% → **100%** |
| Two people close together, 1:1 | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |
| A listener is in the picture too | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |
| Fast cuts | 87% → **100%** | 0 → **0** | 0.0 → **0.0** | 3 → **0** | 10% → **0%** |
| Remainder of another shot at the start | 6% → **100%** | 0 → **0** | 0.0 → **0.0** | 1 → **0** | 0% → **0%** |
| Short shot in between | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 75% → **0%** |
| Someone walks through the picture | 8% → **92%** | 0 → **0** | 0.0 → **0.0** | 1 → **0** | 0% → **0%** |
| Small face in the background | 93% → **93%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |
| Side view for a moment, while walking | 100% → **100%** | 0 → **1** | 0.0 → **0.4** | 0 → **0** | 100% → **0%** |
| Side view for a moment, next to a listener | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 100% → **0%** |
| The speaker walks away | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 100% → **0%** |
| Stands up, vertical video to 1:1 | 94% → **100%** | 1 → **1** | 1.2 → **0.5** | 0 → **0** | 0% → **0%** |
| A flash | 100% → **100%** | 3 → **0** | 0.6 → **0.0** | 0 → **0** | 0% → **0%** |
| Nobody in the picture | 100% → **100%** | 0 → **0** | 0.0 → **0.0** | 0 → **0** | 0% → **0%** |

### Slides, fades, and helpers (0.1.2)

A test with real recordings showed what the scenes above miss, so these were added. Before and **after** 0.1.2. For a slide, "in frame" means that all of it is visible. The scenes above score the same as before.

| Scene | In frame | Changes of person or frame | Whole picture |
|---|---|---|---|
| A helper bends down behind the speaker, twice | 100% → **100%** | 4 → **0** | 29% → **0%** |
| A hand before the face, next to a listener | 69% → **100%** | 2 → **0** | 0% → **0%** |
| Turned away for most of the shot | 100% → **100%** | 0 → **0** | 0% → **0%** |
| Someone walks past an empty stage | 100% → **92%** | 0 → **0** | 0% → **0%** |
| Wide shot of a stage, nobody clearly talks | 71% → **100%** | 0 → **0** | 0% → **100%** |
| Wide shot of a stage, one of two talks | 100% → **100%** | 0 → **0** | 0% → **0%** |
| A slide with a photo of somebody | 0% → **100%** | 0 → **0** | 0% → **100%** |
| A slide | 0% → **100%** | 0 → **0** | 0% → **100%** |
| A slide, then the speaker | 58% → **100%** | 0 → **0** | 0% → **42%** |
| The speaker small in a corner of a slide | 0% → **100%** | 0 → **0** | 0% → **100%** |
| The speaker in front of a slide | 100% → **100%** | 0 → **0** | 0% → **0%** |
| One picture fades over into another | 99% → **100%** | 1 → **1** | 0% → **0%** |
| The speaker fades over into a slide | 52% → **100%** | 0 → **1** | 0% → **50%** |

One thing got worse on purpose: when someone walks past an empty stage, the frame no longer follows them.

### On real recordings

We compared the frames of 17 clips from three Dutch talks, before and after, and looked at pictures of 10 of them `[inference]`. The last adjustment, for the helper, was checked on two of the three talks.

- Slides that were cut through are now shown as a whole, also with the speaker small in a corner.
- In one clip of 53 seconds a helper worked behind the speaker. The frame went to the whole picture twice, and now stays with the speaker.
- On a wide shot of a stage with small faces, the app often showed the wrong person. It now shows the whole stage when it is not clear who talks. So there is more whole picture than before.
- Still wrong: a speaker who points at a slide with a photo, seen from the side. The frame then showed the photo for three seconds.

Finding faces and shots takes about half the work it did, because the video is read once instead of twice and a known face is followed instead of searched for:

| Recording | Length of the clips | Processor time |
|---|---|---|
| 1080p, 3 clips | 108 s | 79 → **43 s** |
| 576p, 4 clips | 84 s | 36 → **20 s** |
| 576p, 10 clips | 161 s | 72 → **41 s** |

To measure again yourself: `cd backend && uv run python tests/framing_scenes.py`.

## How the app chooses

1. **Shots.** Every cut gets a frame of its own, and so does a picture that fades or slides over into the next. The frame never glides through a cut.
2. **Who.** Mouth movement only counts while something is being said, and is weighed together with how long and how large someone is in the picture. Changing costs points, so a short remark changes nothing. Somebody who hardly talks in the whole shot counts for less. If it is not clear who is talking, the app shows everyone.
3. **Slides.** A slide or a screen that the frame would cut through is shown as a whole, small, unless somebody stands in front of it. The app recognises one by few colours, little movement, and edges outside the frame.
4. **Moving.** The app knows the whole clip beforehand and looks for the calmest movement that keeps the face in the frame. All limits are a share of the frame, so 4K and 720p move the same way.

## What this does not measure

- Whether face detection finds a face, for example in the dark, with a face mask, or from the side.
- Whether someone who laughs or chews is taken for a speaker.
- Real recordings in CI. We do not keep recordings of real people in the project. Judge a few clips of those yourself, and use **Choose** when the frame is not right.
