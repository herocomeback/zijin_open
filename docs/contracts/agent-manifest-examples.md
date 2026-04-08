# Agent Manifest 示例

## scribe_blog_writer v1.1.0（stable）
```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.1.0",
  "status": "stable",
  "name": "Scribe · Blog Writer",
  "entry_point": "http://scribe-v1-1-service.internal/invoke",
  "capabilities": ["content_generation", "seo_writing"],
  "input_schema": {
    "type": "object",
    "properties": {
      "topic": {"type": "string", "description": "Main topic"},
      "keywords": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["topic"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "markdown_draft": {"type": "string"}
    },
    "required": ["markdown_draft"]
  }
}
```

## scribe_blog_writer v1.2.0（beta）
```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.2.0",
  "status": "beta",
  "name": "Scribe · Blog Writer",
  "entry_point": "http://scribe-v1-2-service.internal/invoke",
  "capabilities": ["content_generation", "seo_writing"],
  "input_schema": {
    "type": "object",
    "properties": {
      "main_subject": {"type": "string", "description": "Main topic (renamed)"},
      "keywords": {"type": "array", "items": {"type": "string"}}
    },
    "required": ["main_subject"]
  },
  "output_schema": {
    "type": "object",
    "properties": {
      "markdown_draft": {"type": "string"}
    },
    "required": ["markdown_draft"]
  }
}
```

> 注：字段更名演示（topic → main_subject）用于说明 IO 映射在版本演进下的自动适配需求；并不改变架构或需求范围。

