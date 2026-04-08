/**
 * Gateway API 错误代码与用户文案映射
 * 集中管理所有错误提示，确保一致性
 */

export const GATEWAY_ERROR_MESSAGES: Record<string, string> = {
  // 认证与授权
  UNAUTHORIZED: "未授权，请检查凭证或重新登录",
  FORBIDDEN: "无权限访问此资源",
  INVALID_TOKEN: "令牌无效或已过期",

  // 验证错误
  VALIDATION_ERROR: "请求参数格式错误",
  INVALID_MODEL: "选择的模型不存在或已禁用",
  INVALID_CREDENTIAL: "凭证不存在或已禁用",
  INVALID_QUOTA: "配额信息无效",
  INVALID_MONTH: "月份格式错误，应为 YYYY-MM",
  INVALID_ENDPOINT: "端点路径无效",

  // 资源冲突
  CONFLICT: "资源已存在，无法创建重复项",
  CREDENTIAL_EXISTS: "该凭证名称已存在，请使用不同的名称",
  MODEL_EXISTS: "该模型已存在",
  QUOTA_EXISTS: "该月份的配额已存在",

  // 资源不存在
  NOT_FOUND: "请求的资源不存在",
  MODEL_NOT_FOUND: "模型不存在",
  CREDENTIAL_NOT_FOUND: "凭证不存在",
  QUOTA_NOT_FOUND: "配额不存在",

  // OpenAI API 错误
  OPENAI_RATE_LIMIT: "OpenAI API 请求过于频繁，请稍后重试",
  OPENAI_QUOTA_EXCEEDED: "OpenAI 账户配额已超限",
  OPENAI_API_ERROR: "OpenAI API 调用失败，请检查凭证和网络",
  OPENAI_TIMEOUT: "OpenAI API 响应超时，请重试",
  OPENAI_INVALID_REQUEST: "请求参数对 OpenAI 无效",

  // 网络与超时
  TIMEOUT: "请求超时，请重试",
  NETWORK_ERROR: "网络连接失败，请检查网络设置",
  CONNECTION_RESET: "连接被重置，请重试",

  // 服务端错误
  INTERNAL_ERROR: "服务器内部错误，请稍后重试",
  DATABASE_ERROR: "数据库操作失败，请稍后重试",
  ENCRYPTION_ERROR: "加密操作失败，请联系管理员",

  // 流式与处理
  STREAM_INTERRUPTED: "数据流中断，请重新连接",
  STREAM_TIMEOUT: "数据流超时，请重新连接",

  // 默认
  UNKNOWN_ERROR: "未知错误，请稍后重试",
};

/**
 * 根据错误码返回用户友好的错误消息
 * @param code - 错误代码
 * @param detail - 详细信息（可选，会追加到消息后）
 * @returns 用户友好的错误消息
 */
export function getErrorMessage(code: string, detail?: string): string {
  let message = GATEWAY_ERROR_MESSAGES[code] || GATEWAY_ERROR_MESSAGES.UNKNOWN_ERROR;

  if (detail) {
    message += ` (${detail})`;
  }

  return message;
}

/**
 * 解析 HTTP 状态码与错误响应体，返回用户消息
 * @param status - HTTP 状态码
 * @param data - 错误响应体 { code, message, detail }
 * @returns 用户友好的错误消息
 */
export function parseGatewayError(
  status: number,
  data: { code?: string; message?: string; detail?: any }
): string {
  const { code, message, detail } = data;

  // 优先使用映射表
  if (code && GATEWAY_ERROR_MESSAGES[code]) {
    return getErrorMessage(code, typeof detail === "string" ? detail : undefined);
  }

  // 其次使用服务端的 message
  if (message) {
    return message;
  }

  // 最后使用 HTTP 状态码
  switch (status) {
    case 400:
      return "请求参数错误";
    case 401:
      return "未授权，请重新登录";
    case 403:
      return "无权限访问此资源";
    case 404:
      return "请求的资源不存在";
    case 409:
      return "资源冲突，可能已存在";
    case 429:
      return "请求过于频繁，请稍后重试";
    case 500:
      return "服务器错误，请稍后重试";
    case 502:
      return "网关错误，请稍后重试";
    case 503:
      return "服务暂时不可用，请稍后重试";
    default:
      return "网络请求失败，请稍后重试";
  }
}

/**
 * 错误分类（用于不同的 UI 表现）
 */
export enum ErrorSeverity {
  INFO = "info",      // 信息提示
  WARNING = "warning",  // 警告
  ERROR = "error",    // 错误
  FATAL = "fatal",    // 致命错误（通常需要重新登录或重新加载）
}

/**
 * 根据错误码判断严重等级
 */
export function getErrorSeverity(code: string): ErrorSeverity {
  const fatalCodes = ["UNAUTHORIZED", "FORBIDDEN", "INTERNAL_ERROR"];
  const warningCodes = ["CONFLICT", "QUOTA_EXCEEDED", "RATE_LIMIT"];

  if (fatalCodes.includes(code)) return ErrorSeverity.FATAL;
  if (warningCodes.includes(code)) return ErrorSeverity.WARNING;

  return ErrorSeverity.ERROR;
}

/**
 * 是否应该显示详细错误信息（针对开发环境）
 */
export function shouldShowDetailedError(): boolean {
  return process.env.NODE_ENV === "development";
}
