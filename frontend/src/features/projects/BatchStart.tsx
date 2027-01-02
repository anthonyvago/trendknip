import { useMutation } from '@tanstack/react-query'
import { useRef, useState } from 'react'

import { startJob, useRefreshProjects, type Source } from '../../api/projects'
import { saveRights } from '../../api/rights'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { MethodNote } from '../rights/MethodNote'
import { RightsForm } from '../rights/RightsForm'
import { AiNotice, noticeFor, type AiService } from '../settings/AiNotice'
import { Choices } from '../settings/fields'

type Way = 'same' | 'each'

/** Asks for the right of several videos at once, and starts them all. */
export function BatchStart({ sources, onClose }: { sources: Source[]; onClose: () => void }) {
  const { t } = useI18n()
  const refresh = useRefreshProjects()
  const [way, setWay] = useState<Way>('same')
  const [index, setIndex] = useState(0)
  const [withoutAi, setWithoutAi] = useState(false)
  const [chosen, setChosen] = useState<Source[]>([])
  const [notice, setNotice] = useState<{ provider: AiService; videos: Source[] } | null>(null)
  // After a problem halfway, only the rest starts.
  const started = useRef(new Set<string>())

  const start = async (videos: Source[]) => {
    try {
      for (const { id } of videos) {
        if (started.current.has(id)) continue
        await startJob(id, false, withoutAi)
        started.current.add(id)
      }
    } catch (error) {
      const provider = noticeFor(error)
      if (!provider) throw error
      return setNotice({ provider, videos })
    } finally {
      await refresh()
    }
    onClose()
  }
  const resume = useMutation({ mutationFn: start })

  const source = sources[index]!
  const isLast = index === sources.length - 1
  const goOn = async (videos: Source[]) => {
    setChosen(videos)
    if (!isLast) setIndex(index + 1)
    else if (videos.length) await start(videos)
    else onClose()
  }
  const method = <MethodNote withoutAi={withoutAi} onWithoutAi={setWithoutAi} />
  const startText = (count: number) => t('projects.batch.start', { count })

  return (
    <Dialog title={t('projects.batch.title', { count: sources.length })} onClose={onClose}>
      {index === 0 && (
        <Choices
          label={t('projects.batch.way')}
          value={way}
          options={[
            { value: 'same', label: t('projects.batch.same') },
            { value: 'each', label: t('projects.batch.each') },
          ]}
          onChange={setWay}
        />
      )}
      {way === 'same' ? (
        <>
          <ul className="max-h-24 list-disc overflow-y-auto pl-4 text-xs text-muted">
            {sources.map(({ id, title }) => (
              <li key={id} className="wrap-anywhere">
                {title}
              </li>
            ))}
          </ul>
          <RightsForm
            source={sources[0]!}
            save={async (answer) => {
              const saved = []
              for (const { id } of sources) saved.push(await saveRights(id, answer))
              return saved[0]!
            }}
            question={t('projects.batch.question', { count: sources.length })}
            startLabel={startText(sources.length)}
            onConfirmed={() => start(sources)}
          >
            {method}
          </RightsForm>
        </>
      ) : (
        <>
          <p className="font-medium wrap-anywhere">
            {t('projects.batch.video', {
              number: index + 1,
              total: sources.length,
              name: source.title,
            })}
          </p>
          <RightsForm
            key={source.id}
            source={source}
            takeFocus={index > 0}
            startLabel={isLast ? startText(chosen.length + 1) : t('projects.batch.next')}
            onConfirmed={(confirmed) =>
              goOn([...chosen.filter(({ id }) => id !== confirmed.id), confirmed])
            }
          >
            {isLast && method}
          </RightsForm>
          <Button
            className="justify-self-start"
            busy={resume.isPending}
            onClick={() => (isLast ? resume.mutate(chosen) : void goOn(chosen))}
          >
            {t('projects.batch.skip')}
          </Button>
        </>
      )}
      <ErrorNote error={resume.error} />
      {notice && (
        <AiNotice
          provider={notice.provider}
          onCancel={() => setNotice(null)}
          onAccepted={() => {
            setNotice(null)
            resume.mutate(notice.videos)
          }}
        />
      )}
    </Dialog>
  )
}
