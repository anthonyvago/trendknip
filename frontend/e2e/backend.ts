import type { APIRequestContext } from '@playwright/test'

/** Direct calls to the backend, to bring it in the state a test needs. */
const url = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}/api`
const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

/** The key that backend/tests/fake_youtube.py starts with. It accepts any key that looks real. */
const YOUTUBE_KEY = 'AIza-interface-tests'

export const saveSettings = (request: APIRequestContext, data: object) =>
  request.put(`${url}/settings`, { headers, data })

export const setKey = (request: APIRequestContext, name: string, value: string | null) =>
  value === null
    ? request.delete(`${url}/settings/secrets/${name}`, { headers })
    : request.put(`${url}/settings/secrets/${name}`, { headers, data: { value } })

export const setYoutubeKey = (request: APIRequestContext, value: string | null = YOUTUBE_KEY) =>
  setKey(request, 'youtube_api_key', value)

export const deleteModel = (request: APIRequestContext, id: string) =>
  request.delete(`${url}/models/${id}`, { headers })

export const addTopic = (request: APIRequestContext, query: string) =>
  request.post(`${url}/discover/sources`, { headers, data: { kind: 'topic', params: { query } } })

export const deleteSource = (request: APIRequestContext, id: string) =>
  request.delete(`${url}/discover/sources/${id}`, { headers })

export const addOwnChannel = (request: APIRequestContext, name: string) =>
  callApi<{ id: string }>(request, 'POST', '/discover/sources', {
    kind: 'channel',
    params: { channel_id: name },
    own: true,
  })

/** With an own channel, Discover opens with other videos than the tests expect. */
export async function deleteOwnChannels(request: APIRequestContext) {
  const sources = await callApi<{ id: string; own: boolean }[]>(request, 'GET', '/discover/sources')
  for (const { id, own } of sources) if (own) await deleteSource(request, id)
}

export const searchesUsed = async (request: APIRequestContext): Promise<number> =>
  (await (await request.get(`${url}/discover/quota`, { headers })).json()).search.used

export const projectSources = async (request: APIRequestContext) =>
  (await (await request.get(`${url}/sources`, { headers })).json()) as { id: string; title: string }[]

export const startJob = (request: APIRequestContext, sourceId: string) =>
  request.post(`${url}/jobs`, { headers, data: { source_id: sourceId } })

/** Any other call. Fails the test when the backend refuses it. */
export async function callApi<T = void>(
  request: APIRequestContext,
  method: string,
  path: string,
  data?: unknown,
): Promise<T> {
  const response = await request.fetch(url + path, { method, headers, data })
  if (!response.ok()) throw new Error(`${method} ${path}: ${response.status()}`)
  return (response.status() === 204 ? undefined : await response.json()) as T
}
