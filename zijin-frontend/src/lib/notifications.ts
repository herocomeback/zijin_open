'use client';

import { useGlobalStore, type NotificationType } from '@/store/zustand';

let notificationCounter = 0;

export function pushNotification(params: {
  title: string;
  description?: string;
  type?: NotificationType;
}) {
  const { addNotification } = useGlobalStore.getState();
  const id = `notif-${Date.now()}-${notificationCounter++}`;
  addNotification({
    id,
    title: params.title,
    description: params.description,
    type: params.type ?? 'info',
    createdAt: new Date().toISOString(),
    read: false,
  });
}
