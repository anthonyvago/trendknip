import type { Creation, CreationVideo } from '../../api/create'

export const STEPS = ['story', 'voice', 'pictures', 'video'] as const

/** How far a video is, over all its steps together. */
export function progressOf({ step, step_done, step_of }: CreationVideo): number {
  if (!step) return 0
  // The voice is on its way, which its own text says with a percentage.
  if (step === 'download') return STEPS.indexOf('voice') / STEPS.length
  const inStep = step_of ? Math.min(1, step_done / step_of) : 0
  return (STEPS.indexOf(step) + inStep) / STEPS.length
}

export const isBeingMade = ({ status }: CreationVideo) =>
  status === 'working' || status === 'waiting'

/** For the menu: all videos that are being made now, and how far they are together. */
export function runningCreations(creations: Creation[]) {
  const videos = creations
    .filter(({ status }) => status === 'working')
    .flatMap((creation) => creation.videos)
    .filter(({ status }) => status !== 'cancelled' && status !== 'failed')
  if (!videos.some(isBeingMade)) return null
  const done = videos.reduce((sum, video) => sum + (isBeingMade(video) ? progressOf(video) : 1), 0)
  return { count: videos.length, progress: done / videos.length }
}
