import type { VideoStyle } from '../../api/generate'
import type { MessageKey } from '../../i18n'
import animationFigure from './pictures/animation-figure.webp'
import animationAnimal from './pictures/animation-animal.webp'
import animationStreet from './pictures/animation-street.webp'
import blocksFigure from './pictures/blocks-figure.webp'
import blocksAnimal from './pictures/blocks-animal.webp'
import blocksStreet from './pictures/blocks-street.webp'
import modernFigure from './pictures/modern-figure.webp'
import modernAnimal from './pictures/modern-animal.webp'
import modernStreet from './pictures/modern-street.webp'
import ninetiesFigure from './pictures/nineties-figure.webp'
import ninetiesAnimal from './pictures/nineties-animal.webp'
import ninetiesStreet from './pictures/nineties-street.webp'

type FixedId = 'animation' | 'blocks' | 'nineties' | 'modern'

/** Drawings and photos that come with the app, see scripts/style_pictures. */
const EXAMPLES: Record<FixedId, string[]> = {
  animation: [animationFigure, animationStreet, animationAnimal],
  blocks: [blocksFigure, blocksStreet, blocksAnimal],
  nineties: [ninetiesFigure, ninetiesStreet, ninetiesAnimal],
  modern: [modernFigure, modernStreet, modernAnimal],
}

const isFixed = (id: string): id is FixedId => Object.hasOwn(EXAMPLES, id)

/** The examples of a fixed style, for as long as the user's own model made none. */
export const examplesOf = ({ id, pictures }: VideoStyle) =>
  pictures.length || !isFixed(id) ? [] : EXAMPLES[id]

type Translate = (key: MessageKey) => string

/** What people call the style. */
export const nameOf = ({ id, name }: Pick<VideoStyle, 'id' | 'name'>, t: Translate) =>
  name ?? (isFixed(id) ? t(`create.style.${id}`) : id)

export const noteOf = ({ id, look }: VideoStyle, t: Translate) =>
  isFixed(id) ? t(`create.style.${id}.text`) : look
