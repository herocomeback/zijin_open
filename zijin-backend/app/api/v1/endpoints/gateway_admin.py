"""
Gateway Admin API - 反向代理至 llm-gateway 服务
"""
import asyncio
import json
import logging
from typing import Any, Dict, Optional
from fastapi import APIRouter, Request, Response, status, Query, Depends
from fastapi.responses import StreamingResponse
import httpx
import sentry_sdk

from app.config import settings
from app.core.errors import AppException
from app.api.v1.deps import require_admin, get_or_create_request_id

logger = logging.getLogger(__name__)


router = APIRouter(
    dependencies=[Depends(require_admin)]  # 为整个 router 应用 Admin 保护
)

# 单例 AsyncClient，在应用启动/关闭时创建/销毁
_gateway_client: Optional[httpx.AsyncClient] = None
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


async def init_gateway_client():
    """应用启动时初始化 HTTP 客户端"""
    global _gateway_client
    logger.info("Initializing Gateway HTTP client...")
    _gateway_client = httpx.AsyncClient(timeout=settings.GATEWAY_REQUEST_TIMEOUT)
    logger.info("Gateway HTTP client initialized successfully")


async def close_gateway_client():
    """应用关闭时清理 HTTP 客户端"""
    global _gateway_client
    if _gateway_client:
        await _gateway_client.aclose()


def _should_retry_status(status_code: int) -> bool:
    """决定是否在 429/5xx 时进行重试"""
    return status_code in RETRYABLE_STATUS_CODES or 500 <= status_code < 600


async def _sleep_before_retry(
    method: str,
    path: str,
    attempt: int,
    delay_seconds: float,
    reason: str,
) -> None:
    """记录重试信息并按需退避"""
    sentry_sdk.add_breadcrumb(
        category="gateway.retry",
        message=f"Retrying {method} {path}",
        level="info",
        data={
            "attempt": attempt,
            "delay_seconds": delay_seconds,
            "reason": reason,
        },
    )
    if delay_seconds > 0:
        await asyncio.sleep(delay_seconds)


