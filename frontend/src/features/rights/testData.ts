import type { Source } from '../../api/projects'

export const makeSource = (fields: Partial<Source> = {}): Source => ({
  id: 's1',
  type: 'upload',
  title: 'Titel',
  url: null,
  video_id: null,
  filename: null,
  channel: null,
  duration_s: 60,
  width: 1920,
  height: 1080,
  fps: 25,
  has_audio: true,
  has_video: true,
  file_state: 'present',
  size_bytes: 1,
  created_at: '2026-12-30T12:00:00Z',
  rights: null,
  ...fields,
})
