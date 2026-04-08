"""
尚书格式化工具

职责：
- 数据格式化与聚合
- 文本清洗工具链
- 模板渲染

设计文档：docs/architecture/core-components.md
"""
from __future__ import annotations

import html
import re
from typing import Any, Dict, Iterable, Optional

from app.core.pangu import Finalize
from app.graph.master_graph import MasterGraph
from app.graph.state import MasterState


class ShangshuFormatter:
    """尚书格式化工具 - 负责数据格式化、文本清洗与模板渲染"""

    def __init__(self, graph: MasterGraph):
        self._graph = graph

    def format_output(self, state: MasterState, finalize_cfg: Optional[Finalize]) -> Dict[str, Any]:
        """
        将 MasterState 中的散乱 data 聚合为最终交付物

        Args:
            state: 当前运行状态
            finalize_cfg: finalize 配置（包含 output 映射）

        Returns:
            聚合后的输出字典

        - 如果指定 finalize.output，使用 JSONPath 解析
        - 默认返回 state.data
        """
        if not finalize_cfg or not finalize_cfg.output:
            return dict(state.data)
        output: Dict[str, Any] = {}
        for key, path in finalize_cfg.output.items():
            output[key] = self._graph.resolve_path(state, path)
        return output

    def clean_text(self, text: Optional[str], rules: Iterable[str] | None = None) -> str:
        """
        文本清洗工具链（根据规则顺序执行）

        Args:
            text: 待清洗的文本
            rules: 清洗规则列表，支持：
                - "markdown": 清理 Markdown 格式符号
                - "html_strip": 移除 HTML 标签
                - "html_escape": HTML 实体转义
                - "normalize_whitespace": 规范化空白字符
                - "trim": 去除首尾空白

        Returns:
            清洗后的文本
        """
        if text is None:
            return ""

        result = text
        for rule in rules or []:
            if rule == "markdown":
                result = self._strip_markdown(result)
            elif rule == "html_strip":
                result = self._strip_html(result)
            elif rule == "html_escape":
                result = html.escape(result)
            elif rule == "normalize_whitespace":
                result = self._normalize_whitespace(result)
            elif rule == "trim":
                result = result.strip()

        return result

    def render_template(
        self,
        template: str,
        context: Dict[str, Any],
        *,
        strict: bool = False,
    ) -> str:
        """
        模板渲染（支持简单变量替换和 Jinja2）

        Args:
            template: 模板字符串
            context: 渲染上下文
            strict: 是否严格模式（缺少变量时抛出异常）

        Returns:
            渲染后的字符串

        示例：
            >>> formatter.render_template("Hello, {{name}}!", {"name": "World"})
            "Hello, World!"
        """
        # 尝试 Jinja2 渲染
        try:
            from jinja2 import Environment, StrictUndefined, Undefined

            env = Environment(
                undefined=StrictUndefined if strict else Undefined,
                autoescape=False,
            )
            jinja_template = env.from_string(template)
            return jinja_template.render(**context)
        except ImportError:
            # 回退到简单变量替换 {{var}}
            return self._simple_render(template, context, strict=strict)

    def _simple_render(
        self,
        template: str,
        context: Dict[str, Any],
        *,
        strict: bool = False,
    ) -> str:
        """简单变量替换（无 Jinja2 时的回退方案）"""
        result = template
        # 匹配 {{var}} 或 {{ var }}
        pattern = r"\{\{\s*(\w+)\s*\}\}"

        def replace_var(match: re.Match[str]) -> str:
            var_name = match.group(1)
            if var_name in context:
                return str(context[var_name])
            if strict:
                raise KeyError(f"Missing template variable: {var_name}")
            return match.group(0)  # 保留原始占位符

        return re.sub(pattern, replace_var, result)

    def _strip_markdown(self, text: str) -> str:
        """移除 Markdown 格式符号"""
        # 移除代码块
        result = re.sub(r"```[\s\S]*?```", "", text)
        # 移除行内代码
        result = re.sub(r"`[^`]+`", "", result)
        # 移除链接 [text](url) -> text
        result = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", result)
        # 移除图片 ![alt](url)
        result = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", result)
        # 移除标题符号 # ## ###
        result = re.sub(r"^#{1,6}\s*", "", result, flags=re.MULTILINE)
        # 移除加粗 **text** 或 __text__
        result = re.sub(r"\*\*([^*]+)\*\*", r"\1", result)
        result = re.sub(r"__([^_]+)__", r"\1", result)
        # 移除斜体 *text* 或 _text_
        result = re.sub(r"\*([^*]+)\*", r"\1", result)
        result = re.sub(r"_([^_]+)_", r"\1", result)
        # 移除分隔线
        result = re.sub(r"^[-*_]{3,}\s*$", "", result, flags=re.MULTILINE)
        # 规范化 NBSP
        result = result.replace("\u00a0", " ")
        return result.strip()

    def _strip_html(self, text: str) -> str:
        """移除 HTML 标签"""
        # 移除所有 HTML 标签
        result = re.sub(r"<[^>]+>", "", text)
        # 解码 HTML 实体
        result = html.unescape(result)
        return result

    def _normalize_whitespace(self, text: str) -> str:
        """规范化空白字符"""
        # 将多个空白字符替换为单个空格
        result = re.sub(r"[ \t]+", " ", text)
        # 将多个换行替换为单个换行
        result = re.sub(r"\n{3,}", "\n\n", result)
        return result


# 便捷函数
def create_formatter(graph: MasterGraph) -> ShangshuFormatter:
    """创建尚书格式化器实例"""
    return ShangshuFormatter(graph)
