import type nl from '../nl/voices'

const voices: Record<keyof typeof nl, string> = {
  'voices': 'Voices',
  'voices.choose': 'Choose a voice',
  'voices.count': 'Voices to choose from',
  'voices.section': 'Story voice',
  'voices.system': 'a voice of your computer',
  'voices.own': 'Your own voice',
  'voices.now': 'You hear now: {name}',
  'voices.now.own': 'You hear now: your own voice',
  'voices.change': 'Other voice',
  'voices.change_name': 'Other voice for {name}',
  'voices.use': 'Use this voice',
  'voices.undo': 'Swap with the previous voice',
  'voices.all': 'For all {count} videos of this prompt',
  'voices.working': 'Speaking the new voice. You can go on meanwhile.',
  'voices.search': 'Find a voice',
  'voices.gender': 'Male or female',
  'voices.gender.f': 'female',
  'voices.gender.m': 'male',
  'voices.style': 'Style',
  'voices.source': 'Source',
  'voices.source.system': 'Windows or macOS',
  'voices.source.elevenlabs': 'ElevenLabs',
  'voices.source.gemini': 'Google',
  'voices.free': 'free',
  'voices.paid': 'paid',
  'voices.paid.help': 'The app asks first whether the costs are all right.',
  'voices.listen_cost': 'Hear {name}, costs about {cost}',
  'voices.own_sentence': 'My first sentence',
  'voices.own_sentence_name': 'Let {name} say my first sentence',
  'voices.stop': 'Stop',
  'voices.favourite': '{name} is a favourite',
  'voices.nothing': 'No voice found. Search for something else, or remove a filter.',
  'voices.shown': '{count} of {total} voices',
  'voices.none':
    'There are no voices for this language yet. For voices that sound human, connect ElevenLabs or Google, or record it yourself.',
  'voices.only_system':
    'These are the voices of your computer. For voices that sound human, connect ElevenLabs or Google.',
  'voices.more': 'Connect more voices',
  'voices.connected': 'connected',
  'voices.open': 'Open {name}',
  'voices.key': '{name} key',
  'voices.step3': 'Copy the key and paste it below. Do not share it with anyone.',
  'voices.elevenlabs.short': 'many voices, very natural',
  'voices.elevenlabs.step1': 'Make an account at ElevenLabs and sign in.',
  'voices.elevenlabs.step2':
    'Open the page “API Keys” and create a key. If you can choose permissions, allow Text to Speech, Voice Generation, and reading and writing Voices.',
  'voices.elevenlabs.cost':
    'A video of 35 seconds costs about 2 to 4 dollar cents. You get a small free amount every month. A licence for videos that earn money comes with the Starter plan, at 6 dollars a month. Prices of 31 December 2026.',
  'voices.elevenlabs.free_plan':
    'You have the free plan of ElevenLabs. It is not for videos that earn money.',
  'voices.gemini.short': '30 voices, free to try',
  'voices.gemini.step1': 'Sign in at Google AI Studio with your Google account.',
  'voices.gemini.step2': 'Click “Create API key” and choose or make a project.',
  'voices.gemini.cost':
    'Google has a free part, with a limit. Google then uses your text to improve its products. If you pay, a video of 35 seconds costs about 2 dollar cents. Prices of 31 December 2026.',
  'voices.describe':
    'Describe the voice you want',
  'voices.describe.label':
    'What does the voice sound like?',
  'voices.describe.help':
    'For example: a cheerful young British woman, a bit cheeky, talks fast.',
  'voices.describe.needs_key':
    'To make this voice, the app needs a key of ElevenLabs or Google. Both take a few minutes.',
  'voices.describe.make':
    'Make {count} to choose from, about {cost}',
  'voices.describe.again':
    'Make {count} others, about {cost}',
  'voices.describe.goes':
    'Your description and a few sentences of the story go to {name}.',
  'voices.describe.goes.own_text':
    'Your description goes to {name}. You hear a text of theirs.',
  'voices.describe.no_price':
    '{name} names no price for this, so it is a guess.',
  'voices.describe.full':
    'All {total} places for your own voices at ElevenLabs are taken. Delete one below or at ElevenLabs, or take a larger plan there.',
  'voices.describe.previews':
    'New voices',
  'voices.describe.number':
    'Voice {number}',
  'voices.describe.name':
    'A name for this voice',
  'voices.describe.my_voice':
    'My voice',
  'voices.made':
    'Voices you made ({count})',
  'voices.made.one':
    'made by you',
  'voices.made.name':
    'Name of {name}',
  'voices.made.delete':
    'Delete',
  'voices.made.delete_name':
    'Delete {name}',
  'voices.made.delete_sure':
    'The voice also goes at the service, and cannot come back. Videos that are finished stay as they are.',
  'voices.cost': 'The voice costs about {amount}.',
  'voices.cost.item': '{count} characters of your story go to {name}: {amount}',
  'voices.cost.no': 'No, without this voice',
  'voices.age.young': 'young',
  'voices.age.middle': 'adult',
  'voices.age.old': 'older',
  'voices.style.warm': 'warm',
  'voices.style.calm': 'calm',
  'voices.style.lively': 'lively',
  'voices.style.friendly': 'friendly',
  'voices.style.deep': 'deep',
  'voices.style.clear': 'clear',
  'voices.style.serious': 'serious',
  'voices.style.excited': 'excited',
  'voices.style.soft': 'soft',
  'voices.style.confident': 'confident',
  'voices.style.casual': 'casual',
  'voices.style.mysterious': 'mysterious',
  'voices.style.energetic': 'energetic',
  'voices.style.firm': 'firm',
  'voices.style.upbeat': 'upbeat',
  'voices.accent.american': 'American',
  'voices.accent.british': 'British',
  'voices.accent.australian': 'Australian',
  'voices.accent.irish': 'Irish',
  'voices.accent.dutch': 'Dutch',
  'voices.accent.flemish': 'Flemish',
}

export default voices
