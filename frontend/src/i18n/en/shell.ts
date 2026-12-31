import type nl from '../nl/shell'

const shell: Record<keyof typeof nl, string> = {
  'app.name': 'TrendKnip',

  'nav.label': 'Main menu',
  'nav.discover': 'Discover',
  'nav.projects': 'Projects',
  'nav.settings': 'Settings',

  'close.title': 'TrendKnip is still working',
  'close.intro': 'If you close the app now:',
  'close.work.analysis':
    'Processing your video stops. It continues by itself when you open the app again.',
  'close.work.export': 'Exporting stops. You have to start it again yourself later.',
  'close.work.post':
    'Sending your post stops. Check on the Publish screen later whether it arrived.',
  'close.work.model_download': 'The download stops. You can start it again later.',
  'close.work.voice': 'The app is still writing down what you said. You lose that recording.',
  'close.work.ytdlp_update': 'Updating yt-dlp stops. Your current version keeps working.',
  'close.work.other': 'Something the app is working on stops.',
  'close.background': 'Keep working in the background',
  'close.background.help':
    'In the background the window disappears and the TrendKnip icon stays visible. The app closes by itself when everything is done.',
  'close.anyway': 'Close anyway',
  'close.cancel': 'Cancel',
  'close.no_tray':
    'Working in the background is not possible on this computer. Leave the window open until everything is done.',
  'tray.open': 'Open TrendKnip',
  'tray.failed': 'Updating has stopped. Click to fix it',
  'tray.quit': 'Quit TrendKnip',

  'start.loading': 'Starting the app…',
  'start.retry': 'Try again',
  'start.failed': 'The part that processes video did not start.',
  'start.failed.exited':
    'The part that processes video has stopped. Your projects are safe. Start it again to continue.',
  'start.failed.timeout':
    'Starting takes longer than expected. A virus scanner can slow down the first start. Try again.',
  'start.failed.newer_data':
    'A newer version of TrendKnip changed your data, and this version cannot read it. Install the newer version again to continue. Your projects are safe.',
  'start.backup': 'A copy of your data from before the update is here: {file}',
  'start.failed.no_shell': 'Open TrendKnip through the app, not in a browser.',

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
