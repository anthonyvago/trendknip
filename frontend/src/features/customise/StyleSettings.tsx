import { useCaptionStyles, type CaptionStyle } from '../../api/clips'
import { newUserId, useStyleActions } from '../../api/customise'
import { Button, ErrorNote } from '../../components/ui'
import { useI18n } from '../../i18n'
import { useSave } from '../settings/save'
import { EditorPlace } from './controls'
import { useCustomise } from './CustomiseProvider'
import { CardAction, Gallery, PickCard } from './PickCard'
import { useCopyName, useSharing } from './sharing'
import { StyleEditor } from './StyleEditor'
import { StyleSample } from './StylePreview'
import { useStyleName } from './useStyleName'

/** Choose, make, and share caption styles. */
export function StyleSettings() {
  const editing = useCustomise().styleDraft !== null
  return (
    <EditorPlace editing={editing}>{editing ? <StyleEditor /> : <StyleGallery />}</EditorPlace>
  )
}

function StyleGallery() {
  const { t } = useI18n()
  const { settings, save } = useSave()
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
              checked={settings.export.caption_style === style.id}
              onChoose={() => save({ export: { caption_style: style.id } })}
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
      <div>
        <Button onClick={() => void sharing.importFile()}>{t('customise.style.import')}</Button>
      </div>
    </div>
  )
}
