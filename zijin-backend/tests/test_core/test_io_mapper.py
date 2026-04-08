"""
IOMapper 单元测试 (TEST-01)

测试显式 IO 映射解析逻辑。
"""
import pytest
from unittest.mock import MagicMock

from app.core.io_mapper import IOMapper
from app.core.pangu import WorkflowStep
from app.graph.state import MasterState


class TestResolveInputs:
    """测试 resolve_inputs 方法"""

    def test_resolve_from_global_input(self):
        """从全局 input 解析"""
        state = MasterState(input={"topic": "AI技术", "language": "zh"})
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "query": "$.input.topic",
            "lang": "$.input.language"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"query": "AI技术", "lang": "zh"}

    def test_resolve_from_nested_input(self):
        """从嵌套 input 解析"""
        state = MasterState(input={
            "user": {
                "name": "张三",
                "profile": {"role": "admin"}
            }
        })
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "author": "$.input.user.name",
            "role": "$.input.user.profile.role"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"author": "张三", "role": "admin"}

    def test_resolve_from_ctx(self):
        """从上下文 ctx 解析"""
        state = MasterState(ctx={"run_id": "run-123", "site_id": "site-456"})
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "run": "$.ctx.run_id",
            "site": "$.ctx.site_id"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"run": "run-123", "site": "site-456"}

    def test_resolve_from_previous_step_outputs(self):
        """从前序步骤输出解析"""
        state = MasterState()
        state.data = {
            "steps": {
                "writer": {
                    "outputs": {
                        "content": "这是生成的内容",
                        "title": "AI 文章"
                    }
                }
            }
        }
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "text": "$.steps.writer.outputs.content",
            "heading": "$.steps.writer.outputs.title"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"text": "这是生成的内容", "heading": "AI 文章"}

    def test_resolve_mixed_sources(self):
        """混合来源解析"""
        state = MasterState(
            input={"topic": "机器学习"},
            ctx={"site_id": "site-001"}
        )
        state.data = {
            "steps": {
                "draft": {"outputs": {"content": "草稿内容"}}
            }
        }
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "topic": "$.input.topic",
            "site": "$.ctx.site_id",
            "draft": "$.steps.draft.outputs.content",
            "static": "固定值"  # 非表达式
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {
            "topic": "机器学习",
            "site": "site-001",
            "draft": "草稿内容",
            "static": "固定值"
        }

    def test_resolve_missing_path_returns_none(self):
        """缺失路径返回 None"""
        state = MasterState(input={})
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "missing": "$.input.nonexistent",
            "deep_missing": "$.input.a.b.c"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"missing": None, "deep_missing": None}

    def test_resolve_whole_input_object(self):
        """获取整个 input 对象"""
        state = MasterState(input={"a": 1, "b": 2})
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {"all_input": "$.input"}
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"all_input": {"a": 1, "b": 2}}

    def test_no_inputs_returns_none(self):
        """无 inputs 定义返回 None"""
        state = MasterState()
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = None
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved is None

    def test_empty_inputs_returns_empty_dict(self):
        """空 inputs 返回空字典"""
        state = MasterState()
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {}
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {}


