/**
 * Puts text on the clipboard. Only works right after a click, and says whether it did.
 *
 * The windows of the app can lack the modern way: it needs a page that the browser calls
 * secure, and on macOS the page has an address of its own kind.
 */
export async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // Not allowed here. The old way may still be.
    }
  }
  return copyWithSelection(text)
}

function copyWithSelection(text: string): boolean {
  const before = document.activeElement
  const area = document.createElement('textarea')
  area.value = text
  area.readOnly = true
  area.style.position = 'fixed'
  area.style.opacity = '0'
  // Behind an open dialog nothing can be selected, so stay inside it.
  const place = before?.closest('dialog') ?? document.body
  place.append(area)
  area.focus({ preventScroll: true })
  area.select()
  try {
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    area.remove()
    if (before instanceof HTMLElement) before.focus({ preventScroll: true })
  }
}
