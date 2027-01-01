import type nl from '../nl/onboarding'

const onboarding: Record<keyof typeof nl, string> = {
  'onboarding.steps': 'Steps',
  'onboarding.next': 'Next',
  'onboarding.back': 'Back',
  'onboarding.skip': 'Skip for now',
  'onboarding.accept': 'Agree and continue',
  'onboarding.add_video': 'Add your first video',
  'onboarding.finish': 'Go to the app',
  'onboarding.language.step': 'Language',
  'onboarding.language.title': 'Welcome to TrendKnip',
  'onboarding.language.intro':
    'TrendKnip makes short, vertical clips from long videos. First choose your language. You can change everything you choose here later in Settings.',
  'onboarding.terms.step': 'Privacy and terms',
  'onboarding.terms.title': 'How the app handles your data',
  'onboarding.terms.intro':
    'Please read this and tick the box at the bottom. You cannot use the app without agreeing.',
  'onboarding.terms.agree': 'I have read this and agree, including to the YouTube terms.',
  'onboarding.terms.accepted': 'You agreed on {date}.',
  'onboarding.youtube.step': 'YouTube key',
  'onboarding.youtube.title': 'Your own videos and ideas from YouTube',
  'onboarding.youtube.intro':
    'To show your channel and ideas from others, the app needs a YouTube key. You make it for free at Google, the owner of YouTube, in about ten minutes. If you only work with files or links, skip this.',
  'onboarding.channel.step': 'Your channel',
  'onboarding.channel.title': 'Tell something about your channel',
  'onboarding.channel.intro':
    'Your own videos are the best start for clips. You can skip everything on this page.',
  'onboarding.channel.videos': 'Your long videos',
  'onboarding.channel.added': 'Added: {name}. You find your videos in Discover.',
  'onboarding.channel.no_key':
    'Without a YouTube key you choose a file on your computer or paste a link later. That works just as well.',
  'onboarding.ai.step': 'Choosing highlights',
  'onboarding.ai.title': 'Who picks the best moments?',
  'onboarding.ai.intro':
    'Without AI you can start right away. An AI understands better what a video is about.',
  'onboarding.speech.step': 'Speech model',
  'onboarding.speech.title': 'Download the speech model',
  'onboarding.speech.intro':
    'With this, the app turns speech into text on your own computer. If you skip this, the app downloads the model during your first analysis.',
  'onboarding.done.step': 'Done',
  'onboarding.done.title': 'You are ready to start',
  'onboarding.done.intro':
    'This is what you set up. You can find anything still missing in Settings.',
  'onboarding.done.channel_ok': 'Filled in',
  'onboarding.done.youtube_ok': 'Set',
  'onboarding.done.youtube_testing': 'Being tested…',
  'onboarding.done.youtube_refused':
    'Does not work yet. YouTube does not accept your key. The step YouTube key shows why.',
  'onboarding.done.youtube_untested': 'Saved, but not tested yet.',
  'onboarding.done.youtube_none': 'Skipped',
  'onboarding.done.no_ai':
    'Not complete yet. Ollama does not answer, or no model is chosen.',
  'onboarding.done.speech_installed': 'On your computer',
  'onboarding.done.speech_downloading': 'Downloading',
  'onboarding.done.speech_missing': 'Will be downloaded during your first analysis',
}

export default onboarding
