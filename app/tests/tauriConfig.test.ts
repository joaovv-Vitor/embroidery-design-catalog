import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

import { describe, expect, it } from 'vitest'

const APP_DIR = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const TAURI_DIR = resolve(APP_DIR, 'src-tauri')
const config = JSON.parse(
  readFileSync(resolve(TAURI_DIR, 'tauri.conf.json'), 'utf8'),
) as {
  bundle: { icon: string[] }
}

describe('Tauri icon bundle', () => {
  it('declares the canonical icon formats used by the desktop bundles', () => {
    expect(config.bundle.icon).toEqual([
      'icons/32x32.png',
      'icons/128x128.png',
      'icons/128x128@2x.png',
      'icons/icon.icns',
      'icons/icon.ico',
    ])
  })

  it.each(config.bundle.icon)('includes %s in the Tauri source directory', (path) => {
    expect(existsSync(resolve(TAURI_DIR, path))).toBe(true)
  })
})
