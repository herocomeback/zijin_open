'use client';

/**
 * 布局组件 - Header (顶部导航栏)
 */
import React from 'react';
import { useRouter } from 'next/navigation';
import { MoonIcon, SunIcon } from '@radix-ui/react-icons';
import { NotificationCenter } from './NotificationCenter';
import { Button } from '@/components/ui/Button';
import { logout } from '@/lib/api/auth/endpoints';
import { useTheme } from '@/components/providers/ThemeProvider';

export const Header: React.FC = () => {
  const router = useRouter();
  const [isLoggingOut, setIsLoggingOut] = React.useState(false);
  const { isDark, toggleTheme } = useTheme();

  const handleLogout = async () => {
    setIsLoggingOut(true);
    try {
      // 调用后端登出接口，清除服务器端 Session Cookie
      await logout();
    } catch {
      // 即使登出失败，也继续清除本地状态并重定向
      // 静默处理，因为我们无论如何都要重定向到登录页
    } finally {
      // 清除本地存储
      localStorage.removeItem('admin_token');
      localStorage.removeItem('dev-role-override');
      
      // 重定向到登录页
      router.push('/login');
    }
  };

  return (
    <header className="bg-white dark:bg-slate-900 border-b border-gray-200 dark:border-slate-800 p-4 transition-colors">
      <div className="flex justify-between items-center">
        <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100">紫金平台</h2>
        <div className="flex items-center space-x-3">
          <NotificationCenter />
          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label="切换主题"
            className="text-gray-600 dark:text-gray-100"
          >
            {isDark ? <SunIcon className="h-4 w-4" /> : <MoonIcon className="h-4 w-4" />}
          </Button>
          <span className="text-gray-600 dark:text-gray-300 text-sm">帝国管理员</span>
          <Button 
            variant="outline" 
            size="sm"
            onClick={handleLogout}
            disabled={isLoggingOut}
          >
            {isLoggingOut ? '登出中...' : '登出'}
          </Button>
        </div>
      </div>
    </header>
  );
};
