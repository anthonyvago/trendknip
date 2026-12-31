import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import {
  PLATFORMS,
  useOnline,
  usePostTexts,
  useRecordPost,
  useSaveTexts,
  type OwnTexts,
  type Platform,
  type PostTexts,
} from '../../api/byHand'
import type { ApprovedClip, Publication } from '../../api/publish'
import { copyText } from '../../app/copy'
import { Button, Dialog, Field, Select, TextInput } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ClipRow } from './ClipRow'
import { addDays, dayKey, parseDay } from './dates'
import { platformName } from './draft'
import { CheckedField, PublishError, Step, TextArea } from './parts'
import { momentOf } from './PublicationCard'

const PLATFORM_KEY = 'trendknip.by_hand.platform'
/** How long "Copied" stays in view. */
const COPIED_MS = 2500

function usePlatform() {
  const [platform, setPlatform] = useState<Platform>(
    () =>
      PLATFORMS.find((name) => name === localStorage.getItem(PLATFORM_KEY)) ?? PLATFORMS[0],
  )
  const choose = (next: Platform) => {
    localStorage.setItem(PLATFORM_KEY, next)
    setPlatform(next)
  }
  return [platform, choose] as const
}

function CopyButton({ text, label, name }: { text: string; label: string; name: string }) {
  const { t } = useI18n()
  const [result, setResult] = useState<'copied' | 'failed' | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])

  const copy = async () => {
    const done = await copyText(text)
    setResult(done ? 'copied' : 'failed')
    clearTimeout(timer.current)
    if (done) timer.current = setTimeout(() => setResult(null), COPIED_MS)
  }
  return (
    <span className="inline-grid">
      <Button aria-label={name} onClick={() => void copy()}>
        {result === 'copied' ? t('publish.hand.copied') : label}
      </Button>
      <span role="status" className={result === 'failed' ? 'mt-1 text-xs text-bad' : 'sr-only'}>
        {result && t(`publish.hand.${result}`)}
      </span>
    </span>
  )
}

/** Saves by itself when the user leaves a field. */
function Texts({
  clip,
  platform,
  texts,
  value,
  onChange,
}: {
  clip: ApprovedClip
  platform: Platform
  texts: PostTexts
  value: OwnTexts
  onChange: (value: OwnTexts) => void
}) {
  const { t } = useI18n()
  const save = useSaveTexts(clip.id, platform)
  const store = () => {
    if (value.title !== texts.title || value.content !== texts.content) save.mutate(value)
  }
  const tooLong = (used: number, limit: number) =>
    used > limit
      ? t('publish.problem.text_too_long', { channel: platformName(platform), limit })
      : undefined
  const creditGone = texts.attribution && !value.content.includes(texts.attribution)

  return (
    <div className="grid max-w-2xl gap-4 pt-3">
      {texts.title_limit !== null && (
        <CheckedField
          label={t('publish.texts.name')}
          error={tooLong([...value.title].length, texts.title_limit)}
        >
          {(control) => (
            <TextInput
              {...control}
              value={value.title}
              onChange={(event) => onChange({ ...value, title: event.target.value })}
              onBlur={store}
            />
          )}
        </CheckedField>
      )}
      <CheckedField
        label={t('publish.hand.text')}
        error={
          creditGone
            ? t('publish.hand.credit', { credit: texts.attribution })
            : tooLong(value.content.length, texts.text_limit)
        }
      >
        {(control) => (
          <TextArea
            {...control}
            rows={6}
            value={value.content}
            onChange={(event) => onChange({ ...value, content: event.target.value })}
            onBlur={store}
          />
        )}
      </CheckedField>
      <PublishError error={save.error} />
      {texts.edited && (
        <Button
          variant="quiet"
          className="justify-self-start"
          busy={save.isPending}
          onClick={() => save.mutate(null, { onSuccess: onChange })}
        >
          {t('publish.hand.reset')}
        </Button>
      )}
    </div>
  )
}

/** Today is now. An earlier day is over, so whatever was exported that day counts. */
function momentOn(day: string): Date | null {
  const date = parseDay(day)
  if (!date) return null
  const now = new Date()
  return day === dayKey(now) ? now : new Date(addDays(date, 1).getTime() - 60_000)
}

