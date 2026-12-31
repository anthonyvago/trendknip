import type { Character, Colour, Look } from '../../api/look'

let last = 0
export const newId = () => `own-${Date.now()}-${++last}`

/** A generic figure to begin with. */
export const newCharacter = (): Character => ({
  id: newId(),
  name: '',
  skin: '#e0ac86',
  head: 'short',
  hair_colour: '#4a3327',
  face: 'smile',
  jacket: '#2f6fd0',
  trousers: '#39434f',
  shoes: '#f1f1f1',
  bag: null,
  size: 1,
})

/** At most as many as one video can show. */
export const MAX_CHARACTERS = 4
export const MAX_ACCENTS = 6
export const MAX_PLACES = 4

/** The colours of a look for its card: what stands out first. */
export const chipsOf = ({ palette }: Look): Colour[] => [
  ...new Set([...palette.accents, palette.sky, palette.horizon, palette.ground, palette.light]),
]
