"""
代码生成服务：将 Meta-Agent 生成的 JSON 配置转换为 Python 代码
"""
import json
import logging
import time
import yaml
from typing import Dict, Any, Optional, List
from pathlib import Path
from dataclasses import dataclass

from app.core.shangshu import ShangshuFormatter
from app.services.gitea_client import GiteaClient

logger = logging.getLogger(__name__)
formatter = ShangshuFormatter(None)  # 不需要 graph 参数用于模板渲染


@dataclass
class DeploymentResult:
    """部署结果"""
    repo_url: str
    branch: str
    files: List[str]
    commit_sha: Optional[str] = None


def render_agent_code_from_template(
    template_content: str,
    config: Dict[str, Any],
    agent_key: str,
    agent_name: Optional[str] = None,
) -> str:
    """
    使用 Jinja2 模板渲染生成 Agent Python 代码
    
    Args:
        template_content: Jinja2 模板内容
        config: Agent 配置（JSON 格式，从 Meta-Agent 生成）
        agent_key: Agent key
        agent_name: Agent 名称（可选）
    
    Returns:
        渲染后的 Python 代码字符串
    """
    # 准备渲染上下文
    context = {
        "agent_key": agent_key,
        "agent_name": agent_name or agent_key,
        "config": config,
        "nodes": config.get("nodes", []),
        "edges": config.get("edges", []),
        "tools": config.get("tools", []),
        "prompts": config.get("prompts", {}),
    }
    
    try:
        # 使用 ShangshuFormatter 的模板渲染功能
        code = formatter.render_template(template_content, context, strict=False)
        return code
    except Exception as e:
        logger.error(f"Failed to render template for agent {agent_key}: {e}")
        raise


def generate_agent_structure(config: Dict[str, Any]) -> Dict[str, str]:
    """
    从配置生成 Agent 代码结构（多个文件）
    
    Returns:
        文件路径到文件内容的字典
    """
    files = {}
    
    # 复制 zijin_sdk.py 文件（SDK 独立文件，每次生成时复制）
    sdk_path = Path(__file__).parent.parent / "sdk" / "zijin_sdk.py"
    if sdk_path.exists():
        files["zijin_sdk.py"] = sdk_path.read_text(encoding="utf-8")
        logger.debug(f"Copied zijin_sdk.py to agent code")
    else:
        logger.warning(f"zijin_sdk.py not found at {sdk_path}, agent code may not work correctly")
    
    # 生成主文件 main.py
    main_code = _generate_main_file(config)
    files["main.py"] = main_code
    
    # 生成 prompts.yaml（如果有 prompts）
    if config.get("prompts"):
        prompts_yaml = _generate_prompts_yaml(
            config.get("prompts", {}),
            config.get("nodes", []),
            config.get("edges", []),
        )
        files["prompts.yaml"] = prompts_yaml
    
    # 生成 requirements.txt（main.py/zijin_sdk.py 依赖 langgraph/yaml 等，因此始终生成）
    requirements = _generate_requirements(config.get("tools", []))
    files["requirements.txt"] = requirements

    # 生成契约快照与示例请求，便于后续校验/自测
    files["contract.json"] = _generate_contract_snapshot(config)
    files["sample_request.json"] = _generate_sample_request(config)
    files["README.md"] = _generate_readme(config)
    
    return files


