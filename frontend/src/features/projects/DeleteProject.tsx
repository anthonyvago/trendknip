import { Link } from 'react-router-dom'

import { useDeleteSource, type Source } from '../../api/projects'
import { useWaitingPosts, type Publication } from '../../api/publish'
import { Button, Dialog, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { dayKey, formatMoment } from '../publish/dates'
import { momentOf } from '../publish/PublicationCard'

export function DeleteProject({
  source,
  clipCount,
  generated = false,
  onClose,
}: {
  source: Source
  clipCount: number
  /** Made from a text, so there is no file of the user elsewhere. */
  generated?: boolean
  onClose: () => void
}) {
  const { t } = useI18n()
  const remove = useDeleteSource()
  const posts = useWaitingPosts(source.id)
  return (
    <Dialog
      title={t('projects.delete.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('projects.delete.keep')}</Button>
          <Button
            variant="danger"
            busy={remove.isPending || posts.isPending}
            onClick={() => remove.mutate(source.id, { onSuccess: onClose })}
          >
            {t('projects.delete.confirm')}
          </Button>
        </>
      }
    >
      <p className="font-medium break-words">{source.title}</p>
      <p>{t('projects.delete.text', { count: clipCount })}</p>
      <p className="text-muted">{t(generated ? 'generate.delete.copy' : 'projects.delete.exports')}</p>
      {posts.data && posts.data.length > 0 && <WaitingPosts posts={posts.data} />}
      <ErrorNote error={remove.error ?? posts.error} />
    </Dialog>
  )
}

/** These live in Postiz, so deleting the project does not stop them. */
function WaitingPosts({ posts }: { posts: Publication[] }) {
  const { t, language } = useI18n()
  const first = dayKey(momentOf(posts[0]!))
  return (
    <section
      aria-label={t('projects.delete.posts', { count: posts.length })}
      className="grid gap-2 rounded-tk border border-line p-3"
    >
      <h3 className="font-semibold">{t('projects.delete.posts', { count: posts.length })}</h3>
      <ul className="grid max-h-40 gap-1.5 overflow-y-auto">
        {posts.map((post) => (
          <li key={post.id} className="break-words">
            {post.channel_name},{' '}
            {post.status === 'draft' || !post.scheduled_at
              ? t(`publish.status.${post.status}`)
              : formatMoment(momentOf(post), language)}
            <span className="block text-xs text-muted">{post.clip_title}</span>
          </li>
        ))}
      </ul>
      <p>{t('projects.delete.posts.help')}</p>
      <Link
        to={`/publish?view=calendar&day=${first}`}
        className="justify-self-start font-medium underline underline-offset-2"
      >
        {t('projects.delete.posts.open')}
      </Link>
    </section>
  )
}
