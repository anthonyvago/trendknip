import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',
  'error.source_not_found': 'This video is no longer in your projects.',
  'error.rights_required': 'First choose which right you have to use this video.',
  'error.file_required': 'This video has no file yet. Choose a file on your computer.',
  'error.confirm_large': 'This is a large video. Confirm that you want to get it.',
  'error.note_required': 'Describe how the maker gave permission.',
  'error.license_not_cc':
    'YouTube reports no Creative Commons licence for this video. Choose another right.',
  'error.video_not_found': 'This video is no longer in the feed. Refresh the feed and try again.',
  'error.file_present': 'This video already has a file.',
  'error.file_mismatch':
    'This file has a different length than the video your clips come from. Choose the original file.',
  'error.youtube_refused': 'YouTube does not release this video. Choose a file on your computer.',
  'error.video_private': 'This is a private video. Choose a file on your computer.',
  'error.video_members_only':
    'This video is only for members of the channel. Choose a file on your computer.',
  'error.video_unavailable':
    'This video is not available. It may have been removed or blocked in your country. Choose a file on your computer.',
  'error.video_drm': 'This video is protected against copying. Choose a file on your computer.',
  'error.video_age_restricted':
    'This video has an age limit, so the app cannot get it. Choose a file on your computer.',
  'error.video_is_live':
    'This broadcast is still going or has yet to start. Try again when it is over, or choose a file.',
  'error.download_failed':
    'Getting the video did not work. Check your internet connection and try again, or choose a file.',
  'error.update_failed':
    'The update did not work. The version you had stays in use. Try again later.',
  'error.update_bad_hash': 'The download was damaged and is not installed. Try again.',
  'error.update_test_failed':
    'The new version does not work well on this computer. The version you had stays in use.',
  'error.no_previous_version': 'There is no previous version to go back to.',
  'error.video_paid':
    'This video needs a payment or YouTube Premium. Choose a file on your computer.',
  'error.video_content_warning':
    'YouTube asks for a confirmation first because of the content of this video. The app does not give it for you. Choose a file on your computer.',
  'error.unsupported_format':
    'This kind of file does not work here. Choose an mp4, mov, mkv, webm, m4v, mp3, wav, or m4a.',
  'error.unreadable_media':
    'This file cannot be opened. It may be damaged or moved. Choose another file.',
  'error.no_audio':
    'This file has no sound. The app finds highlights by speech, so choose a file with sound.',
}

export default errors
