"""
Zijin Agent SDK - 紫金 Agent SDK

提供 Agent 开发所需的基础工具：
- agent_node: 节点装饰器，用于声明节点元数据
- load_prompts: 加载 prompts.yaml 配置文件
- call_llm: 统一的 LLM Gateway 调用（按 slot 解析 provider/model）
"""
import json
import os
import ssl
import time
import uuid
import urllib.error
import urllib.request
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypedDict

import yaml


class MissingLLMSlot(Exception):
    """缺少 LLM slot 配置"""


class LLMContext(TypedDict, total=False):
    site_id: str
    plan_id: str
    agent_key: str
    agent_version: str
    run_id: str
    llm_slot_overrides: Dict[str, Dict[str, Any]]


def agent_node(
    name: str,
    inputs: List[str],
    outputs: List[str],
    description: str = "",
    node_type: str = "function",
    timeout: Optional[int] = None,
):
    """
    Agent 节点装饰器

    为函数添加元数据，便于平台静态解析。

    Args:
        name: 节点唯一标识，必须与 prompts.yaml 中的 Key 对应
        inputs: 输入字段列表
        outputs: 输出字段列表
        description: 节点描述（用于 UI 展示和文档生成）
        node_type: 节点类型：llm / tool / function，默认 function
        timeout: 执行超时时间（秒）

    Usage:
        @agent_node(name="my_node", inputs=["a"], outputs=["b"])
        def my_node(state):
            return {"b": state["a"] + 1}
    """

    def decorator(func: Callable) -> Callable:
        # 存储元数据到函数对象
        func._zijin_meta = {
            "name": name,
            "inputs": inputs,
            "outputs": outputs,
            "description": description,
            "node_type": node_type,
            "timeout": timeout,
        }

        @wraps(func)
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)

        # 保留元数据到包装函数
        wrapper._zijin_meta = func._zijin_meta
        return wrapper

    return decorator


def load_prompts(file_path: str = "prompts.yaml") -> Dict[str, Any]:
    """
    加载 Prompt 配置文件

    Args:
        file_path: YAML 文件路径

    Returns:
        解析后的配置字典
    """
    path = Path(file_path)
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def _get_node_config_overrides() -> Dict[str, Dict[str, Any]]:
    """从环境变量获取节点级配置覆盖（测试运行使用）"""
    overrides_str = os.getenv("ZIJIN_NODE_CONFIG_OVERRIDES")
    if not overrides_str:
        return {}
    try:
        return json.loads(overrides_str) or {}
    except Exception:
        return {}


def _resolve_slot(
    slot: str,
    *,
    ctx: Optional[LLMContext],
    slot_defaults: Optional[Dict[str, Dict[str, Any]]],
    overrides: Optional[Dict[str, Dict[str, Any]]],
) -> Dict[str, Any]:
    """
    合并 slot 配置，优先级（从高到低）：
    1. overrides（本次调用显式覆盖）
    2. 环境变量 ZIJIN_NODE_CONFIG_OVERRIDES（测试运行的节点级覆盖）
    3. ctx.llm_slot_overrides（上下文覆盖）
    4. slot_defaults（Agent 默认配置）
    """
    # 本次显式覆盖
    if overrides and slot in overrides:
        merged = dict(slot_defaults.get(slot, {}) if slot_defaults else {})
        merged.update(overrides[slot] or {})
        return merged

    # 环境变量中的节点配置覆盖（测试运行场景）
    env_overrides = _get_node_config_overrides()
    if slot in env_overrides:
        merged = dict(slot_defaults.get(slot, {}) if slot_defaults else {})
        merged.update(env_overrides[slot] or {})
        return merged

    # 上下文覆盖
    ctx_override = (ctx or {}).get("llm_slot_overrides", {}) or {}
    if slot in ctx_override:
        merged = dict(slot_defaults.get(slot, {}) if slot_defaults else {})
        merged.update(ctx_override[slot] or {})
        return merged

    # 默认
    if slot_defaults and slot in slot_defaults:
        return dict(slot_defaults[slot] or {})

    raise MissingLLMSlot(f"LLM slot '{slot}' 未配置，无法解析 model_alias")


def _build_audit(slot: str, ctx: Optional[LLMContext]) -> Dict[str, Any]:
    ctx = ctx or {}
    return {
        "agent_key": ctx.get("agent_key"),
        "agent_version": ctx.get("agent_version"),
        "site_id": ctx.get("site_id"),
        "plan_id": ctx.get("plan_id"),
        "run_id": ctx.get("run_id"),
        "slot": slot,
    }


