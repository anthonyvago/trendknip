import type { CreateChoices, CreateLanguage, CreationOptions } from '../../api/create'
import type { Settings } from '../../api/settings'

/** Always works, without a key and without internet. */
export const DRAWN = 'drawn'

type SomeVoice = Pick<CreateChoices['voices'][number], 'id' | 'name'>

export const voicesOf = (choices: CreateChoices | undefined, language: CreateLanguage) =>
  choices?.voices.filter((voice) => voice.language === language) ?? []

/** A voice of this computer. Those of a service speak every language. */
const isHere = (id: string) => !/^(?:elevenlabs|gemini):/.test(id)

/** What the settings say, for a video in this language. */
export function defaultOptions(
  settings: Settings['create'],
  voices: SomeVoice[],
  language: CreateLanguage,
): CreationOptions {
  const wanted = settings.voices[language]
  const listed = voices.find((voice) => voice.id === wanted) ?? voices[0]
  // That of a service can be outside the list, and is there all the same.
  const id = wanted && !isHere(wanted) ? wanted : listed?.id
  const name = listed?.id === id ? listed?.name : undefined
  return {
    voice:
      settings.own_voice || !id ? { kind: 'own' } : { kind: 'computer', id, name, speed: settings.speed },
    pictures: settings.pictures.length ? settings.pictures : [DRAWN],
    sound: settings.sound,
    look: null,
    characters: [],
    inspirations: [],
  }
}

/** What the user chose for this prompt, as far as it still fits the language. */
export function effectiveOptions(
  defaults: CreationOptions,
  changes: Partial<CreationOptions>,
  voices: SomeVoice[],
): CreationOptions {
  const { voice, ...others } = changes
  const fits =
    voice &&
    (voice.kind === 'own' ||
      !isHere(voice.id) ||
      voices.some((available) => available.id === voice.id))
  return { ...defaults, ...others, ...(fits && { voice }) }
}

const FIRST_SETTINGS: Settings['create'] = {
  voices: { en: null, nl: null },
  speed: 1,
  own_voice: false,
  voice_count: 10,
  favourite_voices: [],
  pictures: [DRAWN],
  image_service: null,
  sound: 'soft',
}
export const createSettings = (settings: Settings | undefined) => settings?.create ?? FIRST_SETTINGS
