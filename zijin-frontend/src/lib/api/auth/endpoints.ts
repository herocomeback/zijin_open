/**
 * Auth API 端点封装
 * 用户认证与授权相关接口
 */

import { makeRequest } from './client';

export interface CurrentUserResponse {
  role: 'admin' | 'user';
  email?: string;
  name?: string;
}

export interface LoginRequest {
  username: string;
  password: string;
  mode?: 'cookie' | 'token';
}

export interface LoginResponse {
  message: string;
  role: string;
  email?: string;
  name?: string;
  token?: string;
}

/**
 * 用户登录
 * 调用 POST /auth/login
 *
 * @param username - 用户名
 * @param password - 密码
 * @param mode - 认证模式 ('cookie' | 'token')，默认为 'cookie'
 *
 * @returns 登录响应，包含用户信息和可选的 token
 */
export async function login(
  username: string,
  password: string,
  mode: 'cookie' | 'token' = 'cookie',
): Promise<LoginResponse> {
  return makeRequest<LoginResponse>('POST', '/login', {
    body: { username, password, mode },
  });
}

/**
 * 获取当前用户信息
 * 调用 GET /auth/me
 *
 * 返回当前登录用户的角色与基本信息
 * 若未登录，后端返回 401，Hook 会处理为 null role
 */
export async function getCurrentUser(): Promise<CurrentUserResponse> {
  return makeRequest<CurrentUserResponse>('GET', '/me');
}

/**
 * 登出
 * 调用 POST /auth/logout
 *
 * 清除服务器侧 Session/Cookie
 */
export async function logout(): Promise<void> {
  return makeRequest<void>('POST', '/logout');
}
