import { useState } from 'react'

import type { Character, Look } from '../../api/look'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { CharacterEditor } from './CharacterEditor'
import { chipsOf, MAX_CHARACTERS, newCharacter } from './characters'
import { Figure } from './Figure'
import { LookEditor } from './LookEditor'

/** What the videos are going to look like: colours, a few words, and the figures. */
export function LookCard({
  look,
  characters,
  onLook,
  onCharacters,
}: {
  look: Look | null
  characters: Character[]
  onLook: (look: Look | null) => void
  onCharacters: (characters: Character[]) => void
}) {
  const { t } = useI18n()
  const [changing, setChanging] = useState(false)
  const [editing, setEditing] = useState<Character | null>(null)
  const words = look && [
    t(`create.light.${look.light}`),
    ...(look.weather === 'clear' ? [] : [t(`create.weather.${look.weather}`)]),
    t(`create.mood.${look.mood}`),
    ...look.places.map((place) => t(`create.place.${place}`)),
  ]

  return (
    <div className="grid gap-4 rounded-tk border border-line bg-surface p-4">
      {look && words && (
        <section aria-label={t('create.look')} className="grid gap-2.5">
          <div className="flex flex-wrap items-center gap-3">
            <h3 className="text-sm font-semibold">{look.name || t('create.look')}</h3>
            <ul aria-label={t('create.look.colours')} className="flex gap-1.5">
              {chipsOf(look).map((colour) => (
                <li
                  key={colour}
                  title={colour}
                  style={{ backgroundColor: colour }}
                  className="size-6 rounded-full border border-line"
                >
                  <span className="sr-only">{colour}</span>
                </li>
              ))}
            </ul>
          </div>
          <p className="text-sm text-muted">{words.join(' · ')}</p>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => setChanging(true)}>{t('create.look.change')}</Button>
            <Button variant="quiet" onClick={() => onLook(null)}>
              {t('create.look.remove')}
            </Button>
          </div>
        </section>
      )}
      <section aria-label={t('create.characters')} className="grid gap-2.5">
        {characters.length > 0 && (
          <>
            <h3 className="text-sm font-semibold">{t('create.characters')}</h3>
            <ul className="flex flex-wrap gap-3">
              {characters.map((character, index) => {
                const name = character.name || t('create.character.unnamed')
                return (
                  <li key={character.id} className="grid w-28 justify-items-center gap-1 text-center">
                    <button
                      type="button"
                      aria-label={t('create.character.change_name', { name })}
                      onClick={() => setEditing(character)}
                      className="w-full cursor-pointer rounded-tk border border-line hover:border-muted"
                    >
                      <Figure character={character} className="h-32" />
                    </button>
                    <span className="max-w-full truncate text-xs font-medium">{name}</span>
                    {index === 0 && characters.length > 1 && (
                      <span className="text-xs text-muted">{t('create.character.main')}</span>
                    )}
                    <Button
                      variant="quiet"
                      className="min-h-7 px-2 py-0.5 text-xs"
                      aria-label={t('create.character.remove_name', { name })}
                      onClick={() =>
                        onCharacters(characters.filter((other) => other.id !== character.id))
                      }
                    >
                      {t('create.story.remove')}
                    </Button>
                  </li>
                )
              })}
            </ul>
          </>
        )}
        {characters.length < MAX_CHARACTERS && (
          <Button className="justify-self-start" onClick={() => setEditing(newCharacter())}>
            {t('create.character.add')}
          </Button>
        )}
      </section>
      {changing && look && (
        <LookEditor
          look={look}
          onClose={() => setChanging(false)}
          onDone={(changed) => {
            onLook(changed)
            setChanging(false)
          }}
        />
      )}
      {editing && (
        <CharacterEditor
          character={editing}
          onClose={() => setEditing(null)}
          onDone={(done) => {
            const known = characters.some(({ id }) => id === editing.id)
            onCharacters(
              known
                ? characters.map((other) => (other.id === editing.id ? done : other))
                : [...characters, done],
            )
            setEditing(null)
          }}
        />
      )}
    </div>
  )
}
