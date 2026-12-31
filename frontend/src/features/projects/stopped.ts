import type { Job } from '../../api/projects'
import { isImportProblem } from '../rights/ImportProblem'
import { nextStep } from './nextStep'

/** Whether another attempt without any other change makes sense. */
export const canRetry = ({ status, error_code }: Job) =>
  status === 'failed' &&
  error_code !== 'no_clips' &&
  !nextStep(error_code).noRetry &&
  !isImportProblem(error_code)

/** Projects that stopped for the same reason, which one click can start again together. */
export function stoppedTogether(latest: Job[]): { code: string; jobs: Job[] }[] {
  const byCode = new Map<string, Job[]>()
  for (const job of latest) {
    if (!canRetry(job) || !job.error_code) continue
    byCode.set(job.error_code, [...(byCode.get(job.error_code) ?? []), job])
  }
  return [...byCode].filter(([, jobs]) => jobs.length > 1).map(([code, jobs]) => ({ code, jobs }))
}