def _generate_main_file(config: Dict[str, Any]) -> str:
    """生成主 Python 文件（符合 SDK 规范，带兜底逻辑）"""
    nodes = config.get("nodes", [])
    edges = config.get("edges", [])
    agent_key = config.get("agent_key", config.get("key", "agent"))
    agent_name = config.get("agent_name", config.get("name", agent_key))
    input_schema = config.get("input_schema", {})
    output_schema = config.get("output_schema", {})
    llm_slots = config.get("llm_slots", [])
    prompts = config.get("prompts", {})

    def _py_str(value: Any) -> str:
        # Use JSON string literal as a safe Python string literal (escapes quotes/newlines).
        return json.dumps("" if value is None else str(value), ensure_ascii=False)

    # 规范化 edges：兼容 from/to 和 source/target
    normalized_edges = []
    for edge in edges:
        normalized_edge = {}
        normalized_edge["source"] = edge.get("source") or edge.get("from", "__start__")
        normalized_edge["target"] = edge.get("target") or edge.get("to", "__end__")
        if "condition_expr" in edge:
            normalized_edge["condition_expr"] = edge["condition_expr"]
        normalized_edges.append(normalized_edge)
    edges = normalized_edges

    # 规范化 nodes：兼容字符串数组和对象数组的 inputs/outputs
    normalized_nodes = []
    for node in nodes:
        normalized_node = node.copy()
        node_inputs = node.get("inputs", [])
        if node_inputs and isinstance(node_inputs[0], str):
            normalized_node["inputs"] = [
                {"field_name": inp, "field_type": "string", "is_required": True}
                for inp in node_inputs
            ]
        node_outputs = node.get("outputs", [])
        if node_outputs and isinstance(node_outputs[0], str):
            normalized_node["outputs"] = [
                {"field_name": out, "field_type": "string", "is_required": False}
                for out in node_outputs
            ]
        normalized_nodes.append(normalized_node)
    nodes = normalized_nodes

    # 如果没有 input_schema，根据第一个节点的 inputs 生成默认的
    if not input_schema and nodes:
        first_node = nodes[0]
        first_inputs = first_node.get("inputs", [])
        if first_inputs:
            properties = {}
            required = []
            for inp in first_inputs:
                field_name = inp.get("field_name", "") if isinstance(inp, dict) else str(inp)
                if field_name:
                    properties[field_name] = {
                        "type": inp.get("field_type", "string") if isinstance(inp, dict) else "string",
                        "description": inp.get("description", "") if isinstance(inp, dict) else ""
                    }
                    if inp.get("is_required", False) if isinstance(inp, dict) else True:
                        required.append(field_name)
            input_schema = {
                "type": "object",
                "properties": properties,
                "required": required
            }

    # 如果没有 output_schema，尝试兜底推断
    if not output_schema:
        output_schema = _infer_output_schema(nodes, edges)

    # 确保 edges 包含 START 和 END 连接
    node_ids = [node.get("id") for node in nodes if node.get("id")]
    if node_ids:
        has_start_edge = any(
            (edge.get("source") in ["__start__", "START"]) and edge.get("target") == node_ids[0]
            for edge in edges
        )
        if not has_start_edge:
            edges.insert(0, {"source": "__start__", "target": node_ids[0]})

        has_end_edge = any(
            edge.get("source") == node_ids[-1] and edge.get("target") in ["__end__", "END"]
            for edge in edges
        )
        if not has_end_edge:
            edges.append({"source": node_ids[-1], "target": "__end__"})

    # 构建 llm_slots 字典，方便节点查找
    llm_slots_map = {slot.get("name"): slot for slot in llm_slots if isinstance(slot, dict)}

    code_lines = [
        f'"""',
        f'{agent_name} Agent',
        f'Generated by Meta-Agent',
        f'"""',
        '',
        'from typing import Dict, Any, Optional, List',
        'from langgraph.graph import StateGraph',
        'import json',
        'import yaml',
        '',
        '# SDK 装饰器和工具（从本地 zijin_sdk.py 导入）',
        'from zijin_sdk import agent_node, load_prompts, call_llm',
        '',
        '',
        '# Agent 元数据',
        f'AGENT_KEY = "{agent_key}"',
        f'AGENT_NAME = "{agent_name}"',
        '',
        '# Agent 输入 Schema',
        f'INPUT_SCHEMA = {json.dumps(input_schema, indent=2, ensure_ascii=False)}',
        '',
        '# Agent 输出 Schema',
        f'OUTPUT_SCHEMA = {json.dumps(output_schema, indent=2, ensure_ascii=False)}',
        '',
    ]

    # 生成 LLM_SLOTS
    llm_nodes = [n for n in nodes if n.get("type", "").upper() == "LLM"]
    if llm_nodes:
        code_lines.append('# LLM Slots 配置（可通过 UI 或 API 覆盖）')
        code_lines.append('LLM_SLOTS = {')
        for node in llm_nodes:
            node_id = node.get("id", "node")
            slot_config = llm_slots_map.get(node_id, {})
            model = slot_config.get("default_model", "gpt-4o-mini")
            temperature = slot_config.get("default_temperature", 0.7)
            max_tokens = slot_config.get("default_max_tokens", 2000)
            code_lines.append(f'    "{node_id}": {{')
            # Prefer "model_alias" per SDK docs; SDK also accepts "model" for backward compatibility.
            code_lines.append(f'        "model_alias": "{model}",')
            code_lines.append(f'        "temperature": {temperature},')
            code_lines.append(f'        "max_tokens": {max_tokens},')
            code_lines.append(f'    }},')
        code_lines.append('}')
        code_lines.append('')
    else:
        code_lines.append('LLM_SLOTS = {}')
        code_lines.append('')

    code_lines.extend([
        '# Prompts 配置加载',
        'PROMPTS = load_prompts("prompts.yaml")',
        '',
        '',
        'def create_graph() -> StateGraph:',
        '    """创建 Agent 图"""',
        '    graph = StateGraph(dict)',
        '',
    ])

    # 添加节点，带 @agent_node 装饰器
    for node in nodes:
        node_id = node.get("id", "node")
        node_type = node.get("type", "LLM")
        node_description = node.get("description", "")
        node_inputs = node.get("inputs", [])
        node_outputs = node.get("outputs", [])

        inputs_meta = []
        for inp in node_inputs:
            field_name = inp.get("field_name") if isinstance(inp, dict) else str(inp)
            if not field_name:
                continue
            meta = {
                "field": field_name,
                "type": inp.get("field_type", "string") if isinstance(inp, dict) else "string",
                "required": inp.get("is_required", True) if isinstance(inp, dict) else True,
            }
            if isinstance(inp, dict) and inp.get("default_value") is not None:
                meta["default"] = inp.get("default_value")
            if isinstance(inp, dict) and inp.get("description"):
                meta["description"] = inp.get("description")
            inputs_meta.append(meta)

        outputs_meta = []
        for out in node_outputs:
            field_name = out.get("field_name") if isinstance(out, dict) else str(out)
            if not field_name:
                continue
            meta = {
                "field": field_name,
                "type": out.get("field_type", "string") if isinstance(out, dict) else "string",
            }
            if isinstance(out, dict) and out.get("description"):
                meta["description"] = out.get("description")
            outputs_meta.append(meta)

        code_lines.append(f'    # {node_type} node: {node_id}')
        code_lines.append(f'    @agent_node(')
        code_lines.append(f'        name="{node_id}",')
        code_lines.append(f'        inputs={json.dumps(inputs_meta, ensure_ascii=False)},')
        code_lines.append(f'        outputs={json.dumps(outputs_meta, ensure_ascii=False)},')
        code_lines.append(f'        description="{node_description}",')
        code_lines.append(f'        node_type="{node_type.lower()}"')
        code_lines.append('    )')
        code_lines.append(f'    def {node_id}(state: Dict[str, Any]) -> Dict[str, Any]:')
        code_lines.append(f'        """{node_description}"""')

        transformation_code = node.get("transformation_code", {})
        input_extraction = transformation_code.get("input_extraction", "")
        output_storage = transformation_code.get("output_storage", "")

        if input_extraction:
            code_lines.append('        # 从 state 提取输入参数')
            for line in input_extraction.strip().split('\n'):
                if line.strip():
                    code_lines.append(f'        {line.strip()}')
        else:
            if node_inputs:
                code_lines.append('        # 从 state 提取输入参数（自动生成，建议在配置中提供 transformation_code）')
                node_index = next((i for i, n in enumerate(nodes) if n.get("id") == node_id), -1)
                is_first_node = node_index == 0
                for inp in node_inputs:
                    field_name = inp.get("field_name", "") if isinstance(inp, dict) else str(inp)
                    if not field_name:
                        continue
                    if is_first_node:
                        code_lines.append(f'        {field_name} = state.get("input", {{}}).get("{field_name}", None)')
                    else:
                        code_lines.append(f'        {field_name} = state.get("{field_name}", None)')

        if node_type.upper() == "LLM":
            prompt_config = prompts.get(node_id, {})
            system_prompt = prompt_config.get("system", "你是一个 AI 助手。")
            user_prompt = prompt_config.get("user", "请处理以下输入：{input}")

            code_lines.append('')
            code_lines.append('        # LLM 调用（通过 zijin_sdk.call_llm，按 slot 解析模型）')
            code_lines.append('        ctx = state.get("_ctx") or {}')
            code_lines.append('        messages = [')
            code_lines.append(f'            {{"role": "system", "content": {_py_str(system_prompt)}}},')
            code_lines.append(f'            {{"role": "user", "content": {_py_str(user_prompt)}}}')
            code_lines.append('        ]')
            code_lines.append('        llm_resp = call_llm(')
            code_lines.append(f'            slot="{node_id}",')
            code_lines.append('            messages=messages,')
            code_lines.append('            ctx=ctx,')
            code_lines.append('            slot_defaults=LLM_SLOTS,')
            code_lines.append('        )')
            code_lines.append('        response_content = llm_resp.get("content")')
        else:
            code_lines.append('        # TODO: 在此处添加非 LLM 节点的实现')

        if output_storage:
            code_lines.append('')
            code_lines.append('        # 将输出写入 state')
            for line in output_storage.strip().split('\n'):
                if line.strip():
                    code_lines.append(f'        {line.strip()}')
        else:
            if node_outputs:
                code_lines.append('')
                code_lines.append('        # 将输出写入 state（自动生成，建议在配置中提供 transformation_code）')
                if node_type.upper() == "LLM":
                    for out in node_outputs:
                        field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
                        if field_name:
                            code_lines.append(f'        state["{field_name}"] = response_content')
                else:
                    for out in node_outputs:
                        field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
                        if field_name:
                            code_lines.append(f'        state["{field_name}"] = result  # TODO: 替换为实际输出值')
            else:
                code_lines.append('')
                code_lines.append('        # 将输出写入 state（默认）')
                if node_type.upper() == "LLM":
                    code_lines.append('        state["output"] = response_content')
                else:
                    code_lines.append('        state["output"] = result  # TODO: 替换为实际输出值')

        code_lines.append('')
        code_lines.append('        return state')
        code_lines.append('')
        code_lines.append(f'    graph.add_node("{node_id}", {node_id})')
        code_lines.append('')

    # 添加边（必须明确生成）
    if edges:
        code_lines.append('    # 添加边（定义节点连接关系）')
        for edge in edges:
            source = edge.get("source", "__start__")
            target = edge.get("target", "__end__")
            condition = edge.get("condition_expr")
            if condition:
                code_lines.append(f'    graph.add_conditional_edges("{source}", lambda x: "{target}", condition="{condition}")')
            else:
                code_lines.append(f'    graph.add_edge("{source}", "{target}")')
        code_lines.append('')
    else:
        if len(nodes) > 0:
            code_lines.append('    # 警告：配置中没有 edges，使用默认链式结构')
            code_lines.append('    # 建议：在配置中明确指定 edges')
            code_lines.append('    graph.add_edge("__start__", nodes[0]["id"])')
            prev_node_id = nodes[0].get("id", "node_0")
            for i, node in enumerate(nodes[1:], 1):
                node_id = node.get("id", f"node_{i}")
                code_lines.append(f'    graph.add_edge("{prev_node_id}", "{node_id}")')
                prev_node_id = node_id
            code_lines.append(f'    graph.add_edge("{prev_node_id}", "__end__")')
            code_lines.append('')

    code_lines.extend([
        '    graph.set_entry_point("__start__")',
        '    return graph.compile()',
        '',
        '',
        'def invoke(payload: Dict[str, Any], ctx: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:',
        '    """',
        '    Agent 调用入口（符合 SDK 规范）',
        '    ',
        '    Args:',
        '        payload: 输入参数，必须符合 INPUT_SCHEMA',
        '        ctx: 运行上下文（site/plan/agent/version/run_id），用于 LLM slot 解析',
        '    ',
        '    Returns:',
        '        Agent 执行结果',
        '    """',
        '    graph = create_graph()',
        '    state = {"input": payload, "_ctx": ctx or {}}',
        '    result = graph.invoke(state)',
        '    return result',
        '',
        '',
        'if __name__ == "__main__":',
        '    test_input = {}  # 根据 INPUT_SCHEMA 填写测试输入',
        '    result = invoke(test_input)',
        '    print(result)',
    ])

    return '\n'.join(code_lines)


