import { useEffect, useRef, useState, type DragEvent, type ReactNode } from 'react'

import { onFileDrop } from '../../api/bridge'
import { useI18n } from '../../i18n'
import type { VideoFile } from './useAddVideos'

const hasFiles = (event: DragEvent) => event.dataTransfer.types.includes('Files')

/** Accepts files anywhere on the screen, from the desktop app and from a browser. */
export function DropZone({
  onDrop,
  children,
}: {
  onDrop: (files: VideoFile[]) => void
  children: ReactNode
}) {
  const { t } = useI18n()
  const [over, setOver] = useState(false)
  const latest = useRef(onDrop)
  useEffect(() => {
    latest.current = onDrop
  })
  useEffect(() => onFileDrop((paths) => latest.current(paths)), [])

  return (
    <div
      className="relative min-h-full"
      onDragOver={(event) => {
        if (!hasFiles(event)) return
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(false)
      }}
      onDrop={(event) => {
        event.preventDefault()
        setOver(false)
        onDrop([...event.dataTransfer.files])
      }}
    >
      {children}
      {over && (
        <div className="pointer-events-none absolute inset-3 z-10 grid place-items-center rounded-tk border-2 border-dashed border-accent bg-bg/90">
          <p className="font-display text-lg font-semibold">{t('projects.drop')}</p>
        </div>
      )}
    </div>
  )
}
