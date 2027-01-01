import { expect, test } from '@playwright/test'

import { fakeThumbnails } from './thumbnails'

test('opens and shows the menu', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('navigation', { name: 'Hoofdmenu' })).toBeVisible()
})

/** The smallest window at a zoom of 200%. */
test.describe('zoomed in', () => {
  test.use({ viewport: { width: 480, height: 320 } })

  test('fits without scrolling sideways', async ({ page }) => {
    await fakeThumbnails(page)
    await page.goto('/')
    await expect(page.getByRole('article').first()).toBeVisible()
    const sideways = () =>
      page.evaluate(() =>
        [document.documentElement, document.querySelector('main')!]
          .filter((element) => element.scrollWidth > element.clientWidth)
          .map((element) => `${element.tagName} ${element.scrollWidth}`),
      )
    expect(await sideways()).toEqual([])

    await page.getByRole('button', { name: 'Meer acties' }).first().click()
    await expect(page.getByRole('menu')).toBeInViewport({ ratio: 1 })
    await page.keyboard.press('Escape')

    await page.getByRole('article').first().getByRole('link').click()
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    expect(await sideways()).toEqual([])
    for (const name of ['Maken', 'Projecten', 'Instellingen']) {
      await page.getByRole('link', { name, exact: true }).click()
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      expect(await sideways(), name).toEqual([])
    }
  })
})
