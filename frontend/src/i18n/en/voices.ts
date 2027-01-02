import type nl from '../nl/voices'

const voices: Record<keyof typeof nl, string> = {
  'voices': 'Voices',
  'voices.choose': 'Choose a voice',
  'voices.section': 'Story voice',
  'voices.system': 'a voice of your computer',
  'voices.own': 'Your own voice',
  'voices.now': 'You hear now: {name}',
  'voices.now.own': 'You hear now: your own voice',
  'voices.change': 'Voice',
  'voices.change_name': 'Choose a voice for {name}',
  'voices.use': 'Use this voice',
  'voices.undo': 'Swap with the previous voice',
  'voices.all': 'For all {count} videos of this prompt',
  'voices.working': 'The new voice goes under your video. You can go on meanwhile.',
  'voices.search': 'Find a voice, such as: warm, man, British',
  'voices.gender.f': 'woman',
  'voices.gender.m': 'man',
  'voices.in_use': 'In your video now',
  'voices.recommended': 'Recommended',
  'voices.ready': 'Ready',
  'voices.sample': 'Example',
  'voices.favourite': '{name} is a favourite',
  'voices.nothing': 'No voice found. Search for something else.',
  'voices.intro': 'Your computer makes these voices itself, so your text stays here.',
  'voices.intro.story':
    'Every voice reads exactly your story. With ‘Ready’ you hear all of it at once. If a voice is not that far yet, you hear a short example.',
  'voices.group.now': 'Fits your video',
  'voices.group.favourites': 'Favourites',
  'voices.group.f': 'Women',
  'voices.group.m': 'Men',
  'voices.group.british': 'British accent',
  'voices.group.australian': 'Australian accent',
  'voices.group.system': 'Voices of Windows or macOS',
  'voices.sets':
    'Voices on your computer',
  'voices.sets.intro':
    'The voices are in three groups. A group that you delete stays away until you download it again. Your videos stay as they are.',
  'voices.download': 'Download all voices ({size})',
  'voices.download.help': 'Not all voices are on your computer yet.',
  'voices.download.go_on': 'Download and go on',
  'voices.terms':
    'The voices of Supertonic come with rules of their maker. By using such a voice you agree to those.',
  'voices.terms.licence': 'The full licence',
  'voices.coming':
    'Coming, {percent}%',
  'voices.queued':
    'Coming',
  'voices.retrying':
    'Waiting for the internet',
  'voices.offline':
    'The voice is not here yet. The app goes on as soon as there is internet.',
  'voices.work':
    'Downloading voices, {percent}',
  'voices.no_space':
    'There is too little space for the other voices. Free up {size}, and they come by themselves.',
  'voices.automatic':
    'Get all voices automatically',
  'voices.automatic.help':
    'The app downloads them quietly in the background, 990 MB together. With this off, the app asks you for each voice.',
  'voices.used':
    'The voices use {size} now.',
  'voices.terms.title':
    'Rules for the voices of Supertonic',
  'voices.terms.go_on':
    'Agree and go on',
  'voices.terms.law': 'Do nothing with them that is against the law.',
  'voices.terms.children': 'Never use them to exploit or harm children.',
  'voices.terms.lies': 'Do not spread things that are not true to harm others.',
  'voices.terms.private': 'Do not share personal details that can be used to harm somebody.',
  'voices.terms.computer':
    'Say that a computer made the voice. The app puts that in the description of your video. Leave that sentence there.',
  'voices.terms.insult': 'Do not insult, slander, or harass anybody.',
  'voices.terms.imitate': 'Do not pretend to be somebody else without their consent.',
  'voices.terms.decide':
    'Do not let them take decisions that harm the rights of somebody or bind somebody to something.',
  'voices.terms.behaviour':
    'Do not put anybody at a disadvantage for how they behave or are, also not when you only suspect it.',
  'voices.terms.weak':
    'Do not take advantage of people who are vulnerable because of their age, health, or situation.',
  'voices.terms.groups': 'Do not discriminate against anybody.',
  'voices.terms.medical': 'Do not give medical advice or explain medical results with them.',
  'voices.terms.justice': 'Do not use them for courts, police, immigration, or asylum.',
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