def _llm_gateway_chat(
    url: str,
    payload: Dict[str, Any],
    *,
    credential_id: Optional[str],
    timeout_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """同步调用 LLM Gateway，使用标准库避免额外依赖"""
    headers = {
        "Content-Type": "application/json",
        "X-Zijin-Client": "agent-sdk",
    }
    env_cred = os.getenv("LLM_GATEWAY_CREDENTIAL_ID")
    if credential_id or env_cred:
        headers["X-Gateway-Credential-Id"] = str(credential_id or env_cred)
    else:
        token = os.getenv("LLM_GATEWAY_TOKEN") or os.getenv("ADMIN_API_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    # timeout 以秒为单位
    timeout_sec = (timeout_ms / 1000.0) if timeout_ms else None

    # 默认启用证书校验；如需测试环境自签证书，可设置 LLM_GATEWAY_INSECURE=1
    insecure = (os.getenv("LLM_GATEWAY_INSECURE") or "").lower() in {"1", "true", "yes", "on"}
    ssl_context = ssl._create_unverified_context() if insecure else ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec, context=ssl_context) as resp:
            resp_body = resp.read().decode("utf-8")
            parsed = json.loads(resp_body or "{}")
            return parsed
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8") if e.fp else ""
        raise RuntimeError(f"LLM Gateway HTTP {e.code}: {body}") from e
    except Exception as e:
        raise RuntimeError(f"LLM Gateway 调用失败: {str(e)}") from e


def call_llm(
    slot: str,
    messages: List[Dict[str, str]],
    *,
    ctx: Optional[LLMContext] = None,
    slot_defaults: Optional[Dict[str, Dict[str, Any]]] = None,
    overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    timeout_ms: Optional[int] = None,
    **opts: Any,
) -> Dict[str, Any]:
    """
    按 slot 调用 LLM Gateway，支持 Plan/站点覆盖

    Args:
        slot: slot 名，需与节点绑定一致
        messages: OpenAI 风格消息列表
        ctx: 运行上下文（site/plan/agent_version/run_id 等）
        slot_defaults: Agent 级默认 slot 配置（例如 LLM_SLOTS）
        overrides: 本次调用覆盖
        timeout_ms: 超时（毫秒）
        **opts: 额外参数直传 Gateway（如 response_format）
    """
    gateway_url = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8888").rstrip("/")
    chat_url = f"{gateway_url}/v1/chat/completions"

    cfg = _resolve_slot(slot, ctx=ctx, slot_defaults=slot_defaults, overrides=overrides)
    model = cfg.get("model_alias") or cfg.get("model")
    if not model:
        raise MissingLLMSlot(f"LLM slot '{slot}' 未找到 model_alias")

    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": cfg.get("temperature", 0.7),
    }
    if cfg.get("max_tokens") is not None:
        payload["max_tokens"] = cfg.get("max_tokens")
    if cfg.get("top_p") is not None:
        payload["top_p"] = cfg.get("top_p")
    if cfg.get("extra_params"):
        payload.update(cfg.get("extra_params") or {})

    # 透传 opts 中的可选参数（例如 response_format）
    payload.update({k: v for k, v in (opts or {}).items() if v is not None})

    # 审计元数据（Gateway 可忽略，便于后续扩展）
    payload["audit"] = _build_audit(slot, ctx)

    start_time = time.time()
    
    resp = _llm_gateway_chat(
        chat_url,
        payload,
        credential_id=cfg.get("credential_id"),
        timeout_ms=timeout_ms or cfg.get("timeout_ms"),
    )
    
    end_time = time.time()
    latency_ms = int((end_time - start_time) * 1000)

    # 尝试标准 OpenAI 格式解析；否则返回原始
    try:
        choice = (resp.get("choices") or [])[0]
        content = choice.get("message", {}).get("content")
    except Exception:
        content = None

    # 追踪模式：将调用记录写入文件（如果启用了追踪）
    trace_file = os.getenv("ZIJIN_LLM_TRACE_FILE")
    if trace_file:
        try:
            actual_model = resp.get("model") or model
            usage = resp.get("usage") or {}
            
            trace_record = {
                "call_id": str(uuid.uuid4()),
                "slot": slot,
                "model": actual_model,
                "messages": messages,
                "response_content": content,
                "usage": usage,
                "cost_usd": _calculate_cost(usage, actual_model),
                "latency_ms": latency_ms,
                "timestamp": datetime.utcnow().isoformat(),
            }
            # 追加写入 JSONL 格式
            with open(trace_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(trace_record, ensure_ascii=False) + "\n")
        except Exception as e:
            # 追踪失败不应影响正常执行，仅记录警告
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to write LLM trace: {e}")

    return {
        "content": content,
        "raw": resp,
        "usage": resp.get("usage"),
        "model": resp.get("model") or model,
    }


def _calculate_cost(usage: Dict[str, Any], model: str) -> float:
    """计算 LLM 调用成本（简化版）"""
    if not usage:
        return 0.0

    # 常见模型定价（每 1K tokens）
    pricing = {
        "gpt-4o": {"input": 0.005, "output": 0.015},
        "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
        "gpt-4-turbo": {"input": 0.01, "output": 0.03},
        "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
        "claude-3-sonnet": {"input": 0.003, "output": 0.015},
        "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
        "claude-3-opus": {"input": 0.015, "output": 0.075},
    }

    # 匹配模型名称（支持前缀匹配，如 gpt-4o-mini）
    price = None
    for key, value in pricing.items():
        if model.startswith(key):
            price = value
            break
    
    # 默认定价
    if price is None:
        price = {"input": 0.001, "output": 0.002}

    prompt_tokens = usage.get("prompt_tokens", 0) or 0
    completion_tokens = usage.get("completion_tokens", 0) or 0

    cost = (prompt_tokens / 1000.0 * price["input"]) + (completion_tokens / 1000.0 * price["output"])
    return round(cost, 6)
