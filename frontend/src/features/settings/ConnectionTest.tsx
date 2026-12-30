import { useMutation } from '@tanstack/react-query'

import { Button, useErrorText } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'

export interface TestResult {
  ok: boolean
  code: string
}

/**
 * A button that tries a connection and explains the answer. `messages` is the start
 * of the message keys, one for each code. Give it a `key` that changes with the
 * tested key or address, so an old answer disappears.
 */
export function ConnectionTest({
  label,
  run,
  messages,
  disabled,
}: {
  label: string
  run: () => Promise<TestResult>
  messages: string
  disabled?: boolean
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const test = useMutation({ mutationFn: run })
  const answer = ({ code }: TestResult) => {
    const key = `${messages}.${code}`
    return hasMessage(key) ? t(key) : errorText(code)
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button disabled={disabled} busy={test.isPending} onClick={() => test.mutate()}>
        {test.isPending ? t('settings.test.running') : label}
      </Button>
      <p role="status" className={`min-w-0 flex-1 basis-60 text-sm ${test.data?.ok ? 'text-good' : 'text-bad'}`}>
        {test.data ? answer(test.data) : test.error && !test.isPending ? errorText(test.error) : ''}
      </p>
    </div>
  )
}
