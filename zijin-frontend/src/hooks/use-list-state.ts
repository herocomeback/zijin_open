/**
 * Hook for managing list state (pagination, search, sort)
 * Provides unified interface across Runs/Plans/Agents pages
 */
import { useState, useCallback } from 'react';

export interface ListState {
  page: number;
  pageSize: number;
  total: number;
  search: string;
  sortKey?: string;
  sortOrder?: 'asc' | 'desc';
}

export function useListState(initialPageSize = 20) {
  const [state, setState] = useState<ListState>({
    page: 1,
    pageSize: initialPageSize,
    total: 0,
    search: '',
    sortKey: undefined,
    sortOrder: undefined,
  });

  const setPage = useCallback((page: number) => {
    setState((prev) => ({ ...prev, page }));
  }, []);

  const setSearch = useCallback((search: string) => {
    setState((prev) => ({ ...prev, search, page: 1 })); // Reset to page 1 when searching
  }, []);

  const setSort = useCallback((key: string, order: 'asc' | 'desc') => {
    setState((prev) => ({
      ...prev,
      sortKey: key,
      sortOrder: order,
      page: 1, // Reset to page 1 when sorting
    }));
  }, []);

  const setTotal = useCallback((total: number) => {
    setState((prev) => ({ ...prev, total }));
  }, []);

  const reset = useCallback(() => {
    setState({
      page: 1,
      pageSize: initialPageSize,
      total: 0,
      search: '',
      sortKey: undefined,
      sortOrder: undefined,
    });
  }, [initialPageSize]);

  return {
    ...state,
    setPage,
    setSearch,
    setSort,
    setTotal,
    reset,
  };
}
