import type { Figures } from '../../api/results'

export type Field = keyof Figures

export const FIELDS: Field[] = ['views', 'engaged_views', 'viewed_percent', 'average_percent']

const isPercent = (field: Field) => field.endsWith('percent')
const MOST: Record<Field, number> = {
  views: 1e12,
  engaged_views: 1e12,
  viewed_percent: 100,
  average_percent: 1000,
}

/**
 * Reads a figure the way YouTube Studio writes it, in Dutch or in English: `1,234`,
 * `1.234`, `1.2K`, `1,2 mln.`, `71,5%`. Undefined when it is not a figure.
 */
export function readFigure(field: Field, text: string): number | null | undefined {
  const typed = text.replace(/\s|%/g, '').toLowerCase()
  if (!typed) return null
  const [, digits = '', unit = ''] = /^([\d.,]+)(k|m|mln\.?|d\.?|dzd\.?)?$/.exec(typed) ?? []
  if (!digits) return undefined
  const thousands = !isPercent(field) && !unit && /^\d{1,3}([.,]\d{3})+$/.test(digits)
  const plain = thousands ? digits.replace(/[.,]/g, '') : digits.replace(',', '.')
  const factor = !unit ? 1 : unit.startsWith('m') ? 1e6 : 1e3
  const value = Number(plain) * factor
  if (!Number.isFinite(value) || value > MOST[field]) return undefined
  if (isPercent(field)) return value
  return Number.isInteger(Math.round(value * 1e6) / 1e6) ? Math.round(value) : undefined
}
