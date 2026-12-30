/* global document, localStorage, matchMedia */
// Gives the empty window the background of the last theme. A separate, blocking script,
// because the browser may paint before the app itself is loaded (src/themes/cache.ts).
try {
  const system = matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  const theme = JSON.parse(localStorage.getItem('trendknip.theme'))[system]
  if (/^#[0-9A-F]{6}$/i.test(theme.colors.bg)) {
    document.documentElement.style.backgroundColor = theme.colors.bg
  }
} catch {
  // Nothing remembered yet.
}
