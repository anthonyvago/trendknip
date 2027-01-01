import { useDownloadSets, type VoiceSetId } from '../../api/voices'
import { ApiError } from '../../api/client'
import { formatBytes } from '../../app/format'
import { Button, ErrorNote, ProgressBar } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ExternalLink } from '../publish/postiz'
import { LINKS } from '../settings/links'
import { useVoiceSets, type KnownSet } from './settings'

const RULES = ['law', 'children', 'lies', 'private', 'computer', 'insult', 'imitate', 'decide'] as const
const MORE_RULES = ['behaviour', 'weak', 'groups', 'medical', 'justice'] as const

/** The rules that come with a set. Whoever downloads it agrees to them, so they stand there. */
export function Terms({ sets }: { sets: KnownSet[] }) {
  const { t } = useI18n()
  if (!sets.some((set) => set.needs_terms)) return null
  return (
    <div className="grid gap-1 text-xs text-muted">
      <p>{t('voices.terms')}</p>
      <details>
        <summary className="cursor-pointer rounded-tk font-medium text-ink">
          {t('voices.terms.show')}
        </summary>
        <ul className="list-disc py-2 pl-5">
          {[...RULES, ...MORE_RULES].map((rule) => (
            <li key={rule}>{t(`voices.terms.${rule}`)}</li>
          ))}
        </ul>
        <ExternalLink url={LINKS.supertonicLicence} label={t('voices.terms.licence')} />
      </details>
    </div>
  )
}

/** Everything that is not there yet, in one click. */
export function DownloadAll({ sets }: { sets: KnownSet[] }) {
  const { t, language } = useI18n()
  const download = useDownloadSets()
  const missing = sets.filter((set) => !set.installed)
  const waiting = missing.filter((set) => set.progress === null)
  const busy = missing.filter((set) => set.progress !== null)
  if (!missing.length) return null
  const bytes = (some: KnownSet[]) => some.reduce((sum, set) => sum + set.size_bytes, 0)
  const failed = waiting.find((set) => set.error_code)
  return (
    <div className="grid gap-2 text-sm">
      {busy.length > 0 && (
        <div role="status" className="grid gap-1.5">
          <p>{t('voices.downloading')}</p>
          <ProgressBar
            value={
              busy.reduce((sum, set) => sum + set.size_bytes * (set.progress ?? 0), 0) / bytes(busy)
            }
            label={t('voices.downloading')}
          />
        </div>
      )}
      {waiting.length > 0 && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <p className="text-muted">{t('voices.download.help')}</p>
            <Button
              busy={download.isPending}
              onClick={() => download.mutate(waiting.map((set) => set.id))}
            >
              {t('voices.download', { size: formatBytes(bytes(waiting), language) })}
            </Button>
          </div>
          <Terms sets={waiting} />
        </>
      )}
      <ErrorNote error={download.error ?? failed?.error_code} />
    </div>
  )
}

/** Next to the button that also downloads the set of the chosen voice. */
export function DownloadNote({ set }: { set: KnownSet | undefined }) {
  const { t, language } = useI18n()
  if (!set || set.progress !== null) return null
  return (
    <div className="grid gap-2">
      <p className="text-xs text-muted">
        {t('create.voice.download', { size: formatBytes(set.size_bytes, language) })}
      </p>
      <Terms sets={[set]} />
    </div>
  )
}

/**
 * An error, or the question to download a voice first: for a video that is there already, and
 * whose voice was deleted or is of an older version of the app.
 */
export function VoiceErrorNote({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useI18n()
  const { sets } = useVoiceSets('en')
  const download = useDownloadSets()
  if (!(error instanceof ApiError) || error.code !== 'voice_download_required') {
    return <ErrorNote error={error} />
  }
  const ids = (error.data.sets ?? []) as VoiceSetId[]
  const needed = sets.filter((set) => ids.includes(set.id))
  return (
    <div role="alert" className="grid gap-3 rounded-tk border border-line px-4 py-3 text-sm">
      {needed.map((set) => (
        <DownloadNote key={set.id} set={set} />
      ))}
      <div>
        <Button
          variant="primary"
          busy={download.isPending}
          onClick={() => download.mutate(ids, { onSuccess: retry })}
        >
          {t('voices.download.go_on')}
        </Button>
      </div>
      <ErrorNote error={download.error} />
    </div>
  )
}
