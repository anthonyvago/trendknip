import { useEffect, useRef, useState } from 'react'

import { mediaUrl } from '../../api/client'
import { Button } from '../../components/ui'
import { useI18n } from '../../i18n'
import { Icon } from '../editor/icons'

/** Lets the user hear a voice. */
export function ListenButton({ name, url }: { name: string; url: string }) {
  const { t } = useI18n()
  const audio = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const stop = () => {
    audio.current?.pause()
    audio.current = null
    setPlaying(false)
  }
  // Another voice, or another screen.
  useEffect(() => stop, [url])

  const toggle = () => {
    if (playing) return stop()
    const sound = new Audio(mediaUrl(url))
    audio.current = sound
    sound.onended = stop
    sound.onerror = stop
    setPlaying(true)
    void sound.play().catch(stop)
  }
  return (
    <Button
      variant="quiet"
      className="min-h-7 px-2 py-0.5"
      aria-label={t(playing ? 'create.listen.stop' : 'create.listen.name', { name })}
      onClick={toggle}
    >
      <Icon name={playing ? 'pause' : 'sound'} className="size-4" />
      {t('create.listen')}
    </Button>
  )
}
