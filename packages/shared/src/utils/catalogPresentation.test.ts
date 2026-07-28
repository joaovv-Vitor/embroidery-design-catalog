import { describe, expect, it } from 'vitest'

import {
  DEFAULT_CATALOG_PAGE_SIZE,
  MOBILE_CATALOG_PAGE_SIZE,
  catalogPageSizeForWidth,
} from './catalogPresentation'

describe('catalog presentation', () => {
  it('limits the first batch to eight cards on small screens', () => {
    expect(catalogPageSizeForWidth(390)).toBe(MOBILE_CATALOG_PAGE_SIZE)
    expect(catalogPageSizeForWidth(639)).toBe(MOBILE_CATALOG_PAGE_SIZE)
  })

  it('uses twelve cards from the small breakpoint onward', () => {
    expect(catalogPageSizeForWidth(640)).toBe(DEFAULT_CATALOG_PAGE_SIZE)
    expect(catalogPageSizeForWidth(1440)).toBe(DEFAULT_CATALOG_PAGE_SIZE)
  })
})
