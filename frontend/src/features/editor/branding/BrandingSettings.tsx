import { Link } from 'react-router-dom'

import { useLogo } from '../../../api/branding'
import type { Clip, TitleCard } from '../../../api/clips'
import { useSettings } from '../../../api/settings'
import { TextInput, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Choice } from '../Choice'

const SHOW = ['never', 'start', 'always'] as const

/** The logo and the title of one clip. How the logo looks is a setting for all clips. */
export function BrandingSettings({
  clip,
  onLogo,
  onTitle,
}: {
  clip: Pick<Clip, 'logo' | 'title_card' | 'title'>
  onLogo: (logo: boolean) => void
  /** `continuous` while typing, so that is one step to undo. */
  onTitle: (card: TitleCard, continuous: boolean) => void
}) {
  const { t } = useI18n()
  const { data: logo } = useLogo()
  const onByDefault = useSettings().data?.branding.logo_default ?? false
  const card = clip.title_card

  return (
    <section className="grid gap-3 border-t border-line px-4 py-3" aria-labelledby="branding-title">
      <div className="flex items-center justify-between gap-3">
        <h2 id="branding-title" className="text-sm font-semibold">
          {t('branding.editor')}
        </h2>
        <Link
          to="/settings/logo"
          className="rounded-tk text-xs text-muted underline underline-offset-2 hover:text-text"
        >
          {t(logo ? 'branding.editor.change' : 'branding.editor.add')}
        </Link>
      </div>
      {logo && (
        <Toggle
          label={t('branding.editor.logo')}
          checked={clip.logo ?? onByDefault}
          onChange={onLogo}
        />
      )}
      <Choice
        label={t('branding.title.show')}
        value={card.show}
        onChange={(show) => onTitle({ ...card, show }, false)}
        options={SHOW.map((show) => ({ value: show, label: t(`branding.title.${show}`) }))}
      />
      {card.show !== 'never' && (
        <TextInput
          aria-label={t('branding.title.text')}
          placeholder={clip.title}
          maxLength={300}
          value={card.text ?? ''}
          onChange={({ target }) => onTitle({ ...card, text: target.value || null }, true)}
        />
      )}
    </section>
  )
}
