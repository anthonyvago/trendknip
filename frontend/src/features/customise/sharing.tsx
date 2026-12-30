import { useRef, useState } from 'react'

import { pickFile, pickSavePath } from '../../api/bridge'
import { ApiError } from '../../api/client'
import type { useStyleActions, useThemeActions } from '../../api/customise'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { hasMessage, useI18n, type MessageKey } from '../../i18n'
import type { Problem } from '../../themes/validation'

type Kind = 'theme' | 'style'

/** Importing, exporting, and deleting work the same for themes and caption styles. */
export function useSharing(
  kind: Kind,
  actions: ReturnType<typeof useThemeActions> | ReturnType<typeof useStyleActions>,
) {
  const { t } = useI18n()
  const status = useRef<HTMLParagraphElement>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [removing, setRemoving] = useState<{ id: string; name: string } | null>(null)

  const filters = [{ name: t(`customise.${kind}.fileType`), extensions: [`trendknip-${kind}`] }]

  const run = async (task: () => Promise<string>) => {
    setMessage('')
    setError(null)
    try {
      setMessage(await task())
    } catch (failure) {
      setError(failure)
    }
  }

  const importFile = async () => {
    const file = await pickFile(filters)
    if (file) {
      await run(async () => {
        const { name } = await actions.importFile.mutateAsync(file)
        return t('customise.imported', { name })
      })
    }
  }

  const exportFile = async ({ id, name }: { id: string; name: string }) => {
    const suggestion = name.replace(/[^\p{L}\p{N} _-]/gu, '').trim() || kind
    const file = await pickSavePath(`${suggestion}.trendknip-${kind}`, filters)
    if (file) {
      await run(async () => {
        await actions.exportFile.mutateAsync({ id, file })
        return t('customise.exported', { name })
      })
    }
  }

  const remove = async ({ id, name }: { id: string; name: string }) => {
    setRemoving(null)
    await run(async () => {
      await actions.remove.mutateAsync(id)
      // The button that had the focus goes away, together with its card.
      status.current?.focus()
      return t('customise.deleted', { name })
    })
  }

  const problems = error instanceof ApiError ? (error.data.problems as Problem[] | undefined) : undefined

  const notices = (
    <>
      <p
        ref={status}
        role="status"
        tabIndex={-1}
        className={message ? 'text-sm text-good outline-none' : 'sr-only'}
      >
        {message}
      </p>
      {!problems && <ErrorNote error={error} />}
      {problems && (
        <Dialog
          title={t(`customise.${kind}.badFile`)}
          onClose={() => setError(null)}
          footer={<Button onClick={() => setError(null)}>{t('customise.close')}</Button>}
        >
          <p>{t('customise.badFile.intro')}</p>
          <ProblemList kind={kind} problems={problems} />
        </Dialog>
      )}
      {removing && (
        <Dialog
          title={t(`customise.${kind}.delete.title`)}
          onClose={() => setRemoving(null)}
          footer={
            <>
              <Button onClick={() => setRemoving(null)}>{t('customise.cancel')}</Button>
              <Button variant="danger" onClick={() => void remove(removing)}>
                {t(`customise.${kind}.delete.confirm`)}
              </Button>
            </>
          }
        >
          <p className="break-words">
            {t(`customise.${kind}.delete.text`, { name: removing.name })}
          </p>
        </Dialog>
      )}
    </>
  )

  return { importFile, exportFile, askRemove: setRemoving, notices }
}

const FIELD_LABELS: Record<Kind, Record<string, MessageKey>> = {
  theme: {
    mode: 'customise.mode',
    colors: 'customise.colors',
    'shape.radius': 'customise.radius',
    'type.scale': 'customise.scale',
    density: 'customise.density',
  },
  style: { 'box.color': 'customise.style.box', 'box.opacity': 'customise.style.opacity' },
}

export function ProblemList({ kind, problems }: { kind: Kind; problems: Problem[] }) {
  const { t } = useI18n()

  const fieldName = (field: string) => {
    if (!field) return t('customise.problem.file')
    const own = kind === 'theme' ? `customise.color.${field.replace('colors.', '')}` : `customise.style.${field}`
    const key = field === 'name' ? 'customise.name' : (FIELD_LABELS[kind][field] ?? own)
    // An unknown name comes from the file. It is shown as text, never as anything else.
    return hasMessage(key) ? t(key) : field
  }

  return (
    <ul className="grid max-h-60 list-disc gap-1 overflow-y-auto pl-5 break-words">
      {problems.map(({ field, code }, index) => {
        const key = `customise.problem.${code}`
        return (
          <li key={index}>
            {t(hasMessage(key) ? key : 'customise.problem.other', { field: fieldName(field) })}
          </li>
        )
      })}
    </ul>
  )
}

export function useCopyName() {
  const { t } = useI18n()
  return (name: string) => [...t('customise.copyName', { name })].slice(0, 60).join('')
}
