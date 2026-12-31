import { expect, test, type Page } from '@playwright/test'

const NOTES = `**Fixed**\n\n${Array.from({ length: 12 }, (_, i) => `- Something that works better now, number ${i + 1}`).join('\n')}`

/** What the shell would answer, see api/bridge.ts. The backend is the real one. */
interface Shell {
  update: { version: string; notes: string | null; date: null } | null
  installError?: string
}

declare global {
  interface Window {
    shell: {
      commands: string[]
      progress: (received: number, total: number) => void
      finish: (error?: string) => void
    }
  }
}

async function open(page: Page, baseURL: string, shell: Shell, path = '/#/projects') {
  const backend = `http://127.0.0.1:${Number(new URL(baseURL).port) - 1420 + 8737}`
  await page.addInitScript(
    ({ shell, backend }) => {
      const callbacks = new Map<number, (event: unknown) => void>()
      const listeners = new Map<string, number>()
      let next = 1
      let finish: (error?: string) => void = () => undefined
      window.shell = {
        commands: [],
        progress: (received, total) =>
          callbacks.get(listeners.get('update-progress')!)!({ payload: { received, total } }),
        finish: (error) => finish(error),
      }
      const answers: Record<string, (args: Record<string, unknown>) => unknown> = {
        'plugin:event|listen': ({ event, handler }) => {
          listeners.set(event as string, handler as number)
          return next++
        },
        backend_status: () => ({ state: 'ready', baseUrl: backend, token: 'dev-token-not-secret' }),
        update_check: () => shell.update,
        update_download: () =>
          new Promise<void>((resolve, reject) => {
            finish = (error) => (error ? reject(error) : resolve())
          }),
        update_install: () =>
          shell.installError ? Promise.reject(shell.installError) : new Promise(() => undefined),
      }
      Object.assign(window, {
        isTauri: true,
        __TAURI_EVENT_PLUGIN_INTERNALS__: { unregisterListener: () => undefined },
        __TAURI_INTERNALS__: {
          metadata: { currentWindow: { label: 'main' }, currentWebview: { label: 'main', windowLabel: 'main' } },
          transformCallback: (callback: (event: unknown) => void) => {
            callbacks.set(next, callback)
            return next++
          },
          unregisterCallback: () => undefined,
          invoke: async (command: string, args: Record<string, unknown>) => {
            window.shell.commands.push(command)
            return answers[command]?.(args)
          },
        },
      })
    },
    { shell, backend },
  )
  await page.goto(path)
}

const current = async (page: Page) =>
  (await page.getByRole('link', { name: /^Versie / }).innerText()).replace('Versie', '').trim()
const bar = (page: Page) => page.getByRole('region', { name: 'Update van TrendKnip' })
const dialog = (page: Page) => page.getByRole('dialog', { name: 'TrendKnip updaten' })
const commands = (page: Page) =>
  page.evaluate(() => window.shell.commands.filter((name) => name.startsWith('update_')))
const progress = (page: Page, part: number) =>
  page.evaluate((received) => window.shell.progress(received, 184_000_000), part * 184_000_000)
const finish = (page: Page, error?: string) => page.evaluate((e) => window.shell.finish(e), error)

/** Another part of the app is working, or not. */
async function setWork(page: Page, work: string[]) {
  await page.unroute('**/api/health')
  await page.route('**/api/health', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...(await response.json()), busy: work.length > 0, work } })
  })
}

/** The first start of a version says that it is new. That is for its own test. */
test.beforeEach(({ page }, { title }) =>
  title.startsWith('says once')
    ? undefined
    : page.addInitScript(() => localStorage.setItem('trendknip.last-version', '999.0.0')),
)

const UPDATE = { version: '9.0.1', notes: NOTES, date: null }

test('shows the version, and nothing else without an update', async ({ page, baseURL }) => {
  await open(page, baseURL!, { update: null })
  const version = page.getByRole('link', { name: /^Versie \d+\.\d+\.\d+$/ })
  await expect(version).toBeInViewport({ ratio: 1 })
  await expect(bar(page)).toHaveCount(0)
  expect(await page.getByRole('navigation').first().boundingBox()).toMatchObject({ y: 0, height: 820 })

  await version.click()
  await page.getByRole('button', { name: 'Zoeken naar updates' }).click()
  await expect(page.getByText(`Je hebt de nieuwste versie (${await current(page)}).`)).toBeVisible()
})

