import type { Clip } from '../../api/clips'
import type { Job } from '../../api/projects'
import { useI18n } from '../../i18n'
import { contributionText } from '../rights/contribution'
import { openSection } from './Section'

/** What the user wanted to add to a video of someone else, until this clip has it. */
export function ContributionReminder({ job, clip }: { job: Job; clip: Clip | undefined }) {
  const i18n = useI18n()
  const { t } = i18n
  const rights = job.source?.rights
  const hasVoice = Boolean(clip?.voice.parts.length)
  const wanted = rights?.contribution
  const left = hasVoice
    ? wanted?.filter((item) => item !== 'voice' && item !== 'intro')
    : wanted
  const adds = contributionText(rights && { ...rights, contribution: left ?? null }, i18n)
  if (adds === null || (hasVoice && !adds)) return null
  return (
    <p className="border-b border-line px-4 py-2 text-xs text-muted">
      {adds ? t('rights.contribution.reminder', { adds }) : t('rights.contribution.reminder.none')}{' '}
      {clip && !hasVoice && (wanted?.includes('voice') || wanted?.includes('intro')) && (
        <button
          type="button"
          className="cursor-pointer underline underline-offset-2 hover:text-text"
          onClick={() => openSection('voice')}
        >
          {t('rights.contribution.to_voice')}
        </button>
      )}
    </p>
  )
}
