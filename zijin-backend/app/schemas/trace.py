"""
Trace API 数据模型 (Pydantic v2)
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field


class TraceIndexCreate(BaseModel):
    """创建 Trace 索引请求"""
    run_id: str = Field(..., description="Run UUID 字符串")
    step_id: str = Field(..., description="Step UUID 字符串")
    agent_key: str = Field(..., description="Agent 标识，格式: {module}_{agent_id}")
    agent_version: str = Field(..., description="Agent 版本，格式: x.y.z")
    status: str = Field(..., description="执行状态: completed, failed, cancelled")
    started_at: str = Field(..., description="开始时间（ISO 8601 格式）")
    completed_at: Optional[str] = Field(None, description="完成时间（ISO 8601 格式）")
    duration_ms: Optional[int] = Field(None, description="执行时长（毫秒）")
    node_count: int = Field(default=0, description="节点数量")
    llm_call_count: int = Field(default=0, description="LLM 调用次数")
    total_tokens: int = Field(default=0, description="总 token 数")
    total_cost_usd: float = Field(default=0.0, description="总成本（美元）")
    minio_bucket: str = Field(..., description="MinIO 存储桶名称")
    minio_path: str = Field(..., description="MinIO 对象路径")
    trace_size_bytes: Optional[int] = Field(None, description="Trace JSON 文件大小（字节）")
    error_type: Optional[str] = Field(None, description="错误类型")
    error_message: Optional[str] = Field(None, description="错误消息")


class TraceIndexResponse(BaseModel):
    """Trace 索引响应"""
    id: UUID
    run_id: UUID
    step_id: UUID
    agent_key: str
    agent_version: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime]
    duration_ms: Optional[int]
    node_count: int
    llm_call_count: int
    total_tokens: int
    total_cost_usd: Decimal
    minio_bucket: str
    minio_path: str
    trace_size_bytes: Optional[int]
    error_type: Optional[str]
    error_message: Optional[str]
    prompt_snapshot_refs: Optional[Dict[str, str]] = Field(
        default=None,
        description="运行时 Prompt 快照引用，slot -> snapshot_id",
    )
    created_at: datetime

    class Config:
        from_attributes = True


class PromptSnapshotSlot(BaseModel):
    """Trace 上传的 Prompt 快照信息"""
    prompt_hash: str = Field(..., description="Prompt 内容的 SHA256 哈希")
    system_prompt: Optional[str] = None
    user_prompt_template: str
    llm_config: Optional[Dict[str, Any]] = None


class TraceUploadRequest(BaseModel):
    """Trace 上传请求"""

    run_id: UUID
    step_id: UUID
    agent_key: str
    agent_version: str
    status: str
    input: Dict[str, Any]
    output: Dict[str, Any]
    nodes: List[Dict[str, Any]]
    metrics: Dict[str, Any] = Field(default_factory=dict)
    prompt_snapshot: Optional[Dict[str, PromptSnapshotSlot]] = None
    started_at: datetime
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    error_type: Optional[str] = None

