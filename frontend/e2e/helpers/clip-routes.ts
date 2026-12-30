import type { Page } from '@playwright/test'

import { api } from './backend'

/*
 * Answers for the routes of phase 2 and 4 that the Publish screen reads. The same
 * clips are in the database (backend/tests/e2e_seed_publish.py). Remove this file
 * once those routes are in the app: the tests need nothing else from it.
 */
const clip = (id: string, jobId: string, title: string, exported = true) => ({
  id,
  job_id: jobId,
  start_s: 12,
  end_s: 54,
  duration_s: 42,
  title,
  status: 'kept',
  exports: exported ? [{ id: `${id}-export`, path: `/exports/${id}.mp4`, exists: true }] : [],
})
const job = (id: string, title: string, basis: string, attribution: string) => ({
  id,
  status: 'done',
  clip_count: 1,
  thumbnail_url: '/media/thumb.svg',
  source: { title, rights: { basis, attribution } },
})

const THUMBNAIL =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 9"><rect width="16" height="9" fill="#57708c"/><circle cx="8" cy="5" r="2.5" fill="#c9d6e2"/></svg>'

export async function answerClipRoutes(page: Page) {
  let exported = false
  const answers = (): Record<string, unknown> => ({
    '/api/jobs': [
      job('publish-own', 'Werkbank bouwen, deel 1', 'own', ''),
      job('publish-cc', 'Open Atelier: hout kiezen', 'creative_commons', 'Bron: Open Atelier, CC BY'),
    ],
    '/api/jobs/publish-own/clips': [
      clip('publish-bench', 'publish-own', 'Zo werkt een goede werkbank'),
      clip('publish-glue', 'publish-own', 'Drie fouten met houtlijm', exported),
      { ...clip('publish-no', 'publish-own', 'Niet goedgekeurd'), status: 'candidate' },
    ],
    '/api/jobs/publish-cc/clips': [clip('publish-wood', 'publish-cc', 'Welk hout kies je?')],
    '/api/jobs/publish-own/media': { video_url: '/media/source.mp4' },
    '/api/jobs/publish-cc/media': { video_url: '/media/source.mp4' },
    '/api/exports/tasks': [{ id: 'task', status: 'done', error_code: null }],
  })

  await page.route(/\/(api\/(jobs|clips|exports)|media)\b/, async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const headers = { 'access-control-allow-origin': '*' }
    if (request.method() === 'OPTIONS') return route.continue()
    if (path === '/media/thumb.svg')
      return route.fulfill({ body: THUMBNAIL, contentType: 'image/svg+xml', headers })
    if (path.endsWith('/export')) {
      await api(page, 'POST', `/test/publish/exports/${path.split('/').at(-2)}`)
      exported = true
      const task = { id: 'task', status: 'running', error_code: null }
      return route.fulfill({ status: 202, json: task, headers })
    }
    const answer = answers()[path]
    return route.fulfill(answer ? { json: answer, headers } : { status: 404, headers })
  })
}
