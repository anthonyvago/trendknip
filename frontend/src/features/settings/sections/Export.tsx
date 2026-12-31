import { useEffect, useState } from 'react'

import { pickFolder } from '../../../api/bridge'
import type { Ratio } from '../../../api/settings'
import { Button, Field, Select, TextInput, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Choices, Group, More } from '../fields'
import { useSave } from '../save'
import { checkFilenamePattern, exampleFilename, PLACEHOLDERS } from '../validate'

const RATIOS: { value: Ratio; key: 'vertical' | 'square' | 'wide'; shape: string }[] = [
  { value: '9:16', key: 'vertical', shape: 'h-10 w-[1.4rem]' },
  { value: '1:1', key: 'square', shape: 'size-8' },
  { value: '16:9', key: 'wide', shape: 'h-[1.4rem] w-10' },
]
const PAUSES = ['keep', 'long', 'all'] as const
const LOUDNESS = [-12, -14, -16]

export function Export() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const options = settings.export
  const levels = LOUDNESS.includes(options.loudness_lufs)
    ? LOUDNESS
    : [...LOUDNESS, options.loudness_lufs]

  const chooseFolder = async () => {
    const directory = await pickFolder()
    if (directory) save({ export: { directory } })
  }

  return (
    <>
      <Group title={t('settings.export.ratio')} intro={t('settings.export.ratio.intro')}>
        <Choices
          tiles
          label={t('settings.export.ratio')}
          value={options.ratio}
          onChange={(ratio) => save({ export: { ratio } })}
          options={RATIOS.map(({ value, key, shape }) => ({
            value,
            label: t(`settings.export.ratio.${key}`),
            help: t(`settings.export.ratio.${key}.help`),
            preview: (
              <span aria-hidden="true" className="grid h-12 place-items-center">
                <span className={`${shape} rounded-sm border-2 border-muted`} />
              </span>
            ),
          }))}
        />
      </Group>
      <Group title={t('settings.export.pauses')} intro={t('settings.export.pauses.intro')}>
        <Choices
          label={t('settings.export.pauses')}
          value={options.pauses}
          onChange={(pauses) => save({ export: { pauses } })}
          options={PAUSES.map((value) => ({
            value,
            label: t(`settings.export.pauses.${value}`),
            help: t(`settings.export.pauses.${value}.help`),
          }))}
        />
      </Group>
      <Group title={t('settings.export.folder')}>
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1 basis-60 text-sm break-words">
            {options.directory ?? t('settings.export.folder.default')}
          </p>
          <Button onClick={() => void chooseFolder()}>{t('settings.export.folder.choose')}</Button>
          {options.directory && (
            <Button variant="quiet" onClick={() => save({ export: { directory: null } })}>
              {t('settings.export.folder.reset')}
            </Button>
          )}
        </div>
      </Group>
      <Group title={t('settings.export.pattern')}>
        <FilenamePattern
          value={options.filename_pattern}
          onSave={(filename_pattern) => save({ export: { filename_pattern } })}
        />
      </Group>
      <Group title={t('settings.export.extra')}>
        <Toggle
          label={t('settings.export.srt')}
          help={t('settings.export.srt.help')}
          checked={options.write_srt}
          onChange={(write_srt) => save({ export: { write_srt } })}
        />
        <More label={t('settings.advanced')}>
          <Field label={t('settings.export.loudness')} help={t('settings.export.loudness.help')}>
            {(props) => (
              <Select
                {...props}
                className="max-w-72"
                value={options.loudness_lufs}
                onChange={(event) => save({ export: { loudness_lufs: Number(event.target.value) } })}
              >
                {levels.map((level) => (
                  <option key={level} value={level}>
                    {t(level === -14 ? 'settings.export.loudness.default' : 'settings.export.loudness.level', { level })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Toggle
            label={t('settings.export.hardware')}
            help={t('settings.export.hardware.help')}
            checked={options.prefer_hardware_encoder}
            onChange={(prefer_hardware_encoder) => save({ export: { prefer_hardware_encoder } })}
          />
        </More>
      </Group>
    </>
  )
}

function FilenamePattern({ value, onSave }: { value: string; onSave: (value: string) => void }) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(value)
  useEffect(() => setDraft(value), [value])
  const problem = checkFilenamePattern(draft)
  const today = new Date().toLocaleDateString('sv') // Swedish dates are written as 2026-12-30.

  const commit = (pattern: string) => {
    const text = pattern.trim()
    if (!checkFilenamePattern(text) && text !== value) onSave(text)
  }

  return (
    <div className="grid gap-3">
      <Field
        label={t('settings.export.pattern.label')}
        help={
          problem
            ? undefined
            : t('settings.export.pattern.example', {
                name: exampleFilename(draft.trim(), {
                  title: t('settings.export.pattern.sample_title'),
                  rank: '1',
                  ratio: '9x16',
                  date: today,
                  project: t('settings.export.pattern.sample_project'),
                }),
              })
        }
        error={problem ? t(problem.key, problem.params) : undefined}
      >
        {(props) => (
          <TextInput
            {...props}
            value={draft}
            spellCheck={false}
            aria-invalid={problem !== null}
            onChange={(event) => setDraft(event.target.value)}
            onBlur={() => commit(draft)}
            onKeyDown={(event) => event.key === 'Enter' && commit(draft)}
          />
        )}
      </Field>
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t('settings.export.pattern.add')}>
        <span className="text-xs text-muted">{t('settings.export.pattern.add')}</span>
        {PLACEHOLDERS.map((name) => (
          <button
            key={name}
            type="button"
            className="rounded-tk border border-line px-2 py-1 text-xs font-medium hover:border-muted"
            onClick={() => {
              const next = `${draft}${draft ? '_' : ''}{${name}}`
              setDraft(next)
              commit(next)
            }}
          >
            {t(`settings.export.pattern.${name}`)}
          </button>
        ))}
      </div>
    </div>
  )
}
