import type nl from '../nl/generate'

const generate: Record<keyof typeof nl, string> = {
  'generate.tabs': 'Ways to create',
  'generate.tab.prompt': 'From a prompt',
  'generate.tab.card': 'With your graphics card',
  'generate.title': 'Footage from your own graphics card',
  'generate.intro':
    'First choose a style, then describe your video. Your own graphics card makes the footage.',

  'generate.connect.title': 'First connect the computer with your graphics card',
  'generate.connect.text':
    'The footage is made by ComfyUI, a free program on that computer. You can already look at the styles here.',
  'generate.connect.open': 'Connect ComfyUI',

  'generate.style': 'Choose a style',
  'generate.style.drawn':
    'The examples of the fixed styles are drawings and photos that show the idea. Your model gives them its own look, so the result can differ.',
  'generate.style.animation': '2D animation',
  'generate.style.animation.text': 'Drawn characters with clean lines and cheerful colours.',
  'generate.style.blocks': 'Block world',
  'generate.style.blocks.text': 'Square characters in a world of blocks, like in games.',
  'generate.style.nineties': '90s',
  'generate.style.nineties.text': 'Romantic fashion look on grainy film, in warm light.',
  'generate.style.modern': 'Modern',
  'generate.style.modern.text': 'Lifelike and sharp, with natural light.',
  'generate.style.example': 'Example {number} of {name}',
  'generate.style.own.make': 'Examples with my model',
  'generate.style.own.again': 'New examples',
  'generate.style.own.back': 'Put the first examples back',
  'generate.style.label': '{action}: {name}',
  'generate.style.edit': 'Change',
  'generate.style.delete': 'Delete',
  'generate.style.pending': 'The examples will appear here.',
  'generate.style.none': 'No examples yet.',
  'generate.style.failed':
    'The AI gave no usable answer. This style therefore uses your own words.',
  'generate.style.again': 'Try again',
  'generate.style.cancel': 'Cancel',

  'generate.new': 'Your own style',
  'generate.new.text':
    'Think of a style in a few words. You get three examples, made by your own model.',
  'generate.new.open': 'Create a style with AI',
  'generate.new.title': 'Create your own style',
  'generate.new.idea': 'What should it look like?',
  'generate.new.idea.example': 'For example: a picture book in watercolour, or clay figures',
  'generate.new.ai': 'Let {name} work out my idea',
  'generate.new.ai.help': 'Only what you type above goes to {name}.',
  'generate.new.ai.none':
    'Without AI the app uses your own words. English works best for that. Choose an AI in the settings, such as Ollama, to have your idea worked out.',
  'generate.new.ai.notice':
    'You chose an AI, but have not confirmed yet that your texts may go there. Choose it again in the settings. Until then the app uses your own words.',
  'generate.new.ai.settings': 'Choose an AI',
  'generate.new.confirm': 'Create style',

  'generate.edit.title': 'Change style',
  'generate.edit.name': 'Name',
  'generate.edit.look': 'What the model gets to read',
  'generate.edit.look.help':
    'Only describe how it looks, preferably in English. Make new examples afterwards to see the difference.',
  'generate.edit.save': 'Save',
  'generate.delete.title': 'Delete this style?',
  'generate.delete.text': 'The style and its examples disappear. Your videos stay.',

  'generate.video': 'Describe your video',
  'generate.video.first': 'First choose a style above.',
  'generate.video.style': 'Style: {name}',
  'generate.video.prompt': 'What is there to see?',
  'generate.video.prompt.help':
    'Say who or what is in the picture, what happens, and where. English usually works best. Do not show real, recognisable people without their consent.',
  'generate.video.prompt.example':
    'For example: A baker takes a loaf out of the oven and smiles, early morning',
  'generate.video.ratio': 'Shape',
  'generate.video.seconds': 'Length',
  'generate.video.seconds.value': '{count} seconds',
  'generate.video.quality': 'Quality',
  'generate.video.quality.draft': 'Draft',
  'generate.video.quality.full': 'Full',
  'generate.video.quality.draft.help': 'Smaller and faster, to try out your description.',
  'generate.video.quality.full.help':
    'Larger and sharper. This takes longer and needs more memory of the graphics card.',
  'generate.video.silent':
    'The video has no sound. You add your own voice and text afterwards, while editing.',
  'generate.video.server': 'Your description goes to {server}, and nowhere else.',
  'generate.video.start': 'Create video',

  'generate.list': 'Created videos',
  'generate.list.empty': 'The videos you have made will appear here.',
  'generate.list.closing':
    'You can simply close the app. The other computer goes on, and the app fetches the video when you open it again.',
  'generate.open': 'Edit',
  'generate.open.label': 'Edit {title}',
  'generate.cancel': 'Cancel',
  'generate.cancel.label': 'Stop making {title}',
  'generate.retry': 'Try again',
  'generate.retry.label': 'Try {title} again',
  'generate.remove': 'Remove',
  'generate.remove.label': 'Remove {title}',
  'generate.reuse': 'Use this description again',
  'generate.reuse.label': 'Use the description of {title} again',

  'generate.stage.queued': 'Waiting for its turn',
  'generate.stage.thinking': 'The AI is working out your idea',
  'generate.stage.sending': 'Sending to ComfyUI',
  'generate.stage.waiting': 'ComfyUI is still busy with something else',
  'generate.stage.working': 'The graphics card is working',
  'generate.stage.working.time': 'The graphics card is working, for {time} now',
  'generate.stage.silent': 'The other computer does not answer. The app keeps trying.',
  'generate.stage.fetching': 'Fetching the video',
  'generate.stage.fetching.pictures': 'Fetching the examples',
  'generate.cancelled': 'Cancelled',
  'generate.ready': 'Ready',
  'generate.finished': 'The video {title} is ready.',
  'generate.finished.failed': 'Making {title} has stopped.',

  'generate.made': 'Made with AI',
  'generate.publish.title': 'This video was made with AI',
  'generate.publish.text':
    'If it looks real, YouTube asks you to say so when you post it. Other platforms often have a similar rule. Postiz does not do this by itself.',
  'generate.delete.copy':
    'There is no original of this video anywhere else, except perhaps still in ComfyUI. Clips you exported stay where they are.',

  'generate.settings.intro':
    'TrendKnip has videos made by ComfyUI, on a computer with a good graphics card in your own network.',
  'generate.settings.address': 'Address of ComfyUI',
  'generate.settings.address.help':
    'For example 192.168.1.20. The app adds http:// and port 8188 by itself. Only addresses in your own network work.',
  'generate.settings.test': 'Test the connection',
  'generate.settings.ok': 'It works. ComfyUI {version} uses {device}.',
  'generate.settings.missing':
    'The connection works, but ComfyUI still misses these files. Download them there and test again:',
  'generate.settings.how': 'How to set up ComfyUI',
  'generate.settings.how.1': 'Install ComfyUI on the computer with the graphics card.',
  'generate.settings.how.2':
    'Open the template Wan 2.2 5B there, download the files it asks for, and make one video as a trial.',
  'generate.settings.how.3':
    'Then start ComfyUI with --listen added. Otherwise only that computer itself can reach it.',
  'generate.settings.how.4': 'Fill in the address of that computer above.',
  'generate.settings.download': 'Download ComfyUI',
  'generate.settings.models': 'About the model',
  'generate.settings.safety':
    'ComfyUI asks for no password. Everybody in your network can then use it. Let only the computer with TrendKnip through the firewall, and never open the port to the internet.',
}

export default generate
