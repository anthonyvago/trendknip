import type nl from '../nl/links'

const links: Record<keyof typeof nl, string> = {
  'links.paste': 'Paste a link',
  'links.title': 'Make clips from a link',
  'links.link': 'Link of the video',
  'links.link.help': 'From YouTube or another website. One video, not a playlist.',
  'links.check': 'Look up video',
  'links.checking': 'Looking up the video…',
  'links.cancel': 'Cancel',
  'links.other': 'Use another link',
  'links.size': 'about {size}',
  'links.length_unknown': 'Length unknown.',
  'links.size_unknown': 'Size unknown. The app asks again if it becomes very large.',
  'links.module_off': 'Getting videos from the internet is still off. Your link is kept.',
  'links.terms_elsewhere':
    'You can also get videos from other websites with it. The terms of that website apply then.',
  'links.terms': 'This video is on {site}. The terms of that website apply to you as well.',
}

export default links
