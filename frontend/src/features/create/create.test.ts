import { expect, it } from 'vitest'

import type { Creation, Plan } from '../../api/create'
import { makeCreation, makeStory, makeVideo } from '../../../e2e/fakeCreate'
import { effectiveOptions } from './options'
import { changedPlan, lengthsWith, planDifference } from './plan'
import { progressOf, runningCreations } from './progress'
import { draftOf, storyChange } from './storyChange'

const plan: Plan = makeCreation().plan

it('keeps a change of the user until the prompt says something else about it', () => {
  const changes = { count: { value: 3, instead: 1 } }
  expect(changedPlan(plan, changes).count).toBe(3)
  // The user goes on typing about something else.
  expect(changedPlan({ ...plan, seconds: 40 }, changes)).toMatchObject({ count: 3, seconds: 40 })
  expect(changedPlan({ ...plan, count: 5 }, changes).count).toBe(5)
})

it('sends only what differs from the prompt', () => {
  expect(planDifference(plan, plan)).toEqual({})
  expect(planDifference(plan, { ...plan, language: 'en' })).toEqual({ language: 'en' })
  expect(lengthsWith(22)).toContain(22)
})

it('drops a voice that does not speak the language', () => {
  const { options } = makeCreation()
  const wish = { voice: { kind: 'computer' as const, id: 'en-emma', speed: 1 } }
  const dutch = { id: 'nl-fien', name: 'Fien', language: 'nl' as const, gender: 'f' as const, sample_url: null }
  expect(effectiveOptions(options, wish, [dutch]).voice).toEqual(options.voice)
  expect(effectiveOptions(options, { voice: { kind: 'own' } }, [dutch]).voice).toEqual({ kind: 'own' })
})

it('sends only what changed in a story', () => {
  const story = makeStory(0)
  const draft = draftOf(story)
  expect(storyChange(story, draft)).toEqual({})
  expect(storyChange(story, { ...draft, hashtags: '#een, twee' })).toEqual({ hashtags: ['een', 'twee'] })
  const [first, second] = draft.scenes
  const scenes = [first!, { ...second!, text: 'Anders.' }, { key: 'new-1', text: ' ', wish: '' }]
  expect(storyChange(story, { ...draft, scenes }).scenes).toEqual([
    { id: first!.id, text: first!.text, wish: first!.wish },
    { id: second!.id, text: 'Anders.', wish: second!.wish },
  ])
})

it('counts all steps of a video, and all videos that are being made', () => {
  const video = makeVideo(0, { status: 'working', step: 'pictures', step_done: 1, step_of: 2 })
  expect(progressOf(video)).toBe(0.625)
  expect(progressOf(makeVideo(0))).toBe(0)
  const creation = (part: Partial<Creation>) => makeCreation({ videos: [video, makeVideo(1)], ...part })
  expect(runningCreations([creation({})])).toEqual({ count: 2, progress: 0.3125 })
  expect(runningCreations([creation({ status: 'cancelled' })])).toBeNull()
})
