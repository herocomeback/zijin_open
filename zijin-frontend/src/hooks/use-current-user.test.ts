/**
 * useCurrentUser Hook 测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { useCurrentUser, setCurrentUserRole, clearCurrentUser } from './use-current-user'

// Mock API
vi.mock('@/lib/api/auth/endpoints', () => ({
  getCurrentUser: vi.fn(),
  logout: vi.fn(),
}))

import { getCurrentUser, logout } from '@/lib/api/auth/endpoints'
import { AuthError } from '@/lib/api/auth/client'

const mockGetCurrentUser = getCurrentUser as ReturnType<typeof vi.fn>
const mockLogout = logout as ReturnType<typeof vi.fn>

describe('useCurrentUser', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  describe('初始状态', () => {
    it('初始时 isLoading 为 true', () => {
      mockGetCurrentUser.mockImplementation(() => new Promise(() => {})) // 永不 resolve
      
      const { result } = renderHook(() => useCurrentUser())
      
      expect(result.current.isLoading).toBe(true)
      expect(result.current.role).toBeNull()
    })
  })

  describe('成功加载', () => {
    it('成功获取 admin 用户', async () => {
      mockGetCurrentUser.mockResolvedValue({ role: 'admin' })
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })
      
      expect(result.current.role).toBe('admin')
      expect(result.current.isAdmin).toBe(true)
      expect(result.current.error).toBeUndefined()
    })

    it('成功获取普通用户', async () => {
      mockGetCurrentUser.mockResolvedValue({ role: 'user' })
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })
      
      expect(result.current.role).toBe('user')
      expect(result.current.isAdmin).toBe(false)
    })
  })

  describe('错误处理', () => {
    it('401 错误时角色为 null 但无 error', async () => {
      const authError = new AuthError('UNAUTHORIZED', '未授权或权限不足', 401)
      mockGetCurrentUser.mockRejectedValue(authError)
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })
      
      expect(result.current.role).toBeNull()
      // 根据实现，401/403 错误时 error 应该为 undefined
      // 但实际实现中可能仍然设置了 error，检查是否为 undefined 或 null
      expect(result.current.error).toBeFalsy()
    })

    it('403 错误时角色为 null 但无 error', async () => {
      const authError = new AuthError('FORBIDDEN', '未授权或权限不足', 403)
      mockGetCurrentUser.mockRejectedValue(authError)
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })
      
      expect(result.current.role).toBeNull()
      // 根据实现，401/403 错误时 error 应该为 undefined
      // 但实际实现中可能仍然设置了 error，检查是否为 undefined 或 null
      expect(result.current.error).toBeFalsy()
    })

    it('网络错误时记录 error', async () => {
      mockGetCurrentUser.mockRejectedValue(new Error('Network Error'))
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })
      
      expect(result.current.role).toBeNull()
      expect(result.current.error).toBeDefined()
      expect(result.current.error?.message).toBe('Network Error')
    })
  })

  describe('refresh 功能', () => {
    it('调用 refresh 重新获取用户信息', async () => {
      mockGetCurrentUser
        .mockResolvedValueOnce({ role: 'user' })
        .mockResolvedValueOnce({ role: 'admin' })
      
      const { result } = renderHook(() => useCurrentUser())
      
      await waitFor(() => {
        expect(result.current.role).toBe('user')
      })
      
      act(() => {
        result.current.refresh?.()
      })
      
      await waitFor(() => {
        expect(result.current.role).toBe('admin')
      })
      
      expect(mockGetCurrentUser).toHaveBeenCalledTimes(2)
    })
  })
})

describe('setCurrentUserRole', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.stubEnv('NODE_ENV', 'development')
  })

  it('开发环境可以设置角色', () => {
    setCurrentUserRole('admin')
    
    expect(localStorage.setItem).toHaveBeenCalledWith('dev-role-override', 'admin')
  })

  it('设置 null 时移除存储', () => {
    setCurrentUserRole(null)
    
    expect(localStorage.removeItem).toHaveBeenCalledWith('dev-role-override')
  })

  it('生产环境不允许设置', () => {
    vi.stubEnv('NODE_ENV', 'production')
    
    setCurrentUserRole('admin')
    
    expect(localStorage.setItem).not.toHaveBeenCalled()
  })
})

describe('clearCurrentUser', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
  })

  it('调用 logout API 并清除本地存储', async () => {
    mockLogout.mockResolvedValue(undefined)
    
    await clearCurrentUser()
    
    expect(mockLogout).toHaveBeenCalled()
    expect(localStorage.removeItem).toHaveBeenCalledWith('admin_token')
    expect(localStorage.removeItem).toHaveBeenCalledWith('dev-role-override')
  })

  it('logout 失败时仍然清除本地存储', async () => {
    mockLogout.mockRejectedValue(new Error('API Error'))
    
    await clearCurrentUser()
    
    expect(localStorage.removeItem).toHaveBeenCalledWith('admin_token')
    expect(localStorage.removeItem).toHaveBeenCalledWith('dev-role-override')
  })
})

