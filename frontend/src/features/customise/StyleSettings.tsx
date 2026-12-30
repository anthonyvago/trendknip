import { newUserId, useCaptionStyles, useStyleActions, type CaptionStyle } from '../../api/customise'
import { useSettings, useUpdateSettings } from '../../api/settings'
import { Button, ErrorNote } from '../../components/ui'
import { hasMessage, useI18n } from '../../i18n'
import { useCustomise } from './CustomiseProvider'
import { CardAction, Gallery, PickCard } from './PickCard'
import { useCopyName, useSharing } from './sharing'
import { StyleEditor } from './StyleEditor'
import { StyleSample } from './StylePreview'

/** Built-in styles have a name in the language of the user. */
export function useStyleName() {
  const { t } = useI18n()
  return ({ id, name }: Pick<CaptionStyle, 'id' | 'name'>) => {
    const key = `customise.style.name.${id}`
    return hasMessage(key) ? t(key) : name
  }
}

/** Choose, make, and share caption styles. */
export function StyleSettings() {
  return useCustomise().styleDraft ? <StyleEditor /> : <StyleGallery />
}

function StyleGallery() {
  const { t } = useI18n()
  const settings = useSettings().data
  const update = useUpdateSettings()
  const { setStyleDraft } = useCustomise()
  const styles = useCaptionStyles()
  const sharing = useSharing('style', useStyleActions())
  const styleName = useStyleName()
  const copyName = useCopyName()

  const editCopy = (style: CaptionStyle) => {
    const copy = { ...style, id: newUserId(), builtin: false, name: copyName(styleName(style)) }
    setStyleDraft({ item: copy, original: copy, isNew: true })
  }

  return (
    <div className="grid gap-6">
      <p className="max-w-prose text-sm text-muted">{t('customise.style.intro')}</p>
      <ErrorNote error={styles.error} />
      <Gallery label={t('customise.style.group')}>
        {styles.data?.map((style) => {
          const name = styleName(style)
          const action = (key: 'editCopy' | 'edit' | 'export' | 'delete', run: () => void) => {
            const label = t(`customise.${key}`)
            return (
              <CardAction
                label={label}
                description={t('customise.actionFor', { action: label, name })}
                onClick={run}
              />
            )
          }
          return (
            <PickCard
              key={style.id}
              group="caption-style"
              name={name}
              checked={settings?.export.caption_style === style.id}
              onChoose={() => update.mutate({ export: { caption_style: style.id } })}
              picture={<StyleSample style={style} />}
            >
              {style.builtin ? (
                action('editCopy', () => editCopy(style))
              ) : (
                <>
                  {action('edit', () =>
                    setStyleDraft({ item: style, original: style, isNew: false }),
                  )}
                  {action('export', () => void sharing.exportFile(style))}
                  {action('delete', () => sharing.askRemove(style))}
                </>
              )}
            </PickCard>
          )
        })}
      </Gallery>
      {sharing.notices}
      <ErrorNote error={update.error} />
      <div>
        <Button onClick={() => void sharing.importFile()}>{t('customise.style.import')}</Button>
      </div>
    </div>
  )
}
