import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',
  'error.bad_theme':
    'This theme is not valid. Check the values.',
  'error.bad_style':
    'This caption style is not valid. Check the values.',
  'error.builtin':
    'This is part of the app and cannot be changed. Make a copy first.',
  'error.wrong_file_type':
    'This file does not have the right extension. Choose a TrendKnip file or keep the suggested extension.',
  'error.file_missing':
    'The file was not found. It may have been moved. Choose it again.',
  'error.cannot_read':
    'The file cannot be opened. Check that you have access to it.',
  'error.cannot_write':
    'Saving here does not work. Choose another folder or free up space.',
  'error.not_found':
    'This no longer exists. Open the screen again.',
  'error.busy':
    'A task is still running. Try again when it is done.',
}

export default errors
