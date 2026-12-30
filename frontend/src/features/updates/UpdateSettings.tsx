import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError } from '../../api/client'
import { getHealth } from '../../api/system'
import { runYtdlp, useWorkWatch, useYtdlp, YTDLP } from '../../api/updates'
import { formatDateTime } from '../../app/format'
import { Button, ErrorNote, Field, ProgressBar, Select, Toggle } from '../../components/ui'
import { useFocusAfterRemoval } from '../../components/useFocusAfterRemoval'
import { useI18n } from '../../i18n'
import { Group } from '../settings/fields'
import { useSave } from '../settings/save'
import { SpeechModels } from '../settings/SpeechModels'
import { AppUpdate } from './AppUpdate'

/** The three kinds of updates together (SPECIFICATION.md, chapter 11). */
export function UpdateSettings() {
  const { t } = useI18n()
  const { settings } = useSave()
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })
  return (
    <>
      <Preferences />
      <Group title={t('customise.updates.app')}>
        <AppUpdate version={health.data?.version ?? '…'} />
      </Group>
      <Group title={t('customise.updates.ytdlp')}>
        {settings.imports.youtube_enabled ? (
          <Ytdlp />
        ) : (
          <p className="text-sm text-muted">{t('customise.updates.ytdlp.off')}</p>
        )}
      </Group>
      <Group title={t('customise.updates.models')} intro={t('customise.updates.models.help')}>
        <SpeechModels />
      </Group>
    </>
  )
}

function Preferences() {
  const { t } = useI18n()
  const { settings, save: saveSettings } = useSave()
  const { updates } = settings
  const save = (change: Partial<typeof updates>) => saveSettings({ updates: change })
  return (
    <div className="grid gap-5">
      <Toggle
        label={t('customise.updates.auto_check')}
        help={t('customise.updates.auto_check.help')}
        checked={updates.auto_check}
        onChange={(auto_check) => save({ auto_check })}
      />
      <Toggle
        label={t('customise.updates.auto_download')}
        help={t('customise.updates.auto_download.help')}
        checked={updates.auto_check && updates.auto_download}
        disabled={!updates.auto_check}
        onChange={(auto_download) => save({ auto_download })}
      />
      <Field label={t('customise.updates.channel')}>
        {(props) => (
          <Select
            {...props}
            className="max-w-sm"
            value={updates.channel}
            onChange={(event) => save({ channel: event.target.value as 'stable' | 'beta' })}
          >
            {(['stable', 'beta'] as const).map((channel) => (
              <option key={channel} value={channel}>
                {t(`customise.updates.channel.${channel}`)}
              </option>
            ))}
          </Select>
        )}
      </Field>
    </div>
  )
}

function Ytdlp() {
  const { t, language } = useI18n()
  const queries = useQueryClient()
  const { data, error } = useYtdlp(true)
  const run = useMutation({
    mutationFn: runYtdlp,
    onSettled: () => queries.invalidateQueries({ queryKey: YTDLP }),
  })
  // The buttons to update and to go back disappear once they have done their work.
  const { target: check, onFocus } = useFocusAfterRemoval<HTMLButtonElement>()
  // "Busy" is no longer true once the work is done.
  const refused = run.error instanceof ApiError && run.error.code === 'busy'
  useWorkWatch(refused, (working) => {
    if (!working) run.reset()
  })
  if (!data) return <ErrorNote error={error} />

  const busy = data.state !== 'idle' || run.isPending
  return (
    <div className="grid gap-3" onFocus={onFocus}>
      <p className="text-sm text-muted">
        {t('updates.installed', { version: data.active })}
        {data.checked_at && (
          <>
            <br />
            {t('customise.updates.checkedAt', { time: formatDateTime(data.checked_at, language) })}
          </>
        )}
      </p>
      <div aria-live="polite" className="grid gap-3 text-sm empty:hidden">
        {data.state !== 'idle' ? (
          <>
            <p>{t(`customise.updates.ytdlp.${data.state}`)}</p>
            <ProgressBar value={null} label={t(`customise.updates.ytdlp.${data.state}`)} />
          </>
        ) : (
          data.latest !== null &&
          !data.error_code &&
          !data.update_available && <p className="text-good">{t('updates.current')}</p>
        )}
      </div>
      {!busy && <ErrorNote error={run.error ?? data.error_code} />}
      <div className="flex flex-wrap items-center gap-2">
        {data.update_available && (
          <Button variant="primary" busy={busy} onClick={() => run.mutate('update')}>
            {t('customise.updates.ytdlp.update', { version: data.latest! })}
          </Button>
        )}
        <Button ref={check} busy={busy} onClick={() => run.mutate('check')}>
          {t('updates.check')}
        </Button>
        {data.previous && (
          <>
            <Button variant="quiet" busy={busy} onClick={() => run.mutate('rollback')}>
              {t('customise.updates.ytdlp.rollback')}
            </Button>
            <span className="text-xs text-muted">
              {t('customise.updates.ytdlp.rollback.help', { version: data.previous })}
            </span>
          </>
        )}
      </div>
    </div>
  )
}
