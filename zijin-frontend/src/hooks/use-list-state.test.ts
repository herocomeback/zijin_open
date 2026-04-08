/**
 * useListState Hook 测试
 */
import { describe, it, expect, beforeEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useListState } from './use-list-state'

describe('useListState', () => {
  describe('初始状态', () => {
    it('使用默认 pageSize', () => {
      const { result } = renderHook(() => useListState())
      
      expect(result.current.page).toBe(1)
      expect(result.current.pageSize).toBe(20)
      expect(result.current.search).toBe('')
      expect(result.current.sortKey).toBeUndefined()
      expect(result.current.sortOrder).toBeUndefined()
    })

    it('使用自定义 pageSize', () => {
      const { result } = renderHook(() => useListState(50))
      
      expect(result.current.pageSize).toBe(50)
    })
  })

  describe('分页操作', () => {
    it('setPage 更新页码', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setPage(3)
      })
      
      expect(result.current.page).toBe(3)
    })
  })

  describe('搜索操作', () => {
    it('setSearch 更新搜索词', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setSearch('test query')
      })
      
      expect(result.current.search).toBe('test query')
    })
  })

  describe('排序操作', () => {
    it('setSort 更新排序', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setSort('name', 'asc')
      })
      
      expect(result.current.sortKey).toBe('name')
      expect(result.current.sortOrder).toBe('asc')
    })

    it('切换排序顺序', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setSort('name', 'asc')
      })
      
      act(() => {
        result.current.setSort('name', 'desc')
      })
      
      expect(result.current.sortKey).toBe('name')
      expect(result.current.sortOrder).toBe('desc')
    })
  })

  describe('总数设置', () => {
    it('setTotal 更新总数', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setTotal(100)
      })
      
      expect(result.current.total).toBe(100)
    })
  })

  describe('重置操作', () => {
    it('reset 恢复初始状态', () => {
      const { result } = renderHook(() => useListState())
      
      act(() => {
        result.current.setPage(5)
        result.current.setSearch('test')
        result.current.setSort('name', 'desc')
        result.current.setTotal(100)
      })
      
      act(() => {
        result.current.reset()
      })
      
      expect(result.current.page).toBe(1)
      expect(result.current.search).toBe('')
      expect(result.current.sortKey).toBeUndefined()
      expect(result.current.sortOrder).toBeUndefined()
      expect(result.current.total).toBe(0)
    })
  })
})

