import { useRef, useState } from 'react'

import { mediaUrl } from '../../api/client'
import {
  useCreateChoices,
  type CreationVideo,
  type Story,
  type useVideoActions,
} from '../../api/create'
import { Button, Dialog, Field, TextInput, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { More } from '../settings/fields'
import { VoiceErrorNote } from '../voices/SetNote'
import { useSourceName } from './PictureSources'
import { draftOf, storyChange, type SceneDraft } from './storyChange'

const MAX_SCENES = 20

/** The text and pictures of one video, sentence by sentence. */
export function StoryEditor({
  video,
  story,
  actions,
  onClose,
}: {
  video: CreationVideo
  story: Story
  actions: ReturnType<typeof useVideoActions>
  onClose: () => void
}) {
  const { t } = useI18n()
  const sourceName = useSourceName()
  const errorText = useErrorText()
  const sources = useCreateChoices().data?.pictures.filter(({ ready }) => ready) ?? []
  const [draft, setDraft] = useState(() => draftOf(story))
  const [wish, setWish] = useState('')
  const added = useRef(0)
  const { change, make, rewrite, picture } = actions
  const busy = change.isPending || make.isPending || rewrite.isPending
  const { title, description, hashtags, scenes } = draft

  const setScenes = (next: SceneDraft[]) => setDraft({ ...draft, scenes: next })
  const edit = (key: string, part: Partial<SceneDraft>) =>
    setScenes(scenes.map((scene) => (scene.key === key ? { ...scene, ...part } : scene)))
  const save = async () => {
    const changes = storyChange(story, draft)
    try {
      if (Object.keys(changes).length) await change.mutateAsync(changes)
      // With only another title or description the video itself is still right.
      if (changes.scenes || video.outdated) await make.mutateAsync(undefined)
      onClose()
    } catch {
      // Both mutations keep their error, which shows below.
    }
  }
  const usable = title.trim() !== '' && scenes.some(({ text }) => text.trim())

  return (
    <Dialog
      wide
      title={t('create.story.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button variant="primary" disabled={!usable} busy={busy} onClick={() => void save()}>
            {t('create.story.save')}
          </Button>
        </>
      }
    >
      <Field label={t('create.story.name')}>
        {(props) => (
          <TextInput
            {...props}
            maxLength={100}
            value={title}
            onChange={(event) => setDraft({ ...draft, title: event.target.value })}
          />
        )}
      </Field>
      <ol aria-label={t('create.story.scenes')} className="grid gap-3">
        {scenes.map(({ key, id, text, wish: seen, title: over }, index) => {
          // The newest picture, also after asking for another one here.
          const shown = video.story?.scenes.find((scene) => scene.id === id)?.picture
          const number = index + 1
          return (
            <li
              key={key}
              className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-3 rounded-tk border border-line p-3"
            >
              <div className="aspect-[9/16] self-start overflow-hidden rounded-tk bg-bg">
                {shown?.thumbnail_url && (
                  <img
                    src={mediaUrl(shown.thumbnail_url)}
                    alt=""
                    className="size-full object-cover"
                  />
                )}
              </div>
              <div className="grid content-start gap-2">
                <textarea
                  aria-label={t('create.story.sentence', { number })}
                  rows={2}
                  maxLength={300}
                  value={text}
                  onChange={(event) => edit(key, { text: event.target.value })}
                  className="input resize-y"
                />
                <TextInput
                  aria-label={t('create.story.picture', { number })}
                  placeholder={t('create.story.picture.placeholder')}
                  maxLength={300}
                  value={seen}
                  onChange={(event) => edit(key, { wish: event.target.value })}
                />
                {over !== undefined && (
                  <textarea
                    aria-label={t('create.story.over', { number })}
                    placeholder={t('create.story.over.placeholder')}
                    rows={2}
                    maxLength={120}
                    value={over}
                    onChange={(event) => edit(key, { title: event.target.value })}
                    className="input resize-y"
                  />
                )}
                {shown?.error_code && (
                  <p className="text-xs text-bad">{errorText(shown.error_code)}</p>
                )}
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  {id && shown && (
                    <select
                      aria-label={t('create.story.other_picture_name', { number })}
                      value=""
                      disabled={picture.isPending}
                      onChange={(event) =>
                        picture.mutate({ scene: id, source: event.target.value })
                      }
                      className="cursor-pointer rounded-tk border border-line bg-bg px-1.5 py-1"
                    >
                      <option value="" disabled>
                        {t('create.story.other_picture')}
                      </option>
                      {sources.map((source) => (
                        <option key={source.id} value={source.id}>
                          {sourceName(source.id)}
                        </option>
                      ))}
                    </select>
                  )}
                  {scenes.length > 1 && (
                    <Button
                      variant="quiet"
                      className="min-h-7 px-2 py-0.5 text-xs"
                      aria-label={t('create.story.remove_name', { number })}
                      onClick={() => setScenes(scenes.filter((scene) => scene.key !== key))}
                    >
                      {t('create.story.remove')}
                    </Button>
                  )}
                  {shown?.credit && (
                    <span className="text-muted wrap-anywhere">{shown.credit}</span>
                  )}
                </div>
              </div>
            </li>
          )
        })}
      </ol>
      {scenes.length < MAX_SCENES && (
        <Button
          className="justify-self-start"
          onClick={() =>
            setScenes([...scenes, { key: `new-${++added.current}`, text: '', wish: '' }])
          }
        >
          {t('create.story.add')}
        </Button>
      )}
      <More label={t('create.story.post')}>
        <Field label={t('create.story.description')}>
          {(props) => (
            <textarea
              {...props}
              rows={3}
              maxLength={1000}
              value={description}
              onChange={(event) => setDraft({ ...draft, description: event.target.value })}
              className="input resize-y"
            />
          )}
        </Field>
        <Field label={t('create.story.hashtags')}>
          {(props) => (
            <TextInput
              {...props}
              value={hashtags}
              onChange={(event) => setDraft({ ...draft, hashtags: event.target.value })}
            />
          )}
        </Field>
      </More>
      <More label={t('create.story.rewrite')}>
        <Field label={t('create.story.rewrite.wish')} help={t('create.story.rewrite.help')}>
          {(props) => (
            <TextInput
              {...props}
              maxLength={300}
              value={wish}
              placeholder={t('create.story.rewrite.example')}
              onChange={(event) => setWish(event.target.value)}
            />
          )}
        </Field>
        <Button
          className="justify-self-start"
          busy={busy}
          onClick={() => rewrite.mutate(wish.trim(), { onSuccess: onClose })}
        >
          {t('create.story.rewrite.go')}
        </Button>
      </More>
      <VoiceErrorNote
        error={change.error ?? make.error ?? rewrite.error ?? picture.error}
        retry={() =>
          rewrite.error
            ? rewrite.mutate(wish.trim(), { onSuccess: onClose })
            : make.mutate(undefined, { onSuccess: onClose })
        }
      />
    </Dialog>
  )
}
