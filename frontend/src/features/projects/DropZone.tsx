import { useEffect, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { onFileDrag } from '../../api/bridge'
import { useI18n } from '../../i18n'
import { useCurrentDropTarget } from './dropTarget'
import { useAddVideos, type VideoFile } from './useAddVideos'

const hasFiles = (event: DragEvent) => event.dataTransfer.types.includes('Files')

/** Accepts videos on every screen, from the desktop app and from a browser. */
export function DropZone({ children }: { children: ReactNode }) {
  const { t } = useI18n()
  const { add } = useAddVideos()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [over, setOver] = useState(false)
  const target = useCurrentDropTarget()

  const drop = (files: VideoFile[]) => {
    setOver(false)
    if (!files.length) return
    if (target) return target.onDrop(files)
    add(files)
    // An open dialog may hold something unfinished. The menu shows the files meanwhile.
    if (pathname !== '/projects' && !document.querySelector('dialog[open]')) {
      void navigate('/projects')
    }
  }
  const latest = useRef(drop)
  useEffect(() => {
    latest.current = drop
  })
  useEffect(
    () => onFileDrag({ onOver: setOver, onDrop: (paths) => latest.current(paths) }),
    [],
  )

  return (
    <div
      className="relative h-full"
      onDragOver={(event) => {
        if (!hasFiles(event)) return
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(false)
      }}
      onDrop={(event) => {
        if (!hasFiles(event)) return
        event.preventDefault()
        drop([...event.dataTransfer.files])
      }}
    >
      {children}
      {over && (
        <div className="pointer-events-none absolute inset-3 z-40 grid place-items-center rounded-tk border-2 border-dashed border-accent bg-bg/90">
          <p className="font-display text-lg font-semibold">{target?.text ?? t('projects.drop')}</p>
        </div>
      )}
    </div>
  )
}
