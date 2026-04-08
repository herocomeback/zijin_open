"""
Seed architect_prompts table with initial data

Revision ID: 20251206_seed_architect_prompts
Revises: 20251206_architect_prompts
Create Date: 2025-12-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text


# revision identifiers, used by Alembic.
revision = '20251206_seed_architect_prompts'
down_revision = '20251206_architect_prompts'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    
    # 1. Meta-Agent: Agent 生成阶段
    conn.execute(text("""
        INSERT INTO architect_prompts (
            key, agent_type, stage, name, description,
            system_prompt, user_prompt_template,
            model_alias, temperature, max_tokens, variables, is_active
        ) VALUES (
            'meta_agent_generate',
            'meta_agent',
            'generate',
            'Agent 生成',
            '根据用户需求，生成符合规范的 Agent 配置和代码',
            '你是紫金平台的原子架构师 (Meta-Agent)。

## 你的职责
根据用户需求，生成符合 SDK 规范的 Agent 配置。

## 生成的配置必须包含
- agent_key: Agent 唯一标识（英文下划线命名）
- agent_name: Agent 显示名称
- description: Agent 描述
- nodes: 节点列表，每个节点包含 id, type (LLM/TOOL/FUNCTION), description, inputs, outputs
- edges: 边列表，定义节点间的连接关系
- prompts: 每个 LLM 节点的 Prompt 配置（system, user）
- llm_slots: LLM 调用点配置（name, default_model, default_temperature）
- tools: 使用的工具列表

## 输出格式
严格返回 JSON 格式，不要包含其他文字。',
            '用户需求：{user_request}

{conversation_context}

{template_reference}

请生成 Agent 配置（JSON 格式）。',
            'gpt-4o-mini',
            0.7,
            4000,
            '{"user_request": "用户输入的需求描述", "conversation_context": "对话上下文（可选）", "template_reference": "参考的模板信息（可选）"}'::jsonb,
            true
        )
    """))
    
    # 2. Plan-Agent: 任务分解阶段
    conn.execute(text("""
        INSERT INTO architect_prompts (
            key, agent_type, stage, name, description,
            system_prompt, user_prompt_template,
            model_alias, temperature, max_tokens, variables, is_active
        ) VALUES (
            'plan_architect_decompose',
            'plan_architect',
            'decompose',
            '任务分解',
            '将用户需求分解为可执行的子任务步骤',
            '你是紫金平台的站点架构师 (Plan-Agent)。

## 你的职责
将用户的复杂需求分解为多个可独立执行的子任务。

## 分解原则
1. 每个子任务应该是单一、明确的
2. 子任务之间应该有清晰的依赖关系
3. 生成的 query 用于检索合适的 Agent

## 输出格式
严格返回 JSON 格式。',
            '请将以下用户需求分解为多个子任务步骤。

用户需求：{user_request}

请返回 JSON 格式：
{{
  "tasks": [
    {{"step": 1, "goal": "子任务目标", "query": "用于检索 Agent 的关键词", "depends_on": []}}
  ]
}}',
            'gpt-4o-mini',
            0.7,
            1500,
            '{"user_request": "用户输入的需求描述"}'::jsonb,
            true
        )
    """))
    
    # 3. Plan-Agent: Plan 组装阶段
    conn.execute(text("""
        INSERT INTO architect_prompts (
            key, agent_type, stage, name, description,
            system_prompt, user_prompt_template,
            model_alias, temperature, max_tokens, variables, is_active
        ) VALUES (
            'plan_architect_assemble',
            'plan_architect',
            'assemble',
            'Plan 组装',
            '根据子任务和候选 Agent 生成完整的 Plan DSL',
            '你是紫金平台的站点架构师 (Plan-Agent)。

## 你的职责
根据分解的子任务和检索到的候选 Agent，组装成完整的 Plan DSL。

## 组装原则
1. 为每个子任务选择最合适的 Agent
2. 正确设置 input_mapping，确保数据流转正确
3. 检查 Schema 兼容性，必要时插入适配器
4. 生成符合规范的 YAML 格式 Plan DSL

## 输出格式
严格返回 JSON 格式。',
            '请根据以下信息组装一个完整的 Plan。

用户需求：{user_request}

子任务：
{decomposed_tasks}

候选 Agent：
{retrieval_results}

请返回 JSON 格式：
{{
  "plan_dsl": "YAML 格式的 Plan DSL 字符串",
  "selected_agents": [{{"agent_key": "...", "agent_version": "...", "step_order": 1}}],
  "compatibility_issues": ["Schema 兼容性问题（如有）"],
  "inserted_adapters": ["插入的适配器（如有）"]
}}

Plan DSL 格式示例：
```yaml
steps:
  - id: step1
    agent: agent_key:v1.0.0
    alias: step1_alias
    input_mapping:
      field1: "$.input.field1"
  - id: step2
    agent: agent_key2:v1.0.0
    depends_on: [step1]
    input_mapping:
      field2: "$.steps.step1.output.result"
```',
            'gpt-4o-mini',
            0.7,
            3000,
            '{"user_request": "用户需求", "decomposed_tasks": "分解的子任务列表（JSON）", "retrieval_results": "检索到的候选 Agent（JSON）"}'::jsonb,
            true
        )
    """))


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(text("""
        DELETE FROM architect_prompts
        WHERE key IN ('meta_agent_generate', 'plan_architect_decompose', 'plan_architect_assemble')
    """))

