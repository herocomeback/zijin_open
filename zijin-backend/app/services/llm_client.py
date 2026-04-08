import httpx
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

from app.config import settings

logger = logging.getLogger(__name__)

class ChatResponse(BaseModel):
    content: str
    role: str = "assistant"
    usage: Optional[Dict[str, int]] = None

class LLMClient:
    """
    LLM Gateway 客户端
    封装对 llm-gateway 数据面的调用
    """
    def __init__(self):
        # 从配置读取 Gateway URL，默认使用数据面地址（去掉 /admin 后缀）
        gateway_url = settings.LLM_GATEWAY_BASE_URL or "http://llm-gateway:8888"
        # 如果包含 /admin，去掉（数据面接口在根路径）
        if "/admin" in gateway_url:
            gateway_url = gateway_url.replace("/admin", "")
        self.base_url = gateway_url
        self.api_key = settings.LLM_GATEWAY_ADMIN_TOKEN or settings.ADMIN_API_TOKEN
        self.timeout = settings.GATEWAY_REQUEST_TIMEOUT

    async def chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        top_p: Optional[float] = None,
        timeout_ms: Optional[int] = None,
        response_format: Optional[Dict[str, str]] = None,
        credential_id: Optional[str] = None,
        **kwargs
    ) -> ChatResponse:
        """
        调用 Gateway 的 Chat Completions 接口
        
        Args:
            model: 模型名称
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数
            top_p: Top-P 采样参数（0-1）
            timeout_ms: 超时时间（毫秒），如果提供则覆盖默认 timeout
            response_format: 响应格式
            credential_id: LLM Gateway 凭证 ID（可选，优先使用此凭证）
            **kwargs: 其他参数（会传递给 Gateway）
        """
        url = f"{self.base_url}/v1/chat/completions"
        
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            **kwargs
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if top_p is not None:
            payload["top_p"] = top_p
        if response_format:
            payload["response_format"] = response_format
        # 将 timeout_ms 转换为秒并传递给 Gateway
        if timeout_ms:
            payload["timeout"] = timeout_ms / 1000.0

        headers = {
            "Content-Type": "application/json",
            "X-Zijin-Client": "backend-pangu"
        }
        
        # 优先使用 credential_id（设计文档推荐方式）
        if credential_id:
            headers["X-Gateway-Credential-Id"] = str(credential_id)
        else:
            # 兼容旧方式：使用 admin token
            headers["Authorization"] = f"Bearer {self.api_key}"

        # 处理超时：如果提供了 timeout_ms，使用它（转换为秒）；否则使用默认值
        request_timeout = (timeout_ms / 1000.0) if timeout_ms else self.timeout

        try:
            async with httpx.AsyncClient(timeout=request_timeout) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                
                # 解析标准 OpenAI 格式响应
                choice = data["choices"][0]
                message = choice["message"]
                usage = data.get("usage")
                
                return ChatResponse(
                    content=message["content"],
                    role=message["role"],
                    usage=usage
                )
        except httpx.HTTPStatusError as e:
            logger.error(f"LLM Gateway Error: {e.response.text}")
            raise RuntimeError(f"LLM Gateway returned {e.response.status_code}") from e
        except Exception as e:
            logger.error(f"LLM Client Error: {str(e)}")
            raise RuntimeError(f"Failed to contact LLM Gateway: {str(e)}") from e

