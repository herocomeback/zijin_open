/**
 * Meta-Agent 决策列表页面
 * 这个页面用于处理 Next.js RSC 请求，避免 404 错误
 * 实际的决策列表在 Meta-Agent 主页面的 "决策日志" Tab 中显示
 * 
 * 注意：这是一个服务器组件，用于处理 RSC 请求
 * 客户端重定向在客户端组件中处理
 */
import { redirect } from 'next/navigation';

export default function MetaAgentDecisionsPage() {
  // 服务器端重定向到 Meta-Agent 主页面
  redirect('/meta-agent');
}

