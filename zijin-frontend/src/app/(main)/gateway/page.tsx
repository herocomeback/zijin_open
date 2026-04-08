/**
 * Gateway 入口页面
 * 重定向到 credentials 页面（默认页面）
 */
'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

export default function GatewayPage() {
  const router = useRouter();

  useEffect(() => {
    // 重定向到凭证管理页面（作为默认入口）
    router.replace('/gateway/credentials');
  }, [router]);

  return (
    <div className="flex items-center justify-center h-full">
      <div className="text-center">
        <p className="text-muted-foreground">正在跳转到凭证管理...</p>
      </div>
    </div>
  );
}

