import type nl from '../nl/branding'

const branding: Record<keyof typeof nl, string> = {
  'branding.editor': 'Logo and title',
  'branding.editor.add': 'Add a logo',
  'branding.editor.change': 'Change the logo',
  'branding.editor.logo': 'Logo in this clip',
  'branding.title.show': 'Title in the picture',
  'branding.title.never': 'No title',
  'branding.title.start': 'First 4 seconds',
  'branding.title.always': 'Whole clip',
  'branding.title.text': 'Text of the title in the picture',
  'branding.file': 'Your logo',
  'branding.file.intro':
    'Choose a PNG, preferably with a transparent background. The app makes its own copy. Your logo only leaves your computer as part of a clip.',
  'branding.file.type': 'PNG picture',
  'branding.file.current': 'Your current logo',
  'branding.file.choose': 'Choose a logo',
  'branding.file.replace': 'Choose another logo',
  'branding.file.remove': 'Remove the logo',
  'branding.look': 'Place and size',
  'branding.shape': 'Example in',
  'branding.size': 'Size of the logo',
  'branding.margin': 'Distance to the edge',
  'branding.opacity': 'Opacity',
  'branding.corner': 'Corner',
  'branding.corner.top-left': 'Top left',
  'branding.corner.top-right': 'Top right',
  'branding.corner.bottom-left': 'Bottom left',
  'branding.corner.bottom-right': 'Bottom right',
  'branding.preview': 'Example of your logo in a clip',
  'branding.preview.covered':
    'TikTok, Reels, and Shorts put their buttons in the hatched edges. Your logo stays out of them, and away from the captions.',
  'branding.preview.free': 'Your logo never covers the captions.',
  'branding.sample': 'This is your logo in place',
  'branding.default': 'New and existing clips',
  'branding.default.label': 'Logo in every clip',
  'branding.default.help':
    'You can turn the logo on or off for each clip. Clips you already exported only get it when you export them again.',
  'branding.summary.none': 'None',
  'branding.summary.logo': 'Logo',
  'branding.summary.title': 'Title',
  'branding.summary.both': 'Both on',
}

export default branding
