import { useMutation } from '@tanstack/react-query'

import { testComfy } from '../../../api/generate'
import { Button, useErrorText } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Group, LinkButton, Note, TextSetting } from '../fields'
import { LINKS } from '../links'
import { useSave } from '../save'
import { checkOwnServer } from '../validate'

const STEPS = [1, 2, 3, 4] as const

/** The connection with ComfyUI, which makes the videos. */
export function Generate() {
  const { t } = useI18n()
  const { settings, save } = useSave()
  const address = settings.generate.comfyui_url

  return (
    <>
      <Group title="ComfyUI" intro={t('generate.settings.intro')}>
        <TextSetting
          label={t('generate.settings.address')}
          help={t('generate.settings.address.help')}
          value={address}
          check={checkOwnServer}
          onSave={(comfyui_url) => save({ generate: { comfyui_url } })}
          inputMode="url"
          spellCheck={false}
          placeholder="192.168.1.20"
        />
        {address && <Connection key={address} />}
      </Group>
      <Group title={t('generate.settings.how')}>
        <ol className="grid list-decimal gap-2 pl-5 text-sm">
          {STEPS.map((step) => (
            <li key={step}>{t(`generate.settings.how.${step}`)}</li>
          ))}
        </ol>
        <div className="flex flex-wrap gap-2">
          <LinkButton href={LINKS.comfyui}>{t('generate.settings.download')}</LinkButton>
          <LinkButton href={LINKS.comfyuiModel}>{t('generate.settings.models')}</LinkButton>
        </div>
        <Note>
          <p>{t('generate.settings.safety')}</p>
        </Note>
      </Group>
    </>
  )
}

function Connection() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const test = useMutation({ mutationFn: testComfy })
  const result = test.isPending ? undefined : test.data
  return (
    <div className="grid justify-items-start gap-3">
      <Button busy={test.isPending} onClick={() => test.mutate()}>
        {test.isPending ? t('settings.test.running') : t('generate.settings.test')}
      </Button>
      <div role="status" className="grid gap-2 text-sm">
        {result?.ok && (
          <p className="text-good">
            {t('generate.settings.ok', {
              version: result.version ?? '',
              device: result.device ?? '',
            })}
          </p>
        )}
        {result && !result.ok && (
          <p className="text-bad">
            {result.missing.length ? t('generate.settings.missing') : errorText(result.code)}
          </p>
        )}
        {result && result.missing.length > 0 && (
          <ul className="grid list-disc gap-1 pl-5">
            {result.missing.map((file) => (
              <li key={file} className="break-all">
                <code>{file}</code>
              </li>
            ))}
          </ul>
        )}
        {test.error && <p className="text-bad">{errorText(test.error)}</p>}
      </div>
    </div>
  )
}
