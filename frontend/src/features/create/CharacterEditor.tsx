import { useState } from 'react'

import { useMyCharacters } from '../../api/inspiration'
import { FACES, HEADS, type Character } from '../../api/look'
import { Button, Dialog, ErrorNote, Field, Select, TextInput, Toggle } from '../../components/ui'
import { useI18n } from '../../i18n'
import { ColourField } from './ColourField'
import { Figure } from './Figure'

const COLOURS = ['skin', 'hair_colour', 'jacket', 'trousers', 'shoes'] as const
const FIRST_BAG = '#c2452d'

/** One figure, with every part to choose and the drawing next to it. */
export function CharacterEditor({
  character,
  onDone,
  onClose,
}: {
  character: Character
  onDone: (character: Character) => void
  onClose: () => void
}) {
  const { t } = useI18n()
  const [draft, setDraft] = useState(character)
  const { save } = useMyCharacters()
  const change = (part: Partial<Character>) => setDraft({ ...draft, ...part })
  const named = { ...draft, name: draft.name.trim() || t('create.character.unnamed') }

  return (
    <Dialog
      wide
      title={t('create.character.title')}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>{t('create.cancel')}</Button>
          <Button
            busy={save.isPending}
            onClick={() => save.mutate(named, { onSuccess: (saved) => onDone(saved) })}
          >
            {t('create.character.save')}
          </Button>
          <Button variant="primary" onClick={() => onDone(named)}>
            {t('create.character.use')}
          </Button>
        </>
      }
    >
      <div className="grid grid-cols-[minmax(9rem,15rem)_minmax(0,1fr)] gap-6 max-[36rem]:grid-cols-1">
        <Figure character={draft} className="sticky top-0 h-80 self-start" />
        <div className="grid content-start gap-4">
          <Field label={t('create.character.name')}>
            {(props) => (
              <TextInput
                {...props}
                maxLength={60}
                value={draft.name}
                placeholder={t('create.character.name.example')}
                onChange={(event) => change({ name: event.target.value })}
              />
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('create.character.head')}>
              {(props) => (
                <Select
                  {...props}
                  value={draft.head}
                  onChange={(event) => change({ head: event.target.value as Character['head'] })}
                >
                  {HEADS.map((head) => (
                    <option key={head} value={head}>
                      {t(`create.head.${head}`)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label={t('create.character.face')}>
              {(props) => (
                <Select
                  {...props}
                  value={draft.face}
                  onChange={(event) => change({ face: event.target.value as Character['face'] })}
                >
                  {FACES.map((face) => (
                    <option key={face} value={face}>
                      {t(`create.face.${face}`)}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {COLOURS.map((part) => (
              <ColourField
                key={part}
                label={t(`create.character.${part}`)}
                value={draft[part]}
                onChange={(colour) => change({ [part]: colour })}
              />
            ))}
            {draft.bag && (
              <ColourField
                label={t('create.character.bag_colour')}
                value={draft.bag}
                onChange={(bag) => change({ bag })}
              />
            )}
          </div>
          <Toggle
            label={t('create.character.bag')}
            checked={draft.bag !== null}
            onChange={(on) => change({ bag: on ? FIRST_BAG : null })}
          />
          <Field label={t('create.character.size')}>
            {(props) => (
              <input
                {...props}
                type="range"
                min={0.8}
                max={1.15}
                step={0.05}
                value={draft.size}
                onChange={(event) => change({ size: Number(event.target.value) })}
                className="accent-accent"
              />
            )}
          </Field>
          <p className="text-xs text-muted">{t('create.character.help')}</p>
          <ErrorNote error={save.error} />
        </div>
      </div>
    </Dialog>
  )
}
