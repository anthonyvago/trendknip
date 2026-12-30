import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',
  'error.no_speech':
    'No speech was found in this video. Check the sound, or choose a larger speech model in Settings.',
  'error.no_clips':
    'No suitable part was found. Try a shorter minimum length or another method in Settings.',
  'error.model_missing':
    'This speech model no longer exists. Choose another model in Settings.',
  'error.model_download_failed':
    'The model could not be downloaded. Check your internet connection and try again.',
  'error.ai_notice_required':
    'The text of your video goes to an AI service. Read what that means in Settings, under Choosing highlights.',
  'error.cloud_model':
    'This model runs on the servers of Ollama, so the text of your video would leave your computer. Choose a model without cloud in its name.',
  'error.ai_no_key':
    'There is no key for this AI service yet. Add one in Settings, or choose Without AI.',
  'error.ai_bad_key':
    'The AI service does not accept your key. Check the key in Settings.',
  'error.ai_rate_limited':
    'Your limit or credit at the AI service is used up. Wait a moment, add credit, or choose another method.',
  'error.ai_unreachable':
    'The AI service cannot be reached. Check your internet connection. If you use Ollama, check that it is running.',
  'error.ai_model_missing':
    'No AI model is chosen, or the chosen model no longer exists. Choose a model in Settings.',
  'error.ai_refused':
    'The AI service does not want to judge this video. Try another service or choose Without AI.',
  'error.ai_bad_answer':
    'The AI model gave no usable answer. Try again or choose another model.',
  'error.media_missing':
    'The video file cannot be found anymore. Add the video again.',
  'error.disk_full':
    'Your disk is full. Free up some space and try again.',
  'error.ffmpeg_failed':
    'The video could not be processed. The file may be damaged. Try another file.',
  'error.internal':
    'Something went wrong in the app. Try again. If it keeps happening, make an error report.',
  'error.job_not_found':
    'This analysis no longer exists.',
  'error.source_not_found':
    'This video no longer exists. Add the video again.',
  'error.job_not_active':
    'This analysis has already finished or stopped.',
  'error.job_active':
    'This analysis is still running. Wait until it is done, or stop it first.',
  'error.busy':
    'This is in use right now. Wait until the analysis is done and try again.',
}

export default errors
