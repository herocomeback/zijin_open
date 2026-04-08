/**
 * Next.js API 代理路由
 * 将 /api/v1/* 请求转发到后端
 * 在 Docker 内部，使用 'backend' 服务名作为 DNS
 */

import { NextResponse } from 'next/server';

const BACKEND_URL = process.env.BACKEND_URL || 'http://backend:8000';

export async function GET(
  request: Request,
  { params }: { params: { slug: string[] } }
) {
  return proxyRequest(request, params.slug);
}

export async function POST(
  request: Request,
  { params }: { params: { slug: string[] } }
) {
  return proxyRequest(request, params.slug);
}

export async function PUT(
  request: Request,
  { params }: { params: { slug: string[] } }
) {
  return proxyRequest(request, params.slug);
}

export async function PATCH(
  request: Request,
  { params }: { params: { slug: string[] } }
) {
  return proxyRequest(request, params.slug);
}

export async function DELETE(
  request: Request,
  { params }: { params: { slug: string[] } }
) {
  return proxyRequest(request, params.slug);
}

async function proxyRequest(request: Request, pathSegments: string[]) {
  const path = pathSegments.join('/');
  const backendUrl = `${BACKEND_URL}/api/v1/${path}`;

  // 保留 query 参数
  const url = new URL(request.url);
  const finalUrl = url.search ? `${backendUrl}${url.search}` : backendUrl;
  
  // 调试：如果是 playground 请求，添加特殊响应头
  if (path.includes('playground')) {
    console.error('[API Proxy] Playground request detected:', {
      method: request.method,
      path,
      finalUrl,
    });
  }

  const body = request.method !== 'GET' && request.method !== 'HEAD' ? await request.text() : undefined;

  // 转发请求头，包括 Cookie 和 Authorization
  const headers = new Headers();
  headers.set('Content-Type', 'application/json');

  // 转发 Cookie 头部（重要：用于会话认证）
  const cookieHeader = request.headers.get('cookie');
  if (cookieHeader) {
    headers.set('Cookie', cookieHeader);
  }

  // 转发 Authorization 头部（用于 Bearer token 认证）
  const authHeader = request.headers.get('authorization');
  if (authHeader) {
    headers.set('Authorization', authHeader);
  }

  const response = await fetch(finalUrl, {
    method: request.method,
    headers,
    body,
  });

  // 检查是否是流式响应（SSE）
  const contentType = response.headers.get('content-type');
  const isStreaming = contentType?.includes('text/event-stream') || 
                      contentType?.includes('application/stream+json') ||
                      path.includes('playground') && url.searchParams.get('stream') === 'true';

  // 对于流式响应，直接透传流
  if (isStreaming && response.body) {
    // 创建透传流
    const stream = new ReadableStream({
      async start(controller) {
        const reader = response.body!.getReader();
        
        try {
          while (true) {
            const { done, value } = await reader.read();
            if (done) {
              controller.close();
              break;
            }
            controller.enqueue(value);
          }
        } catch (error) {
          console.error('[API Proxy] Stream error:', error);
          try {
            controller.error(error);
          } catch (e) {
            // 如果 controller 已经关闭，忽略错误
          }
        }
      },
      cancel() {
        // 如果客户端取消，也取消后端流
        if (response.body) {
          response.body.cancel().catch(() => {
            // 忽略取消错误
          });
        }
      },
    });

    // 复制响应头（排除可能冲突的头部）
    const headers = new Headers();
    response.headers.forEach((value, key) => {
      const lowerKey = key.toLowerCase();
      // 跳过一些可能冲突的头部
      if (lowerKey !== 'content-encoding' && 
          lowerKey !== 'transfer-encoding' &&
          lowerKey !== 'content-length') {
        headers.set(key, value);
      }
    });
    
    // 确保设置正确的 Content-Type
    if (!headers.has('Content-Type')) {
      headers.set('Content-Type', contentType || 'text/event-stream');
    }
    
    // 确保设置流式响应所需的头部
    headers.set('Cache-Control', 'no-cache');
    headers.set('X-Accel-Buffering', 'no');

    return new NextResponse(stream, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  }

  // 对于 204 No Content，使用 null body
  const isNoContent = response.status === 204;
  const responseBody = isNoContent ? null : await response.text();

  // 使用 NextResponse 来正确处理 Set-Cookie 头部
  const nextResponse = new NextResponse(responseBody, {
    status: response.status,
    statusText: response.statusText,
  });

  // 复制所有响应头部到 NextResponse
  response.headers.forEach((value, key) => {
    nextResponse.headers.append(key, value);
  });

  return nextResponse;
}
