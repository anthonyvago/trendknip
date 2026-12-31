import { Link } from 'react-router-dom'

import { useRefreshChoices, type CreateChoices } from '../../api/create'
import { Button, useErrorText } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useReturnState } from '../settings/returnTo'

/** Why the app cannot write stories now, with the ways out right there. */
export function Missing({
  writer,
  onOwnStories,
}: {
  writer: CreateChoices['writer']
  onOwnStories: () => void
}) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const returnState = useReturnState()
  const refresh = useRefreshChoices()
  if (writer.ready) return null
  const noneChosen = writer.provider === 'quick' || writer.error_code === 'writer_missing'
  return (
    <div className="grid gap-3 rounded-tk border border-line bg-surface px-4 py-3 text-sm">
      <p>{noneChosen ? t('create.writer.none') : errorText(writer.error_code ?? 'internal')}</p>
      <div className="flex flex-wrap gap-2">
        <Link to="/settings/ai" state={returnState} className="btn btn-secondary">
          {t(noneChosen ? 'create.writer.choose' : 'projects.settings')}
        </Link>
        {!noneChosen && (
          <Button onClick={() => void refresh()}>{t('create.writer.again')}</Button>
        )}
        <Button onClick={onOwnStories}>{t('create.own_stories')}</Button>
      </div>
    </div>
  )
}
