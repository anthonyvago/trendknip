import type nl from '../nl/errors'

const errors: Record<keyof typeof nl, string> = {
  'error.unknown': 'Something went wrong. Try again.',
  'error.backend_unreachable':
    'The part that processes video does not answer. Restart the app if this keeps happening.',
  'error.keyring_unavailable':
    'Your key was not saved because the keyring of your computer is not available. Unlock it and try again.',
  'error.invalid_settings': 'This setting is not valid. Check the value.',

  // Discover
  'error.offline': 'You are offline. See whether your internet connection works and try again.',
  'error.quota_exceeded': 'Today’s searches are used up. You can update again tomorrow.',
  'error.key_missing': 'The list cannot update without a YouTube key.',
  'error.key_invalid': 'YouTube does not accept your key. Check the key or make a new one.',
  'error.api_not_enabled':
    'Your key is right, but the YouTube Data API is still off in Google Cloud. Turn it on and try again.',
  'error.youtube_error': 'YouTube does not give a usable answer right now. Try again later.',
  'error.chart_not_found':
    'YouTube has no list of popular videos for this country and category. Choose another combination.',
  'error.channel_not_found': 'This channel was not found. Check the link or the name with @.',
  'error.too_many_topics':
    'This many topics do not fit within the daily number of searches. Pause a topic or update less often.',
  'error.invalid_source': 'Enter a search term of one or more words.',
  'error.source_not_found': 'This source no longer exists. Open this window again.',
  'error.video_not_found': 'This video is no longer in your list.',
  'error.bad_cursor': 'The list has changed in the meantime. Choose “All” to load it again.',
}

export default errors
