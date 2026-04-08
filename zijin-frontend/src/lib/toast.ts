/**
 * Toast 工具 - 统一的错误/成功提示
 * 基于 sonner 实现
 */
import { toast as sonnerToast } from 'sonner';
import { GatewayAdminError } from './api/gateway-admin/client';

import { RegistryError } from './api/registry/client';

/**
 * 将 GatewayAdminError 转换为友好的 toast 消息
 */
export function showErrorToast(error: unknown, fallbackMessage = '操作失败') {
  if (error instanceof GatewayAdminError) {
    const title = `错误 ${error.code}`;
    let message = error.message;

    // 如果有 retry_after，添加重试提示
    if (error.retry_after) {
      message += `\n\n请等待 ${error.retry_after} 秒后重试`;
    }

    sonnerToast.error(title, {
      description: message,
      duration: 5000,
    });
  } else if (error instanceof RegistryError) {
    // 处理 RegistryError，特别是删除 Agent 时的依赖错误
    let title = '操作失败';
    let description = error.message;

    // 如果是删除 Agent 的错误，且包含 detail 信息（被 Plans 使用）
    if (error.status === 400 && error.detail) {
      // FastAPI 返回的 detail 可能是字符串，也可能是对象
      let detailStr: string;
      if (typeof error.detail === 'string') {
        detailStr = error.detail;
      } else if (error.detail && typeof error.detail === 'object' && 'detail' in error.detail) {
        detailStr = String(error.detail.detail);
      } else {
        detailStr = JSON.stringify(error.detail);
      }
      
      // 检查是否是"被 Plans 使用"的错误
      // 匹配格式：Cannot delete agent: it is used in 7 plan(s): plan1, plan2, ...
      if (detailStr.includes('used in') && detailStr.includes('plan(s)')) {
        title = '无法删除代理';
        // 提取 Plan 列表
        const planMatch = detailStr.match(/used in (\d+) plan\(s\): (.+)/);
        if (planMatch) {
          const planCount = planMatch[1];
          const planNamesStr = planMatch[2];
          const planNames = planNamesStr.split(', ').slice(0, 5); // 最多显示5个
          const totalPlans = parseInt(planCount);
          description = `该代理正在被 ${planCount} 个计划使用，无法删除。\n\n使用的计划：${planNames.join('、')}${totalPlans > 5 ? ' 等' : ''}\n\n请先修改或删除这些计划，然后再删除代理。`;
        } else {
          // 如果正则匹配失败，直接显示原始错误信息
          description = detailStr;
        }
      } else {
        // 其他 400 错误，显示 detail
        description = detailStr;
      }
    }

    sonnerToast.error(title, {
      description,
      duration: 8000, // 错误信息较长，延长显示时间
    });
  } else if (error instanceof Error) {
    sonnerToast.error('操作失败', {
      description: error.message,
      duration: 5000,
    });
  } else {
    sonnerToast.error('操作失败', {
      description: fallbackMessage,
      duration: 5000,
    });
  }
}

/**
 * 显示成功提示
 */
export function showSuccessToast(message: string, description?: string) {
  sonnerToast.success(message, {
    description,
    duration: 3000,
  });
}

/**
 * 显示警告提示
 */
export function showWarningToast(message: string, description?: string) {
  sonnerToast.warning(message, {
    description,
    duration: 4000,
  });
}

/**
 * 显示信息提示
 */
export function showInfoToast(message: string, description?: string) {
  sonnerToast.info(message, {
    description,
    duration: 3000,
  });
}
