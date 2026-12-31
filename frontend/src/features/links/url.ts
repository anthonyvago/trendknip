/** Text that is one web address, also without https:// for the usual ones. */
const LINK = /^(https?:\/\/|www\.|(m\.|music\.)?youtube\.com\/|youtu\.be\/)\S+$/i

export const looksLikeLink = (text: string) => LINK.test(text.trim())

/** The app only follows https links, and nearly every website offers them. */
export function completeLink(text: string): string {
  const link = text.trim()
  if (/^http:\/\//i.test(link)) return `https://${link.slice('http://'.length)}`
  return /^[a-z][a-z0-9+.-]*:/i.test(link) ? link : `https://${link}`
}
