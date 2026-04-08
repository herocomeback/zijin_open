/**
 * Undo/Redo Hook
 * P2-3: 支持撤销/重做操作
 */
import { useState, useCallback, useRef } from 'react';

export interface UseUndoRedoOptions<T> {
  /** 最大历史记录数 */
  maxHistory?: number;
  /** 是否自动保存到 localStorage */
  persistKey?: string;
}

export interface UseUndoRedoResult<T> {
  /** 当前状态 */
  state: T;
  /** 设置新状态并记录历史 */
  setState: (newState: T | ((prev: T) => T)) => void;
  /** 撤销 */
  undo: () => void;
  /** 重做 */
  redo: () => void;
  /** 能否撤销 */
  canUndo: boolean;
  /** 能否重做 */
  canRedo: boolean;
  /** 历史记录数量 */
  historyLength: number;
  /** 当前历史位置 */
  historyIndex: number;
  /** 清除历史记录 */
  clearHistory: () => void;
  /** 重置到初始状态 */
  reset: (initialState: T) => void;
}

export function useUndoRedo<T>(
  initialState: T,
  options: UseUndoRedoOptions<T> = {}
): UseUndoRedoResult<T> {
  const { maxHistory = 50, persistKey } = options;

  // 从 localStorage 加载历史（如果有）
  const loadPersistedState = (): { history: T[]; index: number } | null => {
    if (!persistKey || typeof window === 'undefined') return null;
    try {
      const saved = localStorage.getItem(persistKey);
      if (saved) {
        const parsed = JSON.parse(saved);
        return {
          history: parsed.history || [initialState],
          index: typeof parsed.index === 'number' ? parsed.index : 0,
        };
      }
    } catch {
      // 忽略解析错误
    }
    return null;
  };

  const persisted = loadPersistedState();
  const [history, setHistory] = useState<T[]>(persisted?.history || [initialState]);
  const [currentIndex, setCurrentIndex] = useState(persisted?.index || 0);

  // 用于防抖保存
  const saveTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  // 保存到 localStorage（防抖）
  const persist = useCallback(
    (newHistory: T[], newIndex: number) => {
      if (!persistKey || typeof window === 'undefined') return;

      if (saveTimeoutRef.current) {
        clearTimeout(saveTimeoutRef.current);
      }

      saveTimeoutRef.current = setTimeout(() => {
        try {
          localStorage.setItem(
            persistKey,
            JSON.stringify({ history: newHistory, index: newIndex })
          );
        } catch {
          // 忽略存储错误
        }
      }, 500);
    },
    [persistKey]
  );

  const setState = useCallback(
    (newState: T | ((prev: T) => T)) => {
      setHistory((prevHistory) => {
        const currentState = prevHistory[currentIndex];
        const resolvedState =
          typeof newState === 'function'
            ? (newState as (prev: T) => T)(currentState)
            : newState;

        // 如果状态相同，不记录
        if (JSON.stringify(currentState) === JSON.stringify(resolvedState)) {
          return prevHistory;
        }

        // 裁剪历史：丢弃当前位置之后的记录
        const newHistory = prevHistory.slice(0, currentIndex + 1);
        newHistory.push(resolvedState);

        // 限制历史长度
        const trimmedHistory =
          newHistory.length > maxHistory
            ? newHistory.slice(newHistory.length - maxHistory)
            : newHistory;

        const newIndex = trimmedHistory.length - 1;
        setCurrentIndex(newIndex);
        persist(trimmedHistory, newIndex);

        return trimmedHistory;
      });
    },
    [currentIndex, maxHistory, persist]
  );

  const undo = useCallback(() => {
    if (currentIndex > 0) {
      const newIndex = currentIndex - 1;
      setCurrentIndex(newIndex);
      persist(history, newIndex);
    }
  }, [currentIndex, history, persist]);

  const redo = useCallback(() => {
    if (currentIndex < history.length - 1) {
      const newIndex = currentIndex + 1;
      setCurrentIndex(newIndex);
      persist(history, newIndex);
    }
  }, [currentIndex, history, persist]);

  const clearHistory = useCallback(() => {
    const current = history[currentIndex];
    setHistory([current]);
    setCurrentIndex(0);
    persist([current], 0);
  }, [history, currentIndex, persist]);

  const reset = useCallback(
    (newInitialState: T) => {
      setHistory([newInitialState]);
      setCurrentIndex(0);
      persist([newInitialState], 0);
    },
    [persist]
  );

  return {
    state: history[currentIndex],
    setState,
    undo,
    redo,
    canUndo: currentIndex > 0,
    canRedo: currentIndex < history.length - 1,
    historyLength: history.length,
    historyIndex: currentIndex,
    clearHistory,
    reset,
  };
}

/**
 * 键盘快捷键 Hook - 支持 Cmd+Z / Cmd+Shift+Z
 */
export function useUndoRedoKeyboard(
  undo: () => void,
  redo: () => void,
  canUndo: boolean,
  canRedo: boolean,
  enabled = true
) {
  useKeyboardShortcut(
    ['Meta+z', 'Control+z'],
    (e) => {
      if (!enabled) return;
      e.preventDefault();
      if (canUndo) undo();
    },
    [enabled, canUndo, undo]
  );

  useKeyboardShortcut(
    ['Meta+Shift+z', 'Control+Shift+z', 'Meta+y', 'Control+y'],
    (e) => {
      if (!enabled) return;
      e.preventDefault();
      if (canRedo) redo();
    },
    [enabled, canRedo, redo]
  );
}

// 内部使用的键盘快捷键 hook
function useKeyboardShortcut(
  keys: string[],
  callback: (e: KeyboardEvent) => void,
  deps: unknown[]
) {
  const callbackRef = useRef(callback);
  callbackRef.current = callback;

  useState(() => {
    if (typeof window === 'undefined') return;

    const handler = (e: KeyboardEvent) => {
      const pressed = buildKeyString(e);
      if (keys.some((k) => k.toLowerCase() === pressed.toLowerCase())) {
        callbackRef.current(e);
      }
    };

    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  });
}

function buildKeyString(e: KeyboardEvent): string {
  const parts: string[] = [];
  if (e.metaKey) parts.push('Meta');
  if (e.ctrlKey) parts.push('Control');
  if (e.shiftKey) parts.push('Shift');
  if (e.altKey) parts.push('Alt');
  parts.push(e.key);
  return parts.join('+');
}