class TestApplyOutputs:
    """测试 apply_outputs 方法"""

    def test_apply_explicit_outputs(self):
        """应用显式 outputs 定义"""
        state = MasterState()
        state.data = {"steps": {}}
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.id = "writer"
        step.outputs = {
            "content": "$.output.text",
            "word_count": "$.output.metadata.words"
        }
        
        agent_response = {
            "output": {
                "text": "生成的文章内容",
                "metadata": {"words": 500}
            },
            "metrics": {"latency_ms": 100}
        }
        
        result = mapper.apply_outputs(step, agent_response)
        
        assert result == {"content": "生成的文章内容", "word_count": 500}
        assert state.data["steps"]["writer"]["outputs"] == result

    def test_apply_default_outputs_no_definition(self):
        """无 outputs 定义时使用默认行为"""
        state = MasterState()
        state.data = {"steps": {}}
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.id = "validator"
        step.outputs = None
        
        agent_response = {
            "output": {"is_valid": True, "errors": []},
            "metrics": {"latency_ms": 50}
        }
        
        result = mapper.apply_outputs(step, agent_response)
        
        assert result == {"result": {"is_valid": True, "errors": []}}
        assert state.data["steps"]["validator"]["outputs"] == result

    def test_apply_metrics_extraction(self):
        """提取 metrics 数据"""
        state = MasterState()
        state.data = {"steps": {}}
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.id = "cost_step"
        step.outputs = {
            "cost": "$.metrics.total_cost_usd",
            "latency": "$.metrics.latency_ms"
        }
        
        agent_response = {
            "output": {"result": "ok"},
            "metrics": {"total_cost_usd": 0.05, "latency_ms": 200}
        }
        
        result = mapper.apply_outputs(step, agent_response)
        
        assert result == {"cost": 0.05, "latency": 200}

    def test_apply_whole_output_object(self):
        """获取整个 output 对象"""
        state = MasterState()
        state.data = {"steps": {}}
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.id = "full_out"
        step.outputs = {"all": "$.output"}
        
        agent_response = {"output": {"a": 1, "b": 2}}
        
        result = mapper.apply_outputs(step, agent_response)
        
        assert result == {"all": {"a": 1, "b": 2}}


class TestLegacyCompatibility:
    """测试旧版 DSL 兼容性"""

    def test_resolve_from_modules_namespace(self):
        """兼容 $.data.modules.xxx 语法"""
        state = MasterState()
        state.data = {
            "modules": {
                "writer": {"output": {"content": "旧版内容"}}
            }
        }
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {"text": "$.data.modules.writer.output.content"}
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"text": "旧版内容"}

    def test_resolve_legacy_short_syntax(self):
        """兼容 $.writer.output 旧版短语法"""
        state = MasterState()
        state.data = {
            "modules": {
                "writer": {"output": {"content": "短语法内容"}}
            }
        }
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {"text": "$.writer.output.content"}
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"text": "短语法内容"}


class TestEdgeCases:
    """边界情况测试"""

    def test_non_string_expression_passthrough(self):
        """非字符串表达式直接透传"""
        state = MasterState()
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "number": 42,
            "boolean": True,
            "list": [1, 2, 3],
            "dict": {"key": "value"}
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {
            "number": 42,
            "boolean": True,
            "list": [1, 2, 3],
            "dict": {"key": "value"}
        }

    def test_non_jsonpath_string_passthrough(self):
        """非 JSONPath 字符串直接透传"""
        state = MasterState()
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "prompt": "请生成一篇文章",
            "template": "Hello, {name}!"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {
            "prompt": "请生成一篇文章",
            "template": "Hello, {name}!"
        }

    def test_deeply_nested_access(self):
        """深层嵌套访问"""
        state = MasterState(input={
            "level1": {
                "level2": {
                    "level3": {
                        "level4": {"value": "深层值"}
                    }
                }
            }
        })
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {"deep": "$.input.level1.level2.level3.level4.value"}
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"deep": "深层值"}

    def test_access_array_in_path(self):
        """路径中包含数组（不支持，返回 None）"""
        state = MasterState(input={"items": [{"name": "a"}, {"name": "b"}]})
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        # 注意：当前实现不支持数组索引访问
        step.inputs = {"first": "$.input.items.0.name"}
        
        resolved = mapper.resolve_inputs(step)
        
        # 由于 split('.') 后 '0' 作为 key 访问 list，会返回 None
        assert resolved == {"first": None}

    def test_empty_state(self):
        """空状态"""
        state = MasterState()
        mapper = IOMapper(state)
        
        step = MagicMock(spec=WorkflowStep)
        step.inputs = {
            "a": "$.input.x",
            "b": "$.ctx.y",
            "c": "$.steps.z.outputs.w"
        }
        
        resolved = mapper.resolve_inputs(step)
        
        assert resolved == {"a": None, "b": None, "c": None}

