import type nl from '../nl/onboarding'

const onboarding: Record<keyof typeof nl, string> = {
  'onboarding.steps': 'Steps',
  'onboarding.next': 'Next',
  'onboarding.back': 'Back',
  'onboarding.skip': 'Skip for now',
  'onboarding.accept': 'Agree and continue',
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
  'onboarding.youtube.title': 'See what is popular on YouTube',
  'onboarding.youtube.intro':
    'For that, the app needs a YouTube key. You make it for free at Google, the owner of YouTube, in about ten minutes. If you only work with your own files, skip this.',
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
  'onboarding.done.youtube_ok': 'Set',
  'onboarding.done.youtube_testing': 'Being tested…',
  'onboarding.done.youtube_refused':
    'Does not work yet. YouTube does not accept your key. The step YouTube key shows why.',
  'onboarding.done.youtube_untested': 'Saved, but not tested yet.',
  'onboarding.done.youtube_none': 'Skipped',
  'onboarding.done.no_ai': 'Not complete yet. A key, model, or connection is missing.',
  'onboarding.done.speech_installed': 'On your computer',
  'onboarding.done.speech_downloading': 'Downloading',
  'onboarding.done.speech_missing': 'Will be downloaded during your first analysis',
}

export default onboarding
