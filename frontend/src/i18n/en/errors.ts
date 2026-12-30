import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',
  'error.not_found': 'This no longer exists. Go back and choose again.',
  'error.unsupported_format':
    'This kind of file does not work. Choose a video (mp4, mov, mkv, webm, m4v) or audio (mp3, wav, m4a).',
  'error.unreadable_media': 'This file cannot be read. It may be damaged. Try another file.',
  'error.no_audio':
    'This video has no sound. The app needs speech to find highlights. Choose a video with sound.',
  'error.bad_subtitles':
    'This subtitle file cannot be read. Choose another .srt file, or continue without one.',
  'error.not_ready': 'The video is still being prepared. Try again in a moment.',
  'error.bad_range': 'This clip cannot start or end here. Choose another word.',
  'error.unknown_style': 'This caption style no longer exists. Choose another style.',
  'error.folder_unavailable':
    'The export folder cannot be reached. Connect the drive, or choose another folder in Export options.',
}

export default errors
