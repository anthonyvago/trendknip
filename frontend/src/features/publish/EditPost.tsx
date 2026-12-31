import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'

import { useEditedPublication, type ApprovedClip, type Publication } from '../../api/publish'
import { useI18n } from '../../i18n'
import { Compose } from './Compose'
import { draftOf, type UpdateDraft } from './draft'
import { PublishError } from './parts'

interface Props {
  approved: ApprovedClip[]
  /** `publication` is the changed post, or null when nothing was sent. */
  onClose: (old: Publication, publication: Publication | null) => void
}

/** The form for a post that exists already, filled in the way it was sent. */
export function EditPost({ id, ...props }: Props & { id: string }) {
  const { t } = useI18n()
  const edited = useEditedPublication(id)
  const clip = props.approved.find((other) => other.id === edited.data?.clip_id)
  if (edited.error) return <PublishError error={edited.error} />
  if (!edited.data) return null
  if (!clip)
    return (
      <div className="grid justify-items-start gap-3 text-sm">
        <p role="status">{t('publish.edit.no_clip')}</p>
        <p className="rounded-tk bg-surface px-3 py-2 break-words whitespace-pre-wrap select-text">
          {edited.data.content}
        </p>
        <Link to="/projects" className="btn btn-secondary">
          {t('publish.file.projects')}
        </Link>
      </div>
    )
  return <Form key={id} publication={edited.data} clip={clip} {...props} />
}

function Form({
  publication,
  clip,
  approved,
  onClose,
}: Props & { publication: Publication; clip: ApprovedClip }) {
  // Apart from the form for new posts, so nothing the user was writing there is lost.
  const [draft, setDraft] = useState(() => draftOf(publication, clip))
  const update = useCallback<UpdateDraft>(
    (change) => setDraft((current) => ({ ...current, ...change(current) })),
    [],
  )
  return (
    <Compose
      approved={approved}
      draft={draft}
      update={update}
      onStarted={([changed]) => onClose(publication, changed ?? null)}
      takeFocus
      replaces={{ publication, onCancel: () => onClose(publication, null) }}
    />
  )
}
