import { Link } from 'react-router-dom'

import { useLogo } from '../../../api/branding'
import type { Clip, TitleCard } from '../../../api/clips'
import { useSettings } from '../../../api/settings'
import { TextInput, Toggle } from '../../../components/ui'
import { useI18n } from '../../../i18n'
import { Choice } from '../Choice'
import { Section } from '../Section'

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
  const hasLogo = Boolean(logo) && (clip.logo ?? onByDefault)
  const hasTitle = card.show !== 'never'

  return (
    <Section
      name="branding"
      title={t('branding.editor')}
      summary={t(
        hasLogo && hasTitle
          ? 'branding.summary.both'
          : hasLogo
            ? 'branding.summary.logo'
            : hasTitle
              ? 'branding.summary.title'
              : 'branding.summary.none',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        {logo && (
          <Toggle
            label={t('branding.editor.logo')}
            checked={clip.logo ?? onByDefault}
            onChange={onLogo}
          />
        )}
        <Link
          to="/settings/logo"
          className="rounded-tk text-xs text-muted underline underline-offset-2 hover:text-text"
        >
          {t(logo ? 'branding.editor.change' : 'branding.editor.add')}
        </Link>
      </div>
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
    </Section>
  )
}