test('downloads, goes on in the corner, and installs after a click', async ({ page, baseURL }) => {
  await open(page, baseURL!, { update: UPDATE })
  const version = await current(page)
  await bar(page).getByRole('button', { name: 'Update 9.0.1 downloaden' }).click()
  await expect(dialog(page)).toContainText(`Je hebt ${version}. Nieuw: 9.0.1.`)
  await expect(dialog(page).getByRole('group', { name: 'Wat is er nieuw' })).toContainText('number 12')
  await progress(page, 0.45)
  await expect(dialog(page).getByRole('progressbar')).toHaveAttribute('aria-valuenow', '45')
  await expect(dialog(page)).toContainText('83 MB van 184 MB')

  // Escape closes the pop-up and not the download.
  await page.keyboard.press('Escape')
  await expect(dialog(page)).toHaveCount(0)
  await expect(bar(page).getByRole('button')).toBeFocused()
  await page.getByRole('link', { name: 'Ontdekken' }).click()
  await progress(page, 0.8)
  await bar(page).getByRole('button', { name: 'Downloaden 80%' }).click()
  await finish(page)
  await expect(dialog(page)).toContainText('sluit, installeert de update en opent vanzelf weer')
  // Pressing Enter at the wrong moment must not install: no button takes over the focus.
  await expect(dialog(page)).toBeFocused()
  await page.keyboard.press('Enter')
  await dialog(page).getByRole('button', { name: 'Later' }).click()
  expect(await commands(page)).toEqual(['update_check', 'update_download'])
  await bar(page).getByRole('button', { name: 'Update 9.0.1 installeren' }).click()
  await dialog(page).getByRole('button', { name: 'Update installeren' }).click()
  await expect(dialog(page)).toContainText('De update wordt geïnstalleerd')
  expect(await commands(page)).toEqual(['update_check', 'update_download', 'update_install'])
})

test('cancels, and explains what went wrong', async ({ page, baseURL }) => {
  await open(page, baseURL!, { update: UPDATE, installError: 'disk_full' })
  await bar(page).getByRole('button').click()
  await dialog(page).getByRole('button', { name: 'Downloaden annuleren' }).click()
  await expect(dialog(page)).toHaveCount(0)
  expect(await commands(page)).toContain('update_cancel')

  await bar(page).getByRole('button', { name: 'Update 9.0.1 downloaden' }).click()
  await finish(page, 'offline')
  await expect(dialog(page).getByRole('alert')).toContainText('geen verbinding met internet')
  await dialog(page).getByRole('button', { name: 'Opnieuw proberen' }).click()
  await finish(page, 'bad_signature')
  await expect(dialog(page).getByRole('alert')).toContainText('beschadigd of niet te vertrouwen')
  await page.keyboard.press('Escape')
  await bar(page).getByRole('button', { name: 'Downloaden mislukt' }).click()
  await dialog(page).getByRole('button', { name: 'Opnieuw proberen' }).click()
  await finish(page)
  await dialog(page).getByRole('button', { name: 'Update installeren' }).click()
  await expect(dialog(page).getByRole('alert')).toContainText('te weinig ruimte')
})

test('waits for running work when asked to', async ({ page, baseURL }) => {
  await setWork(page, ['analysis', 'export'])
  await open(page, baseURL!, { update: UPDATE })
  await bar(page).getByRole('button').click()
  await finish(page)
  await dialog(page).getByRole('button', { name: 'Update installeren' }).click()
  await expect(dialog(page).getByRole('status').getByRole('listitem')).toHaveText([
    'Highlights zoeken in je video’s',
    'Clips exporteren',
  ])
  await dialog(page).getByRole('button', { name: 'Installeren als het klaar is' }).click()
  await dialog(page).getByRole('button', { name: 'Sluiten' }).click()
  await expect(bar(page).getByRole('button', { name: 'Wacht met installeren' })).toBeVisible()
  expect(await commands(page)).not.toContain('update_install')
  await setWork(page, [])
  await expect(dialog(page)).toContainText('De update wordt geïnstalleerd', { timeout: 10_000 })
  expect(await commands(page)).toContain('update_install')
})

test('says once that the app was updated', async ({ page, baseURL }) => {
  await open(page, baseURL!, { update: null })
  const note = page.getByRole('dialog', { name: /^TrendKnip is bijgewerkt naar \d/ })
  await note.getByRole('button', { name: 'Verder' }).click()
  await page.reload()
  await expect(page.getByRole('link', { name: /^Versie / })).toBeVisible()
  await expect(note).toHaveCount(0)
})

/** Also the smallest window, and that window at a zoom of 200%. */
for (const [width, height] of [[1280, 800], [960, 640], [480, 320]] as const) {
  test(`fits beside every screen at ${width}x${height}`, async ({ page, baseURL }) => {
    await page.setViewportSize({ width, height })
    await open(page, baseURL!, { update: UPDATE })
    for (const path of ['discover', 'projects', 'publish', 'settings/updates']) {
      await page.goto(`/#/${path}`)
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      await expect(bar(page).getByRole('button')).toBeInViewport({ ratio: 1 })
      await expect(page.getByRole('link', { name: /^Versie / })).toBeInViewport({ ratio: 1 })
      // The bar stands above the screen, so it cannot cover a button.
      const [above, below] = await Promise.all([bar(page).boundingBox(), page.getByRole('main').boundingBox()])
      expect(below!.y).toBeGreaterThanOrEqual(above!.y + above!.height)
      expect(below!.y + below!.height).toBeLessThanOrEqual(height)
      const sideways = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      )
      expect(sideways, path).toBe(0)
    }
  })
}
