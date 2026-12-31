import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useOnline } from '../../api/byHand'
import type { ApprovedClip, Problem } from '../../api/publish'
import { Button, EmptyState } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Online } from './ByHand'
import { ClipRow } from './ClipRow'
import { toggled, type Draft, type UpdateDraft } from './draft'
import { Step } from './parts'
import { useProblemText } from './problems'

export function ClipStep({
  approved,
  draft,
  update,
  problems,
}: {
  approved: ApprovedClip[]
  draft: Draft
  update: UpdateDraft
  problems: Problem[]
}) {
  const { t } = useI18n()
  const problemText = useProblemText()
  const online = useOnline()
  const chosen = approved.filter(({ id }) => draft.clipIds.includes(id))
  // Coming from the editor with a clip, the other clips only distract.
  const [showAll, setShowAll] = useState(chosen.length === 0)
  const missing = draft.clipIds.length - chosen.length
  const shown = showAll || chosen.length === 0 ? approved : chosen

  return (
    <Step
      title={t('publish.clips.title')}
      help={t('publish.clips.help')}
      action={
        chosen.length > 0 &&
        chosen.length < approved.length && (
          <Button variant="quiet" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
            {t(showAll ? 'publish.clips.less' : 'publish.clips.more')}
          </Button>
        )
      }
    >
      {missing > 0 && (
        <p role="status" className="rounded-tk border border-line px-3 py-2 text-sm">
          {t('publish.clips.missing', { count: missing })}
        </p>
      )}
      {approved.length === 0 ? (
        <EmptyState title={t('publish.clips.none.title')} text={t('publish.clips.none.text')}>
          <Link to="/projects" className="btn btn-primary">
            {t('publish.file.projects')}
          </Link>
        </EmptyState>
      ) : (
        <ul className="-my-2.5 grid max-h-80 grid-cols-1 divide-y divide-line overflow-y-auto">
          {shown.map((clip) => {
            const problem = problems.find((p) => p.field === 'clip_id' && p.clipId === clip.id)
            return (
              <ClipRow
                key={clip.id}
                clip={clip}
                checked={draft.clipIds.includes(clip.id)}
                onToggle={() => {
                  setShowAll(true)
                  update(({ clipIds }) => ({ clipIds: toggled(clipIds, clip.id) }))
                }}
                problem={problem && problemText(problem)}
              >
                <Online posts={online.data?.filter(({ clip_id }) => clip_id === clip.id) ?? []} />
              </ClipRow>
            )
          })}
        </ul>
      )}
    </Step>
  )
}
