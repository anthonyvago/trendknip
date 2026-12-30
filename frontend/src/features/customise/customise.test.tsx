import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import { newUserId } from '../../api/customise'
import { DEFAULT_DARK, DEFAULT_LIGHT } from '../../themes/themes'
import { ColorField, readColor } from './controls'
import { ProblemList } from './sharing'
import { choose, DEFAULT_APPEARANCE, isDefault } from './themeChoice'

describe('choosing a theme', () => {
  const dark = { ...DEFAULT_DARK, id: 'user-00000001' }
  const light = { ...DEFAULT_LIGHT, id: 'user-00000002' }

  it('serves the light or the dark moments when the app follows the system', () => {
    expect(choose(DEFAULT_APPEARANCE, dark)).toEqual({ dark_theme: dark.id })
    expect(choose(DEFAULT_APPEARANCE, light)).toEqual({ light_theme: light.id })
  })

  it('leaves the other moment when a theme changed from dark to light', () => {
    const appearance = { ...DEFAULT_APPEARANCE, dark_theme: light.id }
    expect(choose(appearance, light)).toEqual({ light_theme: light.id, dark_theme: 'montage' })
  })

  it('is one choice otherwise', () => {
    expect(choose({ ...DEFAULT_APPEARANCE, follow_system: false }, light)).toEqual({ theme: light.id })
    expect(isDefault(DEFAULT_APPEARANCE)).toBe(true)
    expect(isDefault({ ...DEFAULT_APPEARANCE, dark_theme: 'x' })).toBe(false)
  })
})

it('makes IDs the backend accepts', () => {
  expect(newUserId()).toMatch(/^user-[a-z0-9]{8,32}$/)
  expect(newUserId()).not.toBe(newUserId())
})

it('reads colours the way people write them', () => {
  expect(readColor(' ffc94a ')).toBe('#FFC94A')
  expect(readColor('#fc4')).toBe('#FFCC44')
  for (const text of ['', '#', '#12', '#12345', '#1234567', 'red', 'url(x)']) {
    expect(readColor(text), text).toBeNull()
  }
})

describe('ColorField', () => {
  function Example() {
    const [value, setValue] = useState('#112233')
    return (
      <>
        <ColorField label="Accent" value={value} onChange={setValue} />
        <output>{value}</output>
        <button onClick={() => setValue('#ABCDEF')}>suggestion</button>
      </>
    )
  }

  it('applies a full colour while typing and explains an incomplete one', async () => {
    render(<Example />)
    const field = screen.getByRole('textbox', { name: 'Accent' })
    await userEvent.clear(field)
    await userEvent.type(field, '#44556')
    expect(screen.getByRole('status').textContent).toBe('#112233')
    await userEvent.tab()
    expect(field.getAttribute('aria-invalid')).toBe('true')

    await userEvent.type(field, '6')
    expect(screen.getByRole('status').textContent).toBe('#445566')
    expect(field.getAttribute('aria-invalid')).toBe('false')
  })

  it('follows changes from outside', async () => {
    render(<Example />)
    await userEvent.click(screen.getByText('suggestion'))
    expect(screen.getByRole<HTMLInputElement>('textbox', { name: 'Accent' }).value).toBe('#ABCDEF')
  })
})

it('names fields in the language of the user, and unknown ones as plain text', () => {
  const problems = [
    { field: 'colors.onAccent', code: 'bad_color' },
    { field: 'shape.radius', code: 'bad_number' },
    { field: '<script>', code: 'unknown' },
    { field: '', code: 'not_json' },
    { field: 'mode', code: 'from_a_newer_version' },
  ]
  render(<ProblemList kind="theme" problems={problems} />)
  expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
    'Tekst op accent: dit is geen geldige kleur.',
    'Ronde hoeken: dit getal ontbreekt of valt buiten de grenzen.',
    '<script>: dit onderdeel is niet toegestaan.',
    'De inhoud is niet te lezen.',
    'Soort: dit klopt niet.',
  ])
})
