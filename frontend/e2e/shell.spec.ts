import { expect, test } from '@playwright/test'

test('opens and shows the menu', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('navigation', { name: 'Hoofdmenu' })).toBeVisible()
})
