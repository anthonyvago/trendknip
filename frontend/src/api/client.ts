/** Error from the backend, with a code the interface can translate. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly data: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

let baseUrl = ''
let token = ''

export function connect(url: string, sessionToken: string) {
  baseUrl = url
  token = sessionToken
}

const HEADER = 'X-TrendKnip-Token'

async function toError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null)
  const detail = (body as { detail?: unknown } | null)?.detail
  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const { code, message, ...data } = detail as Record<string, unknown>
    return new ApiError(response.status, String(code ?? 'unknown'), String(message ?? ''), data)
  }
  return new ApiError(response.status, 'unknown', typeof detail === 'string' ? detail : '')
}

async function send(
  method: string,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  let response: Response
  try {
    response = await fetch(baseUrl + path, {
      method,
      signal,
      headers: {
        [HEADER]: token,
        ...(body !== undefined && !(body instanceof FormData)
          ? { 'Content-Type': 'application/json' }
          : {}),
      },
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(0, 'backend_unreachable', String(error))
  }
  if (!response.ok) throw await toError(response)
  return response
}

export async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await send(method, path, body, signal)
  return (response.status === 204 ? undefined : await response.json()) as T
}

/** For an answer that is a picture. */
export const requestBlob = async (...call: Parameters<typeof send>): Promise<Blob> =>
  (await send(...call)).blob()

/** Turn a signed path from the backend into a full address for `<video>` or `<img>`. */
export const mediaUrl = (signedPath: string) => baseUrl + signedPath

export interface StreamEvent {
  event: string
  data: unknown
}

/** Parse complete server-sent events from a buffer. Returns the unfinished rest. */
export function parseEvents(buffer: string): { events: StreamEvent[]; rest: string } {
  const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n')
  const rest = blocks.pop() ?? ''
  const events = blocks.flatMap((block) => {
    const lines = block.split('\n')
    const event = lines.find((line) => line.startsWith('event:'))?.slice(6).trim() ?? 'message'
    const data = lines
      .filter((line) => line.startsWith('data:'))
      .map((line) => line.slice(5).trimStart())
      .join('\n')
    return data ? [{ event, data: JSON.parse(data) as unknown }] : []
  })
  return { events, rest }
}

/**
 * Follow a server-sent event stream. `EventSource` cannot send the token header,
 * so this reads the response itself. With a `body` it is a POST request.
 */
export async function follow(
  path: string,
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
  body?: unknown,
): Promise<void> {
  const response = await fetch(baseUrl + path, {
    signal,
    headers: { [HEADER]: token, ...(body !== undefined && { 'Content-Type': 'application/json' }) },
    ...(body !== undefined && { method: 'POST', body: JSON.stringify(body) }),
  })
  if (!response.ok || !response.body) throw await toError(response)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    const parsed = parseEvents(buffer + value)
    buffer = parsed.rest
    parsed.events.forEach(onEvent)
  }
}
