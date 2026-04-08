from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ============================
# Meta-Agent schemas
# ============================


class AtomicAgentTemplateBase(BaseModel):
    key: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    template_content: str
    category: Optional[str] = None
    required_variables: Optional[Dict[str, Any]] = None
    supported_tools: Optional[List[str]] = None
    example_config: Optional[Dict[str, Any]] = None
    example_output: Optional[str] = None
    is_builtin: bool = True
    is_active: bool = True


class AtomicAgentTemplateCreate(AtomicAgentTemplateBase):
    pass


class AtomicAgentTemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    template_content: Optional[str] = None
    category: Optional[str] = None
    required_variables: Optional[Dict[str, Any]] = None
    supported_tools: Optional[List[str]] = None
    example_config: Optional[Dict[str, Any]] = None
    example_output: Optional[str] = None
    is_builtin: Optional[bool] = None
    is_active: Optional[bool] = None


class AtomicAgentTemplateRead(AtomicAgentTemplateBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class StandardToolBase(BaseModel):
    key: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    package_name: str
    import_path: str
    class_name: str
    config_schema: Optional[Dict[str, Any]] = None
    default_config: Optional[Dict[str, Any]] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    embedding_text: Optional[str] = None
    compatible_templates: Optional[List[str]] = None
    requires_api_key: bool = False
    is_active: bool = True


class StandardToolCreate(StandardToolBase):
    pass


class StandardToolUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    package_name: Optional[str] = None
    import_path: Optional[str] = None
    class_name: Optional[str] = None
    config_schema: Optional[Dict[str, Any]] = None
    default_config: Optional[Dict[str, Any]] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    embedding_text: Optional[str] = None
    compatible_templates: Optional[List[str]] = None
    requires_api_key: Optional[bool] = None
    is_active: Optional[bool] = None


class StandardToolRead(StandardToolBase):
    id: UUID
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MetaAgentPromptBase(BaseModel):
    key: str = Field(..., max_length=50)
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: str
    user_prompt_template: Optional[str] = None
    version: str = "v1.0"
    is_active: bool = True
    traffic_weight: float = 1.0
    avg_acceptance_rate: Optional[float] = None
    avg_confidence_score: Optional[float] = None
    total_uses: int = 0


class MetaAgentPromptCreate(MetaAgentPromptBase):
    pass


class MetaAgentPromptUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    user_prompt_template: Optional[str] = None
    version: Optional[str] = None
    is_active: Optional[bool] = None
    traffic_weight: Optional[float] = None
    avg_acceptance_rate: Optional[float] = None
    avg_confidence_score: Optional[float] = None
    total_uses: Optional[int] = None


class MetaAgentPromptRead(MetaAgentPromptBase):
    id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MetaAgentDecisionCreate(BaseModel):
    user_request: str
    conversation_context: Optional[Dict[str, Any]] = None
    selected_template: Optional[str] = None
    generated_config: Optional[Dict[str, Any]] = None
    selected_tools: Optional[List[str]] = None
    llm_model: Optional[str] = None
    llm_prompt: Optional[str] = None
    llm_response: Optional[str] = None
    llm_tokens_used: Optional[int] = None
    llm_cost_usd: Optional[float] = None
    decision_time_ms: Optional[int] = None
    confidence_score: Optional[float] = None
    was_accepted: Optional[bool] = None
    user_feedback: Optional[str] = None
    rejection_reason: Optional[str] = None


class MetaAgentDecisionRead(MetaAgentDecisionCreate):
    id: UUID
    agent_id: Optional[UUID] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class MetaAgentGenerateRequest(BaseModel):
    user_request: str
    conversation_context: Optional[Dict[str, Any]] = None
    preferred_template: Optional[str] = None
    preferred_tools: Optional[List[str]] = None
    credential_id: Optional[str] = Field(None, description="LLM Gateway 凭证 ID，用于指定使用的 LLM Provider 凭证")
    options: Optional[Dict[str, Any]] = Field(None, description="生成选项，如 skip_initial_review, include_review_in_repo")


class MetaAgentGenerateResponse(BaseModel):
    decision_id: UUID
    selected_template: Optional[str] = None
    generated_config: Optional[Dict[str, Any]] = None
    selected_tools: Optional[List[str]] = None
    confidence_score: Optional[float] = None
    generated_code: Optional[str] = Field(None, description="生成的 Python 代码（如果使用模板渲染）")
    code_files: Optional[Dict[str, str]] = Field(None, description="生成的代码文件结构（文件路径到内容）")
    gitea: Optional[Dict[str, Any]] = Field(None, description="Gitea 仓库信息（如果已创建）")
    agent_id: Optional[UUID] = Field(None, description="注册的 Agent ID（如果已自动注册）")
    agent_key: Optional[str] = Field(None, description="注册的 Agent Key（如果已自动注册，用于跳转到详情页）")
    code_preview: Optional[Dict[str, Any]] = Field(None, description="代码预览信息（文件列表等）")
    initial_review: Optional[Dict[str, Any]] = Field(None, description="初始审查报告（如果执行了审查）")


class MetaAgentFeedbackRequest(BaseModel):
    feedback: str = Field(..., description="用户反馈内容")
    was_accepted: Optional[bool] = Field(None, description="是否接受生成的 Agent")
    rejection_reason: Optional[str] = Field(None, description="拒绝原因（如果未接受）")


# ============================
# Meta-Agent Review schemas
# ============================

class ReviewIssue(BaseModel):
    """审查问题"""
    id: str
    severity: str = Field(..., description="blocking, warning, info")
    category: str = Field(..., description="code_structure, prompt_quality, business_logic, dependencies_security")
    title: str
    description: str
    location: Optional[Dict[str, Any]] = None  # {file: str, line_start: int, line_end: int}
    suggestion: Optional[str] = None
    code_snippet: Optional[str] = None
    suggested_fix: Optional[str] = None


class ReviewSuggestion(BaseModel):
    """审查建议"""
    id: str
    category: str = Field(..., description="testing, documentation, performance, security")
    title: str
    description: str
    priority: Optional[str] = Field(None, description="high, medium, low")


class ReviewSummary(BaseModel):
    """审查摘要"""
    completeness_score: float = Field(..., ge=0.0, le=1.0)
    quality_score: float = Field(..., ge=0.0, le=1.0)
    ready_for_release: Optional[bool] = None  # 仅 release_review 有值
    blocking_issues_count: int = 0
    warning_issues_count: int = 0
    suggestion_count: int = 0
    overall_assessment: Optional[str] = None


class ReleaseDecision(BaseModel):
    """发布判定（仅 release_review）"""
    allowed: bool
    reason: str
    conditions: Optional[List[str]] = None


class MetaAgentReviewRead(BaseModel):
    """审查记录读取"""
    id: UUID
    agent_id: UUID
    decision_id: Optional[UUID] = None
    review_type: str  # initial_review, release_review, manual_review
    source: str  # generated, gitea
    commit_sha: Optional[str] = None
    code_snapshot: Optional[Dict[str, Any]] = None
    summary: Dict[str, Any]
    issues: List[Dict[str, Any]]
    suggestions: List[Dict[str, Any]]
    passed: Optional[bool] = None
    release_decision: Optional[ReleaseDecision] = None  # 发布判定（仅 release_review）
    llm_model: Optional[str] = None
    llm_tokens_used: Optional[int] = None
    llm_cost_usd: Optional[float] = None
    review_time_ms: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MetaAgentReviewRequest(BaseModel):
    """手动触发审查请求"""
    review_type: Literal["manual_review", "release_review"] = Field("manual_review", description="审查类型：manual_review, release_review")
    source: Literal["gitea", "generated"] = Field("gitea", description="代码来源：generated, gitea")
    version: Optional[str] = Field("latest", description="版本号或 latest")
    commit_sha: Optional[str] = Field(None, description="Git Commit SHA（如果指定）")
    credential_id: Optional[str] = Field(None, description="LLM Gateway 凭证 ID")


class MetaAgentReviewResponse(BaseModel):
    """审查响应"""
    review_id: UUID
    agent_id: UUID
    review_type: str
    summary: Dict[str, Any]
    issues: List[Dict[str, Any]]
    suggestions: List[Dict[str, Any]]
    passed: Optional[bool] = None
    release_decision: Optional[ReleaseDecision] = None  # 发布判定（仅 release_review）
    llm_metadata: Optional[Dict[str, Any]] = None


# ============================
# Meta-Agent Version Management schemas
# ============================

class DesignVersionCreate(BaseModel):
    """创建设计版本请求"""
    version: str = Field(..., description="版本号，如 v1.0")
    description: Optional[str] = Field(None, description="版本说明")
    source: Literal["ai_generated", "human_refined"] = Field("ai_generated", description="来源：ai_generated 或 human_refined")
    topology: Optional[Dict[str, Any]] = Field(None, description="拓扑图（可选，如果不传则从代码解析）")
    input_schema: Optional[Dict[str, Any]] = Field(None, description="输入 Schema（可选）")
    output_schema: Optional[Dict[str, Any]] = Field(None, description="输出 Schema（可选）")


class ReleaseVersionCreate(BaseModel):
    """创建发布版本请求"""
    version: str = Field(..., description="版本号，如 v1.0")
    description: str = Field(..., description="版本说明")
    base_commit: Optional[str] = Field(None, description="基于哪个 commit（默认 main HEAD）")
    credential_id: Optional[str] = Field(None, description="LLM Gateway 凭证 ID（用于发布审查）")
    options: Optional[Dict[str, Any]] = Field(None, description="选项，如 force_release（跳过审查）")


class SnapshotRead(BaseModel):
    """快照读取模型"""
    id: UUID
    agent_id: UUID
    version: str
    snapshot_type: str  # design | release
    git_tag: str
    git_commit_sha: str
    topology_snapshot: Dict[str, Any]
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    dependencies: Optional[Dict[str, Any]] = None
    code_stats: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    source: str
    created_by: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReleaseVersionResponse(BaseModel):
    """发布版本响应（包含审查结果）"""
    snapshot: SnapshotRead
    release_review: Optional[Dict[str, Any]] = None  # 审查结果（如果进行了审查）


class SnapshotListResponse(BaseModel):
    """版本列表响应"""
    items: List[SnapshotRead]
    total: int
    page: int
    page_size: int


class SnapshotSummary(BaseModel):
    """快照摘要（用于对比）"""
    snapshot_id: UUID
    version: str
    snapshot_type: str
    git_tag: str


class VersionDiff(BaseModel):
    """版本对比响应"""
    left: SnapshotSummary
    right: SnapshotSummary
    diff: Dict[str, Any]
    summary: str


class RuntimeInfo(BaseModel):
    """运行时信息响应"""
    agent_id: UUID
    agent_key: str
    repo_url: str
    branch: str
    latest_commit: Dict[str, Any]
    current_topology: Optional[Dict[str, Any]] = None
    current_input_schema: Optional[Dict[str, Any]] = None
    current_output_schema: Optional[Dict[str, Any]] = None
    latest_release: Optional[Dict[str, Any]] = None  # 最新发布版本信息


# ==================== Agent 测试运行相关 Schema ====================

class AgentTestRunCreate(BaseModel):
    """创建 Agent 测试运行请求"""
    input: Dict[str, Any] = Field(..., description="测试输入参数")
    credential_id: Optional[str] = Field(None, description="全局默认 LLM 凭证 ID")
    node_config_overrides: Optional[Dict[str, Dict[str, Any]]] = Field(None, description="节点级 LLM 配置覆盖")
    timeout_seconds: Optional[int] = Field(None, ge=10, le=600, description="执行超时（秒）")
    branch: Optional[str] = Field("main", description="分支名称")
    commit_sha: Optional[str] = Field(None, description="Commit SHA（可选，留空使用分支最新提交）")


class AgentTestRunResponse(BaseModel):
    """Agent 测试运行响应"""
    id: str
    status: str
    message: Optional[str] = None
    estimated_wait_seconds: Optional[int] = None


class AgentTestRunRead(BaseModel):
    """Agent 测试运行详情"""
    id: str
    agent_id: str
    version_id: Optional[str] = None
    
    # 测试配置
    test_input: Dict[str, Any]
    credential_id: Optional[str] = None
    node_config_overrides: Optional[Dict[str, Dict[str, Any]]] = None
    timeout_seconds: int
    commit_sha: Optional[str] = None
    branch: str
    
    # 执行状态
    status: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    
    # 执行结果
    output: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    error_type: Optional[str] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    
    # LLM 调用追踪
    llm_calls: List[Dict[str, Any]] = Field(default_factory=list)
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    
    # 执行指标
    execution_time_ms: Optional[int] = None
    code_fetch_time_ms: Optional[int] = None
    
    # 元数据
    created_by: Optional[str] = None
    created_at: str
    updated_at: str
    
    @classmethod
    def from_orm(cls, obj: "models.AgentTestRun") -> "AgentTestRunRead":
        """从 ORM 模型转换为 Schema"""
        return cls(
            id=str(obj.id),
            agent_id=str(obj.agent_id),
            version_id=str(obj.version_id) if obj.version_id else None,
            test_input=obj.test_input,
            credential_id=str(obj.credential_id) if obj.credential_id else None,
            node_config_overrides=obj.node_config_overrides,
            timeout_seconds=obj.timeout_seconds,
            commit_sha=obj.commit_sha,
            branch=obj.branch,
            status=obj.status,
            started_at=obj.started_at.isoformat() if obj.started_at else None,
            completed_at=obj.completed_at.isoformat() if obj.completed_at else None,
            output=obj.output,
            error_message=obj.error_message,
            error_type=obj.error_type,
            stdout=obj.stdout,
            stderr=obj.stderr,
            llm_calls=obj.llm_calls or [],
            total_tokens=obj.total_tokens or 0,
            total_cost_usd=float(obj.total_cost_usd or 0),
            execution_time_ms=obj.execution_time_ms,
            code_fetch_time_ms=obj.code_fetch_time_ms,
            created_by=str(obj.created_by) if obj.created_by else None,
            created_at=obj.created_at.isoformat(),
            updated_at=obj.updated_at.isoformat(),
        )


class AgentTestRunSummary(BaseModel):
    """Agent 测试运行摘要（用于列表）"""
    id: str
    status: str
    commit_sha: Optional[str] = None
    execution_time_ms: Optional[int] = None
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    error_message: Optional[str] = None
    created_at: str


class AgentTestRunHistoryResponse(BaseModel):
    """Agent 测试运行历史响应"""
    items: List[AgentTestRunSummary]
    total: int
    limit: int
    offset: int
    latest_release: Optional[Dict[str, Any]] = None

