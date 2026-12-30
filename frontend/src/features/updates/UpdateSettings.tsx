import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'

import { request } from '../../api/client'
import { useSettings, useUpdateSettings, type Settings } from '../../api/settings'
import { getHealth } from '../../api/system'
import { MODELS, runYtdlp, useModels, useYtdlp, YTDLP, type SpeechModel } from '../../api/updates'
import { formatBytes, formatDateTime } from '../../app/format'
import { Button, ErrorNote, Field, ProgressBar, Select, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { AppUpdate } from './AppUpdate'
import { hasNewYtdlp } from './appUpdate'

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="grid gap-3 border-t border-line pt-5">
      <h3 className="font-display font-semibold">{title}</h3>
      {children}
    </section>
  )
}

/** The three kinds of updates together (SPECIFICATION.md, chapter 11). */
export function UpdateSettings() {
  const { t } = useI18n()
  const settings = useSettings().data
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth })
  if (!settings) return null
  return (
    <div className="grid gap-6">
      <Preferences updates={settings.updates} />
      <Part title={t('customise.updates.app')}>
        <AppUpdate version={health.data?.version ?? '…'} />
      </Part>
      <Part title={t('customise.updates.ytdlp')}>
        {settings.imports.youtube_enabled ? (
          <Ytdlp />
        ) : (
          <p className="max-w-prose text-sm text-muted">{t('customise.updates.ytdlp.off')}</p>
        )}
      </Part>
      <Part title={t('customise.updates.models')}>
        <Models inUse={settings.whisper.model} />
      </Part>
    </div>
  )
}

function Preferences({ updates }: { updates: Settings['updates'] }) {
  const { t } = useI18n()
  const { mutate, error } = useUpdateSettings()
  const save = (change: Partial<Settings['updates']>) => mutate({ updates: change })
  return (
    <div className="grid gap-4">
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
      <ErrorNote error={error} />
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
  if (!data) return <ErrorNote error={error} />

  const busy = data.state !== 'idle' || run.isPending
  return (
    <div className="grid gap-3">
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
          !hasNewYtdlp(data) && <p className="text-good">{t('updates.current')}</p>
        )}
      </div>
      {!busy && <ErrorNote error={run.error ?? data.error_code} />}
      <div className="flex flex-wrap items-center gap-2">
        {hasNewYtdlp(data) && (
          <Button variant="primary" disabled={busy} onClick={() => run.mutate('update')}>
            {t('customise.updates.ytdlp.update', { version: data.latest! })}
          </Button>
        )}
        <Button disabled={busy} onClick={() => run.mutate('check')}>
          {t('updates.check')}
        </Button>
        {data.previous && (
          <>
            <Button variant="quiet" disabled={busy} onClick={() => run.mutate('rollback')}>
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

function Models({ inUse }: { inUse: string }) {
  const { t } = useI18n()
  const { data, error } = useModels()
  return (
    <>
      <p className="max-w-prose text-sm text-muted">{t('customise.updates.models.help')}</p>
      <ErrorNote error={error} />
      <ul className="divide-y divide-line">
        {data
          ?.filter(({ kind }) => kind === 'speech')
          .map((model) => <ModelRow key={model.id} model={model} inUse={model.id === inUse} />)}
      </ul>
    </>
  )
}

function ModelRow({ model, inUse }: { model: SpeechModel; inUse: boolean }) {
  const { t, language } = useI18n()
  const queries = useQueryClient()
  const onSettled = () => queries.invalidateQueries({ queryKey: MODELS })
  const download = useMutation({
    mutationFn: () => request<unknown>('POST', `/api/models/${model.id}/download`),
    onSettled,
  })
  const remove = useMutation({
    mutationFn: () => request<void>('DELETE', `/api/models/${model.id}`),
    onSettled,
  })
  const running = model.download !== null && !model.download.error_code
  const note = inUse
    ? 'customise.updates.models.inUse'
    : model.recommended && !model.installed
      ? 'customise.updates.models.recommended'
      : null

  return (
    <li className="grid gap-2 py-2.5">
      <div className="flex min-h-9 items-center gap-3 text-sm">
        <span className="font-medium">{model.id}</span>
        <span className="text-muted">{formatBytes(model.size_bytes, language)}</span>
        {note && <span className="text-xs font-semibold text-good">{t(note)}</span>}
        <span className="ml-auto">
          {model.installed ? (
            !inUse && (
              <Button variant="quiet" disabled={remove.isPending} onClick={() => remove.mutate()}>
                {t('customise.updates.models.delete')}
              </Button>
            )
          ) : (
            <Button disabled={running || download.isPending} onClick={() => download.mutate()}>
              {t('customise.updates.models.download')}
            </Button>
          )}
        </span>
      </div>
      {running && (
        <ProgressBar
          value={model.download!.progress}
          label={t('customise.updates.models.progress', { name: model.id })}
        />
      )}
      <ErrorNote error={download.error ?? remove.error ?? model.download?.error_code} />
    </li>
  )
}