async def call_gateway(
    method: str,
    path: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    stream: bool = False,
):
    """
    调用 llm-gateway 服务的通用函数

    Args:
        method: HTTP 方法 (GET, POST, PUT, PATCH, DELETE)
        path: 请求路径（相对于 LLM_GATEWAY_BASE_URL）
        params: 查询参数
        json_data: JSON 请求体
        headers: 额外的请求头
        stream: 是否流式返回响应

    Returns:
        stream=True 时: 返回异步上下文管理器 (httpx.StreamContextManager)
        stream=False 时: 返回 tuple (status_code, response_json)

    Raises:
        AppException: 网络错误或下游服务错误
    """
    if _gateway_client is None:
        raise AppException(
            code="GATEWAY_NOT_INITIALIZED",
            message="Gateway 客户端未初始化",
            detail=None,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # 组装 URL
    url = f"{settings.LLM_GATEWAY_BASE_URL}{path}"

    # 组装请求头
    req_headers = headers or {}
    # 注入下游 token（如果配置了）；否则保留上游透传的 Authorization（由各端点收集）
    if settings.LLM_GATEWAY_ADMIN_TOKEN:
        req_headers["Authorization"] = f"Bearer {settings.LLM_GATEWAY_ADMIN_TOKEN}"

    # 流式返回直接转发，不做重试
    # httpx.AsyncClient.stream() 返回的是异步上下文管理器，不能直接 await
    if stream:
        return _gateway_client.stream(
            method,
            url,
            params=params,
            json=json_data,
            headers=req_headers,
        )

    retries_remaining = max(0, settings.GATEWAY_REQUEST_RETRIES)
    retry_attempt = 0
    backoff = max(0.0, settings.GATEWAY_RETRY_BACKOFF_SECONDS)
    max_backoff = max(backoff, settings.GATEWAY_RETRY_BACKOFF_MAX_SECONDS)

    while True:
        try:
            response = await _gateway_client.request(
                method,
                url,
                params=params,
                json=json_data,
                headers=req_headers,
            )
            if response.status_code >= 400:
                if _should_retry_status(response.status_code) and retries_remaining > 0:
                    await _sleep_before_retry(
                        method,
                        path,
                        retry_attempt + 1,
                        backoff,
                        f"status={response.status_code}",
                    )
                    retry_attempt += 1
                    retries_remaining -= 1
                    if backoff > 0:
                        backoff = min(backoff * 2, max_backoff if max_backoff > 0 else backoff)
                    continue

                try:
                    error_json = response.json()
                except Exception:
                    error_json = {
                        "code": f"HTTP_{response.status_code}",
                        "message": response.reason_phrase or "Gateway Error",
                        "detail": response.text[:200],
                    }

                sentry_sdk.add_breadcrumb(
                    category="gateway.error",
                    message=f"Gateway {method} {path} returned {response.status_code}",
                    level="warning",
                    data={
                        "method": method,
                        "path": path,
                        "status_code": response.status_code,
                        "error_code": error_json.get("code"),
                        "error_message": error_json.get("message"),
                    },
                )

                # 处理 detail 字段：如果是列表或字典，转换为字符串
                detail = error_json.get("detail")
                if detail is not None:
                    if isinstance(detail, (list, dict)):
                        import json
                        detail = json.dumps(detail, ensure_ascii=False)
                    elif not isinstance(detail, str):
                        detail = str(detail)

                raise AppException(
                    code=error_json.get("code", f"HTTP_{response.status_code}"),
                    message=error_json.get("message", response.reason_phrase or "Error"),
                    detail=detail,
                    status_code=response.status_code,
                )

            return response.status_code, response.json() if response.text else None
        except httpx.RequestError as e:
            if retries_remaining > 0:
                await _sleep_before_retry(
                    method,
                    path,
                    retry_attempt + 1,
                    backoff,
                    f"error={type(e).__name__}",
                )
                retry_attempt += 1
                retries_remaining -= 1
                if backoff > 0:
                    backoff = min(backoff * 2, max_backoff if max_backoff > 0 else backoff)
                continue

            sentry_sdk.add_breadcrumb(
                category="gateway.network_error",
                message=f"Gateway request failed: {str(e)[:100]}",
                level="error",
                data={
                    "method": method,
                    "path": path,
                    "error_type": type(e).__name__,
                },
            )

            raise AppException(
                code="GATEWAY_REQUEST_FAILED",
                message="Gateway 请求失败",
                detail=str(e)[:200],
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        except AppException:
            raise
        except Exception as e:
            sentry_sdk.add_breadcrumb(
                category="gateway.error",
                message=f"Unexpected error: {str(e)[:100]}",
                level="error",
                data={
                    "method": method,
                    "path": path,
                    "error_type": type(e).__name__,
                },
            )

            raise AppException(
                code="GATEWAY_ERROR",
                message="Gateway 处理异常",
                detail=str(e)[:200],
                status_code=status.HTTP_502_BAD_GATEWAY,
            )


# 需要透传给下游的请求头收集
def _collect_forward_headers(request: Request) -> Dict[str, str]:
    """收集需要向下游透传的请求头

    - X-Request-Id：链路追踪 ID（自动生成或来自上游）
    - Idempotency-Key：写操作的幂等保障
    - Authorization：仅当未配置 LLM_GATEWAY_ADMIN_TOKEN 时透传上游的 Authorization
    """
    headers: Dict[str, str] = {}

    # 1. 获取或生成 Request ID 用于链路追踪
    request_id = get_or_create_request_id(request)
    headers["X-Request-Id"] = request_id

    # 2. 透传幂等键（如果存在）
    if idempotency_key := request.headers.get("Idempotency-Key"):
        headers["Idempotency-Key"] = idempotency_key

    # 3. Authorization 透传（条件：未配置下游 token 时）
    if not settings.LLM_GATEWAY_ADMIN_TOKEN:
        if auth := request.headers.get("Authorization"):
            headers["Authorization"] = auth

    return headers


# ============ 1. Models 端点 ============


@router.get("/models")
async def list_models(
    limit: int = Query(50, ge=1, le=200),
    cursor: Optional[str] = Query(None),
    enabled: Optional[bool] = None,
    q: Optional[str] = None,
):
    """获取 Model 路由列表（游标分页）"""
    params: Dict[str, Any] = {"limit": limit}
    if cursor:
        params["cursor"] = cursor
    if enabled is not None:
        params["enabled"] = str(enabled).lower()
    if q:
        params["q"] = q

    _, response_json = await call_gateway("GET", "/models", params=params)
    return response_json


@router.get("/models/{alias}")
async def get_model(alias: str):
    """获取单个 Model 详情"""
    status_code, response_json = await call_gateway("GET", f"/models/{alias}")
    return response_json


@router.put("/models/{alias}")
async def update_model(alias: str, model_data: Dict[str, Any], request: Request):
    """更新 Model 路由"""
    status_code, response_json = await call_gateway(
        "PUT", f"/models/{alias}", json_data=model_data, headers=_collect_forward_headers(request)
    )
    return response_json


@router.delete("/models/{alias}")
async def delete_model(alias: str, request: Request):
    """删除 Model 路由"""
    await call_gateway("DELETE", f"/models/{alias}", headers=_collect_forward_headers(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/models/{alias}/test-route")
async def test_model_route(alias: str, request_data: Dict[str, Any], request: Request):
    """测试 Model 路由选择"""
    status_code, response_json = await call_gateway(
        "POST", f"/models/{alias}/test-route", json_data=request_data, headers=_collect_forward_headers(request)
    )
    return response_json


# ============ 2. Credentials 端点 ============


@router.get("/credentials")
async def list_credentials(
    limit: int = Query(50, ge=1, le=200),
    cursor: Optional[str] = Query(None),
    provider: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
):
    """获取凭证列表（mask 敏感字段）"""
    params: Dict[str, Any] = {"limit": limit}
    if cursor:
        params["cursor"] = cursor
    if provider:
        params["provider"] = provider
    if status_filter:
        params["status"] = status_filter
    _, response_json = await call_gateway("GET", "/credentials", params=params)
    return response_json


@router.post("/credentials")
async def create_credential(credential_data: Dict[str, Any], request: Request):
    """创建新凭证"""
    status_code, response_json = await call_gateway(
        "POST", "/credentials", json_data=credential_data, headers=_collect_forward_headers(request)
    )
    return response_json


@router.get("/credentials/{credential_id}")
async def get_credential(credential_id: str):
    """获取单个凭证详情（敏感字段由下游掩码）"""
    status_code, response_json = await call_gateway("GET", f"/credentials/{credential_id}")
    return response_json


@router.patch("/credentials/{credential_id}")
async def update_credential(credential_id: str, operation: Dict[str, Any], request: Request):
    """修改凭证（disable/enable/rotate）"""
    status_code, response_json = await call_gateway(
        "PATCH", f"/credentials/{credential_id}", json_data=operation, headers=_collect_forward_headers(request)
    )
    return response_json


# ============ 3. Quotas 端点 ============


@router.get("/quotas")
async def list_quotas(
    limit: int = Query(50, ge=1, le=200),
    cursor: Optional[str] = Query(None),
    subject_type: Optional[str] = Query(None),
    subject_id: Optional[str] = Query(None),
    enabled: Optional[bool] = Query(None),
    keyword: Optional[str] = Query(None, alias="q"),
):
    """获取配额规则列表"""
    params: Dict[str, Any] = {"limit": limit}
    if cursor:
        params["cursor"] = cursor
    if subject_type:
        params["subject_type"] = subject_type
    if subject_id:
        params["subject_id"] = subject_id
    if enabled is not None:
        params["enabled"] = str(enabled).lower()
    if keyword:
        params["q"] = keyword
    _, response_json = await call_gateway("GET", "/quotas", params=params)
    return response_json


@router.post("/quotas")
async def create_quota(quota_data: Dict[str, Any], request: Request):
    """创建新配额规则"""
    status_code, response_json = await call_gateway(
        "POST", "/quotas", json_data=quota_data, headers=_collect_forward_headers(request)
    )
    return response_json


@router.put("/quotas/{quota_id}")
async def update_quota(quota_id: str, quota_data: Dict[str, Any], request: Request):
    """更新配额规则"""
    status_code, response_json = await call_gateway(
        "PUT", f"/quotas/{quota_id}", json_data=quota_data, headers=_collect_forward_headers(request)
    )
    return response_json


@router.delete("/quotas/{quota_id}")
async def delete_quota(quota_id: str, request: Request):
    """删除配额规则"""
    await call_gateway("DELETE", f"/quotas/{quota_id}", headers=_collect_forward_headers(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ============ 3.5. Sync 端点 ============


@router.post("/sync")
async def sync_gateway(request: Request):
    """触发下游 Gateway 同步（配置刷新）"""
    status_code, response_json = await call_gateway(
        "POST", "/sync", headers=_collect_forward_headers(request)
    )
    return response_json


# ============ 3.6. Healthz 端点 ============


@router.get("/healthz")
async def gateway_healthz():
    """获取 Gateway 健康检查状态"""
    _, response_json = await call_gateway("GET", "/health")
    return response_json


# ============ 4. Logs 端点 ============


@router.get("/logs")
async def list_logs(
    from_time: Optional[str] = Query(None, alias="from"),
    to_time: Optional[str] = Query(None, alias="to"),
    agent: Optional[str] = None,
    site_id: Optional[str] = None,
    model_alias: Optional[str] = None,
    provider: Optional[str] = None,
    status_q: Optional[str] = Query(None, alias="status"),
    q: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: Optional[str] = Query(None),
):
    """获取请求日志"""
    params: Dict[str, Any] = {"limit": limit}
    if from_time:
        params["from"] = from_time
    if to_time:
        params["to"] = to_time
    if agent:
        params["agent"] = agent
    if site_id:
        params["site_id"] = site_id
    if model_alias:
        params["model_alias"] = model_alias
    if provider:
        params["provider"] = provider
    if status_q:
        params["status"] = status_q
    if q:
        params["q"] = q
    if cursor:
        params["cursor"] = cursor

    _, response_json = await call_gateway("GET", "/logs", params=params)
    return response_json


@router.get("/logs/{request_id}")
async def get_log_detail(request_id: str):
    """获取单个请求日志详情"""
    status_code, response_json = await call_gateway("GET", f"/logs/{request_id}")
    return response_json


# ============ 4.5. Settings 端点 ============


@router.get("/settings")
async def get_settings():
    """获取 Gateway 配置"""
    status_code, response_json = await call_gateway("GET", "/settings")
    return response_json


@router.put("/settings")
async def update_settings(settings_data: Dict[str, Any], request: Request):
    """更新 Gateway 配置"""
    status_code, response_json = await call_gateway(
        "PUT", "/settings", json_data=settings_data, headers=_collect_forward_headers(request)
    )
    return response_json


# ============ 5. Stats 端点 ============


@router.get("/stats/overview")
async def get_stats_overview(
    from_time: Optional[str] = Query(None, alias="from"),
    to_time: Optional[str] = Query(None, alias="to"),
    agent: Optional[str] = None,
    model_alias: Optional[str] = None,
    provider: Optional[str] = None,
):
    """获取统计概览"""
    params: Dict[str, Any] = {}
    if from_time:
        params["from"] = from_time
    if to_time:
        params["to"] = to_time
    if agent:
        params["agent"] = agent
    if model_alias:
        params["model_alias"] = model_alias
    if provider:
        params["provider"] = provider

    status_code, response_json = await call_gateway("GET", "/stats/overview", params=params)
    return response_json


@router.get("/stats/timeseries")
async def get_stats_timeseries(
    from_time: Optional[str] = Query(None, alias="from"),
    to_time: Optional[str] = Query(None, alias="to"),
    bucket: str = Query(..., regex="^(1m|5m|1h|1d)$"),
    metric: str = Query(..., regex="^(requests|tokens|cost|latency|error_rate)$"),
    group_by: Optional[str] = Query(None, regex="^(model_alias|agent|provider)$"),
    agent: Optional[str] = None,
    model_alias: Optional[str] = None,
    provider: Optional[str] = None,
):
    """获取时间序列统计数据（可选分组）"""
    params: Dict[str, Any] = {"bucket": bucket, "metric": metric}
    if from_time:
        params["from"] = from_time
    if to_time:
        params["to"] = to_time
    if group_by:
        params["group_by"] = group_by
    if agent:
        params["agent"] = agent
    if model_alias:
        params["model_alias"] = model_alias
    if provider:
        params["provider"] = provider

    _, response_json = await call_gateway(
        "GET", "/stats/timeseries", params=params
    )
    return response_json


# ============ 6. Playground 端点 ============


@router.post("/playground/chat")
async def playground_chat(
    request: Request,
    inspect: Optional[bool] = Query(False),
    stream: Optional[bool] = Query(False),
):
    """
    Playground Chat 端点 - 支持流式和同步两种模式

    stream=true 时返回 text/event-stream，否则返回 JSON
    """
    # 读取请求体
    try:
        body = await request.json()
    except Exception:
        raise AppException(
            code="INVALID_REQUEST",
            message="无效的请求体",
            detail="无法解析 JSON",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # 构造查询参数
    params = {}
    if inspect:
        params["inspect"] = "true"
    if stream:
        params["stream"] = "true"

    # 透传上游的关键 header
    headers = _collect_forward_headers(request)

    # 流式模式
    if stream:
        # 直接使用 _gateway_client.stream()，因为 call_gateway 是 async 函数但 stream() 返回同步上下文管理器
        if _gateway_client is None:
            raise AppException(
                code="GATEWAY_NOT_INITIALIZED",
                message="Gateway 客户端未初始化",
                detail=None,
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
        url = f"{settings.LLM_GATEWAY_BASE_URL}/playground/chat"
        req_headers = headers or {}
        if settings.LLM_GATEWAY_ADMIN_TOKEN:
            req_headers["Authorization"] = f"Bearer {settings.LLM_GATEWAY_ADMIN_TOKEN}"
        
        gateway_stream_context = _gateway_client.stream(
            "POST",
            url,
            params=params,
            json=body,
            headers=req_headers,
        )
        
        # 返回 StreamingResponse，逐行透传下游响应
        async def generate():
            try:
                # gateway_stream_context 本身就是异步上下文管理器
                async with gateway_stream_context as response:
                    async for chunk in response.aiter_bytes(chunk_size=4096):
                        yield chunk
            except Exception as e:
                import traceback
                error_trace = traceback.format_exc()
                logger.error(f"Stream error: {e}\n{error_trace}", exc_info=True)
                # 发送错误消息给客户端
                error_msg = f"data: {json.dumps({'error': str(e), 'type': type(e).__name__})}\n\n"
                yield error_msg.encode('utf-8')

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    # 同步模式
    else:
        status_code, response_json = await call_gateway(
            "POST",
            "/playground/chat",
            params=params,
            json_data=body,
            headers=headers,
        )
        return response_json


@router.post("/playground/embeddings")
async def playground_embeddings(
    request: Request,
    inspect: Optional[bool] = Query(False),
):
    """
    Playground Embeddings 端点 - 生成文本嵌入

    支持 inspect 参数查看中间过程
    """
    # 读取请求体
    try:
        body = await request.json()
    except Exception:
        raise AppException(
            code="INVALID_REQUEST",
            message="无效的请求体",
            detail="无法解析 JSON",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # 构造查询参数
    params = {}
    if inspect:
        params["inspect"] = "true"

    # 透传上游的关键 header
    headers = _collect_forward_headers(request)

    status_code, response_json = await call_gateway(
        "POST",
        "/playground/embeddings",
        params=params,
        json_data=body,
        headers=headers,
    )
    return response_json


@router.post("/playground/images")
async def playground_images(
    request: Request,
    inspect: Optional[bool] = Query(False),
):
    """
    Playground Images 端点 - 生成图像

    支持 inspect 参数查看中间过程
    """
    # 读取请求体
    try:
        body = await request.json()
    except Exception:
        raise AppException(
            code="INVALID_REQUEST",
            message="无效的请求体",
            detail="无法解析 JSON",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # 构造查询参数
    params = {}
    if inspect:
        params["inspect"] = "true"

    # 透传上游的关键 header
    headers = _collect_forward_headers(request)

    status_code, response_json = await call_gateway(
        "POST",
        "/playground/images",
        params=params,
        json_data=body,
        headers=headers,
    )
    return response_json
