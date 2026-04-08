"""
代码解析服务：从 Meta-Agent 代码中提取拓扑、Schema、依赖等信息
"""
import os
import ast
import yaml
import json
import re
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


class CodeParserService:
    """
    代码解析服务

    负责从 Meta-Agent 代码中提取：
    - 拓扑图（节点、边、执行流程）
    - 输入/输出 Schema
    - 依赖关系
    - 代码统计信息

    支持的代码结构：
    1. agent.yaml / agent.json - DSL 定义文件（优先）
    2. Python 代码 - 通过 AST 分析（简化版）
    """

    # 已知的入口文件名
    ENTRY_FILES = ["main.py", "agent.py", "run.py", "__main__.py"]

    # DSL 定义文件名
    DSL_FILES = ["agent.yaml", "agent.yml", "agent.json", "meta.yaml", "meta.json"]

    async def parse(self, repo_dir: str) -> Dict[str, Any]:
        """
        解析仓库目录，提取元数据

        Args:
            repo_dir: 仓库根目录

        Returns:
            {
                "topology": {...},
                "input_schema": {...},
                "output_schema": {...},
                "dependencies": {...},
                "code_stats": {...}
            }
        """
        repo_path = Path(repo_dir)

        # 1. 尝试从 DSL 文件解析（优先）
        dsl_result = await self._parse_from_dsl(repo_path)
        if dsl_result:
            logger.info(f"Parsed from DSL file: {repo_path}")
            # 补充代码统计
            dsl_result["code_stats"] = self._calculate_code_stats(repo_path)
            return dsl_result

        # 2. 从 Python 代码解析（简化版）
        code_result = await self._parse_from_code(repo_path)
        code_result["code_stats"] = self._calculate_code_stats(repo_path)

        return code_result

    # ==================== DSL 解析 ====================

    async def _parse_from_dsl(self, repo_path: Path) -> Optional[Dict[str, Any]]:
        """从 DSL 定义文件解析"""
        for dsl_file in self.DSL_FILES:
            dsl_path = repo_path / dsl_file
            if dsl_path.exists():
                try:
                    content = dsl_path.read_text(encoding="utf-8")

                    if dsl_file.endswith(('.yaml', '.yml')):
                        data = yaml.safe_load(content)
                    else:
                        data = json.loads(content)

                    return self._extract_from_dsl(data)
                except Exception as e:
                    logger.warning(f"Failed to parse DSL file {dsl_file}: {e}")
                    continue

        return None

    def _extract_from_dsl(self, dsl_data: Dict[str, Any]) -> Dict[str, Any]:
        """从 DSL 数据提取元信息"""
        # 提取拓扑
        topology = {
            "nodes": [],
            "edges": [],
            "entry_node": None,
            "exit_node": None,
        }

        steps = dsl_data.get("steps", [])
        for step in steps:
            node = {
                "id": step.get("id"),
                "type": step.get("type", "agent"),  # agent, tool, llm_call, adapter
                "name": step.get("name", step.get("id")),
                "config": {},
            }

            # 提取配置
            if step.get("type") == "agent":
                node["config"]["agent_key"] = step.get("agent", {}).get("key")
                node["config"]["agent_version"] = step.get("agent", {}).get("version")
            elif step.get("type") == "tool":
                node["config"]["tool_key"] = step.get("tool", {}).get("key")
            elif step.get("type") == "llm_call":
                node["config"]["model"] = step.get("model")
                node["config"]["prompt_template"] = step.get("prompt_template")

            topology["nodes"].append(node)

            # 提取边（依赖关系）
            depends_on = step.get("depends_on", [])
            for dep in depends_on:
                topology["edges"].append({
                    "from": dep,
                    "to": step.get("id"),
                })

        # 确定入口和出口节点
        if topology["nodes"]:
            # 入口：没有依赖的节点
            all_targets = {e["to"] for e in topology["edges"]}
            for node in topology["nodes"]:
                if node["id"] not in all_targets:
                    topology["entry_node"] = node["id"]
                    break

            # 出口：没有被依赖的节点
            all_sources = {e["from"] for e in topology["edges"]}
            for node in reversed(topology["nodes"]):
                if node["id"] not in all_sources:
                    topology["exit_node"] = node["id"]
                    break

        # 提取 Schema
        input_schema = self._convert_to_json_schema(dsl_data.get("inputs", []))
        output_schema = self._convert_to_json_schema(dsl_data.get("outputs", []))

        # 提取依赖
        dependencies = self._extract_dependencies_from_dsl(dsl_data)

        return {
            "topology": topology,
            "input_schema": input_schema,
            "output_schema": output_schema,
            "dependencies": dependencies,
        }

    def _convert_to_json_schema(self, fields: List[Dict]) -> Optional[Dict[str, Any]]:
        """将 DSL 字段定义转换为 JSON Schema"""
        if not fields:
            return None

        properties = {}
        required = []

        for field in fields:
            name = field.get("name")
            if not name:
                continue

            prop = {
                "type": field.get("type", "string"),
                "description": field.get("description", ""),
            }

            if "default" in field:
                prop["default"] = field["default"]

            if "enum" in field:
                prop["enum"] = field["enum"]

            properties[name] = prop

            if field.get("required", False):
                required.append(name)

        schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "properties": properties,
        }

        if required:
            schema["required"] = required

        return schema

    def _extract_dependencies_from_dsl(self, dsl_data: Dict) -> Dict[str, Any]:
        """从 DSL 提取依赖"""
        dependencies = {
            "agents": [],
            "tools": [],
            "external_apis": [],
        }

        for step in dsl_data.get("steps", []):
            step_type = step.get("type")

            if step_type == "agent":
                agent_info = step.get("agent", {})
                if agent_info.get("key"):
                    dependencies["agents"].append({
                        "agent_key": agent_info.get("key"),
                        "version": agent_info.get("version"),
                        "usage": step.get("name", ""),
                    })

            elif step_type == "tool":
                tool_info = step.get("tool", {})
                if tool_info.get("key"):
                    dependencies["tools"].append({
                        "tool_key": tool_info.get("key"),
                        "version": tool_info.get("version"),
                        "usage": step.get("name", ""),
                    })

        return dependencies

    # ==================== Python 代码解析 ====================

    async def _parse_from_code(self, repo_path: Path) -> Dict[str, Any]:
        """从 Python 代码解析（简化版）"""
        # 找到入口文件
        entry_file = self._find_entry_file(repo_path)
        if not entry_file:
            logger.warning(f"No entry file found in {repo_path}")
            return self._empty_result()

        # 简化版：只返回基本结构，实际解析可以后续扩展
        return self._empty_result()

    def _find_entry_file(self, repo_path: Path) -> Optional[Path]:
        """查找入口文件"""
        # 先找根目录
        for name in self.ENTRY_FILES:
            entry = repo_path / name
            if entry.exists():
                return entry

        # 再找 src 目录
        src_dir = repo_path / "src"
        if src_dir.exists():
            for name in self.ENTRY_FILES:
                entry = src_dir / name
                if entry.exists():
                    return entry

        # 找任意 .py 文件
        py_files = list(repo_path.glob("*.py"))
        if py_files:
            return py_files[0]

        return None

    # ==================== 代码统计 ====================

    def _calculate_code_stats(self, repo_path: Path) -> Dict[str, Any]:
        """计算代码统计信息"""
        stats = {
            "total_files": 0,
            "total_lines": 0,
            "by_language": {},
            "entry_file": None,
            "last_modified": None,
        }

        # 语言扩展名映射
        lang_map = {
            ".py": "python",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".json": "json",
            ".md": "markdown",
            ".txt": "text",
            ".sh": "shell",
        }

        # 忽略的目录
        ignore_dirs = {".git", "__pycache__", ".venv", "venv", "node_modules", ".idea"}

        latest_mtime = 0

        for root, dirs, files in os.walk(repo_path):
            # 过滤忽略的目录
            dirs[:] = [d for d in dirs if d not in ignore_dirs]

            for file in files:
                file_path = Path(root) / file
                ext = file_path.suffix.lower()

                if ext not in lang_map:
                    continue

                lang = lang_map[ext]

                try:
                    content = file_path.read_text(encoding="utf-8")
                    lines = len(content.split("\n"))

                    stats["total_files"] += 1
                    stats["total_lines"] += lines

                    if lang not in stats["by_language"]:
                        stats["by_language"][lang] = {"files": 0, "lines": 0}

                    stats["by_language"][lang]["files"] += 1
                    stats["by_language"][lang]["lines"] += lines

                    # 跟踪最后修改时间
                    mtime = file_path.stat().st_mtime
                    if mtime > latest_mtime:
                        latest_mtime = mtime

                except Exception:
                    continue

        # 找入口文件
        entry = self._find_entry_file(repo_path)
        if entry:
            stats["entry_file"] = str(entry.relative_to(repo_path))

        # 格式化最后修改时间
        if latest_mtime > 0:
            stats["last_modified"] = datetime.fromtimestamp(latest_mtime).isoformat()

        return stats

    def _empty_result(self) -> Dict[str, Any]:
        """返回空结果"""
        return {
            "topology": {"nodes": [], "edges": [], "entry_node": None, "exit_node": None},
            "input_schema": None,
            "output_schema": None,
            "dependencies": {"agents": [], "tools": [], "external_apis": []},
        }
