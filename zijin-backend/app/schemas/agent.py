"""
Agent API 数据模型 (Pydantic v2)
"""
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class AgentBase(BaseModel):
    """Agent 基础属性"""

    module: str = Field(..., max_length=100)
    agent_id: str = Field(..., max_length=100)
    version: str = Field(..., max_length=50)
    status: str = Field(default="beta", max_length=50)

    name: Optional[str] = None
    description: Optional[str] = None

    capabilities: Optional[List[str]] = None
    dependencies: Optional[List[str]] = None

    entry_point: str
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None

    cost_tier: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    # ====== Agent 可见性扩展字段 ======
    llm_config: Optional[Dict[str, Any]] = Field(None, description="LLM 配置（Agent 声称的默认配置）")
    prompt_templates: Optional[Dict[str, Any]] = Field(None, description="Prompt 模板（向后兼容）")
    graph_definition: Optional[Dict[str, Any]] = Field(None, description="执行流程图定义")
    examples: Optional[List[Dict[str, Any]]] = Field(None, description="使用示例")
    docs_url: Optional[str] = Field(None, max_length=512, description="文档链接")
    node_configs_summary: Optional[Dict[str, Any]] = Field(None, description="节点配置摘要")
    llm_slots: Optional[List["LLMSlotDefinition"]] = Field(
        None,
        description="Agent 声明的 LLM 调用点列表",
    )


class AgentCreate(AgentBase):
    """创建 Agent 的请求模型"""
    pass


class AgentRead(AgentBase):
    """Agent 响应模型"""
    id: UUID
    health_status: Optional[str] = "healthy"
    last_heartbeat_at: Optional[datetime] = None
    fingerprint: Optional[str] = None
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")
    # 覆盖 metadata 字段，映射到数据库的 meta 字段
    metadata: Optional[Dict[str, Any]] = Field(None, validation_alias="meta")

    class Config:
        from_attributes = True
        populate_by_name = True


class PromptTemplateInput(BaseModel):
    """Prompt 模板输入定义"""

    system_prompt: Optional[str] = None
    user_prompt_template: str
    variables: Optional[List[Dict[str, Any]]] = None


class AgentRegisterRequest(AgentBase):
    """
    Agent 注册请求

    外部 Agent 通过此 API 向 Registry 自注册，提交完整 manifest
    """
    prompt_templates: Dict[str, PromptTemplateInput] = Field(
        ...,
        description="Prompt 模板定义，key 为 slot_name（必须与 llm_slots 对齐）",
    )
    graph_definition: Dict[str, Any] = Field(
        ...,
        description="执行流程图定义（LangGraph 兼容）",
    )
    llm_slots: List["LLMSlotDefinition"] = Field(
        ...,
        description="Agent 声明的 LLM 调用点列表（与 prompt_templates 对齐）",
    )


class AgentRegisterResponse(BaseModel):
    """Agent 注册响应"""

    id: UUID
    agent_key: str
    version: str
    status: str
    prompt_snapshots_created: int = 0
    fingerprint: Optional[str] = None


class PromptSnapshotRead(BaseModel):
    """Prompt 快照响应"""

    slot_name: str
    system_prompt: Optional[str] = None
    user_prompt_template: str
    prompt_hash: str
    semantic_hash: Optional[str] = None
    variables: Optional[List[Dict[str, Any]]] = None

    class Config:
        from_attributes = True


class AgentPromptsResponse(BaseModel):
    """Agent Prompt 列表响应"""

    agent_id: UUID
    agent_key: str
    version: str
    prompts: Dict[str, PromptSnapshotRead]


class AgentUpdateRequest(BaseModel):
    """
    Agent 更新请求

    外部 Agent 通过此 API 更新已存在的 Agent 信息
    所有字段都是可选的，只更新提供的字段
    """
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)
    capabilities: Optional[List[str]] = None
    dependencies: Optional[List[str]] = None
    entry_point: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    cost_tier: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    # ====== Agent 可见性扩展字段 ======
    llm_config: Optional[Dict[str, Any]] = Field(None, description="LLM 配置（Agent 声称的默认配置）")
    prompt_templates: Optional[Dict[str, Any]] = Field(None, description="Prompt 模板（向后兼容）")
    graph_definition: Optional[Dict[str, Any]] = Field(None, description="执行流程图定义")
    examples: Optional[List[Dict[str, Any]]] = Field(None, description="使用示例")
    docs_url: Optional[str] = Field(None, max_length=512, description="文档链接")
    llm_slots: Optional[List["LLMSlotDefinition"]] = Field(
        None,
        description="Agent 声明的 LLM 调用点列表",
    )


class AgentHeartbeatRequest(BaseModel):
    """
    Agent 心跳请求

    Agent 定期发送心跳以更新 health_status 和 last_heartbeat_at
    """
    agent_id: str = Field(..., max_length=100)
    module: str = Field(..., max_length=100)
    version: str = Field(..., max_length=50)
    health_status: str = Field(default="healthy", pattern="^(healthy|degraded|unhealthy)$")
    metadata: Optional[Dict[str, Any]] = None  # 可选的额外状态信息


