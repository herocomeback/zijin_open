'use client';

import React, { useEffect, useRef, useState } from 'react';
import { useGlobalStore } from '@/store/zustand';
import { Button } from '@/components/ui/Button';

function useClickOutside<T extends HTMLElement>(callback: () => void) {
  const ref = useRef<T>(null);

  useEffect(() => {
    function handleClick(event: MouseEvent) {
      if (!ref.current) return;
      if (!ref.current.contains(event.target as Node)) {
        callback();
      }
    }
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, [callback]);

  return ref;
}

export const NotificationCenter: React.FC = () => {
  const notifications = useGlobalStore((state) => state.notifications);
  const markRead = useGlobalStore((state) => state.markNotificationRead);
  const remove = useGlobalStore((state) => state.removeNotification);
  const clearAll = useGlobalStore((state) => state.clearNotifications);

  const [open, setOpen] = useState(false);
  const unreadCount = notifications.filter((item) => !item.read).length;

  const panelRef = useClickOutside<HTMLDivElement>(() => setOpen(false));

  const handleToggle = () => {
    setOpen((prev) => !prev);
  };

  const handleMarkAllRead = () => {
    notifications.forEach((notification) => {
      if (!notification.read) {
        markRead(notification.id);
      }
    });
  };

  return (
    <div className="relative">
      <Button
        type="button"
        variant="ghost"
        className="relative h-10 w-10 rounded-full border border-gray-200"
        onClick={handleToggle}
      >
        <span className="sr-only">通知</span>
        <span className="text-xl" aria-hidden>
          🔔
        </span>
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-red-600 px-1 text-xs font-semibold text-white">
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </Button>

      {open && (
        <div
          ref={panelRef}
          className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white shadow-2xl z-50"
        >
          <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
            <div>
              <p className="text-sm font-semibold text-slate-900">通知中心</p>
              <p className="text-xs text-gray-500">
                {unreadCount > 0 ? `${unreadCount} 条未读` : '所有通知已读'}
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="ghost" size="sm" onClick={handleMarkAllRead} disabled={!notifications.length}>
                全部已读
              </Button>
              <Button variant="ghost" size="sm" onClick={clearAll} disabled={!notifications.length}>
                清空
              </Button>
            </div>
          </div>

          {notifications.length === 0 ? (
            <div className="px-4 py-6 text-center text-sm text-gray-500">暂无通知</div>
          ) : (
            <ul className="max-h-80 overflow-y-auto divide-y divide-slate-100">
              {notifications.map((notification) => (
                <li
                  key={notification.id}
                  className={`px-4 py-3 text-sm ${notification.read ? 'bg-white' : 'bg-slate-50'}`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-slate-900">{notification.title}</p>
                      {notification.description && (
                        <p className="text-xs text-gray-600 mt-1">{notification.description}</p>
                      )}
                      <p className="text-[11px] text-gray-400 mt-1">
                        {new Date(notification.createdAt).toLocaleString('zh-CN')}
                      </p>
                    </div>
                    <div className="flex flex-col gap-1">
                      {!notification.read && (
                        <button
                          type="button"
                          className="text-xs text-blue-600 hover:underline"
                          onClick={() => markRead(notification.id)}
                        >
                          已读
                        </button>
                      )}
                      <button
                        type="button"
                        className="text-xs text-gray-400 hover:text-red-600"
                        onClick={() => remove(notification.id)}
                      >
                        ✕
                      </button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};
