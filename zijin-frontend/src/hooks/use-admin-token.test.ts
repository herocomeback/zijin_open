/**
 * useAdminToken Hook 测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useAdminToken } from './use-admin-token'

// Mock gateway-admin client
vi.mock('@/lib/api/gateway-admin/client', () => ({
  getAdminToken: vi.fn(),
  setAdminToken: vi.fn(),
  clearAdminToken: vi.fn(),
}))

import { getAdminToken, setAdminToken as saveToken, clearAdminToken } from '@/lib/api/gateway-admin/client'

const mockGetAdminToken = getAdminToken as ReturnType<typeof vi.fn>
const mockSetAdminToken = saveToken as ReturnType<typeof vi.fn>
const mockClearAdminToken = clearAdminToken as ReturnType<typeof vi.fn>

describe('useAdminToken', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockGetAdminToken.mockReturnValue(null)
  })

  describe('初始状态', () => {
    it('从 localStorage 读取 token', () => {
      mockGetAdminToken.mockReturnValue('test-token')
      
      const { result } = renderHook(() => useAdminToken())
      
      expect(result.current.token).toBe('test-token')
      expect(result.current.hasToken).toBe(true)
      expect(result.current.isLoading).toBe(false)
    })

    it('没有 token 时返回 null', () => {
      mockGetAdminToken.mockReturnValue(null)
      
      const { result } = renderHook(() => useAdminToken())
      
      expect(result.current.token).toBeNull()
      expect(result.current.hasToken).toBe(false)
    })
  })

  describe('设置 token', () => {
    it('调用 setAdminToken 保存并更新状态', () => {
      const { result } = renderHook(() => useAdminToken())
      
      act(() => {
        result.current.setAdminToken('new-token')
      })
      
      expect(mockSetAdminToken).toHaveBeenCalledWith('new-token')
      expect(result.current.token).toBe('new-token')
      expect(result.current.hasToken).toBe(true)
    })
  })

  describe('清除 token', () => {
    it('调用 clearToken 清除并更新状态', () => {
      mockGetAdminToken.mockReturnValue('existing-token')
      const { result } = renderHook(() => useAdminToken())
      
      act(() => {
        result.current.clearToken()
      })
      
      expect(mockClearAdminToken).toHaveBeenCalled()
      expect(result.current.token).toBeNull()
      expect(result.current.hasToken).toBe(false)
    })
  })
})