class AgentNodeConfigRead(BaseModel):
    """Agent 节点配置响应模型"""
    id: UUID
    agent_id: UUID
    node_id: str
    llm_route: Optional[str] = None
    llm_temperature: Optional[float] = None
    llm_top_p: Optional[float] = None
    llm_max_tokens: Optional[int] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    credential_id: Optional[UUID] = None
    llm_timeout_ms: Optional[int] = None
    enabled: Optional[bool] = True
    prompt_id: Optional[UUID] = None
    prompt_version: Optional[str] = None
    config: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class AgentConfigSetRead(BaseModel):
    """Agent 配置集响应模型"""
    id: UUID
    agent_id: UUID
    name: str
    description: Optional[str] = None
    node_overrides: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class AgentBindingResponse(BaseModel):
    """Agent 资源绑定响应"""
    agent_id: UUID
    agent_name: Optional[str] = None
    agent_version: str
    node_configs: List[AgentNodeConfigRead]
    config_sets: List[AgentConfigSetRead]
    prompts: List[Dict[str, Any]]


class AgentVersionDiff(BaseModel):
    """Agent 版本差异项"""
    field: str = Field(..., description="字段名")
    path: str = Field(..., description="字段路径（JSONPath）")
    old_value: Optional[Any] = Field(None, description="旧版本值")
    new_value: Optional[Any] = Field(None, description="新版本值")
    change_type: str = Field(..., description="变更类型：added/removed/modified")


class PromptDiff(BaseModel):
    """Prompt 快照差异"""
    changed: bool = Field(..., description="是否有变更")
    from_hash: Optional[str] = Field(None, description="源版本 Prompt 哈希")
    to_hash: Optional[str] = Field(None, description="目标版本 Prompt 哈希")
    diff: Optional[Dict[str, List[str]]] = Field(
        None,
        description="文本差异（removed/added）",
    )


class AgentVersionCompareResponse(BaseModel):
    """Agent 版本对比响应"""
    agent_id: str = Field(..., description="Agent ID（不含版本）")
    version1: str = Field(..., description="版本1")
    version2: str = Field(..., description="版本2")
    agent1: Optional[AgentRead] = Field(None, description="版本1 的 Agent 信息")
    agent2: Optional[AgentRead] = Field(None, description="版本2 的 Agent 信息")
    diffs: List[AgentVersionDiff] = Field(default_factory=list, description="差异列表")
    node_config_diffs: List[Dict[str, Any]] = Field(default_factory=list, description="节点配置差异")
    prompt_binding_diffs: List[Dict[str, Any]] = Field(default_factory=list, description="Prompt 绑定差异")
    prompt_changes: Dict[str, PromptDiff] = Field(
        default_factory=dict,
        description="Prompt 快照差异（按 Slot）",
    )


# ====== LLM Slot Schemas ======

class LLMSlotDefinition(BaseModel):
    """Agent 声明的 LLM 调用点"""

    name: str = Field(..., description="调用点名称，唯一标识")
    description: Optional[str] = Field(None, description="调用点描述")
    required: bool = Field(default=True, description="是否必须配置")
    default_model: Optional[str] = Field(None, description="默认模型（别名或具体名）")
    default_temperature: Optional[float] = Field(None, ge=0, le=2)
    default_max_tokens: Optional[int] = Field(None, ge=1)
    default_top_p: Optional[float] = Field(None, ge=0, le=1)
    capabilities: Optional[List[str]] = Field(None, description="所需能力，如 text_generation, vision")
    min_context_length: Optional[int] = Field(None, description="最小上下文长度")
    supports_streaming: Optional[bool] = Field(None, description="是否需要流式支持")


class LLMSlotConfig(BaseModel):
    """平台为 Slot 配置的 LLM 设置"""

    provider: Optional[str] = Field(None, description="LLM Provider，如 openai, anthropic")
    model: Optional[str] = Field(None, description="具体模型名，如 gpt-4o, claude-3-sonnet")
    credential_id: Optional[UUID] = Field(None, description="LLM Gateway 凭证 ID")
    temperature: Optional[float] = Field(None, ge=0, le=2)
    max_tokens: Optional[int] = Field(None, ge=1)
    top_p: Optional[float] = Field(None, ge=0, le=1)
    timeout_ms: Optional[int] = Field(None, description="LLM 调用超时时间（毫秒）")
    enabled: bool = Field(default=True, description="是否启用此 Slot 配置")


class LLMSlotWithConfig(LLMSlotDefinition):
    """LLM Slot 定义 + 配置，用于管理展示"""

    current_config: Optional[LLMSlotConfig] = Field(None, description="当前平台配置")
    configured: bool = Field(default=False, description="是否已经配置")


class AgentLLMSlotsResponse(BaseModel):
    """管理端获取 Agent LLM Slots 响应"""

    agent_id: UUID
    agent_name: str
    llm_slots: List[LLMSlotWithConfig]


class AgentLLMConfigResponse(BaseModel):
    """Agent 运行时拉取的 LLM 配置"""

    agent_id: UUID
    agent_name: str
    slots: Dict[str, LLMSlotConfig]
    config_version: datetime
    gateway_url: str


class UpdateSlotConfigRequest(BaseModel):
    """更新 Slot 配置请求"""

    slots: Dict[str, LLMSlotConfig] = Field(..., description="Key 为 slot name")


# Rebuild models with forward references
AgentBase.model_rebuild()
AgentRead.model_rebuild()
AgentRegisterRequest.model_rebuild()
AgentUpdateRequest.model_rebuild()
