import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',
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
