import { useState } from 'react'

import { mediaUrl } from '../../api/client'

/** The still of a video, or an empty frame when there is none. */
export function Thumbnail({ path }: { path: string | null | undefined }) {
  const [broken, setBroken] = useState<string | null>(null)
  if (!path || path === broken) return null
  return (
    <img
      src={mediaUrl(path)}
      alt=""
      loading="lazy"
      className="size-full object-cover"
      onError={() => setBroken(path)}
    />
  )
}
