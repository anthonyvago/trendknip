import { expect, it } from 'vitest'

import type { Job } from '../../api/projects'
import { makeSource } from '../rights/testData'
import { matches, projectState } from './filter'
import { stoppedTogether } from './stopped'

const job = (status: Job['status'], error_code: string | null = null) =>
  ({ id: `${status}-${error_code}`, status, error_code }) as Job

it('knows which projects need the user', () => {
  expect(projectState(job('queued'))).toBe('busy')
  expect(projectState(job('done'))).toBe('ready')
  expect([job('failed'), job('cancelled'), undefined].map(projectState)).toEqual(
    Array(3).fill('attention'),
  )
})

it('finds a project by words from its title or channel, without accents', () => {
  const source = { ...makeSource(), title: 'Café met Zoë', channel: 'Groen Dichtbij' }
  expect(matches(source, 'zoe cafe')).toBe(true)
  expect(matches(source, ' groen ')).toBe(true)
  expect(matches(source, 'zoe brood')).toBe(false)
})

it('groups projects that stopped for the same reason, if trying again can help', () => {
  const unreachable = [job('failed', 'ai_ollama_unreachable'), job('failed', 'ai_ollama_unreachable')]
  const others = [job('failed', 'crashed'), job('failed', 'file_required'), job('failed', 'file_required')]
  expect(stoppedTogether([...unreachable, ...others, job('done')])).toEqual([
    { code: 'ai_ollama_unreachable', jobs: unreachable },
  ])
})
