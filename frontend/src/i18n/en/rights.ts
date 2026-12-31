import type nl from '../nl/rights'

const rights: Record<keyof typeof nl, string> = {
  'rights.title': 'Make clips from this video',
  'rights.question': 'Why may you use this video?',
  'rights.own': 'It is my own video',
  'rights.own.help': 'You made it yourself.',
  'rights.own.channel': 'This video is on your channel {channel}.',
  'rights.contribution': 'What do you add yourself?',
  'rights.contribution.voice': 'My own voice',
  'rights.contribution.voice.short': 'your own voice',
  'rights.contribution.intro': 'My own introduction',
  'rights.contribution.intro.short': 'your own introduction',
  'rights.contribution.own_material': 'My own footage, or my opinion in the text',
  'rights.contribution.own_material.short': 'your own footage or your opinion in the text',
  'rights.contribution.none': 'Nothing yet',
  'rights.contribution.reminder': 'Video of someone else. What you wanted to add: {adds}.',
  'rights.contribution.reminder.none':
    'Video of someone else. You add nothing yourself yet. The app asks about it when you post.',
  'rights.permission': 'I have permission',
  'rights.permission.help': 'From the maker. Write down what shows this.',
  'rights.creative_commons': 'The video is Creative Commons',
  'rights.creative_commons.help': 'You may reuse it if you name the source.',
  'rights.creative_commons.unavailable':
    'According to {site}, this video does not have that licence.',
  'rights.none': 'No right, or I do not know',
  'rights.none.help': 'You cannot make clips in that case.',
  'rights.note': 'What shows the permission?',
  'rights.note.example': 'For example: email of 12 December',
  'rights.note.help': 'Needed to continue. This does not appear in your post.',
  'rights.attribution': 'This credit will go with your clips:',
  'rights.attribution.change': 'You can change this later in your project.',
  'rights.share_alike':
    'If you share the clip, you have to do so under the same licence: CC BY-SA.',
  'rights.attribution.limits':
    'The licence covers reuse of the video, not downloading it from {site}.',
  'rights.blocked':
    'Without a right or permission the app does not look for highlights. Ask the maker for permission, or filter Discover on “Only Creative Commons”.',
  'rights.people': 'Can people be recognised in the video? You may need their consent too.',
  'rights.start': 'Find highlights',
  'rights.starting': 'One moment…',
  'rights.method.quick': 'Choosing highlights without AI',
  'rights.method.local': 'Everything stays on this computer.',
  'rights.method.network':
    'The text of the video goes to {service} and stays within your own network.',
  'rights.method.sends': 'The text of the video goes to {service}. Picture and sound do not.',
  'rights.method.cost':
    'This costs money: {service} charges it to your own account. A longer video costs more.',
  'rights.method.change': 'Choose another way',
  'rights.ai_settings': 'Go to the AI settings',
  'rights.choose_again': 'Choose the right again',
  'rights.live': 'This broadcast has not ended yet. After that you can make clips from it.',
  'rights.project': 'You already have a project of this video.',
  'rights.project.open': 'Open project',

  'rights.estimate':
    'The app first gets the video: {duration}, about {size}. You have {free} free.',
  'rights.import_off':
    'Next, you choose the file of this video yourself. The app gets nothing from YouTube, because the import module is off.',
  'rights.import_settings': 'About the import module',
  'rights.large': 'Get a large video',
  'rights.large.duration': 'This video lasts {duration}.',
  'rights.large.size': 'The file is about {size} or larger.',
  'rights.large.text': 'You have {free} free. Getting and processing it can take long.',
  'rights.large.confirm': 'Get it anyway',
  'rights.large.cancel': 'Cancel',
  'rights.large.view': 'See the size',
  'rights.file':
    'Choose the file of this video on your computer. Your choice and the details of the video are saved.',
  'rights.file.choose': 'Choose file',
  'rights.contribution.to_voice': 'Add your voice',
}

export default rights
