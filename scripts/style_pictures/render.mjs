/**
 * Draws the example pictures of the fixed video styles (SPECIFICATION.md, 7.6) again.
 *
 * The app does not need this, so the tools are not in package.json. In an empty folder:
 *
 *   npm install three@0.188.0 esbuild playwright
 *   NODE_PATH=$PWD/node_modules node <repository>/scripts/style_pictures/render.mjs
 *
 * FFmpeg makes the pictures smaller. Everything in them is made for TrendKnip.
 */
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(join(process.cwd(), 'package.json'))
const { chromium } = require('playwright')
const esbuild = require('esbuild')

const here = dirname(fileURLToPath(import.meta.url))
const target = process.argv[2] ?? join(here, '../../frontend/src/features/create/pictures')
const only = process.argv[3]
const work = mkdtempSync(join(tmpdir(), 'style-pictures-'))
mkdirSync(target, { recursive: true })

const { outputFiles } = esbuild.buildSync({
  entryPoints: [join(here, 'scenes.js')],
  bundle: true,
  write: false,
  nodePaths: [join(process.cwd(), 'node_modules')],
})
const browser = await chromium.launch({
  args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
})
const page = await browser.newPage({ viewport: { width: 1280, height: 1280 } })
await page.addScriptTag({ content: outputFiles[0].text })

for (const style of ['animation', 'blocks', 'nineties', 'modern']) {
  for (const subject of ['figure', 'street', 'fox']) {
    const name = `${style}-${subject}`
    if (only && !name.startsWith(only)) continue
    const png = join(work, `${name}.png`)
    if (style === 'animation') {
      const drawing = await browser.newPage({ viewport: { width: 1280, height: 1280 } })
      await drawing.setContent(
        `<style>body{margin:0}svg{display:block;width:1280px;height:1280px}</style>${readFileSync(join(here, `animation-${subject}.svg`), 'utf8')}`,
      )
      await drawing.screenshot({ path: png })
      await drawing.close()
    } else {
      const data = await page.evaluate(([s, t]) => window.picture(s, t), [style, subject])
      writeFileSync(png, Buffer.from(data.split(',')[1], 'base64'))
    }
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', png, '-vf', 'scale=560:560:flags=lanczos', '-c:v', 'libwebp', '-quality', '80', '-map_metadata', '-1', join(target, `${name}.webp`)])
    console.log(name)
  }
}
await browser.close()
