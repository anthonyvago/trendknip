import type nl from '../nl/create'

const create: Record<keyof typeof nl, string> = {
  'create.nav': 'Create',
  'create.title': 'Create a video',
  'create.intro':
    'First choose a style, then describe your video. Your own graphics card makes the footage.',

  'create.connect.title': 'First connect the computer with your graphics card',
  'create.connect.text':
    'The footage is made by ComfyUI, a free program on that computer. You can already look at the styles here.',
  'create.connect.open': 'Connect ComfyUI',

  'create.style': 'Choose a style',
  'create.style.drawn':
    'The examples of the fixed styles are drawings and photos that show the idea. Your model gives them its own look, so the result can differ.',
  'create.style.animation': '2D animation',
  'create.style.animation.text': 'Drawn characters with clean lines and cheerful colours.',
  'create.style.blocks': 'Block world',
  'create.style.blocks.text': 'Square characters in a world of blocks, like in games.',
  'create.style.nineties': '90s',
  'create.style.nineties.text': 'Lifelike home video on tape, with grain and warm colours.',
  'create.style.modern': 'Modern',
  'create.style.modern.text': 'Lifelike and sharp, with natural light.',
  'create.style.example': 'Example {number} of {name}',
  'create.style.own.make': 'Examples with my model',
  'create.style.own.again': 'New examples',
  'create.style.own.back': 'Put the first examples back',
  'create.style.label': '{action}: {name}',
  'create.style.edit': 'Change',
  'create.style.delete': 'Delete',
  'create.style.pending': 'The examples will appear here.',
  'create.style.none': 'No examples yet.',
  'create.style.failed':
    'The AI gave no usable answer. This style therefore uses your own words.',
  'create.style.again': 'Try again',
  'create.style.cancel': 'Cancel',

  'create.new': 'Your own style',
  'create.new.text':
    'Think of a style in a few words. You get three examples, made by your own model.',
  'create.new.open': 'Create a style with AI',
  'create.new.title': 'Create your own style',
  'create.new.idea': 'What should it look like?',
  'create.new.idea.example': 'For example: a picture book in watercolour, or clay figures',
  'create.new.ai': 'Let {name} work out my idea',
  'create.new.ai.help': 'Only what you type above goes to {name}.',
  'create.new.ai.none':
    'Without AI the app uses your own words. English works best for that. Choose an AI in the settings, such as Ollama, to have your idea worked out.',
  'create.new.ai.notice':
    'You chose an AI, but have not confirmed yet that your texts may go there. Choose it again in the settings. Until then the app uses your own words.',
  'create.new.ai.settings': 'Choose an AI',
  'create.new.confirm': 'Create style',

  'create.edit.title': 'Change style',
  'create.edit.name': 'Name',
  'create.edit.look': 'What the model gets to read',
  'create.edit.look.help':
    'Only describe how it looks, preferably in English. Make new examples afterwards to see the difference.',
  'create.edit.save': 'Save',
  'create.delete.title': 'Delete this style?',
  'create.delete.text': 'The style and its examples disappear. Your videos stay.',

  'create.video': 'Describe your video',
  'create.video.first': 'First choose a style above.',
  'create.video.style': 'Style: {name}',
  'create.video.prompt': 'What is there to see?',
  'create.video.prompt.help':
    'Say who or what is in the picture, what happens, and where. English usually works best. Do not show real, recognisable people without their consent.',
  'create.video.prompt.example':
    'For example: A baker takes a loaf out of the oven and smiles, early morning',
  'create.video.ratio': 'Shape',
  'create.video.seconds': 'Length',
  'create.video.seconds.value': '{count} seconds',
  'create.video.quality': 'Quality',
  'create.video.quality.draft': 'Draft',
  'create.video.quality.full': 'Full',
  'create.video.quality.draft.help': 'Smaller and faster, to try out your description.',
  'create.video.quality.full.help':
    'Larger and sharper. This takes longer and needs more memory of the graphics card.',
  'create.video.silent':
    'The video has no sound. You add your own voice and text afterwards, while editing.',
  'create.video.server': 'Your description goes to {server}, and nowhere else.',
  'create.video.start': 'Create video',

  'create.list': 'Created videos',
  'create.list.empty': 'The videos you have made will appear here.',
  'create.list.closing':
    'You can simply close the app. The other computer goes on, and the app fetches the video when you open it again.',
  'create.open': 'Edit',
  'create.open.label': 'Edit {title}',
  'create.cancel': 'Cancel',
  'create.cancel.label': 'Stop making {title}',
  'create.retry': 'Try again',
  'create.retry.label': 'Try {title} again',
  'create.remove': 'Remove',
  'create.remove.label': 'Remove {title}',
  'create.reuse': 'Use this description again',
  'create.reuse.label': 'Use the description of {title} again',

  'create.stage.queued': 'Waiting for its turn',
  'create.stage.thinking': 'The AI is working out your idea',
  'create.stage.sending': 'Sending to ComfyUI',
  'create.stage.waiting': 'ComfyUI is still busy with something else',
  'create.stage.working': 'The graphics card is working',
  'create.stage.working.time': 'The graphics card is working, for {time} now',
  'create.stage.silent': 'The other computer does not answer. The app keeps trying.',
  'create.stage.fetching': 'Fetching the video',
  'create.stage.fetching.pictures': 'Fetching the examples',
  'create.cancelled': 'Cancelled',
  'create.ready': 'Ready',
  'create.finished': 'The video {title} is ready.',
  'create.finished.failed': 'Making {title} has stopped.',

  'create.made': 'Made with AI',
  'create.publish.title': 'This video was made with AI',
  'create.publish.text':
    'If it looks real, YouTube asks you to say so when you post it. Other platforms often have a similar rule. Postiz does not do this by itself.',
  'create.delete.copy':
    'There is no original of this video anywhere else, except perhaps still in ComfyUI. Clips you exported stay where they are.',

  'create.settings.intro':
    'TrendKnip has videos made by ComfyUI, on a computer with a good graphics card in your own network.',
  'create.settings.address': 'Address of ComfyUI',
  'create.settings.address.help':
    'For example 192.168.1.20. The app adds http:// and port 8188 by itself. Only addresses in your own network work.',
  'create.settings.test': 'Test the connection',
  'create.settings.ok': 'It works. ComfyUI {version} uses {device}.',
  'create.settings.missing':
    'The connection works, but ComfyUI still misses these files. Download them there and test again:',
  'create.settings.how': 'How to set up ComfyUI',
  'create.settings.how.1': 'Install ComfyUI on the computer with the graphics card.',
  'create.settings.how.2':
    'Open the template Wan 2.2 5B there, download the files it asks for, and make one video as a trial.',
  'create.settings.how.3':
    'Then start ComfyUI with --listen added. Otherwise only that computer itself can reach it.',
  'create.settings.how.4': 'Fill in the address of that computer above.',
  'create.settings.download': 'Download ComfyUI',
  'create.settings.models': 'About the model',
  'create.settings.safety':
    'ComfyUI asks for no password. Everybody in your network can then use it. Let only the computer with TrendKnip through the firewall, and never open the port to the internet.',
}

export default create
