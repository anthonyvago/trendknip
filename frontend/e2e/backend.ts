import type { APIRequestContext } from '@playwright/test'

/** Direct calls to the backend, to bring it in the state a test needs. */
const url = `http://127.0.0.1:${8737 + Number(process.env.TK_PORT_OFFSET ?? 0)}/api`
const headers = { 'X-TrendKnip-Token': 'dev-token-not-secret' }

/** The key that backend/tests/fake_youtube.py starts with. It accepts any key that looks real. */
const YOUTUBE_KEY = 'AIza-interface-tests'

export const saveSettings = (request: APIRequestContext, data: object) =>
  request.put(`${url}/settings`, { headers, data })

export const setYoutubeKey = (request: APIRequestContext, value: string | null = YOUTUBE_KEY) =>
  value === null
    ? request.delete(`${url}/settings/secrets/youtube_api_key`, { headers })
    : request.put(`${url}/settings/secrets/youtube_api_key`, { headers, data: { value } })

export const deleteModel = (request: APIRequestContext, id: string) =>
  request.delete(`${url}/models/${id}`, { headers })

export const addTopic = (request: APIRequestContext, query: string) =>
  request.post(`${url}/discover/sources`, { headers, data: { kind: 'topic', params: { query } } })

export const deleteSource = (request: APIRequestContext, id: string) =>
  request.delete(`${url}/discover/sources/${id}`, { headers })
