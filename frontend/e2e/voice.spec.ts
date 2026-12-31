import { writeFileSync } from 'node:fs'
import { join } from 'node:path'

import { expect, test, type Page } from '@playwright/test'

import { callApi } from './backend'
import { chooseFile, folder, unfold } from './helpers'

// Chromium then has a microphone that beeps every second, and does not ask about it.
test.use({
  launchOptions: {
    args: [
      '--use-fake-device-for-media-stream',
      '--use-fake-ui-for-media-stream',
      '--autoplay-policy=no-user-gesture-required',
    ],
  },
})

const voice = (page: Page) => page.getByRole('region', { name: 'Je eigen stem' })
const parts = (page: Page) => voice(page).getByRole('list').getByRole('listitem')
const button = (page: Page, name: string | RegExp) => voice(page).getByRole('button', { name, exact: true })
const lane = (page: Page) => page.locator('[data-voice-lane]')
const saved = (page: Page) =>
  expect(page.getByRole('status').filter({ hasText: /^Opgeslagen$/ })).toBeVisible()
const length = async (page: Page) =>
  Number((await page.getByText(/^Lengte /).textContent())!.match(/(\d+):(\d+)/)!.slice(1)
    .reduce((sum, part) => String(Number(sum) * 60 + Number(part)), '0'))

/** A tone as a WAV file, in the name of a recording that somebody made elsewhere. */
function soundFile(name: string, seconds: number, volume = 0.3) {
  const rate = 16_000
  const samples = Int16Array.from({ length: rate * seconds }, (_, i) =>
    Math.round(Math.sin(i / 8) * volume * 32767),
  )
  const header = Buffer.alloc(44)
  header.write('RIFF', 0)
  header.writeUInt32LE(36 + samples.byteLength, 4)
  header.write('WAVEfmt ', 8)
  header.writeUInt32LE(16, 16)
  header.writeUInt16LE(1, 20)
  header.writeUInt16LE(1, 22)
  header.writeUInt32LE(rate, 24)
  header.writeUInt32LE(rate * 2, 28)
  header.writeUInt16LE(2, 32)
  header.writeUInt16LE(16, 34)
  header.write('data', 36)
  header.writeUInt32LE(samples.byteLength, 40)
  const file = join(folder, name)
  writeFileSync(file, Buffer.concat([header, Buffer.from(samples.buffer)]))
  return file
}

const chooseSound = async (page: Page, file: string) => {
  page.once('dialog', (dialog) => void dialog.accept(file))
  await button(page, 'Geluidsbestand kiezen').click()
}

/** Whether a microphone of the page is on. */
const watchMicrophone = (page: Page) =>
  page.addInitScript(() => {
    const tracks: MediaStreamTrack[] = []
    const open = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
    navigator.mediaDevices.getUserMedia = async (wanted) => {
      const stream = await open(wanted)
      tracks.push(...stream.getTracks())
      return stream
    }
    Object.assign(window, { isOn: () => tracks.some(({ readyState }) => readyState === 'live') })
  })
const isOn = (page: Page) => page.evaluate(() => (window as unknown as { isOn(): boolean }).isOn())

async function open(page: Page, clip = 2) {
  // Another test looks for highlights again, so take the first analysis.
  const jobs = await callApi<{ id: string; source: { title: string } }[]>(
    page.request,
    'GET',
    '/jobs',
  )
  const first = jobs.filter(({ source }) => source.title === 'Podcast aflevering 12').at(-1)!
  await page.goto(`/#/projects/${first.id}`)
  await page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(clip).click()
  await unfold(page, 'Je eigen stem')
  // What a test that failed left behind.
  await clear(page)
}

/** Leave the clip as it was, for the other tests. */
async function clear(page: Page) {
  while (await parts(page).count()) await button(page, /^Weghalen/).first().click()
  await saved(page)
}

