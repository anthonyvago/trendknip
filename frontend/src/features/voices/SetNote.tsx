import { useAcceptTerms, useDownloadSets, type VoiceSet, type VoiceSetId } from '../../api/voices'
import { ApiError } from '../../api/client'
import { formatBytes } from '../../app/format'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ExternalLink } from '../publish/postiz'
import { LINKS } from '../settings/links'
import { isOnItsWay, needsTerms, useVoiceSets } from './settings'

const RULES = ['law', 'children', 'lies', 'private', 'computer', 'insult', 'imitate', 'decide'] as const
const MORE_RULES = ['behaviour', 'weak', 'groups', 'medical', 'justice'] as const

function Rules() {
  const { t } = useI18n()
  return (
    <ul className="list-disc columns-2 gap-8 pl-5 max-[44rem]:columns-1">
      {[...RULES, ...MORE_RULES].map((rule) => (
        <li key={rule} className="break-inside-avoid">{t(`voices.terms.${rule}`)}</li>
      ))}
    </ul>
  )
}

/** The rules of Supertonic before its first use. The button next to it is the yes. */
export function Terms() {
  const { t } = useI18n()
  return (
    <div className="grid gap-2 rounded-tk border border-line px-3.5 py-3 text-xs">
      <p className="font-medium">{t('voices.terms')}</p>
      {/* All of them in view: nobody agrees to what is cut off. */}
      <div className="text-muted">
        <Rules />
      </div>
      <div>
        <ExternalLink url={LINKS.supertonicLicence} label={t('voices.terms.licence')} />
      </div>
    </div>
  )
}

/** The same rules, to read again in the settings. */
export function TermsInSettings() {
  const { t } = useI18n()
  return (
    <details className="text-sm">
      <summary className="cursor-pointer rounded-tk font-medium">{t('voices.terms.title')}</summary>
      <div className="grid gap-3 py-2 text-muted">
        <Rules />
        <div>
          <ExternalLink url={LINKS.supertonicLicence} label={t('voices.terms.licence')} />
        </div>
      </div>
    </details>
  )
}

/** Says it once when the disk is too full for what the app gets by itself. */
export function NoSpace({ sets }: { sets: VoiceSet[] }) {
  const { t, language } = useI18n()
  const short = sets
    .filter(({ state }) => state === 'no_space')
    .map((set) => (set.needed_bytes ?? 0) - (set.free_bytes ?? 0))
  if (!short.length) return null
  return (
    <p className="text-sm text-muted">
      {t('voices.no_space', { size: formatBytes(Math.max(...short), language) })}
    </p>
  )
}

/** With the switch in the settings off: everything that is not there yet, in one click. */
export function DownloadAll() {
  const { t, language } = useI18n()
  const { automatic, sets } = useVoiceSets()
  const download = useDownloadSets()
  const away = sets.filter(({ state }) => state === 'away')
  if (automatic || !away.length) return null
  const size = away.reduce((sum, set) => sum + set.size_bytes, 0)
  return (
    <div className="grid gap-2 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <p className="text-muted">{t('voices.download.help')}</p>
        <Button busy={download.isPending} onClick={() => download.mutate(away.map(({ id }) => id))}>
          {t('voices.download', { size: formatBytes(size, language) })}
        </Button>
      </div>
      <ErrorNote error={download.error} />
    </div>
  )
}

/** Next to the button that uses a voice: what happens first. */
export function BeforeUse({ set }: { set: VoiceSet | undefined }) {
  const { t, language } = useI18n()
  if (!set) return null
  const size = formatBytes(set.size_bytes, language)
  const text =
    set.state === 'away'
      ? t('create.voice.download', { size })
      : set.state === 'retrying'
        ? t('voices.offline')
        : isOnItsWay(set)
          ? t('create.voice.coming', { percent: percentOf(set) })
          : null
  return (
    <div className="grid gap-2">
      {text && <p className="text-xs text-muted">{text}</p>}
      {needsTerms(set) && <Terms />}
    </div>
  )
}

const percentOf = ({ progress }: VoiceSet) => Math.floor(progress * 100)

/** Behind a voice that cannot read the story of the user yet: why it plays a sample. */
export function useStateText() {
  const { t } = useI18n()
  return (set: VoiceSet) => {
    if (set.state === 'coming') return t('voices.coming', { percent: percentOf(set) })
    if (set.state === 'queued') return t('voices.queued')
    if (set.state === 'retrying') return t('voices.retrying')
    return t('voices.sample')
  }
}

/** An error, or what the user has to say yes to first. */
export function VoiceErrorNote({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useI18n()
  const { sets } = useVoiceSets()
  const download = useDownloadSets()
  const accept = useAcceptTerms()
  const asks =
    error instanceof ApiError &&
    (error.code === 'voice_download_required' || error.code === 'voice_terms_required')
  if (!asks) return <ErrorNote error={error} />
  const ids = (error.data.sets ?? []) as VoiceSetId[]
  const isTerms = error.code === 'voice_terms_required'
  const say = isTerms ? accept : download
  return (
    <div role="alert" className="grid gap-3 rounded-tk border border-line px-4 py-3 text-sm">
      {isTerms ? (
        <Terms />
      ) : (
        sets
          .filter((set) => ids.includes(set.id))
          .map((set) => <BeforeUse key={set.id} set={{ ...set, accepted: true }} />)
      )}
      <div>
        <Button
          variant="primary"
          busy={say.isPending}
          onClick={() => say.mutate(ids, { onSuccess: retry })}
        >
          {t(isTerms ? 'voices.terms.go_on' : 'voices.download.go_on')}
        </Button>
      </div>
      <ErrorNote error={say.error} />
    </div>
  )
}
