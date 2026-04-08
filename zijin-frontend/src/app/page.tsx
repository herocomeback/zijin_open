/**
 * 前端应用根页面 - 重定向到 Dashboard
 */
import { redirect } from 'next/navigation';

export default function HomePage() {
  redirect('/dashboard');
}
