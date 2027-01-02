import type nl from '../nl/shell'

const shell: Record<keyof typeof nl, string> = {
  'app.name': 'TrendKnip',

  'nav.label': 'Main menu',
  'nav.discover': 'Discover',
  'nav.create': 'Create',
  'nav.projects': 'Projects',
  'nav.settings': 'Settings',
  'nav.version': 'Version',

  'close.title': 'TrendKnip is still working',
  'close.intro': 'If you close the app now:',
  'close.work.import':
    'Adding videos stops. You have to add what is not copied yet again later. Your own files stay.',
  'close.work.create':
    'Making videos stops. It goes on where it was when you open the app again.',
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
  'updates.install': 'Install update',
  'updates.installing':
    'The update is being installed. TrendKnip closes and opens again by itself.',
  'updates.busy': 'TrendKnip is still busy with:',
  'updates.region': 'Update of TrendKnip',
  'updates.button.download': 'Download update {version}',
  'updates.button.downloading': 'Downloading {percent}%',
  'updates.button.download_failed': 'Download failed',
  'updates.button.install': 'Install update {version}',
  'updates.button.waiting': 'Waiting to install',
  'updates.button.installing': 'Installing…',
  'updates.button.install_failed': 'Installing failed',
  'updates.title': 'Update TrendKnip',
  'updates.versions': 'You have {current}. New: {next}.',
  'updates.whatIsNew': 'What is new',
  'updates.size': '{received} of {total}',
  'updates.downloading.help': 'You can close this and go on working. The download goes on.',
  'updates.cancel': 'Cancel download',
  'updates.close': 'Close',
  'updates.later': 'Later',
  'updates.retry': 'Try again',
  'updates.ready': 'Version {version} is ready to install.',
  'updates.ready.help': 'TrendKnip closes, installs the update, and opens again by itself.',
  'updates.busy.help': 'TrendKnip can install the update by itself as soon as this is finished.',
  'updates.wait': 'Install when finished',
  'updates.waiting': 'TrendKnip installs the update as soon as this is finished:',
  'updates.waiting.help': 'TrendKnip then closes and opens again by itself.',
  'updates.doNotWait': 'Do not install by itself',
  'updates.unknownWork':
    'We could not tell whether TrendKnip is still busy, so nothing was installed. Try again in a moment.',
  'updates.work.import': 'Adding videos',
  'updates.work.create': 'Making videos',
  'updates.work.analysis': 'Finding highlights in your videos',
  'updates.work.export': 'Exporting clips',
  'updates.work.voice': 'Writing down what you said',
  'updates.work.post': 'Sending a post',
  'updates.work.model_download': 'Downloading a speech model',
  'updates.work.ytdlp_update': 'Updating yt-dlp',
  'updates.work.other': 'Another task',
  'updates.look': 'Look for updates',
  'updates.newest': 'You have the newest version ({version}).',
  'updates.available.help': 'Use the button in the top right corner.',
  'updates.updated': 'TrendKnip has been updated to {version}',
  'updates.updated.text': 'Your projects and settings are still there.',
  'updates.updated.close': 'Continue',
  'updates.error.offline': 'No connection with the internet. Check your connection and try again.',
  'updates.error.disk_full':
    'Your computer has too little space. Free up some space and try again. Your current version keeps working.',
  'updates.error.nothing_to_install': 'This update has been replaced by another one. Try again.',
  'updates.error.not_configured': 'Updates are not set up in this version.',
  'updates.error.check_failed':
    'Checking does not work right now. See whether your internet connection works and try again later.',
  'updates.error.download_failed': 'The download did not work. Try again.',
  'updates.error.bad_signature':
    'The update was damaged or could not be trusted, so it was not installed. Your current version keeps working.',
  'updates.error.install_failed': 'Installation failed. Your current version keeps working.',
  'updates.error.unknown': 'Something went wrong with the update. Try again later.',
}

export default shell
