/**
 * 无障碍访问工具和 Hooks
 * P2-2: 增强键盘导航和屏幕阅读器支持
 */
import { useCallback, useEffect, useRef } from 'react';

/**
 * 键盘导航 Hook - 支持列表/网格的方向键导航
 */
export interface UseKeyboardNavigationOptions {
  /** 是否启用 */
  enabled?: boolean;
  /** 列表项数量 */
  itemCount: number;
  /** 当前选中的索引 */
  currentIndex: number;
  /** 选择项回调 */
  onSelect: (index: number) => void;
  /** 激活项回调（Enter 键） */
  onActivate?: (index: number) => void;
  /** 是否循环导航 */
  loop?: boolean;
  /** 网格模式：每行的列数（用于左右导航） */
  columns?: number;
}

export function useKeyboardNavigation({
  enabled = true,
  itemCount,
  currentIndex,
  onSelect,
  onActivate,
  loop = true,
  columns,
}: UseKeyboardNavigationOptions) {
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (!enabled || itemCount === 0) return;

      const isGrid = columns && columns > 1;

      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault();
          if (isGrid) {
            // 网格模式：下移一行
            const nextRow = currentIndex + columns;
            if (nextRow < itemCount) {
              onSelect(nextRow);
            } else if (loop) {
              onSelect(currentIndex % columns);
            }
          } else {
            // 列表模式：下移一项
            if (currentIndex < itemCount - 1) {
              onSelect(currentIndex + 1);
            } else if (loop) {
              onSelect(0);
            }
          }
          break;

        case 'ArrowUp':
          e.preventDefault();
          if (isGrid) {
            const prevRow = currentIndex - columns;
            if (prevRow >= 0) {
              onSelect(prevRow);
            } else if (loop) {
              const lastRowStart = Math.floor((itemCount - 1) / columns) * columns;
              onSelect(Math.min(lastRowStart + (currentIndex % columns), itemCount - 1));
            }
          } else {
            if (currentIndex > 0) {
              onSelect(currentIndex - 1);
            } else if (loop) {
              onSelect(itemCount - 1);
            }
          }
          break;

        case 'ArrowRight':
          if (isGrid) {
            e.preventDefault();
            const nextCol = currentIndex + 1;
            const currentRow = Math.floor(currentIndex / columns);
            const nextRow = Math.floor(nextCol / columns);
            if (nextCol < itemCount && currentRow === nextRow) {
              onSelect(nextCol);
            } else if (loop && currentRow === nextRow) {
              onSelect(currentRow * columns);
            }
          }
          break;

        case 'ArrowLeft':
          if (isGrid) {
            e.preventDefault();
            const prevCol = currentIndex - 1;
            const currentRow = Math.floor(currentIndex / columns);
            const prevRow = Math.floor(prevCol / columns);
            if (prevCol >= 0 && currentRow === prevRow) {
              onSelect(prevCol);
            } else if (loop) {
              const rowEnd = Math.min((currentRow + 1) * columns - 1, itemCount - 1);
              onSelect(rowEnd);
            }
          }
          break;

        case 'Enter':
        case ' ':
          e.preventDefault();
          onActivate?.(currentIndex);
          break;

        case 'Home':
          e.preventDefault();
          onSelect(0);
          break;

        case 'End':
          e.preventDefault();
          onSelect(itemCount - 1);
          break;
      }
    },
    [enabled, itemCount, currentIndex, onSelect, onActivate, loop, columns]
  );

  useEffect(() => {
    if (!enabled) return;
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [enabled, handleKeyDown]);
}

/**
 * 焦点陷阱 Hook - 用于模态框等需要限制焦点范围的场景
 */
