import { useSyncExternalStore } from 'react'

interface Playing {
  key: string
  audio: HTMLAudioElement | null
}

/** One voice speaks at a time, wherever its button is. */
let current: Playing | null = null
const listeners = new Set<() => void>()
const changed = () => listeners.forEach((listener) => listener())

export function stopVoice() {
  current?.audio?.pause()
  current = null
  changed()
}

/** `find` gives the address of the sound, at once or after making it. */
export async function playVoice(key: string, find: () => string | Promise<string>) {
  stopVoice()
  const mine: Playing = { key, audio: null }
  current = mine
  changed()
  try {
    const audio = new Audio(await find())
    // The user pressed another button in the meantime.
    if (current !== mine) return
    mine.audio = audio
    audio.onended = () => {
      if (current === mine) stopVoice()
    }
    await audio.play()
  } catch (error) {
    if (current !== mine) return
    stopVoice()
    throw error
  }
}

export const usePlaying = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => void listeners.delete(listener)
    },
    () => current?.key ?? null,
  )
