/**
 * Sentry 浏览器端初始化配置
 * 包含：错误捕获、性能监控、自定义集成
 */
import * as Sentry from '@sentry/nextjs';
// 使用官方 Replay 集成（单独包）
import { Replay } from '@sentry/replay';

export function initSentry() {
  // 仅在浏览器端执行
  if (typeof window === 'undefined') return;

  // 如果已初始化，跳过（兼容不同 Sentry 版本 API）
  try {
    const anySentry: any = Sentry as any;
    const existingClient = anySentry.getCurrentHub?.().getClient?.();
    if (existingClient) return;
  } catch {}

  const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN;
  const environment = process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT || process.env.NODE_ENV || 'development';

  Sentry.init({
    dsn,
    environment,
    // ============ 性能监控 ============
    tracesSampleRate: environment === 'production' ? 0.05 : 0.1,
    // 捕获最大化：LCP, FID, CLS, 页面加载时间
    integrations: [
      new Replay({
        maskAllText: true,
        blockAllMedia: true,
      }) as any,
    ],
    // Replay 采样率
    replaysSessionSampleRate: environment === 'production' ? 0.01 : 0.1,
    replaysOnErrorSampleRate: environment === 'production' ? 0.1 : 1.0,

    // ============ 错误捕获 ============
    // 自动捕获 uncaught errors 和 promise rejections
    attachStacktrace: true,
    denyUrls: [
      // 忽略浏览器扩展错误
      /extensions\//i,
      /^chrome:\/\//i,
    ],

    // ============ 日志上下文 ============
    beforeSend(event, hint) {
      // 可在此过滤或修改事件
      // 例如：隐藏敏感信息
      return event;
    },

    // ============ 全局标签 ============
    // 默认添加的标签（在集成时可追加）
    initialScope: {
      tags: {
        app: 'zijin-frontend',
        module: 'unknown', // 将在具体使用点覆盖
      },
    },
  });

  // ============ 全局配置 ============
  // 设置用户信息（如果有认证）
  const token = typeof localStorage !== 'undefined' ? localStorage.getItem('admin_token') : null;
  if (token) {
    // 不建议在 Sentry 中暴露 token；仅记录"已认证"状态
    Sentry.setUser({
      id: 'authenticated',
      username: 'admin',
    });
  }
}
