import { describe, expect, it } from 'vitest'

import { safeAuthRedirect } from './authNavigation'

describe('auth navigation', () => {
  it('accepts only internal redirect paths', () => {
    expect(safeAuthRedirect('/categorias?pagina=2')).toBe(
      '/categorias?pagina=2',
    )
    expect(safeAuthRedirect('//example.com')).toBe('/')
    expect(safeAuthRedirect('https://example.com')).toBe('/')
    expect(safeAuthRedirect('/login')).toBe('/')
    expect(safeAuthRedirect(['/lixeira'])).toBe('/')
  })
})
