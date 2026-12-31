import { createServer, type IncomingMessage, type ServerResponse } from 'node:http'
import type { AddressInfo } from 'node:net'
import { hostname } from 'node:os'

import { expect, test, type Page } from '@playwright/test'

import { callApi, saveSettings } from './backend'
import { chooseFile } from './helpers'

/** This computer by its own name, which is "another computer" for the app. */
const HOME = hostname().split('.')[0]!.toLowerCase()

type Handler = (request: IncomingMessage, response: ServerResponse) => void

async function listen(handler: Handler): Promise<{ port: number; stop: () => void }> {
  const server = createServer(handler)
  await new Promise<void>((done) => server.listen(0, done))
  return {
    port: (server.address() as AddressInfo).port,
    stop: () => {
      server.closeAllConnections()
      server.close()
    },
  }
}

const sendJson = (response: ServerResponse, body: unknown) => {
  response.setHeader('Content-Type', 'application/json')
  response.end(JSON.stringify(body))
}
const tags = { models: [{ name: 'gemma3:4b' }] }

const open = async (page: Page) => {
  await page.goto('/#/settings/ai')
  await page.getByRole('radio', { name: 'Je eigen AI, thuis (Ollama)' }).check()
}
const fill = async (page: Page, address: string) => {
  await page.getByLabel('Adres').fill(address)
  await page.getByLabel('Adres').press('Enter')
}

let original: string
test.beforeEach(async ({ request }) => {
  const settings = await callApi<{ providers: { ollama: { base_url: string } } }>(
    request,
    'GET',
    '/settings',
  )
  original = settings.providers.ollama.base_url
  await saveSettings(request, { general: { language: 'nl' }, active_provider: 'quick' })
})
test.afterEach(async ({ request }) => {
  await saveSettings(request, {
    active_provider: 'quick',
    general: { ai_notice_accepted: [] },
    providers: { ollama: { base_url: original, model: '' } },
  })
})

test('finds Ollama on another computer from what a router shows', async ({ page }) => {
  const ollama = await listen((_, response) => sendJson(response, tags))
  await open(page)
  await expect(page.getByText('Verbonden met Ollama op deze computer')).toBeVisible()
  await expect(page.getByText('De tekst van je video blijft op deze computer.')).toBeVisible()

  await page.getByRole('radio', { name: 'Op een andere computer in mijn netwerk' }).check()
  await expect(page.getByLabel('Adres')).toHaveValue('')
  await expect(page.getByText('Verbonden met Ollama')).toHaveCount(0)
  await fill(page, `${HOME}:${ollama.port}`)
  await expect(page.getByText(`Verbonden met Ollama op ${HOME}`)).toBeVisible()
  await expect(page.getByText(`gaat naar ${HOME} en blijft binnen je eigen netwerk`)).toBeVisible()
  await expect(page.getByLabel('Adres')).toHaveValue(`http://${HOME}:${ollama.port}`)
  await expect(page.getByLabel('Model', { exact: true })).toContainText('gemma3:4b')

  // The address comes back after trying the other choice.
  await page.getByRole('radio', { name: 'Op deze computer' }).check()
  await expect(page.getByLabel('Adres')).toHaveCount(0)
  await page.getByRole('radio', { name: 'Op een andere computer in mijn netwerk' }).check()
  await expect(page.getByText(`Verbonden met Ollama op ${HOME}`)).toBeVisible()
  ollama.stop()
})

test('offers http when https does not work', async ({ page }) => {
  const ollama = await listen((_, response) => sendJson(response, tags))
  await open(page)
  await page.getByRole('radio', { name: 'Op een andere computer in mijn netwerk' }).check()
  await fill(page, `https://${HOME}:${ollama.port}`)
  await expect(page.getByText('antwoordt, maar alleen zonder https')).toBeVisible()
  await page.getByRole('button', { name: `http://${HOME}:${ollama.port} gebruiken` }).click()
  await expect(page.getByText(`Verbonden met Ollama op ${HOME}`)).toBeVisible()
  ollama.stop()
})

test('says what is wrong at an address', async ({ page }) => {
  const other = await listen((_, response) => response.end('<html>Home Assistant</html>'))
  await open(page)
  await page.getByRole('radio', { name: 'Op een andere computer in mijn netwerk' }).check()
  await fill(page, `${HOME}:${other.port}`)
  await expect(page.getByText('maar dat is niet Ollama. Controleer het getal')).toBeVisible()
  other.stop()

  await fill(page, `${HOME}:9`)
  await expect(page.getByText(`Ollama op ${HOME} antwoordt niet. Kijk dit na:`)).toBeVisible()
  await expect(page.getByText('OLLAMA_HOST')).toBeVisible()
  await expect(page.getByText('Installeer het')).toHaveCount(0)
})

test('checks the AI before the work starts, and can do without it once', async ({
  page,
  request,
}) => {
  await saveSettings(request, {
    active_provider: 'ollama',
    providers: { ollama: { base_url: `http://${HOME}:9`, model: 'gemma3:4b' } },
    general: { ai_notice_accepted: [`http://${HOME}:9`] },
  })
  await page.goto('/#/projects')
  chooseFile(page, 'Lang verhaal.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Lang verhaal' })
  await expect(dialog.getByRole('alert')).toContainText(`Ollama op ${HOME}:9 antwoordt niet.`)
  await expect(dialog.getByRole('link', { name: 'Oplossen' })).toBeVisible()
  await dialog.getByRole('button', { name: 'Deze keer zonder AI' }).click()
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await page.getByLabel('Het is mijn eigen video').check()
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()
  await expect(page.getByRole('region', { name: 'Transcript' })).toBeVisible({ timeout: 40_000 })
  const { active_provider } = await callApi<{ active_provider: string }>(request, 'GET', '/settings')
  expect(active_provider).toBe('ollama')
})

test('tells what a slow AI is doing', async ({ page, request }) => {
  let answer = () => {}
  const ollama = await listen((incoming, response) => {
    if (incoming.url !== '/api/chat') return sendJson(response, tags)
    answer = () =>
      sendJson(response, {
        message: { role: 'assistant', content: '{"clips": []}' },
        done: true,
        done_reason: 'stop',
      })
  })
  const address = `http://${HOME}:${ollama.port}`
  await saveSettings(request, {
    active_provider: 'ollama',
    providers: { ollama: { base_url: address, model: 'gemma3:4b' } },
    general: { ai_notice_accepted: [address] },
  })
  await page.goto('/#/projects')
  chooseFile(page, 'Lang verhaal.mp4')
  await page.getByRole('button', { name: 'Video toevoegen' }).click()
  const dialog = page.getByRole('dialog', { name: 'Lang verhaal' })
  await page.getByLabel('Het is mijn eigen video').check()
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await dialog.getByRole('button', { name: 'Highlights zoeken' }).click()
  await expect(page.locator('[aria-current="step"]')).toContainText(
    `gemma3:4b op ${HOME} denkt na.`,
    { timeout: 40_000 },
  )
  await page.getByRole('button', { name: 'Annuleren' }).click()
  await expect(page.getByText('Je hebt het zoeken geannuleerd')).toBeVisible()
  answer()
  ollama.stop()
})
