# 适配器契约（GlobalInput ↔ 子图 IO）— 补充说明 v1

本文件补充定义主图与子图之间的输入/输出映射契约，确保自由组合与向后兼容；不改变既有架构。

## 角色与职责
- `build_input(master_state) -> sub_input`：从 MasterState 构造目标模块所需的必要入参。
- `invoke(sub_input) -> sub_state`：调用子图（优先 execute()；或 compiled_graph.invoke()）。
- `write_back(master_state, sub_state) -> None`：将子图产物写回 `data.<module>`，并保持统一键。

## 统一约定
- 主产物键：`data.<module>.output`（类型因模块而异）。
- 指标：`data.<module>.metrics.{tokens,cost_usd,latency_ms}`。
- 其他字段：按领域命名（如 `seo`、`images`、`metadata`）。

## 示例：Scribe（文书）
```python
def build_input(s: dict) -> dict:
    inp = s["input"]
    return {
        "topic": inp["topic"],
        "tone": inp.get("tone", "professional"),
        "keywords": inp.get("keywords", []),
        "target_length": inp.get("target_words", 1200)
    }

def invoke(i: dict) -> dict:
    from services.agent_mcp.langgraphs.scribe.graph import execute
    return execute(i)

def write_back(s: dict, o: dict) -> None:
    data = o.get("data", {})
    s["data"]["scribe"] = {
        "output": data.get("output", ""),
        "seo": data.get("seo_result", {}),
        "metrics": o.get("metrics", {})
    }
```

## 示例：Danqing（丹青）
```python
def build_input(s: dict) -> dict:
    md = s["data"].get("shangshu", {}).get("output") or s["data"].get("scribe", {}).get("output", "")
    desc = (md or s["input"]["topic"])[:180]
    return {"description": desc, "style": "photo", "aspect_ratio": "16:9", "size": "1024x768"}

def invoke(i: dict) -> dict:
    from services.agent_mcp.langgraphs.danqing.graph import execute
    return execute(i)

def write_back(s: dict, o: dict) -> None:
    d = o.get("data", {})
    url = d.get("image_url", "")
    s["data"]["danqing"] = {"output": url, "images": [url], "meta": d.get("metadata", {})}
```

## 版本与演进
- 适配器负责吸收子图 IO 的细微变化，主图不感知内部 schema 变动；
- 若子图主产物键变化，适配器仍需映射回统一 `output` 键；
- 建议为适配器引入合约测试（固定输入 → 期望写回形态）。
