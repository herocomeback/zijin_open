"""
解析 Agent 源码，提取 atomic_* 所需元数据。
"""
import zipfile
import json
import hashlib
from pathlib import Path
from typing import Any, Dict, Optional
import yaml
import ast


def _ensure_dir_from_source(source_path: Path, workdir: Path) -> Path:
    """
    接受 zip 或已解压目录，返回可解析的源码目录。
    """
    if source_path.is_dir():
        return source_path
    if zipfile.is_zipfile(source_path):
        with zipfile.ZipFile(source_path, "r") as zf:
            unzip_dir = workdir / "unpacked"
            zf.extractall(unzip_dir)
            return unzip_dir
    raise ValueError("source_path must be a directory or zip bundle")


def parse_agent_source(source_path: Path) -> Dict[str, Any]:
    """
    解析源码目录，返回 atomic_* 所需的元数据结构。

    策略：
    - AST 扫描 @agent_node 获取节点/IO/描述
    - 扫描 graph.add_edge 调用获取拓扑边
    - 读取 prompts.yaml 生成节点 Prompt 资产
    - 指纹：对所有文件内容求 sha256
    """
    prompts_path = source_path / "prompts.yaml"
    warnings: list[str] = []
    nodes = _parse_python_nodes(source_path)
    edges = _parse_python_edges(source_path)

    if not prompts_path.exists():
        warnings.append("prompts.yaml not found; prompts will be empty")
    prompts_data = {}
    if prompts_path.exists():
        prompts_data = yaml.safe_load(prompts_path.read_text(encoding="utf-8")) or {}
        for node_key, conf in prompts_data.items():
            if not isinstance(conf, dict):
                continue
            node_prompts = []
            for prompt_type in ["system", "user", "assistant"]:
                if conf.get(prompt_type):
                    node_prompts.append(
                        {
                            "prompt_type": prompt_type,
                            "content": conf.get(prompt_type),
                            "variables": list((conf.get("_variables") or {}).keys()) if conf.get("_variables") else [],
                        }
                    )
            existing = next((n for n in nodes if n["node_key"] == node_key), None)
            if existing:
                existing_prompts = existing.get("prompts", [])
                existing_prompts.extend(node_prompts)
                existing["prompts"] = existing_prompts
                if not existing.get("description"):
                    existing["description"] = conf.get("_description")
            else:
                nodes.append(
                    {
                        "node_key": node_key,
                        "node_type": "LLM",
                        "name": conf.get("_description") or node_key,
                        "description": conf.get("_description"),
                        "inputs": [],
                        "outputs": [],
                        "prompts": node_prompts,
                        "configuration": {"model_alias": "gpt-4o-mini", "enabled": True},
                    }
                )
        _ensure_inputs_from_prompts(nodes, prompts_data, warnings)
    _ensure_outputs_from_returns(nodes, source_path)

    if not nodes:
        # 回退占位
        warnings.append("No @agent_node definitions found; generated fallback node")
        nodes.append(
            {
                "node_key": "main_node",
                "node_type": "LLM",
                "name": "Main",
                "description": "Auto-parsed main node",
                "inputs": [
                    {"field_name": "input", "field_type": "string", "direction": "INPUT", "is_required": True}
                ],
                "outputs": [
                    {"field_name": "output", "field_type": "string", "direction": "OUTPUT", "is_required": False}
                ],
                "prompts": [
                    {"prompt_type": "system", "content": "You are an assistant", "variables": []}
                ],
                "configuration": {"model_alias": "gpt-4o-mini", "temperature": 0.7, "enabled": True},
            }
        )

    node_keys = {n["node_key"] for n in nodes}
    for edge in edges:
        if edge["source_node"] not in node_keys or edge["target_node"] not in node_keys:
            warnings.append(f"Edge {edge['source_node']}->{edge['target_node']} references unknown node")

    topology = {"nodes": [{"id": n["node_key"], "type": n["node_type"], "label": n.get("name") or n["node_key"]} for n in nodes], "edges": edges}

    fingerprint = _calc_dir_fingerprint(source_path)

    # 生成全局输入/输出 schema（从所有节点的 I/O 聚合）
    global_input_schema = _build_global_input_schema(nodes)
    global_output_schema = _build_global_output_schema(nodes)

    # 校验节点和边的引用完整性
    _validate_topology(nodes, edges, warnings)

    return {
        "metadata": {
            "name": nodes[0]["name"] if nodes else "agent",
            "module": "default",
            "description": nodes[0].get("description") if nodes else None,
        },
        "global_input_schema": global_input_schema,
        "global_output_schema": global_output_schema,
        "nodes": nodes,
        "edges": edges,
        "topology_json": topology,
        "docker_image": _detect_docker_image(source_path),
        "minio_snapshot_path": _detect_minio_snapshot(source_path),
        "fingerprint": fingerprint,
        "warnings": warnings,
        "variables_map": _variables_from_prompts(prompts_data),
    }


