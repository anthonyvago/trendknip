import type { Plan } from '../../api/create'

export type PlanPart = 'count' | 'seconds' | 'language' | 'style'
export type PlanChanges = Partial<{ [Part in PlanPart]: { value: Plan[Part]; instead: Plan[Part] } }>

/**
 * The plan with what the user changed. A change ends once the prompt says something else
 * about the same part: then the last thing the user did counts.
 */
export function changedPlan(plan: Plan, changes: PlanChanges): Plan {
  const kept = Object.entries(changes).filter(
    ([part, change]) => change && change.instead === plan[part as PlanPart],
  )
  return { ...plan, ...Object.fromEntries(kept.map(([part, change]) => [part, change.value])) }
}

/** Only what differs from the prompt, for the backend. */
export function planDifference(plan: Plan, changed: Plan): Partial<Pick<Plan, PlanPart>> {
  const parts = (['count', 'seconds', 'language', 'style'] as const).filter(
    (part) => plan[part] !== changed[part],
  )
  return Object.fromEntries(parts.map((part) => [part, changed[part]]))
}

export const COUNTS = Array.from({ length: 10 }, (_, index) => index + 1)
const LENGTHS = [15, 20, 25, 30, 35, 40, 45, 60, 75, 90]

/** The usual lengths, with the one of the prompt among them. */
export const lengthsWith = (seconds: number) =>
  [...new Set([...LENGTHS, seconds])].sort((a, b) => a - b)