def _generate_prompts_yaml(
    prompts: Dict[str, Any],
    nodes: List[Dict[str, Any]] = None,
    edges: List[Dict[str, Any]] = None,
) -> str:
    """
    生成 prompts.yaml 文件（符合 SDK 规范）

    兜底逻辑：
    - 如果缺少 _description，则从节点描述补齐
    - 如果缺少 _variables，则根据 inputs 和 edges 推断来源
    """
    nodes = nodes or []
    edges = edges or []
    result: Dict[str, Any] = {}

    for node_key, prompt_config in prompts.items():
        if not isinstance(prompt_config, dict):
            continue

        node_prompt: Dict[str, Any] = {}

        # _description
        if "_description" in prompt_config:
            node_prompt["_description"] = prompt_config["_description"]
        else:
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            node_prompt["_description"] = node_info.get("description", f"{node_key} 节点")

        # _variables
        if "_variables" in prompt_config:
            node_prompt["_variables"] = prompt_config["_variables"]
        else:
            node_info = next((n for n in nodes if n.get("id") == node_key), {})
            inferred = _infer_variables_from_node(node_info, nodes, edges)
            if inferred:
                node_prompt["_variables"] = inferred

        # system/user/assistant
        for prompt_type in ["system", "user", "assistant"]:
            if prompt_type in prompt_config:
                node_prompt[prompt_type] = prompt_config[prompt_type]

        result[node_key] = node_prompt

    return yaml.dump(result, allow_unicode=True, default_flow_style=False, sort_keys=False)


