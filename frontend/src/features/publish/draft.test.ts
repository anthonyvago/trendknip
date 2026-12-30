import { expect, it } from 'vitest'

import type { Rights, Source } from '../../api/projects'
import type { ApprovedClip, Channel, Suggestion } from '../../api/publish'
import { makeClip } from '../editor/testData'
import { audienceKey, buildPosts, EMPTY_DRAFT, platformName, settingsOf, textKey, toItems } from './draft'
import { postizCalendar } from './postiz'
import { localProblems, mergeProblems } from './problems'

const clip = (id: string, basis: Rights['basis'], credit = ''): ApprovedClip => ({
  ...makeClip(id, { title: `Clip ${id}` }),
  thumbnail_url: null,
  source: { rights: { basis, note: '', attribution: credit, confirmed_at: '' } } as Source,
})
const channel = (id: string, provider: string, more: Partial<Channel> = {}): Channel => ({
  id,
  name: id,
  provider,
  picture: null,
  disabled: false,
  refresh_needed: false,
  supported: true,
  text_limit: 60,
  title_limit: null,
  ...more,
})
const youtube = channel('yt', 'youtube', { title_limit: 10 })
const tiktok = channel('tt', 'tiktok')
const suggestion: Suggestion = {
  title: 'Titel',
  content: 'Voorstel.\n\nBron: Maker',
  hashtags: ['a', 'b', 'c', 'd'],
  attribution: 'Bron: Maker',
}

it('shares one text, except on a channel with its own', () => {
  const draft = {
    ...EMPTY_DRAFT,
    own: { [textKey('1', 'tt')]: { title: '', content: 'Eigen', hashtags: '' } },
  }
  const posts = buildPosts(draft, [clip('1', 'own')], [youtube, tiktok], {
    '1': { ...suggestion, content: 'Voorstel.', attribution: '' },
  })
  expect(posts.map(({ content }) => content)).toEqual(['Voorstel.\n\n#a #b #c', 'Eigen'])
  const items = toItems(draft, posts)
  expect(items[0]).toMatchObject({ title: 'Titel', settings: { type: 'private' } })
  expect(items[1]).not.toHaveProperty('title')
})

it('always ends with the credit as it is now, once', () => {
  const contentOf = (credit: string, draft: Partial<typeof EMPTY_DRAFT> = {}) =>
    buildPosts(
      { ...EMPTY_DRAFT, ...draft },
      [clip('1', 'permission', credit)],
      [tiktok],
      { '1': suggestion },
    )[0]!.content
  expect(contentOf('Bron: Maker')).toBe('Voorstel.\n\nBron: Maker\n\n#a #b #c')
  // Changed after the suggestion was made.
  expect(contentOf('Van: Maker')).toBe('Voorstel.\n\nVan: Maker\n\n#a #b #c')
  const written = { '1': { title: '', content: 'Zelf.', hashtags: '' } }
  expect(contentOf('Bron: Maker', { shared: written })).toBe('Zelf.\n\nBron: Maker')
  expect(contentOf('', { shared: written })).toBe('Zelf.')
})

it('starts with nobody else able to see or change anything', () => {
  expect(audienceKey('youtube', settingsOf(EMPTY_DRAFT, youtube))).toBe(
    'publish.youtube.type.private',
  )
  const settings = settingsOf(EMPTY_DRAFT, tiktok)
  expect(audienceKey('tiktok', settings)).toBe('publish.tiktok.privacy.SELF_ONLY')
  expect(settings).toMatchObject({ comment: false, duet: false, stitch: false })
  expect(EMPTY_DRAFT.mode).toBe('draft')
})

it('counts like the platforms: an emoji is two in a text and one in a title', () => {
  const problemsFor = (title: string, content: string) => {
    const draft = { ...EMPTY_DRAFT, shared: { '1': { title, content, hashtags: '' } } }
    const posts = buildPosts(draft, [clip('1', 'own')], [youtube], {})
    return localProblems(draft, posts, new Date()).map(({ code, limit }) => [code, limit])
  }
  expect(problemsFor('👍'.repeat(10), '👍'.repeat(30))).toEqual([])
  expect(problemsFor('👍'.repeat(11), '👍'.repeat(31))).toEqual([
    ['text_too_long', 60],
    ['title_too_long', 10],
  ])
})

it('mentions every problem once', () => {
  const tooLong = { clipId: '1', channelId: 'yt', field: 'content', code: 'text_too_long', limit: 9 }
  const notExported = { clipId: '1', field: 'clip_id', code: 'not_exported' }
  const merged = mergeProblems(
    [tooLong, { field: 'scheduled_at', code: 'date_skipped' }],
    [
      tooLong,
      { field: 'scheduled_at', code: 'date_required' },
      { ...notExported, channelId: 'yt' },
      { ...notExported, channelId: 'tt' },
      { ...notExported, clipId: '2', channelId: 'tt' },
    ],
  )
  expect(merged.map(({ clipId, code }) => [clipId, code])).toEqual([
    ['1', 'text_too_long'],
    [undefined, 'date_skipped'],
    ['1', 'not_exported'],
    ['2', 'not_exported'],
  ])
})

it('writes every type of channel as a name', () => {
  expect(['youtube', 'threads', 'google-business', 'wordpress'].map(platformName)).toEqual([
    'YouTube',
    'Threads',
    'Google Business',
    'WordPress',
  ])
})

it('opens the calendar of the Postiz that is used', () => {
  expect(postizCalendar({ postiz_mode: 'cloud', postiz_url: 'https://own.example' })).toBe(
    'https://platform.postiz.com/launches',
  )
  expect(
    postizCalendar({ postiz_mode: 'self_hosted', postiz_url: 'https://own.example:5000/api' }),
  ).toBe('https://own.example:5000/launches')
  expect(postizCalendar({ postiz_mode: 'self_hosted', postiz_url: '' })).toBeNull()
})
