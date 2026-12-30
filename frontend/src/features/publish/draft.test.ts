import { expect, it } from 'vitest'

import type { ApprovedClip, Channel, Suggestion } from '../../api/publish'
import { audienceKey, buildPosts, EMPTY_DRAFT, settingsOf, textKey, toItems } from './draft'
import { localProblems, mergeProblems } from './problems'

const clip = (id: string, basis: 'own' | 'creative_commons'): ApprovedClip => ({
  id,
  job_id: 'job',
  start_s: 0,
  end_s: 30,
  duration_s: 30,
  title: `Clip ${id}`,
  status: 'kept',
  exports: [],
  source_title: 'Video',
  thumbnail_url: null,
  rights: { basis, attribution: '' },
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

it('keeps the agreed attribution, once, whatever the user writes', () => {
  const contentOf = (draft: Partial<typeof EMPTY_DRAFT>, from: Suggestion | undefined) =>
    buildPosts({ ...EMPTY_DRAFT, ...draft }, [clip('1', 'creative_commons')], [tiktok], {
      '1': from,
    })[0]!.content
  expect(contentOf({}, suggestion)).toBe('Voorstel.\n\nBron: Maker\n\n#a #b #c')
  expect(contentOf({ attribution: { '1': 'Iets anders' } }, suggestion)).toContain('Bron: Maker')
  const written = { '1': { title: '', content: 'Zelf.', hashtags: '' } }
  expect(contentOf({ shared: written }, suggestion)).toBe('Zelf.\n\nBron: Maker')
  // Nothing agreed: what the user adds is used.
  expect(contentOf({ shared: written, attribution: { '1': 'Met dank' } }, undefined)).toBe(
    'Zelf.\n\nMet dank',
  )
})

it('starts with nobody else able to see or change anything', () => {
  expect(audienceKey(youtube, settingsOf(EMPTY_DRAFT, youtube))).toBe(
    'publish.youtube.type.private',
  )
  const settings = settingsOf(EMPTY_DRAFT, tiktok)
  expect(audienceKey(tiktok, settings)).toBe('publish.tiktok.privacy.SELF_ONLY')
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