def _build_global_input_schema(nodes: list[dict]) -> dict:
    """从所有节点的输入聚合生成全局输入 schema"""
    schema = {
        "type": "object",
        "properties": {},
        "required": []
    }
    seen_fields = set()
    
    for node in nodes:
        for input_field in node.get("inputs", []):
            field_name = input_field.get("field_name")
            if not field_name or field_name in seen_fields:
                continue
            seen_fields.add(field_name)
            schema["properties"][field_name] = {
                "type": input_field.get("field_type", "string"),
                "description": input_field.get("description"),
            }
            if input_field.get("is_required", False):
                schema["required"].append(field_name)
    
    return schema if schema["properties"] else {}


def _build_global_output_schema(nodes: list[dict]) -> dict:
    """从所有节点的输出聚合生成全局输出 schema"""
    schema = {
        "type": "object",
        "properties": {}
    }
    seen_fields = set()
    
    for node in nodes:
        for output_field in node.get("outputs", []):
            field_name = output_field.get("field_name")
            if not field_name or field_name in seen_fields:
                continue
            seen_fields.add(field_name)
            schema["properties"][field_name] = {
                "type": output_field.get("field_type", "string"),
                "description": output_field.get("description"),
            }
    
    return schema if schema["properties"] else {}


def _validate_topology(nodes: list[dict], edges: list[dict], warnings: list[str]) -> None:
    """校验拓扑完整性：节点引用、边引用等"""
    node_keys = {n["node_key"] for n in nodes}
    
    for edge in edges:
        source = edge.get("source_node")
        target = edge.get("target_node")
        if source not in node_keys:
            warnings.append(f"Edge source node '{source}' not found in nodes")
        if target not in node_keys:
            warnings.append(f"Edge target node '{target}' not found in nodes")
    
    # 检查孤立节点（没有入边也没有出边）
    connected_nodes = set()
    for edge in edges:
        connected_nodes.add(edge.get("source_node"))
        connected_nodes.add(edge.get("target_node"))
    
    isolated = node_keys - connected_nodes
    if len(isolated) > 1:  # 允许一个孤立节点（可能是入口节点）
        warnings.append(f"Isolated nodes detected: {isolated}")


def _detect_docker_image(source_path: Path) -> Optional[str]:
    """检测 Docker 镜像信息（从 Dockerfile 或 docker-compose.yml）"""
    dockerfile = source_path / "Dockerfile"
    if dockerfile.exists():
        try:
            content = dockerfile.read_text(encoding="utf-8")
            # 简单提取 FROM 行
            for line in content.splitlines():
                if line.strip().startswith("FROM"):
                    parts = line.strip().split()
                    if len(parts) > 1:
                        return parts[1]
        except Exception:
            pass
    return None


def _detect_minio_snapshot(source_path: Path) -> Optional[str]:
    """检测 MinIO 快照路径（从配置文件或 .minio 目录）"""
    minio_dir = source_path / ".minio"
    if minio_dir.exists() and minio_dir.is_dir():
        return f"snapshots/{source_path.name}"
    return None


def _calc_dir_fingerprint(path: Path) -> str:
    hashes = []
    for p in sorted(path.rglob("*")):
        if p.is_file():
            try:
                data = p.read_bytes()
            except Exception:
                continue
            hashes.append(hashlib.sha256(data).hexdigest())
    joined = "".join(hashes).encode()
    return hashlib.sha256(joined).hexdigest()


def _parse_python_nodes(source_dir: Path) -> list[dict]:
    results: list[dict] = []
    for pyfile in source_dir.rglob("*.py"):
        try:
            tree = ast.parse(pyfile.read_text(encoding="utf-8"))
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                meta = _extract_agent_node_meta(node)
                if meta:
                    results.append(meta)
    return results


def _extract_agent_node_meta(func: ast.FunctionDef) -> dict | None:
    for deco in func.decorator_list:
        if isinstance(deco, ast.Name) and deco.id == "agent_node":
            kwargs = _kw_to_dict(deco.keywords)
            return _build_meta(kwargs, func)
        if isinstance(deco, ast.Call) and isinstance(deco.func, ast.Name) and deco.func.id == "agent_node":
            kwargs = _kw_to_dict(deco.keywords)
            return _build_meta(kwargs, func)
    return None