export function useFocusTrap(enabled = true) {
  const containerRef = useRef<HTMLDivElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!enabled || !containerRef.current) return;

    // 保存之前聚焦的元素
    previousFocusRef.current = document.activeElement as HTMLElement;

    // 获取容器内所有可聚焦元素
    const getFocusableElements = () => {
      if (!containerRef.current) return [];
      return Array.from(
        containerRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      );
    };

    // 聚焦到第一个可聚焦元素
    const focusableElements = getFocusableElements();
    if (focusableElements.length > 0) {
      focusableElements[0].focus();
    }

    // 处理 Tab 键
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Tab') return;

      const focusableElements = getFocusableElements();
      if (focusableElements.length === 0) return;

      const firstElement = focusableElements[0];
      const lastElement = focusableElements[focusableElements.length - 1];

      if (e.shiftKey) {
        // Shift+Tab
        if (document.activeElement === firstElement) {
          e.preventDefault();
          lastElement.focus();
        }
      } else {
        // Tab
        if (document.activeElement === lastElement) {
          e.preventDefault();
          firstElement.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      // 恢复之前聚焦的元素
      previousFocusRef.current?.focus();
    };
  }, [enabled]);

  return containerRef;
}

/**
 * 实时区域 Hook - 用于屏幕阅读器播报动态内容
 */
export function useLiveRegion() {
  const regionRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    // 创建实时区域元素
    const region = document.createElement('div');
    region.setAttribute('role', 'status');
    region.setAttribute('aria-live', 'polite');
    region.setAttribute('aria-atomic', 'true');
    region.className = 'sr-only'; // 视觉隐藏
    region.style.cssText =
      'position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;';
    document.body.appendChild(region);
    regionRef.current = region;

    return () => {
      region.remove();
    };
  }, []);

  const announce = useCallback((message: string, priority: 'polite' | 'assertive' = 'polite') => {
    if (!regionRef.current) return;
    regionRef.current.setAttribute('aria-live', priority);
    // 清空后重新设置，确保屏幕阅读器能够播报
    regionRef.current.textContent = '';
    requestAnimationFrame(() => {
      if (regionRef.current) {
        regionRef.current.textContent = message;
      }
    });
  }, []);

  return { announce };
}

/**
 * 跳过导航链接 Hook - 允许键盘用户跳过重复导航
 */
export function useSkipLink(targetId: string) {
  const handleClick = useCallback(
    (e: React.MouseEvent | React.KeyboardEvent) => {
      e.preventDefault();
      const target = document.getElementById(targetId);
      if (target) {
        target.setAttribute('tabindex', '-1');
        target.focus();
        target.scrollIntoView({ behavior: 'smooth' });
      }
    },
    [targetId]
  );

  return { onClick: handleClick, onKeyDown: handleClick };
}

/**
 * 可访问性工具函数
 */

/** 生成唯一 ID（用于 aria-labelledby 等） */
let idCounter = 0;
export function generateA11yId(prefix = 'a11y'): string {
  return `${prefix}-${++idCounter}`;
}

/** 判断用户是否在使用键盘导航 */
export function useIsKeyboardUser() {
  const isKeyboardRef = useRef(false);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Tab') {
        isKeyboardRef.current = true;
        document.body.classList.add('keyboard-user');
      }
    };

    const handleMouseDown = () => {
      isKeyboardRef.current = false;
      document.body.classList.remove('keyboard-user');
    };

    document.addEventListener('keydown', handleKeyDown);
    document.addEventListener('mousedown', handleMouseDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      document.removeEventListener('mousedown', handleMouseDown);
    };
  }, []);

  return isKeyboardRef;
}

/**
 * 高对比度模式检测
 */
export function useHighContrastMode() {
  const mediaQuery =
    typeof window !== 'undefined'
      ? window.matchMedia('(prefers-contrast: more)')
      : null;

  const getInitialState = () => mediaQuery?.matches ?? false;

  const subscribe = useCallback(
    (callback: () => void) => {
      mediaQuery?.addEventListener('change', callback);
      return () => mediaQuery?.removeEventListener('change', callback);
    },
    [mediaQuery]
  );

  // 简单的状态管理
  const isHighContrast = getInitialState();

  return isHighContrast;
}

/**
 * 减少动画偏好检测
 */
export function usePrefersReducedMotion() {
  const mediaQuery =
    typeof window !== 'undefined'
      ? window.matchMedia('(prefers-reduced-motion: reduce)')
      : null;

  return mediaQuery?.matches ?? false;
}
