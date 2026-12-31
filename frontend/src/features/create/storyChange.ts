import type { Scene, Story, StoryChange } from '../../api/create'

export type SceneDraft = Pick<Scene, 'text' | 'wish'> & { id?: string; key: string }

export interface StoryDraft {
  title: string
  description: string
  hashtags: string
  scenes: SceneDraft[]
}

export const draftOf = ({ title, description, hashtags, scenes }: Story): StoryDraft => ({
  title,
  description,
  hashtags: hashtags.map((tag) => `#${tag}`).join(' '),
  scenes: scenes.map(({ id, text, wish }) => ({ id, key: id, text, wish })),
})

/** What differs from the story as it is. The backend keeps the voice and pictures of the rest. */
export function storyChange(story: Story, draft: StoryDraft): StoryChange {
  const title = draft.title.trim()
  const description = draft.description.trim()
  const hashtags = draft.hashtags
    .split(/[\s,]+/)
    .map((tag) => tag.replace(/^#+/, ''))
    .filter(Boolean)
  const scenes = draft.scenes
    .map(({ id, text, wish }) => ({ ...(id && { id }), text: text.trim(), wish: wish.trim() }))
    .filter(({ text }) => text)
  const isSame =
    scenes.length === story.scenes.length &&
    scenes.every(({ id, text, wish }, index) => {
      const old = story.scenes[index]!
      return id === old.id && text === old.text && wish === old.wish
    })
  return {
    ...(title !== story.title && { title }),
    ...(description !== story.description && { description }),
    ...(hashtags.join() !== story.hashtags.join() && { hashtags }),
    ...(!isSame && { scenes }),
  }
}