def _kw_to_dict(keywords: list[ast.keyword]) -> dict:
    result = {}
    for kw in keywords:
        key = kw.arg
        if key is None:
            continue
        result[key] = _literal_eval_safe(kw.value)
    return result


def _literal_eval_safe(node: ast.AST):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def _infer_type_from_annotation(annotation: ast.AST) -> str:
    """从类型注解推断类型字符串"""
    if isinstance(annotation, ast.Name):
        return annotation.id
    if isinstance(annotation, ast.Constant):
        return str(annotation.value)
    if isinstance(annotation, ast.Subscript):
        if isinstance(annotation.value, ast.Name):
            base = annotation.value.id
            if base in ("List", "Dict", "Optional", "Union"):
                return base.lower()
            return base
    return "string"


def _extract_function_signature(func: ast.FunctionDef) -> tuple[list[str], dict[str, str]]:
    """从函数签名提取参数名和类型注解"""
    param_names = []
    param_types = {}
    for arg in func.args.args:
        if arg.arg == "self":
            continue
        param_names.append(arg.arg)
        if arg.annotation:
            param_types[arg.arg] = _infer_type_from_annotation(arg.annotation)
    return param_names, param_types


def _build_meta(kwargs: dict, func: ast.FunctionDef) -> dict:
    """
    增强的 @agent_node 装饰器解析
    
    支持的装饰器参数:
        @agent_node(
            node_type="LLM",
            name="节点名称",
            description="节点描述",
            model_alias="gpt-4o",           # 新增: 模型别名
            retry_policy={"max_retries": 3}, # 新增: 重试策略
            timeout=30,                      # 新增: 超时设置
            cache_key="user_id"              # 新增: 缓存键
        )
    """
    node_key = kwargs.get("name") or func.name
    explicit_inputs = kwargs.get("inputs") or []
    explicit_outputs = kwargs.get("outputs") or []
    description = kwargs.get("description") or ast.get_docstring(func)
    node_type = kwargs.get("node_type") or "LLM"
    
    # 从函数签名推断输入参数
    param_names, param_types = _extract_function_signature(func)
    inferred_inputs = []
    for param in param_names:
        if param not in explicit_inputs:
            inferred_inputs.append(param)
    
    # 合并显式声明的和推断的输入
    all_inputs = list(set(explicit_inputs + inferred_inputs))
    
    # 构建配置对象（支持新增的配置参数）
    configuration = {
        "model_alias": kwargs.get("model_alias", "gpt-4o-mini"),
        "enabled": kwargs.get("enabled", True),
    }
    
    # 新增配置参数
    if "retry_policy" in kwargs:
        configuration["retry_policy"] = kwargs["retry_policy"]
    if "timeout" in kwargs:
        configuration["timeout"] = kwargs["timeout"]
    if "cache_key" in kwargs:
        configuration["cache_key"] = kwargs["cache_key"]
    
    return {
        "node_key": node_key,
        "node_type": node_type,
        "name": node_key,
        "description": description,
        "inputs": [
            {
                "field_name": f,
                "field_type": param_types.get(f, "string"),
                "direction": "INPUT",
                "is_required": f in explicit_inputs or f not in inferred_inputs,
            }
            for f in all_inputs
        ],
        "outputs": [
            {"field_name": f, "field_type": "string", "direction": "OUTPUT", "is_required": False}
            for f in explicit_outputs
        ],
        "prompts": [],
        "configuration": configuration,
    }


def _parse_python_edges(source_dir: Path) -> list[dict]:
    edges: list[dict] = []
    for pyfile in source_dir.rglob("*.py"):
        try:
            tree = ast.parse(pyfile.read_text(encoding="utf-8"))
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "add_edge" and len(node.args) >= 2:
                    src = _literal_eval_safe(node.args[0])
                    tgt = _literal_eval_safe(node.args[1])
                    if isinstance(src, str) and isinstance(tgt, str):
                        edges.append(
                            {
                                "source_node": src,
                                "target_node": tgt,
                                "edge_type": "default",
                            }
                        )
    return edges


