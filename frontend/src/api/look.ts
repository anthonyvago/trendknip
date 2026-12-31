/** How videos from a prompt look, and what that is based on. See "Looks" in docs/API.md. */

/** `#rrggbb` in small letters. */
export type Colour = string

export const LIGHTS = ['day', 'evening', 'night'] as const
export const WEATHERS = ['clear', 'rain', 'snow'] as const
export const MOODS = ['calm', 'happy', 'tense', 'sad', 'mysterious', 'exciting'] as const
export const PLACES = [
  'course', 'town', 'street', 'forest', 'hills', 'room', 'corridor', 'sea', 'space',
] as const
export const CAPTION_PLACES = ['top', 'middle', 'bottom'] as const
export const TONES = ['funny', 'scary', 'warm', 'epic', 'calm', 'factual'] as const
export const HEADS = [
  'none', 'short', 'long', 'curly', 'ponytail', 'cap', 'beanie', 'hood',
] as const
export const FACES = ['plain', 'smile', 'glasses', 'freckles'] as const

export interface Character {
  id: string
  /** What the user calls it. */
  name: string
  skin: Colour
  /** The hair, or what is worn over it. */
  head: (typeof HEADS)[number]
  hair_colour: Colour
  face: (typeof FACES)[number]
  jacket: Colour
  trousers: Colour
  shoes: Colour
  /** Null for no backpack. */
  bag: Colour | null
  /** 0.8 to 1.15. */
  size: number
}

export interface Look {
  id: string
  name: string
  /** `accents`: one to six, the most important first. */
  palette: { sky: Colour; horizon: Colour; ground: Colour; light: Colour; accents: Colour[] }
  light: (typeof LIGHTS)[number]
  weather: (typeof WEATHERS)[number]
  mood: (typeof MOODS)[number]
  /** The most fitting first, at most four. Empty: whatever the story asks for. */
  places: (typeof PLACES)[number][]
  /** `pace`: 0.6 to 1.6. */
  camera: { height: 'low' | 'normal' | 'high'; distance: 'near' | 'normal' | 'far'; pace: number }
  /** How long a picture stays, 1 to 15 seconds. Null: as the story needs it. */
  shot_s: number | null
  /** Null: as in the settings. */
  captions: (typeof CAPTION_PLACES)[number] | null
  tone: (typeof TONES)[number] | null
  /** The look in one English sentence, for the AI. */
  words: string
}

/** Something the user gave as an example. */
export interface Inspiration {
  id: string
  kind: 'link' | 'video' | 'picture' | 'text'
  /** The title of a video or page, or the name of the file. */
  name: string
  url: string | null
  status: 'reading' | 'ready' | 'failed'
  error_code: string | null
  /** Only the title and the pictures of a link were used, not the video itself. */
  limited: boolean
  /** An AI that can see looked at it as well. */
  seen_by_ai: boolean
  /** Signed. Small copies of what was looked at. */
  thumbnails: string[]
  /** The official player, for a video of YouTube. */
  embed_url: string | null
}
