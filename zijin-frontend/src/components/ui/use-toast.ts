"use client"

/**
 * Toast Hook - 使用 sonner 提供 Toast 通知
 * 兼容 shadcn/ui toast 接口
 */
import { toast as sonnerToast } from "sonner"

type ToastProps = {
  title?: string
  description?: string
  variant?: "default" | "destructive"
}

export function useToast() {
  const toast = ({ title, description, variant }: ToastProps) => {
    const message = title || description || ""
    const details = title && description ? description : undefined
    
    if (variant === "destructive") {
      sonnerToast.error(message, { description: details })
    } else {
      sonnerToast(message, { description: details })
    }
  }

  return { toast }
}