function PostedDialog({
  clip,
  platform,
  onClose,
}: {
  clip: ApprovedClip
  platform: Platform
  onClose: () => void
}) {
  const { t } = useI18n()
  const record = useRecordPost()
  const [day, setDay] = useState(() => dayKey(new Date()))
  const moment = momentOn(day)
  const isWrong = !moment || moment > new Date()
  return (
    <Dialog
      title={t('publish.hand.posted.title', { platform: platformName(platform) })}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('publish.back')}</Button>
          <Button
            variant="primary"
            busy={record.isPending}
            aria-disabled={isWrong || undefined}
            onClick={() =>
              !isWrong &&
              record.mutate(
                { clip_id: clip.id, platform, posted_at: moment.toISOString() },
                { onSuccess: onClose },
              )
            }
          >
            {t('publish.hand.posted.save')}
          </Button>
        </>
      }
    >
      <PublishError error={record.error} />
      <p>{t('publish.hand.posted.text')}</p>
      <CheckedField
        label={t('publish.hand.posted.day')}
        error={isWrong ? t('publish.hand.posted.wrong') : undefined}
      >
        {(control) => (
          <TextInput
            {...control}
            type="date"
            data-autofocus
            max={dayKey(new Date())}
            value={day}
            onChange={(event) => setDay(event.target.value)}
          />
        )}
      </CheckedField>
    </Dialog>
  )
}

/** Where the clip is online, and whether that is still the clip as it is now. */
export function Online({ posts }: { posts: Publication[] }) {
  const { t, language } = useI18n()
  return posts.map((post) => (
    <p key={post.id} className="text-xs">
      <Link
        to={`/publish?view=calendar&day=${dayKey(momentOf(post))}`}
        className="font-medium underline"
      >
        {t('publish.hand.online', {
          channel: post.channel_name,
          day: momentOf(post).toLocaleDateString(language, { dateStyle: 'medium' }),
        })}
      </Link>
      {post.clip_changed && <span className="text-muted"> {t('publish.post.changed')}</span>}
    </p>
  ))
}

function HandRow({
  clip,
  platform,
  posts,
}: {
  clip: ApprovedClip
  platform: Platform
  posts: Publication[]
}) {
  const { t } = useI18n()
  const texts = usePostTexts(clip.id, platform)
  const [typed, setTyped] = useState<OwnTexts | null>(null)
  const [saying, setSaying] = useState(false)
  const value = typed ?? texts.data
  const title = clip.title

  return (
    <ClipRow clip={clip}>
      <Online posts={posts} />
      <PublishError error={texts.error} />
      {texts.data && value && (
        <>
          <div className="mt-1 flex flex-wrap items-start gap-2">
            {texts.data.title_limit !== null && (
              <CopyButton
                text={value.title}
                label={t('publish.hand.copy_title')}
                name={t('publish.hand.copy_title.label', { title })}
              />
            )}
            <CopyButton
              text={value.content}
              label={t('publish.hand.copy_text')}
              name={t('publish.hand.copy_text.label', { title })}
            />
            {clip.exports.length > 0 && (
              <Button
                variant="quiet"
                aria-label={t('publish.hand.posted.label', { title })}
                onClick={() => setSaying(true)}
              >
                {t('publish.hand.posted')}
              </Button>
            )}
          </div>
          <details className="text-sm">
            <summary className="w-fit cursor-pointer text-xs text-muted">
              {t('publish.hand.edit')}
            </summary>
            <Texts
              clip={clip}
              platform={platform}
              texts={texts.data}
              value={value}
              onChange={({ title: name, content }) => setTyped({ title: name, content })}
            />
          </details>
        </>
      )}
      {saying && (
        <PostedDialog clip={clip} platform={platform} onClose={() => setSaying(false)} />
      )}
    </ClipRow>
  )
}

/** Posting without Postiz: the file, the texts to copy, and saying that it is done. */
export function ByHand({ approved }: { approved: ApprovedClip[] }) {
  const { t } = useI18n()
  const [platform, setPlatform] = usePlatform()
  const online = useOnline()
  return (
    <Step title={t('publish.file.title')} help={t('publish.file.text')}>
      {approved.length > 0 ? (
        <>
          <div className="max-w-60">
            <Field label={t('publish.hand.platform')}>
              {(control) => (
                <Select
                  {...control}
                  value={platform}
                  onChange={(event) => setPlatform(event.target.value as Platform)}
                >
                  {PLATFORMS.map((name) => (
                    <option key={name} value={name}>
                      {platformName(name)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <PublishError error={online.error} />
          <ul className="-my-2.5 divide-y divide-line">
            {approved.map((clip) => (
              <HandRow
                key={`${clip.id} ${platform}`}
                clip={clip}
                platform={platform}
                posts={online.data?.filter(({ clip_id }) => clip_id === clip.id) ?? []}
              />
            ))}
          </ul>
        </>
      ) : (
        <div className="grid justify-items-start gap-3 text-sm">
          <p>{t('publish.file.none')}</p>
          <Link to="/projects" className="btn btn-secondary">
            {t('publish.file.projects')}
          </Link>
        </div>
      )}
    </Step>
  )
}