def _ensure_inputs_from_prompts(nodes: list[dict], prompts_data: dict, warnings: list[str]) -> None:
    if not prompts_data:
        return
    node_map = {n["node_key"]: n for n in nodes}
    for node_key, conf in prompts_data.items():
        if not isinstance(conf, dict):
            continue
        node = node_map.get(node_key)
        if not node:
            warnings.append(f"Prompt references unknown node: {node_key}")
            continue
        variables = conf.get("_variables") or {}
        if not isinstance(variables, dict):
            continue
        for var_name, var_meta in variables.items():
            if not isinstance(var_meta, dict):
                continue
            existing = next((i for i in node.get("inputs", []) if i.get("field_name") == var_name), None)
            inferred_type = var_meta.get("type") or (existing.get("field_type") if existing else None) or "string"
            required = bool(var_meta.get("required"))
            default = var_meta.get("default")
            if existing:
                existing["field_type"] = inferred_type
                existing["is_required"] = existing.get("is_required", False) or required
                if default is not None and existing.get("default_value") is None:
                    existing["default_value"] = default
            else:
                node.setdefault("inputs", []).append(
                    {
                        "field_name": var_name,
                        "field_type": inferred_type,
                        "direction": "INPUT",
                        "is_required": required,
                        "default_value": default,
                    }
                )


def _ensure_outputs_from_returns(nodes: list[dict], source_dir: Path) -> None:
    """
    通过 AST 扫描 return dict 的键和类型，推断输出字段。
    仅在节点未声明 outputs 时补充，并尝试推断类型。
    """
    node_meta: dict[str, dict] = {n["node_key"]: n for n in nodes}
    for pyfile in source_dir.rglob("*.py"):
        try:
            tree = ast.parse(pyfile.read_text(encoding="utf-8"))
        except Exception:
            continue
        for func in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            meta = _extract_agent_node_meta(func)
            if not meta:
                continue
            node_key = meta["node_key"]
            node = node_meta.get(node_key)
            if not node:
                continue
            if node.get("outputs"):
                continue
            outputs = _collect_return_keys(func)
            return_types = _infer_return_type(func)
            if outputs:
                node["outputs"] = [
                    {
                        "field_name": key,
                        "field_type": return_types.get(key, "string"),
                        "direction": "OUTPUT",
                        "is_required": False,
                    }
                    for key in sorted(outputs)
                ]


def _collect_return_keys(func: ast.FunctionDef) -> set[str]:
    """收集函数返回字典的所有键"""
    keys: set[str] = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Return):
            val = node.value
            if isinstance(val, ast.Dict):
                for key_node in val.keys:
                    lit = _literal_eval_safe(key_node)
                    if isinstance(lit, str):
                        keys.add(lit)
            # 也检查 return 语句中的变量赋值
            elif isinstance(val, ast.Name):
                # 如果返回的是变量，尝试查找该变量的赋值
                var_name = val.id
                for stmt in ast.walk(func):
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Name) and target.id == var_name:
                                if isinstance(stmt.value, ast.Dict):
                                    for key_node in stmt.value.keys:
                                        lit = _literal_eval_safe(key_node)
                                        if isinstance(lit, str):
                                            keys.add(lit)
    return keys


def _infer_return_type(func: ast.FunctionDef) -> dict[str, str]:
    """从函数返回语句推断返回字段的类型"""
    return_types: dict[str, str] = {}
    for node in ast.walk(func):
        if isinstance(node, ast.Return):
            val = node.value
            if isinstance(val, ast.Dict):
                for key_node, value_node in zip(val.keys, val.values):
                    key = _literal_eval_safe(key_node)
                    if isinstance(key, str):
                        # 尝试推断值的类型
                        if isinstance(value_node, ast.Constant):
                            val_type = type(value_node.value).__name__
                            return_types[key] = val_type
                        elif isinstance(value_node, ast.Name):
                            return_types[key] = "any"
                        elif isinstance(value_node, ast.Dict):
                            return_types[key] = "dict"
                        elif isinstance(value_node, ast.List):
                            return_types[key] = "list"
                        else:
                            return_types[key] = "string"
    return return_types


def _variables_from_prompts(prompts_data: dict) -> dict[str, list[dict]]:
    if not prompts_data:
        return {}
    result: dict[str, list[dict]] = {}
    for node_key, conf in prompts_data.items():
        if not isinstance(conf, dict):
            continue
        variables = conf.get("_variables") or {}
        if not isinstance(variables, dict):
            continue
        for name, meta in variables.items():
            if not isinstance(meta, dict):
                continue
            result.setdefault(node_key, []).append(
                {
                    "name": name,
                    "source": meta.get("source"),
                    "required": bool(meta.get("required")),
                    "type": meta.get("type") or "string",
                    "default": meta.get("default"),
                }
            )
    return result
