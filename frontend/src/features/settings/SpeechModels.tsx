import { useState, type ReactNode } from 'react'

import {
  isDownloading,
  useDeleteModel,
  useDownloadModel,
  useModels,
  type Model,
} from '../../api/models'
import { formatBytes } from '../../app/format'
import { Button, Dialog, ErrorNote, ProgressBar, useErrorText } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { NoSpace, TermsInSettings, useStateText } from '../voices/SetNote'
import { isOnItsWay, useVoiceSets } from '../voices/settings'
import { More } from './fields'
import { NextSpeech } from './NextAnalysis'
import { useSave } from './save'
import { useModelName } from './useModelName'

/** Choose, download, and delete speech models. The recommended one comes first. */
export function SpeechModels() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const models = useModels()
  const speech = models.data?.filter((model) => model.kind === 'speech') ?? []
  const chosen = speech.find((model) => model.id === settings.whisper.model)
  // Rows stay where they are while the user chooses, so nothing moves away under the hand.
  const [chosenAtFirst] = useState(settings.whisper.model)
  const onTop = speech.filter((model) => model.recommended || model.id === chosenAtFirst)
  const others = speech.filter((model) => !onTop.includes(model))

  const row = (model: Model) => (
    <ModelRow
      key={model.id}
      model={model}
      onDownload={() => {
        // Someone who downloads their first model wants to use it.
        if (!chosen?.installed) save({ whisper: { model: model.id } })
      }}
      choice={
        <input
          type="radio"
          name="speech-model"
          checked={model === chosen}
          aria-labelledby={`model-${model.id}`}
          onChange={() => save({ whisper: { model: model.id } })}
          className="mt-1 accent-accent"
        />
      }
    />
  )

  return (
    <div className="grid gap-4">
      {models.data && <NextSpeech chosen={chosen} />}
      <ErrorNote error={models.error}>
        <Button onClick={() => void models.refetch()}>{t('settings.retry')}</Button>
      </ErrorNote>
      <fieldset className="grid gap-4">
        <legend className="sr-only">{t('settings.model.label')}</legend>
        <ul className="grid gap-2">{onTop.map(row)}</ul>
        {others.length > 0 && (
          <More label={t('settings.model.others')}>
            <ul className="grid gap-2">{others.map(row)}</ul>
          </More>
        )}
      </fieldset>
    </div>
  )
}

/** The small model that finds faces, to keep people in the frame. */
export function FaceModels() {
  const models = useModels().data?.filter((model) => model.kind === 'face') ?? []
  return (
    <ul className="grid gap-2">
      {models.map((model) => (
        <ModelRow key={model.id} model={model} />
      ))}
    </ul>
  )
}

/** The sets of voices: how large they are, how far, and what can go. */
export function VoiceSets() {
  const { t, language } = useI18n()
  const models = useModels().data?.filter((model) => model.kind === 'voice') ?? []
  const { sets } = useVoiceSets()
  const stateText = useStateText()
  const used = sets
    .filter(({ state }) => state === 'ready')
    .reduce((sum, set) => sum + set.size_bytes, 0)
  return (
    <>
      <p className="text-sm text-muted">{t('voices.used', { size: formatBytes(used, language) })}</p>
      <NoSpace sets={sets} />
      <ul className="grid gap-2">
        {models.map((model) => {
          const set = sets.find(({ model_id }) => model_id === model.id)
          const waits = set && isOnItsWay(set) ? stateText(set) : undefined
          return <ModelRow key={model.id} model={model} waits={waits} />
        })}
      </ul>
      <TermsInSettings />
    </>
  )
}

function ModelRow({
  model,
  choice,
  onDownload,
  waits,
}: {
  model: Model
  choice?: ReactNode
  onDownload?: () => void
  /** It comes by itself, and this says how far it is. */
  waits?: string
}) {
  const { t, language } = useI18n()
  const errorText = useErrorText()
  const modelName = useModelName()
  const download = useDownloadModel()
  const remove = useDeleteModel()
  const [removing, setRemoving] = useState(false)
  const closeDialog = () => {
    setRemoving(false)
    remove.reset()
  }
  const name = modelName(model.id)
  const helpKey = `settings.model.${model.id}.help`
  const size = formatBytes(model.size_bytes, language)
  const downloading = isDownloading(model) || waits !== undefined
  const failed = !waits && (download.isError || Boolean(model.download?.error_code))

  return (
    <li className="grid gap-3 rounded-tk border border-line bg-surface p-3.5 has-checked:border-accent">
      <div className="flex items-start gap-3">
        <label className="flex min-w-0 flex-1 items-start gap-3">
          {choice}
          <span>
            <span id={`model-${model.id}`} className="text-sm font-medium">
              {name}
              {model.recommended && model.kind === 'speech' && (
                <span className="ml-2 rounded-tk border border-accent px-1.5 py-0.5 text-xs font-medium">
                  {t('settings.model.recommended')}
                </span>
              )}
            </span>
            <span className="mt-0.5 block text-xs text-muted">
              {hasMessage(helpKey) && `${t(helpKey)} `}
              {t(model.installed ? 'settings.model.installed' : 'settings.model.size', { size })}
            </span>
          </span>
        </label>
        {model.installed ? (
          <Button
            variant="quiet"
            aria-label={t('settings.model.delete.label', { name })}
            onClick={() => setRemoving(true)}
          >
            {t('settings.model.delete')}
          </Button>
        ) : downloading ? (
          <Button
            variant="quiet"
            aria-label={t('settings.model.stop.label', { name })}
            busy={remove.isPending}
            onClick={() => remove.mutate(model.id)}
          >
            {t('settings.model.stop')}
          </Button>
        ) : (
          <Button
            aria-label={t('settings.model.download.label', { name })}
            busy={download.isPending}
            onClick={() => {
              onDownload?.()
              download.mutate(model.id)
            }}
          >
            {t(failed ? 'settings.retry' : 'settings.model.download')}
          </Button>
        )}
      </div>
      {downloading && (
        <div className="grid gap-1.5">
          <ProgressBar
            value={model.download?.progress ?? null}
            label={t('settings.model.downloading', { name })}
          />
          <p className="text-xs text-muted">{waits ?? t('settings.model.background')}</p>
        </div>
      )}
      {failed && !downloading && (
        <p role="alert" className="text-xs text-bad">
          {model.download?.error_code === 'disk_full' ? errorText(model.download) : t('settings.model.failed')}
        </p>
      )}
      {!removing && <ErrorNote error={remove.error} />}
      {removing && (
        <Dialog
          title={t('settings.model.delete.title', { name })}
          onClose={closeDialog}
          footer={
            <>
              <Button onClick={closeDialog}>{t('settings.cancel')}</Button>
              <Button
                variant="danger"
                busy={remove.isPending}
                onClick={() => remove.mutate(model.id, { onSuccess: () => setRemoving(false) })}
              >
                {t('settings.model.delete.confirm')}
              </Button>
            </>
          }
        >
          <p>{t('settings.model.delete.text', { size })}</p>
          <ErrorNote error={remove.error} />
        </Dialog>
      )}
    </li>
  )
}