test('records an introduction, plays it before the clip, and undoes it', async ({ page }) => {
  await watchMicrophone(page)
  await open(page)
  const before = await length(page)
  await voice(page).getByLabel('Tekst om voor te lezen').fill('Dit moet je horen')
  expect(await isOn(page)).toBe(false)

  await button(page, 'Opnemen').click()
  const recording = page.locator('[data-recording]')
  await expect(recording.getByText('De microfoon staat aan')).toBeVisible()
  await expect(recording.getByText('Dit moet je horen')).toBeVisible()
  expect(await isOn(page)).toBe(true)
  await page.waitForTimeout(3200)
  await page.screenshot({ path: test.info().outputPath('recording.png') })
  await button(page, 'Stoppen en bewaren').click()
  await expect.poll(() => isOn(page)).toBe(false)

  await expect(parts(page)).toHaveCount(1)
  await expect(parts(page)).toContainText('Inleiding')
  await expect(parts(page).getByRole('button', { name: 'Iedereen' })).toBeVisible()
  await saved(page)
  const after = await length(page)
  expect(after).toBeGreaterThanOrEqual(before + 2)
  await page.screenshot({ path: test.info().outputPath('voice.png') })

  // The picture waits while the introduction plays, with its captions.
  await button(page, /^Beluisteren/).click()
  const video = page.locator('video')
  const start = await video.evaluate((element: HTMLVideoElement) => element.currentTime)
  const caption = page
    .getByRole('region', { name: 'Voorbeeld van de clip' })
    .locator('[data-active]')
  await expect(caption).toHaveText(/^(IEDEREEN|VRAAGT|MIJ|HOE)$/)
  expect(await video.evaluate((element: HTMLVideoElement) => element.currentTime)).toBe(start)
  await expect
    .poll(() => video.evaluate((element: HTMLVideoElement) => element.currentTime))
    .toBeGreaterThan(start + 0.3)
  await page.getByRole('button', { name: 'Pauzeren' }).click()

  await page.reload()
  await expect(parts(page)).toHaveCount(1)
  await clear(page)
  expect(await length(page)).toBe(before)
  await page.keyboard.press('Control+z')
  await expect(parts(page)).toHaveCount(1)
  await clear(page)
})

test('puts a comment over the clip, corrects its text, and moves it', async ({ page }) => {
  await open(page)
  const before = await length(page)
  await voice(page).getByText('Over de clip', { exact: true }).click()
  await chooseSound(page, soundFile('stem.wav', 2))

  await expect(parts(page)).toContainText('Commentaar op 0:00')
  expect(await length(page)).toBe(before)
  const slider = lane(page).getByRole('slider', { name: 'Commentaar verplaatsen' })
  await slider.focus()
  for (let i = 0; i < 4; i++) await page.keyboard.press('Shift+ArrowRight')
  await expect(parts(page)).toContainText('Commentaar op 0:04')

  await parts(page).getByRole('button', { name: 'Iedereen' }).click()
  await page.getByLabel('Woord corrigeren').fill('Hallo')
  await page.keyboard.press('Enter')
  await saved(page)

  // The clip goes down while the comment plays.
  await button(page, /^Beluisteren/).click()
  const volumes = () =>
    page.locator('video').evaluate((element: HTMLVideoElement) => element.volume)
  await expect.poll(volumes, { intervals: [20] }).toBeCloseTo(0.126, 2)
  await expect(
    page.getByRole('region', { name: 'Voorbeeld van de clip' }).locator('[data-active]'),
  ).toHaveText(/^(HALLO|VRAAGT|MIJ|HOE)$/)
  await expect.poll(volumes, { intervals: [50] }).toBe(1)
  await page.getByRole('button', { name: 'Pauzeren' }).click()
  await clear(page)
})

test('says what is wrong, and keeps nothing', async ({ page }) => {
  await open(page)
  await chooseSound(page, soundFile('stil.wav', 2, 0))
  await expect(voice(page).getByRole('alert')).toContainText('Er is niets te horen')
  chooseFile(page, 'bestaat-niet.wav')
  await button(page, 'Geluidsbestand kiezen').click()
  await expect(voice(page).getByRole('alert')).toBeVisible()
  await expect(parts(page)).toHaveCount(0)
})

test('without permission a file still works', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () =>
      Promise.reject(new DOMException('no', 'NotAllowedError'))
  })
  await open(page)
  await button(page, 'Opnemen').click()
  await expect(voice(page).getByRole('alert')).toContainText('mag de microfoon niet gebruiken')
  await chooseSound(page, soundFile('stem.wav', 2))
  await expect(parts(page)).toHaveCount(1)
  await expect(voice(page).getByRole('alert')).toHaveCount(0)
  await clear(page)
})

test('the microphone goes off when the user leaves', async ({ page }) => {
  await watchMicrophone(page)
  await open(page)
  const record = async () => {
    await button(page, 'Opnemen').click()
    await expect.poll(() => isOn(page)).toBe(true)
  }
  const heading = voice(page).getByRole('heading').getByRole('button')

  await record()
  await button(page, 'Annuleren').click()
  await expect.poll(() => isOn(page)).toBe(false)

  await record()
  await heading.click()
  await expect.poll(() => isOn(page)).toBe(false)
  await heading.click()
  await expect(button(page, 'Opnemen')).toBeVisible()

  await record()
  await page.getByRole('list', { name: 'Clips, de beste eerst' }).getByRole('button').nth(0).click()
  await expect.poll(() => isOn(page)).toBe(false)
  await expect(page.locator('[data-recording]')).toHaveCount(0)
  await expect(parts(page)).toHaveCount(0)
})
