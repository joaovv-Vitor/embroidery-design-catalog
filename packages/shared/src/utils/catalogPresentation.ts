export const MOBILE_CATALOG_BREAKPOINT_PX = 640
export const MOBILE_CATALOG_PAGE_SIZE = 8
export const DEFAULT_CATALOG_PAGE_SIZE = 12

export function catalogPageSizeForWidth(width: number): number {
  return width < MOBILE_CATALOG_BREAKPOINT_PX
    ? MOBILE_CATALOG_PAGE_SIZE
    : DEFAULT_CATALOG_PAGE_SIZE
}
