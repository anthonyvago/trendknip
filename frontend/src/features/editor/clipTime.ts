/**
 * The time of the source against the time of the clip, by the same rules as
 * `pipeline/timeline.py` in the backend. `backend/tests/data/timeline.json` tests both.
 */
export interface Cut {
  start_s: number
  end_s: number
}

/** A part of the source without its cuts, which are in order and do not touch. */
export interface Timeline {
  start: number
  end: number
  cuts: readonly Cut[]
  /** What comes before the start in the clip: the user's own introduction. */
  intro?: number
}

/**
 * When the clip shows this moment. A moment in a cut gives the place of the cut. Goes on
 * in a straight line before the start, also through the introduction.
 */
export function toClip({ start, cuts, intro = 0 }: Timeline, time: number): number {
  const removed = cuts.reduce(
    (sum, cut) => sum + Math.min(Math.max(time - cut.start_s, 0), cut.end_s - cut.start_s),
    0,
  )
  return intro + time - start - removed
}

/** Which moment the clip shows. At a cut that is the first moment after it. */
export function toSource({ start, cuts, intro = 0 }: Timeline, time: number): number {
  let moment = start + time - intro
  for (const cut of cuts) {
    if (moment < cut.start_s) break
    moment += cut.end_s - cut.start_s
  }
  return moment
}

export const lengthOf = (timeline: Timeline) => toClip(timeline, timeline.end)
