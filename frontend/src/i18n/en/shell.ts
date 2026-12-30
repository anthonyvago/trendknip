import type nl from '../nl/shell'

const shell: Record<keyof typeof nl, string> = {
  'app.name': 'TrendKnip',

  'nav.label': 'Main menu',
  'nav.projects': 'Projects',
  'nav.settings': 'Settings',

  'tray.open': 'Open TrendKnip',
  'tray.quit': 'Quit TrendKnip',

  'start.loading': 'Starting the app…',
  'start.retry': 'Try again',
  'start.failed': 'The part that processes video did not start.',
  'start.failed.exited':
    'The part that processes video has stopped. Your projects are safe. Start it again to continue.',
  'start.failed.timeout':
    'Starting takes longer than expected. A virus scanner can slow down the first start. Try again.',
  'start.failed.no_shell': 'Open TrendKnip through the app, not in a browser.',

  'status.intro': 'The app is running. The screens for clips follow in the next version.',
  'status.title': 'Components',
  'status.ok': 'OK',
  'status.missing': 'Missing',
  'status.checking': 'Checking components…',
  'status.error': 'The check failed. Restart the app.',
  'status.engine': 'Processing',
  'status.ffmpeg': 'FFmpeg',
  'status.captions': 'Burning in captions',
  'status.analysis': 'Transcription and framing',
  'status.cpu': 'Processor',

  'updates.title': 'Updates',
  'updates.installed': 'Installed version: {version}',
  'updates.check': 'Check now',
  'updates.checking': 'Checking…',
  'updates.current': 'You have the latest version.',
  'updates.available': 'Version {version} is available',
  'updates.download': 'Download update',
  'updates.downloading': 'Downloading update',
  'updates.install': 'Install and restart',
  'updates.installing': 'The update is being installed. The app will restart shortly.',
  'updates.busy': 'A job is still running. Install the update once it is done.',
  'updates.error.not_configured': 'Updates are not set up in this version.',
  'updates.error.check_failed':
    'Checking does not work right now. See whether your internet connection works and try again later.',
  'updates.error.download_failed': 'The download failed. Try again.',
  'updates.error.bad_signature':
    'The update was not installed because its signature is not valid. Your current version keeps working.',
  'updates.error.install_failed': 'Installation failed. Your current version keeps working.',
  'updates.error.unknown': 'Something went wrong with the update. Try again later.',
}

export default shell
