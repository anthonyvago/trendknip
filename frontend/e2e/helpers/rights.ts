import type { Page } from '@playwright/test'

/*
 * The rights of a video (phase 4) are not in `GET /jobs` yet, so they are added to
 * the real answer here. Remove this file when they are.
 */
const RIGHTS: Record<string, { basis: string; attribution: string }> = {
  'publish-own': { basis: 'own', attribution: '' },
  'publish-gone': { basis: 'own', attribution: '' },
  'publish-cc': { basis: 'creative_commons', attribution: 'Bron: Open Atelier, CC BY' },
}

export const addRights = (page: Page) =>
  page.route('**/api/jobs', async (route) => {
    if (route.request().method() !== 'GET') return route.continue()
    const response = await route.fetch()
    const jobs = (await response.json()) as { id: string; source: object | null }[]
    const json = jobs.map((job) => ({
      ...job,
      source: job.source && { ...job.source, rights: RIGHTS[job.id] ?? null },
    }))
    return route.fulfill({ response, json })
  })
