from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ============================
# Atomic Agent schemas
# ============================


class AtomicAgentBase(BaseModel):
    key: str = Field(..., max_length=100)
    module: Optional[str] = Field(None, max_length=100)
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    repo_url: Optional[str] = Field(None, max_length=255)
    owner_id: Optional[UUID] = None


class AtomicAgentCreate(AtomicAgentBase):
    pass


class AtomicAgentRead(AtomicAgentBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    decision_id: Optional[str] = Field(None, description="关联的 Meta-Agent 决策 ID（如果由 Meta-Agent 生成）")
    latest_release_version: Optional[str] = Field(None, description="最新发布版本号")
    versions: Optional[List[Dict[str, Any]]] = Field(None, description="Agent 版本列表（简化版，仅包含必要字段）")

    class Config:
        from_attributes = True


class AtomicAgentNodeIOCreate(BaseModel):
    field_name: str
    field_type: str
    direction: str  # INPUT / OUTPUT
    is_required: bool = False
    default_value: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型
    description: Optional[str] = None
    examples: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型


class AtomicNodePromptCreate(BaseModel):
    prompt_type: str  # system/user/assistant/custom
    content: str
    variables: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型（列表、字典等）


class AtomicNodeConfigurationCreate(BaseModel):
    model_alias: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    extra_params: Optional[Dict[str, Any]] = None
    enabled: bool = True


class AtomicAgentNodeCreate(BaseModel):
    node_key: str
    node_type: str
    name: Optional[str] = None
    description: Optional[str] = None
    position_x: Optional[int] = None
    position_y: Optional[int] = None
    inputs: Optional[List[AtomicAgentNodeIOCreate]] = None
    outputs: Optional[List[AtomicAgentNodeIOCreate]] = None
    prompts: Optional[List[AtomicNodePromptCreate]] = None
    configuration: Optional[AtomicNodeConfigurationCreate] = None


class AtomicAgentEdgeCreate(BaseModel):
    source_node: str
    target_node: str
    condition_expr: Optional[str] = None
    edge_type: str = "default"


class AtomicAgentVersionCreate(BaseModel):
    version: str
    commit_hash: Optional[str] = None
    status: str = "draft"  # 默认改为 draft
    is_latest: bool = False
    global_input_schema: Optional[Dict[str, Any]] = None
    global_output_schema: Optional[Dict[str, Any]] = None
    topology_json: Optional[Dict[str, Any]] = None
    docker_image: Optional[str] = None
    minio_snapshot_path: Optional[str] = None
    fingerprint: Optional[str] = None
    nodes: Optional[List[AtomicAgentNodeCreate]] = None
    edges: Optional[List[AtomicAgentEdgeCreate]] = None
    # 发布相关选项
    release_notes: Optional[str] = None
    credential_id: Optional[str] = Field(None, description="LLM Gateway 凭证 ID，用于审查")
    options: Optional[Dict[str, Any]] = Field(None, description="发布选项，如 force_release")


# ============================
# Batch operation schemas
# ============================


class BatchAtomicAgentCreate(BaseModel):
    """批量创建 Atomic Agent"""
    agents: List[AtomicAgentCreate] = Field(..., min_items=1, max_items=100)


class BatchAtomicAgentCreateResponse(BaseModel):
    """批量创建响应"""
    created: List[AtomicAgentRead]
    failed: List[Dict[str, Any]]  # {index: int, error: str}


class BatchAtomicAgentUpdate(BaseModel):
    """批量更新 Atomic Agent"""
    updates: List[Dict[str, Any]] = Field(..., min_items=1, max_items=100)  # [{key: str, ...fields}]


class BatchAtomicAgentUpdateResponse(BaseModel):
    """批量更新响应"""
    updated: List[AtomicAgentRead]
    failed: List[Dict[str, Any]]  # {key: str, error: str}


class BatchAtomicAgentDelete(BaseModel):
    """批量删除 Atomic Agent"""
    keys: List[str] = Field(..., min_items=1, max_items=100)


class BatchAtomicAgentDeleteResponse(BaseModel):
    """批量删除响应"""
    deleted: List[str]  # deleted keys
    failed: List[Dict[str, Any]]  # {key: str, error: str}


class AtomicNodePromptRead(BaseModel):
    id: UUID
    prompt_type: str
    content: str
    variables: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型（列表、字典等）

    class Config:
        from_attributes = True


class AtomicNodeConfigurationRead(BaseModel):
    id: UUID
    model_alias: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    extra_params: Optional[Dict[str, Any]] = None
    enabled: bool

    class Config:
        from_attributes = True


class AtomicAgentNodeIORead(BaseModel):
    id: UUID
    field_name: str
    field_type: str
    direction: str
    is_required: bool
    default_value: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型
    description: Optional[str] = None
    examples: Optional[Any] = None  # JSONB 可以存储任意 JSON 类型

    class Config:
        from_attributes = True


class AtomicAgentNodeRead(BaseModel):
    id: UUID
    node_key: str
    node_type: str
    name: Optional[str] = None
    description: Optional[str] = None
    position_x: Optional[int] = None
    position_y: Optional[int] = None
    inputs: List[AtomicAgentNodeIORead] = []
    outputs: List[AtomicAgentNodeIORead] = []
    prompts: List[AtomicNodePromptRead] = []
    configuration: Optional[AtomicNodeConfigurationRead] = None

    class Config:
        from_attributes = True


class AtomicAgentEdgeRead(BaseModel):
    id: UUID
    source_node: str
    target_node: str
    condition_expr: Optional[str] = None
    edge_type: str

    class Config:
        from_attributes = True


class AtomicAgentVersionRead(BaseModel):
    id: UUID
    version: str
    commit_hash: Optional[str] = None
    status: str
    is_latest: bool
    global_input_schema: Optional[Dict[str, Any]] = None
    global_output_schema: Optional[Dict[str, Any]] = None
    topology_json: Optional[Dict[str, Any]] = None
    docker_image: Optional[str] = None
    minio_snapshot_path: Optional[str] = None
    fingerprint: Optional[str] = None
    created_at: Optional[str] = None
    published_at: Optional[str] = None
    nodes: List[AtomicAgentNodeRead] = []
    edges: List[AtomicAgentEdgeRead] = []
    # 审查相关字段
    last_review_id: Optional[UUID] = None
    published_by: Optional[str] = None
    release_review: Optional[Dict[str, Any]] = None  # 最后一次发布审查的摘要

    class Config:
        from_attributes = True


class AtomicAgentWithVersionsRead(AtomicAgentRead):
    versions: List[AtomicAgentVersionRead] = []


class AtomicAgentSchemaRead(BaseModel):
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    version: Optional[str] = None


class AtomicParsePreview(BaseModel):
    metadata: Dict[str, Any] = Field(default_factory=dict)
    global_input_schema: Dict[str, Any] = Field(default_factory=dict)
    global_output_schema: Dict[str, Any] = Field(default_factory=dict)
    nodes: List[AtomicAgentNodeCreate] = Field(default_factory=list)
    edges: List[AtomicAgentEdgeCreate] = Field(default_factory=list)
    topology_json: Optional[Dict[str, Any]] = None
    docker_image: Optional[str] = None
    minio_snapshot_path: Optional[str] = None
    fingerprint: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    variables_map: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