def _infer_variables_from_node(
    node: Dict[str, Any],
    all_nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """从节点 inputs 和拓扑关系推断 _variables"""
    variables: Dict[str, Any] = {}
    node_id = node.get("id", "")
    node_inputs = node.get("inputs", [])

    upstream_node_ids = [
        edge.get("source")
        for edge in edges
        if edge.get("target") == node_id and edge.get("source") not in ["__start__", "START"]
    ]

    upstream_outputs: Dict[str, str] = {}
    for upstream_id in upstream_node_ids:
        upstream_node = next((n for n in all_nodes if n.get("id") == upstream_id), {})
        for out in upstream_node.get("outputs", []):
            field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
            if field_name:
                upstream_outputs[field_name] = upstream_id

    for inp in node_inputs:
        field_name = inp.get("field_name", "") if isinstance(inp, dict) else str(inp)
        if not field_name:
            continue

        var_def: Dict[str, Any] = {
            "required": inp.get("is_required", True) if isinstance(inp, dict) else True,
            "description": inp.get("description", "") if isinstance(inp, dict) else "",
        }

        if field_name in upstream_outputs:
            var_def["source"] = "upstream_node_output"
            var_def["from_node"] = upstream_outputs[field_name]
        else:
            var_def["source"] = "input"
            if isinstance(inp, dict) and inp.get("default_value") is not None:
                var_def["default"] = inp.get("default_value")

        variables[field_name] = var_def

    return variables


def _infer_output_schema(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    """兜底推断 output_schema：优先找到连接 __end__ 的节点，否则取最后节点"""
    end_sources = [
        edge.get("source")
        for edge in edges
        if edge.get("target") in ["__end__", "END"]
    ]
    target_node = None
    if end_sources:
        target_id = end_sources[-1]
        target_node = next((n for n in nodes if n.get("id") == target_id), None)
    if not target_node and nodes:
        target_node = nodes[-1]

    if not target_node:
        return {"type": "object", "properties": {}}

    properties = {}
    required = []
    for out in target_node.get("outputs", []):
        field_name = out.get("field_name", "") if isinstance(out, dict) else str(out)
        if not field_name:
            continue
        properties[field_name] = {
            "type": out.get("field_type", "string") if isinstance(out, dict) else "string",
            "description": out.get("description", "") if isinstance(out, dict) else "",
        }
        if out.get("is_required", True) if isinstance(out, dict) else True:
            required.append(field_name)

    schema: Dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def _generate_contract_snapshot(config: Dict[str, Any]) -> str:
    """生成契约快照（input/output schema + nodes IO + llm_slots）"""
    nodes = config.get("nodes", []) or []
    node_contracts = []
    for n in nodes:
        node_contracts.append(
            {
                "id": n.get("id"),
                "type": n.get("type"),
                "inputs": n.get("inputs") or [],
                "outputs": n.get("outputs") or [],
            }
        )

    contract = {
        "agent_key": config.get("agent_key") or config.get("key"),
        "agent_name": config.get("agent_name") or config.get("name"),
        "version": config.get("version"),
        "input_schema": config.get("input_schema"),
        "output_schema": config.get("output_schema"),
        "nodes": node_contracts,
        "llm_slots": config.get("llm_slots") or [],
    }
    return json.dumps(contract, ensure_ascii=False, indent=2)


def _generate_sample_request(config: Dict[str, Any]) -> str:
    """根据 input_schema 生成示例请求"""
    schema = config.get("input_schema") or {}
    properties = schema.get("properties") or {}
    sample = {}
    for name, prop in properties.items():
        default = prop.get("default")
        if default is not None:
            sample[name] = default
        else:
            t = prop.get("type")
            # 简单兜底示例
            if t == "string":
                sample[name] = f"example_{name}"
            elif t == "number":
                sample[name] = 1
            elif t == "boolean":
                sample[name] = False
            elif t == "array":
                sample[name] = []
            elif t == "object":
                sample[name] = {}
            else:
                sample[name] = None
    return json.dumps({"input": sample, "ctx": {}}, ensure_ascii=False, indent=2)


def _generate_readme(config: Dict[str, Any]) -> str:
    """为生成的 Agent 附带 README，强调契约与 ctx 用法"""
    agent_key = config.get("agent_key") or config.get("key", "agent")
    lines = [
        f"# {agent_key} Agent",
        "",
        "## 契约与调用约束",
        "- 输入/输出 Schema、节点 inputs/outputs、LLM slots 构成契约，后续迭代不得破坏；详见 `contract.json`。",
        "- LLM 节点必须使用 `zijin_sdk.call_llm(slot=节点名, ctx=ctx, slot_defaults=LLM_SLOTS)`，禁止写死 provider/model/key。",
        "- 顶层入口 `invoke(payload, ctx=None)`：ctx 会传入 state `_ctx`，Plan/站点可覆盖 slot 配置。",
        "- 默认 LLM 配置在 `LLM_SLOTS`，可被 ctx 覆盖；缺 slot 应报错而不是静默降级。",
        "",
        "## 文件说明",
        "- `main.py`：Agent 主入口，节点定义、调用逻辑。",
        "- `prompts.yaml`：Prompt 配置。",
        "- `contract.json`：契约快照（schema + nodes IO + llm_slots）。",
        "- `sample_request.json`：示例调用，含 ctx 占位。",
        "- `requirements.txt`：依赖清单；`.env.example` 如有生成，需设置 `LLM_GATEWAY_URL` / credential。",
        "",
        "## 本地测试",
        "```bash",
        "python main.py  # 可在 main 中增加简单调用，或自写脚本调用 invoke(payload, ctx)",
        "```",
        "",
        "示例 Python 调用：",
        "```python",
        "from main import invoke",
        "ctx = {",
        '    "agent_key": "%s",' % agent_key,
        '    "agent_version": "%s",' % (config.get("version") or "v1.0.0"),
        '    "site_id": "site-123",',
        '    "plan_id": "plan-abc",',
        '    "run_id": "local-test",',
        '    "llm_slot_overrides": {',
        '        # "node_id": {"model_alias": "gpt-4o-mini", "credential_id": "cred-xyz"}',
        "    },",
        "}",
        "payload = {}  # 按 input_schema 填充（注意：invoke 的 payload 不是 HTTP body）",
        "print(invoke(payload, ctx=ctx))",
        "```",
        "",
        "HTTP 调用（如有封装 Web 服务）可直接参考 `sample_request.json` 的结构：",
        "```json",
        "{",
        "  \"input\": {\"...\": \"...\"},",
        "  \"ctx\": {}",
        "}",
        "```",
        "",
        "## 迭代注意",
        "- 不要重命名/删除节点、输入输出字段、llm slot；如需重大变更请新版本。",
        "- 修改 Prompt 或实现时，保持输入输出字段与契约一致；如需增加字段请更新 schema 并走兼容性校验。",
    ]
    return "\n".join(lines)


def _generate_requirements(tools: list) -> str:
    """生成 requirements.txt"""
    # main.py / zijin_sdk.py 基础依赖
    packages = {
        "langgraph>=0.1.0",
        "langchain>=0.2.0",
        "pydantic>=2.0.0",
        "PyYAML>=6.0",
    }

    # 工具到包的映射（简化版）
    tool_to_package = {
        "web_search": "tavily-python>=0.3.0",
        "tavily_search": "tavily-python>=0.3.0",
        "code_interpreter": "e2b>=0.15.0",
        "code_executor": "e2b>=0.15.0",
        "browser": "playwright>=1.40.0",
        "python_repl": "",  # 内置
        "calculator": "",  # 内置
        "file_reader": "",
    }

    for tool in tools or []:
        if isinstance(tool, str):
            tool_key = tool
        elif isinstance(tool, dict):
            tool_key = tool.get("key") or tool.get("name") or ""
        else:
            tool_key = str(tool)

        dep = tool_to_package.get(tool_key)
        if dep:
            packages.add(dep)

    lines = ["# Generated requirements.txt"]
    lines.extend(sorted(packages))
    return "\n".join(lines)


def save_agent_code_to_directory(
    code_files: Dict[str, str],
    output_dir: Path,
) -> Path:
    """
    将生成的代码文件保存到目录
    
    Args:
        code_files: 文件路径到文件内容的字典
        output_dir: 输出目录
    
    Returns:
        保存的目录路径
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    for file_path, content in code_files.items():
        file_full_path = output_dir / file_path
        file_full_path.parent.mkdir(parents=True, exist_ok=True)
        file_full_path.write_text(content, encoding="utf-8")
        logger.info(f"Saved {file_path} to {output_dir}")
    
    return output_dir


class AgentCodeGenerator:
    """完整的 Agent 代码生成器"""
    
    def __init__(self, gitea_client: Optional[GiteaClient] = None):
        self.gitea = gitea_client
    
    async def generate_and_deploy(
        self,
        agent_config: Dict,
        template: Any,  # AtomicAgentTemplate
        target_repo: str,
        branch: Optional[str] = None
    ) -> DeploymentResult:
        """
        完整的生成部署流程
        
        Args:
            agent_config: Meta-Agent 生成的 JSON 配置
            template: Agent 模板
            target_repo: 目标仓库 (格式: owner/repo)
            branch: 目标分支，None 则自动创建
        
        Returns:
            DeploymentResult 包含仓库URL、分支、文件列表
        """
        if not self.gitea:
            raise ValueError("GiteaClient is required for deployment")
        
        owner, repo = target_repo.split("/", 1)
        
        # 1. 生成代码文件
        files = self._generate_agent_files(agent_config, template)
        
        # 2. 创建分支 (如果指定)
        if branch:
            branch_name = branch
        else:
            branch_name = f"agent/{agent_config.get('key', 'agent')}-{int(time.time())}"
            try:
                await self.gitea.create_branch(owner, repo, branch_name)
            except Exception as e:
                logger.warning(f"Failed to create branch {branch_name}, using main: {e}")
                branch_name = "main"
        
        # 3. 推送代码
        commit_message = f"feat: 生成 Agent {agent_config.get('name', agent_config.get('key', 'agent'))}"
        push_results = await self.gitea.push_directory(
            owner, repo, files, commit_message, branch_name
        )
        
        # 4. 提取 commit SHA
        commit_sha = None
        if push_results:
            last_result = push_results[-1]
            commit_sha = last_result.get("commit", {}).get("sha")
        
        # 5. 返回结果
        return DeploymentResult(
            repo_url=f"{self.gitea.base_url}/{owner}/{repo}",
            branch=branch_name,
            files=list(files.keys()),
            commit_sha=commit_sha
        )
    
    def _generate_agent_files(
        self,
        config: Dict,
        template: Any  # AtomicAgentTemplate
    ) -> Dict[str, str]:
        """
        生成 Agent 代码文件结构
        
        Returns:
            {
                "agent_key/main.py": "...",
                "agent_key/prompts.yaml": "...",
                "agent_key/requirements.txt": "...",
                "agent_key/__init__.py": ""
            }
        """
        agent_key = config.get("key", "agent")
        
        # 主文件 - 使用模板渲染
        template_content = template.template_content if hasattr(template, 'template_content') else {}
        if isinstance(template_content, dict):
            # 如果模板内容是字典，尝试提取 main_template
            main_template = template_content.get("main_template", "")
        else:
            main_template = str(template_content) if template_content else ""
        
        if main_template:
            main_py = render_agent_code_from_template(
                template_content=main_template,
                config=config,
                agent_key=agent_key,
                agent_name=config.get("name", agent_key)
            )
        else:
            # 降级到基础生成
            main_py = _generate_main_file(config)
        
        # Prompt 配置
        prompts_yaml = _generate_prompts_yaml(
            config.get("prompts", {}),
            config.get("nodes", []),
            config.get("edges", []),
        )
        
        # 依赖文件
        requirements = self._generate_requirements(config)
        
        # 复制 zijin_sdk.py 文件（SDK 独立文件，每次生成时复制）
        sdk_path = Path(__file__).parent.parent / "sdk" / "zijin_sdk.py"
        if sdk_path.exists():
            sdk_content = sdk_path.read_text(encoding="utf-8")
            logger.debug(f"Copied zijin_sdk.py to agent code")
        else:
            logger.warning(f"zijin_sdk.py not found at {sdk_path}, agent code may not work correctly")
            sdk_content = "# zijin_sdk.py not found\n"
        
        # 其他文件
        files = {
            f"{agent_key}/main.py": main_py,
            f"{agent_key}/zijin_sdk.py": sdk_content,
            f"{agent_key}/prompts.yaml": prompts_yaml,
            f"{agent_key}/requirements.txt": requirements,
            f"{agent_key}/contract.json": _generate_contract_snapshot(config),
            f"{agent_key}/sample_request.json": _generate_sample_request(config),
            f"{agent_key}/README.md": _generate_readme(config),
            f"{agent_key}/__init__.py": f'"""Agent: {config.get("name", agent_key)}"""'
        }
        
        # 可选：生成 Dockerfile 和 .env.example
        if config.get("docker_image"):
            files[f"{agent_key}/Dockerfile"] = self._generate_dockerfile(config)
        
        files[f"{agent_key}/.env.example"] = self._generate_env_example(config)
        
        return files
    
    def _generate_prompts_yaml(self, config: Dict) -> str:
        """生成 prompts.yaml"""
        return _generate_prompts_yaml(
            config.get("prompts", {}),
            config.get("nodes", []),
            config.get("edges", []),
        )
    
    def _generate_requirements(self, config: Dict) -> str:
        """生成 requirements.txt"""
        base_deps = [
            "langgraph>=0.1.0",
            "langchain>=0.2.0",
            "pydantic>=2.0.0",
            "PyYAML>=6.0",
        ]
        
        # 根据工具添加依赖
        tool_deps = {
            "web_search": "tavily-python>=0.3.0",
            "tavily_search": "tavily-python>=0.3.0",
            "code_interpreter": "e2b>=0.15.0",
            "code_executor": "e2b>=0.15.0",
            "browser": "playwright>=1.40.0",
            "python_repl": "",  # 内置
            "calculator": "",  # 内置
        }
        
        tools = config.get("tools", [])
        for tool in tools:
            tool_key = tool.get("key") or tool.get("name") if isinstance(tool, dict) else str(tool)
            if tool_key in tool_deps and tool_deps[tool_key]:
                base_deps.append(tool_deps[tool_key])
        
        return "\n".join(sorted(set(base_deps)))
    
    def _generate_dockerfile(self, config: Dict) -> str:
        """生成 Dockerfile"""
        return """FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "main.py"]
"""
    
    def _generate_env_example(self, config: Dict) -> str:
        """生成 .env.example"""
        return """# LLM Gateway Configuration
LLM_GATEWAY_URL=http://llm-gateway:8888
LLM_GATEWAY_CREDENTIAL_ID=

# Agent Configuration
AGENT_KEY=
AGENT_NAME=
"""
