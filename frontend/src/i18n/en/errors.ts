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
  'error.https_required':
    'This address starts with http, so your key would be readable on the internet. Use an address that starts with https.',
  'error.no_subscription':
    'Postiz knows your key, but your account has no subscription. Check this in Postiz.',
  'error.postiz_error': 'Postiz has a problem. Try again later.',
  'error.postiz_refused':
    'Postiz refuses this post. Check the text and the settings of the channel.',
  'error.plan_limit':
    'Your Postiz plan does not allow more posts this month. See in Postiz what you can do.',
  'error.rate_limited':
    'Postiz only takes a limited number of posts per hour. Try again later. Your video will not have to be uploaded again.',
  'error.platform_failed': 'The platform refused this post. Change it or try again.',
  'error.remote_missing': 'This post is no longer in Postiz. Try again to create it once more.',
  'error.interrupted': 'The app closed before this post was sent. You can safely try again.',
  'error.unknown_outcome':
    'We are not sure whether this post was made. Check Postiz or the platform before you post it again.',
  'error.not_failed': 'This post did not fail, so there is no need to try again.',
  'error.not_confirmed': 'First confirm that you want to post this now.',
  'error.forbidden_characters': 'YouTube does not allow the characters < and >. Remove them.',
  'error.file_too_large':
    'This video is larger than 1 GB, which Postiz does not accept. Make the clip shorter.',
  'error.duplicate':
    'This clip is already on its way to this channel, or the same post is already there.',
  'error.attribution_not_shown':
    'Your text is not shown here, so the attribution is not either. Choose another way to post.',
  'error.date_too_far': 'You can plan up to a year ahead. Choose an earlier date.',
  'error.export_changed':
    'The video you chose is gone, or the clip was changed since. Publish the clip again.',
  'error.already_published': 'This post is already online. Remove it on the platform itself.',
  'error.invalid_request':
    'The text contains characters that cannot be sent. Type that part again.',
}

export default errors
