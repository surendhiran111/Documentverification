import { describe, it, expect } from 'vitest'
import { buildWsUrl } from './api/client'

describe('CertiVerify Frontend Helpers', () => {
  it('constructs valid WebSocket URLs', () => {
    const url = buildWsUrl('/ws/verifications/123')
    expect(url).toContain('/ws/verifications/123')
    expect(url.startsWith('ws')).toBe(true)
  })
})
