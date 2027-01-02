import type { VideoStyle } from '../../api/generate'
import type { MessageKey } from '../../i18n'
import animationFigure from './pictures/animation-figure.webp'
import animationFox from './pictures/animation-fox.webp'
import animationStreet from './pictures/animation-street.webp'
import blocksFigure from './pictures/blocks-figure.webp'
import blocksFox from './pictures/blocks-fox.webp'
import blocksStreet from './pictures/blocks-street.webp'
import modernFigure from './pictures/modern-figure.webp'
import modernFox from './pictures/modern-fox.webp'
import modernStreet from './pictures/modern-street.webp'
import ninetiesFigure from './pictures/nineties-figure.webp'
import ninetiesFox from './pictures/nineties-fox.webp'
import ninetiesStreet from './pictures/nineties-street.webp'

type FixedId = 'animation' | 'blocks' | 'nineties' | 'modern'

/** Drawn for this app, see scripts/style_pictures. */
const DRAWINGS: Record<FixedId, string[]> = {
  animation: [animationFigure, animationStreet, animationFox],
  blocks: [blocksFigure, blocksStreet, blocksFox],
  nineties: [ninetiesFigure, ninetiesStreet, ninetiesFox],
  modern: [modernFigure, modernStreet, modernFox],
}

const isFixed = (id: string): id is FixedId => Object.hasOwn(DRAWINGS, id)

/** The drawings of a fixed style, for as long as the user's own model made none. */
export const drawingsOf = ({ id, pictures }: VideoStyle) =>
  pictures.length || !isFixed(id) ? [] : DRAWINGS[id]

type Translate = (key: MessageKey) => string

/** What people call the style. */
export const nameOf = ({ id, name }: Pick<VideoStyle, 'id' | 'name'>, t: Translate) =>
  name ?? (isFixed(id) ? t(`create.style.${id}`) : id)

export const noteOf = ({ id, look }: VideoStyle, t: Translate) =>
  isFixed(id) ? t(`create.style.${id}.text`) : look
