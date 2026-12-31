const PATHS = {
  play: 'M8 5v14l11-7z',
  pause: 'M7 5h4v14H7zM13 5h4v14h-4z',
  microphone:
    'M12 15a3.5 3.5 0 0 0 3.5-3.5v-6a3.5 3.5 0 0 0-7 0v6A3.5 3.5 0 0 0 12 15zm6-3.5a6 6 0 0 1-12 0H4a8 8 0 0 0 7 7.9V22h2v-2.6a8 8 0 0 0 7-7.9z',
  undo: 'M9 7 4 12l5 5v-3.5h5a3.5 3.5 0 0 1 0 7h-2V23h2a5.5 5.5 0 0 0 0-12.5H9z',
  redo: 'm15 7 5 5-5 5v-3.5h-5a3.5 3.5 0 0 0 0 7h2V23h-2a5.5 5.5 0 0 1 0-12.5h5z',
  sound: 'M4 9v6h4l5 4V5L8 9zM15.5 8.5a5 5 0 0 1 0 7l1.4 1.4a7 7 0 0 0 0-9.8z',
  fold: 'M12 8.5 5.5 15 7 16.4l5-5 5 5 1.5-1.4z',
  unfold: 'M12 15.5 18.5 9 17 7.6l-5 5-5-5L5.5 9z',
  muted: 'M4 9v6h4l5 4V5L8 9zM15 9.4l1.4-1.4 2.1 2.1L20.6 8 22 9.4l-2.1 2.1 2.1 2.1-1.4 1.4-2.1-2.1-2.1 2.1-1.4-1.4 2.1-2.1z',
}

export function Icon({ name, className = 'size-5' }: { name: keyof typeof PATHS; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className={className}>
      <path d={PATHS[name]} />
    </svg>
  )
}
