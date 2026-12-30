import type nl from '../nl/projects'

const projects: Record<keyof typeof nl, string> = {
  'projects.intro': 'Add a video and have its best moments cut out.',
  'projects.add': 'Add video',
  'projects.files': 'Video and audio',
  'projects.adding': 'Adding {name}…',
  'projects.drop': 'Drop to add',
  'projects.reload': 'Load again',
  'projects.back': 'Go to projects',
  'projects.empty.title': 'Start with a video',
  'projects.empty.text':
    'Choose a video or audio file from your computer, or drag it onto this window. The app then finds the highlights.',

  'projects.new': 'Ready to find highlights',
  'projects.queued': 'Waiting',
  'projects.starting': 'Starting',
  'projects.cancelled': 'Cancelled',
  'projects.clips': '{count} clips',
  'projects.clips.one': '{count} clip',
  'projects.cancel': 'Cancel',
  'projects.cancel.label': 'Cancel searching {title}',
  'projects.delete': 'Delete',
  'projects.delete.label': 'Delete {title}',

  'projects.delete.title': 'Delete this video?',
  'projects.delete.text':
    'The copy of the video, the transcript, and {count} clips will be removed from TrendKnip. You cannot undo this.',
  'projects.delete.text.one':
    'The copy of the video, the transcript, and {count} clip will be removed from TrendKnip. You cannot undo this.',
  'projects.delete.exports': 'Your own file and clips you already exported stay where they are.',
  'projects.delete.keep': 'Keep',
  'projects.delete.confirm': 'Delete video',

  'projects.start': 'Find highlights',
  'projects.method.quick': 'Without AI',
  'projects.method.quick.help':
    'The app picks moments by sentence length, pace, questions, and pauses. It is quick and everything stays on your computer.',
  'projects.method.ai': 'With {name}',
  'projects.method.ai.help': 'The AI model reads the transcript and picks the strongest moments.',
  'projects.method.change': 'Choose another method',
  'projects.subtitles': 'Subtitle file (.srt)',
  'projects.subtitles.help':
    'Already have one? The app then skips transcribing. The timing of each word is less precise.',
  'projects.subtitles.added': 'Added. No need to transcribe.',
  'projects.subtitles.choose': 'Choose file',

  'projects.stages': 'Steps',
  'projects.stage.download': 'Downloading',
  'projects.stage.prepare': 'Preparing',
  'projects.stage.transcribe': 'Transcribing',
  'projects.stage.highlights': 'Finding highlights',
  'projects.stage.reframe': 'Framing',
  'projects.stage.captions': 'Captions',
  'projects.stage.ready': 'Ready',
  'projects.stage.done': 'finished',
  'projects.stage.model': 'The speech model is downloaded first. This happens only once.',
  'projects.queued.help': 'Another video is still running. This one starts when that is done.',
  'projects.running.help':
    'You can do something else in the meantime. The clips appear here when they are ready.',
  'projects.cancelled.help':
    'You cancelled the search. What was finished is kept. You can continue where it stopped.',
  'projects.failed.help': 'The search stopped. What was finished is kept.',
  'projects.retry': 'Try again',
  'projects.resume': 'Continue',
  'projects.settings': 'Go to settings',
  'projects.other': 'Choose another video',
  'projects.file_removed': 'Video file cleaned up',
  'projects.credit': 'Credit',
  'projects.credit.none': 'Not filled in yet.',
  'projects.credit.add': 'Fill in',
  'projects.credit.change': 'Change',
  'projects.credit.label': 'Name or link of the maker',
  'projects.credit.help': 'This goes with the text of your post.',
  'projects.credit.example': 'For example: Video by Green Nearby',
  'projects.credit.save': 'Save',
  'projects.credit.cancel': 'Cancel',
  'projects.credit.permission': 'Permission: {note}',
}

export default projects
