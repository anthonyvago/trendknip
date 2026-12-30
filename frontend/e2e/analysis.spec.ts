import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'

import { expect, test, type APIRequestContext } from '@playwright/test'

/*
 * The real pipeline in the world of backend/tests/e2e_world.py. This goes through the
 * API, so it shows that world works before any screen depends on it.
 */
const backend = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}`
const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

interface Job {
  id: string
  status: string
  error_code: string | null
  provider: string
}

/** A moving picture with a tone, long enough for several clips. */
function makeVideo(path: string, seconds: number) {
  const source = ['-f', 'lavfi', '-i']
  execFileSync('ffmpeg', [
    ...['-v', 'error', '-y'],
    ...[...source, `testsrc=size=320x180:rate=5:duration=${seconds}`],
    ...[...source, `sine=frequency=220:beep_factor=4:duration=${seconds}`],
    ...['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', path],
  ])
}

const put = (request: APIRequestContext, data: object) =>
  request.put(`${backend}/api/settings`, { headers, data })

const start = (request: APIRequestContext, sourceId: string) =>
  request.post(`${backend}/api/jobs`, { headers, data: { source_id: sourceId } })

async function finish(request: APIRequestContext, job: Job): Promise<Job> {
  let current = job
  await expect
    .poll(
      async () => {
        const response = await request.get(`${backend}/api/jobs/${job.id}`, { headers })
        current = (await response.json()) as Job
        return current.status
      },
      { timeout: 40_000 },
    )
    .toMatch(/done|failed/)
  return current
}

let sourceId = ''

test('an analysis runs from video to clips, with and without AI', async ({ request }, info) => {
  const path = info.outputPath('keukentafel.mp4')
  makeVideo(path, 150)
  const file = { name: 'keukentafel.mp4', mimeType: 'video/mp4', buffer: readFileSync(path) }
  const upload = await request.post(`${backend}/api/sources/upload`, {
    headers,
    multipart: { file },
  })
  const { id } = (await upload.json()) as { id: string }
  sourceId = id
  await request.put(`${backend}/api/sources/${id}/rights`, { headers, data: { basis: 'own' } })

  // The speech model is not there yet, so the job fetches it first.
  await request.delete(`${backend}/api/models/small`, { headers })
  await put(request, { active_provider: 'quick' })
  const quick = await finish(request, (await (await start(request, id)).json()) as Job)
  expect(quick).toMatchObject({ status: 'done', error_code: null, provider: 'quick' })

  for (const provider of ['anthropic', 'openai', 'gemini', 'ollama']) {
    await put(request, { active_provider: provider, providers: { [provider]: { model: 'm' } } })
    if (provider !== 'ollama') {
      const refused = await start(request, id)
      expect(refused.status()).toBe(409)
      expect(await refused.json()).toMatchObject({
        detail: { code: 'ai_notice_required', provider },
      })
      await request.put(`${backend}/api/settings/secrets/${provider}`, {
        headers,
        data: { value: 'good-key' },
      })
      await put(request, { general: { ai_notice_accepted: [provider] } })
    }
    const job = await finish(request, (await (await start(request, id)).json()) as Job)
    expect(job).toMatchObject({ status: 'done', error_code: null, provider })
    const clips = await request.get(`${backend}/api/jobs/${job.id}/clips`, { headers })
    expect(((await clips.json()) as { title: string }[])[0]?.title).toMatch(/^Fragment \d$/)
  }
})

test.afterAll(async ({ request }) => {
  await request.delete(`${backend}/api/sources/${sourceId}`, { headers })
  await put(request, {
    active_provider: 'quick',
    general: { ai_notice_accepted: [] },
    providers: Object.fromEntries(
      ['anthropic', 'openai', 'gemini', 'ollama'].map((name) => [name, { model: '' }]),
    ),
  })
  for (const name of ['anthropic', 'openai', 'gemini']) {
    await request.delete(`${backend}/api/settings/secrets/${name}`, { headers })
  }
  await request.delete(`${backend}/api/models/small`, { headers })
  await request.delete(`${backend}/api/models/face_landmarker`, { headers })
})
