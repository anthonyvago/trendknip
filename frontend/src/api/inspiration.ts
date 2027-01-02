import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'

import { request, requestBlob } from './client'
import type { Character, Inspiration, Look } from './look'

const POLL_MS = 1000
const key = (id: string) => ['create', 'inspiration', id]

/** A link, the path of a file on this computer, or a picture without a path, such as a screenshot. */
export type Example = { url: string } | { path: string } | { file: File }

/**
 * The app knows something about how this example looks. Of a YouTube video by somebody
 * else it does not: the rules of YouTube leave only the player.
 */
export const isUsable = ({ status, limited, thumbnails }: Inspiration) =>
  status === 'ready' && (!limited || thumbnails.length > 0)

/** Start reading an example. `withoutAi`: no AI may see its pictures. */
export function addInspiration(example: Example, withoutAi: boolean) {
  const answer = withoutAi ? { pictures_to_ai: false } : {}
  if (!('file' in example)) {
    return request<Inspiration>('POST', '/api/create/inspiration', { ...example, ...answer })
  }
  const form = new FormData()
  form.append('file', example.file, example.file.name || 'screenshot.png')
  const query = withoutAi ? '?pictures_to_ai=false' : ''
  return request<Inspiration>('POST', `/api/create/inspiration/upload${query}`, form)
}

export const removeInspiration = (id: string) =>
  request<void>('DELETE', `/api/create/inspiration/${encodeURIComponent(id)}`)

/** Everything the user gave, in the same order. What is still being read is asked for again. */
export const useInspirations = (ids: string[]) =>
  useQueries({
    queries: ids.map((id) => ({
      queryKey: key(id),
      queryFn: () =>
        request<Inspiration>('GET', `/api/create/inspiration/${encodeURIComponent(id)}`),
      refetchInterval: (query: { state: { data?: Inspiration } }) =>
        query.state.data?.status === 'reading' ? POLL_MS : (false as const),
    })),
    combine: (results) => ({
      items: results.flatMap(({ data }) => data ?? []),
      /** Forgotten by the app after a day. */
      gone: ids.filter((_, index) => results[index]?.isError),
    }),
  })

export const makeLook = (inspirations: string[]) =>
  request<{ look: Look; characters: Character[] }>('POST', '/api/create/look', { inspirations })

/** A figure, drawn by the code that draws the videos. An address of this window, or undefined. */
export const useFigure = (character: Character) => {
  return useQuery({
    // The name and id change nothing about the drawing.
    queryKey: ['create', 'figure', { ...character, id: '', name: '' }],
    queryFn: async ({ signal }) => {
      const picture = await requestBlob('POST', '/api/create/figure', character, signal)
      return new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(reader.result as string)
        reader.onerror = () => reject(reader.error)
        reader.readAsDataURL(picture)
      })
    },
    placeholderData: (previous) => previous,
    staleTime: Infinity,
  }).data
}

interface Saved {
  id: string
  name: string
}

/** "My looks" and "my characters" work the same. */
function useSavedItems<T extends Saved>(kind: 'looks' | 'characters') {
  const queries = useQueryClient()
  const path = `/api/create/${kind}`
  const refresh = () => queries.invalidateQueries({ queryKey: ['create', kind] })
  const items = useQuery({ queryKey: ['create', kind], queryFn: () => request<T[]>('GET', path) })
  const save = useMutation({
    mutationFn: (item: T) =>
      items.data?.some(({ id }) => id === item.id)
        ? request<T>('PUT', `${path}/${encodeURIComponent(item.id)}`, item)
        : request<T>('POST', path, item),
    onSuccess: refresh,
  })
  const remove = useMutation({
    mutationFn: (id: string) => request<void>('DELETE', `${path}/${encodeURIComponent(id)}`),
    onSuccess: refresh,
  })
  return { items: items.data ?? [], save, remove }
}
export const useMyLooks = () => useSavedItems<Look>('looks')
export const useMyCharacters = () => useSavedItems<Character>('characters')
