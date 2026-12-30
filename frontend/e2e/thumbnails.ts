import type { Page } from '@playwright/test'

/** The tests have no internet, so draw something in place of YouTube's thumbnails. */
export async function fakeThumbnails(page: Page) {
  await page.route('https://i.ytimg.com/**', (route) => {
    const hue = [...route.request().url()].reduce((sum, char) => sum + char.charCodeAt(0) * 47, 0) % 360
    return route.fulfill({
      contentType: 'image/svg+xml',
      body: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180">
        <defs><linearGradient id="sky" x2="0.3" y2="1">
          <stop stop-color="hsl(${hue} 45% 62%)"/><stop offset="1" stop-color="hsl(${hue + 40} 50% 28%)"/>
        </linearGradient></defs>
        <rect width="320" height="180" fill="url(#sky)"/>
        <circle cx="${60 + (hue % 200)}" cy="60" r="26" fill="hsl(${hue + 20} 70% 82%)"/>
        <path d="M0 140 90 95l70 40 60-55 100 60v40H0z" fill="hsl(${hue + 60} 35% 18%)"/>
      </svg>`,
    })
  })
}
