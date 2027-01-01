import { describe, expect, it } from 'vitest'

import en from './en'
import nl from './nl'

/** Nothing in the app leads to a bill, so no text speaks of prices, plans, or paying. */
const MONEY =
  /[$€£]|\b(?:dollars?|euros?|cents?|prices?|pricing|costs?|paid|pays?|paying|payments?|subscriptions?|upgrades?|invoices?|bill(?:ing|s)?|credits|plans?|charged?|buy)\b|\b(?:dollarcent|prijs|prijzen|kosten|kost|betaal\w*|betalen|abonnement\w*|facturering|factuur|tegoed|upgraden|kopen)\b|rekening brengen/i

/** Each of these is about something else. */
const HONEST: Record<string, string> = {
  'settings.section.postiz.intro': 'planning a post',
  'error.date_too_far': 'planning a post',
  'settings.youtube.step1.text': 'says that no billing account is needed',
  'voices.gemini.step2': 'says to take a project without billing',
  'gemini.no_billing': 'says how Google cannot charge anything',
  'publish.others.why': 'the income of the channel of the user',
  'publish.tiktok.brand_content': 'what TikTok calls an ad for somebody else',
  'error.video_paid': 'a video of somebody else that is behind a payment',
}

describe.each([
  ['nl', nl],
  ['en', en],
] as const)('%s', (_language, texts) => {
  it('has no text about money', () => {
    const found = Object.entries(texts)
      .filter(([key, text]) => MONEY.test(text) && !(key in HONEST))
      .map(([key, text]) => `${key}: ${text}`)
    expect(found.join('\n')).toBe('')
  })

  it('has no exception that is not needed', () => {
    for (const key of Object.keys(HONEST)) expect(Object.keys(texts)).toContain(key)
  })

  it('names no service that is gone', () => {
    const gone = /elevenlabs|openai|anthropic|claude|postiz cloud/i
    expect(Object.entries(texts).filter(([, text]) => gone.test(text))).toEqual([])
  })
})
