"""
Seed architect support domain data: templates, tools, adapters, compatibility rules

Revision ID: 20251206_seed_support_data
Revises: 20251206_seed_architect_prompts
Create Date: 2025-12-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text


# revision identifiers, used by Alembic.
revision = '20251206_seed_support_data'
down_revision = '20251206_seed_architect_prompts'
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()
    
    # 注意：由于数据量较大，这里只插入关键数据
    # 完整数据请参考 docs/requirements/architect-seed-data.md
    
    # 1. 模板库 - 插入 6 个模板
    # 注意：由于 template_content JSON 很大，这里使用 Python 字符串拼接
    import json
    
    # 模板 1: 对话型 Agent
    chatbot_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {
                "role": "conversation",
                "node_type": "LLM",
                "description": "对话处理节点",
                "llm_slot": {
                    "name": "chat",
                    "default_model": "gpt-4o-mini",
                    "default_temperature": 0.7,
                    "default_max_tokens": 2000
                },
                "optional": False
            }
        ],
        "topology_pattern": "linear",
        "typical_inputs": [
            {"name": "user_input", "type": "string", "description": "用户输入"},
            {"name": "history", "type": "list", "description": "对话历史", "optional": True}
        ],
        "typical_outputs": [
            {"name": "response", "type": "string", "description": "Agent 回复"}
        ],
        "use_cases": ["客服对话", "智能问答", "闲聊机器人"],
        "example_prompts": {
            "conversation": {
                "system": "你是一个友好的对话助手。",
                "user": "{{user_input}}"
            }
        }
    }
    
    # 模板 2: RAG 问答 Agent（简化版，完整版见需求文档）
    rag_qa_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {
                "role": "retrieval",
                "node_type": "TOOL",
                "description": "知识检索节点",
                "typical_tools": ["vector_search", "knowledge_base"],
                "optional": False
            },
            {
                "role": "generation",
                "node_type": "LLM",
                "description": "答案生成节点",
                "llm_slot": {
                    "name": "generator",
                    "default_model": "gpt-4o",
                    "default_temperature": 0.3,
                    "default_max_tokens": 2000
                },
                "optional": False
            }
        ],
        "topology_pattern": "linear",
        "typical_inputs": [
            {"name": "query", "type": "string", "description": "用户问题"}
        ],
        "typical_outputs": [
            {"name": "answer", "type": "string", "description": "生成的答案"}
        ],
        "use_cases": ["知识库问答", "文档问答", "企业FAQ"]
    }
    
    # 模板 3-6: 其他模板（简化版，完整数据见需求文档）
    react_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {"role": "reasoning", "node_type": "LLM", "description": "推理决策节点", "optional": False},
            {"role": "tool_execution", "node_type": "TOOL", "description": "工具执行节点", "optional": False}
        ],
        "topology_pattern": "loop",
        "use_cases": ["复杂问题解答", "多步骤任务"]
    }
    
    content_pipeline_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {"role": "research", "node_type": "TOOL", "description": "信息收集节点", "optional": True},
            {"role": "planning", "node_type": "LLM", "description": "内容规划节点", "optional": True},
            {"role": "writing", "node_type": "LLM", "description": "内容生成节点", "optional": False}
        ],
        "topology_pattern": "linear",
        "use_cases": ["博客文章写作", "SEO 内容生成"]
    }
    
    data_processor_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {"role": "fetching", "node_type": "TOOL", "description": "数据获取节点", "optional": False},
            {"role": "transformation", "node_type": "FUNCTION", "description": "数据转换节点", "optional": True}
        ],
        "topology_pattern": "linear",
        "use_cases": ["网页数据抓取", "API 数据聚合"]
    }
    
    multi_step_reasoning_template = {
        "version": "2.0",
        "type": "template_metadata",
        "node_patterns": [
            {"role": "decomposition", "node_type": "LLM", "description": "任务分解节点", "optional": False},
            {"role": "execution", "node_type": "LLM", "description": "子任务执行节点", "optional": False},
            {"role": "synthesis", "node_type": "LLM", "description": "结果综合节点", "optional": False}
        ],
        "topology_pattern": "dag",
        "use_cases": ["复杂问题分析", "决策支持"]
    }
    
    # 1. 模板库 - 插入 6 个模板
    # 使用字符串转义方式插入，避免参数绑定问题
    for key, name, desc, template_content, category, required_vars, supported_tools, example_config in [
        ('chatbot', '对话型 Agent', '基础对话 Agent，支持多轮对话和上下文记忆。适用于客服、咨询、闲聊等场景。', chatbot_template, 'chatbot', {"user_input": "用户输入文本"}, [], {"agent_name": "my_chatbot"}),
        ('rag_qa', 'RAG 问答 Agent', '基于检索增强生成(RAG)的问答 Agent，先检索知识库，再生成答案。适用于企业知识库问答、文档问答等场景。', rag_qa_template, 'rag', {"query": "用户问题"}, ["vector_search"], {"agent_name": "doc_qa"}),
        ('react_agent', 'ReAct 推理 Agent', '使用 ReAct (Reasoning + Acting) 范式的推理 Agent，支持思考-行动-观察循环。适用于需要多步推理和工具调用的复杂任务。', react_template, 'react', {"task": "任务描述"}, ["tavily_search", "calculator"], {"agent_name": "smart_assistant"}),
        ('content_pipeline', '内容生产流水线', '多步骤内容生产 Agent，包含信息收集、大纲规划、内容生成等阶段。适用于文章写作、报告生成、SEO 内容等场景。', content_pipeline_template, 'content', {"topic": "内容主题"}, ["tavily_search", "web_scraper"], {"agent_name": "article_writer"}),
        ('data_processor', '数据处理 Agent', '数据获取、转换、输出流水线。适用于数据抓取、ETL、格式转换等场景。', data_processor_template, 'data', {"source": "数据源"}, ["web_scraper", "api_caller"], {"agent_name": "data_fetcher"}),
        ('multi_step_reasoning', '多步推理 Agent', '复杂的多步推理 Agent，支持任务分解和分步执行。适用于复杂问题分析、决策支持等场景。', multi_step_reasoning_template, 'reasoning', {"problem": "问题描述"}, [], {"agent_name": "problem_solver"}),
    ]:
        # 转义单引号
        name_escaped = name.replace("'", "''")
        desc_escaped = desc.replace("'", "''")
        template_content_json = json.dumps(template_content, ensure_ascii=False).replace("'", "''")
        required_vars_json = json.dumps(required_vars, ensure_ascii=False).replace("'", "''")
        supported_tools_json = json.dumps(supported_tools, ensure_ascii=False).replace("'", "''")
        example_config_json = json.dumps(example_config, ensure_ascii=False).replace("'", "''")
        
        conn.execute(text(f"""
            INSERT INTO atomic_agent_templates (key, name, description, template_content, category, required_variables, supported_tools, example_config, is_builtin, is_active)
            VALUES ('{key}', '{name_escaped}', '{desc_escaped}', '{template_content_json}'::text, '{category}', '{required_vars_json}'::jsonb, '{supported_tools_json}'::jsonb, '{example_config_json}'::jsonb, true, true)
            ON CONFLICT (key) DO NOTHING
        """))
    
    # 2. 工具库 - 插入 10 个工具
    conn.execute(text("""
        INSERT INTO standard_tools (key, name, description, package_name, import_path, class_name, config_schema, default_config, category, tags, embedding_text, compatible_templates, requires_api_key, is_active) VALUES
        ('tavily_search', 'Tavily 网络搜索', '使用 Tavily API 进行高质量网络搜索', 'langchain_community', 'langchain_community.tools.tavily_search', 'TavilySearchResults', '{"type": "object", "properties": {"max_results": {"type": "integer", "default": 5}}}'::jsonb, '{"max_results": 5}'::jsonb, 'search', '["search", "web"]'::jsonb, 'Tavily 网络搜索 联网搜索', '["react_agent", "content_pipeline"]'::jsonb, true, true),
        ('duckduckgo_search', 'DuckDuckGo 搜索', '使用 DuckDuckGo 进行网络搜索', 'langchain_community', 'langchain_community.tools.ddg_search', 'DuckDuckGoSearchRun', '{"type": "object", "properties": {"num_results": {"type": "integer", "default": 4}}}'::jsonb, '{"num_results": 4}'::jsonb, 'search', '["search", "web", "free"]'::jsonb, 'DuckDuckGo 搜索 免费搜索', '["react_agent", "content_pipeline"]'::jsonb, false, true),
        ('calculator', '数学计算器', '执行数学计算', 'langchain_community', 'langchain_community.tools.llm_math', 'LLMMathChain', '{}'::jsonb, '{}'::jsonb, 'math', '["math", "calculate"]'::jsonb, '数学计算 计算器', '["react_agent"]'::jsonb, false, true),
        ('python_repl', 'Python 执行器', '在沙盒环境中执行 Python 代码', 'langchain_experimental', 'langchain_experimental.tools.python', 'PythonREPLTool', '{"type": "object", "properties": {"timeout": {"type": "integer", "default": 30}}}'::jsonb, '{"timeout": 30}'::jsonb, 'code', '["code", "python"]'::jsonb, 'Python 代码执行', '["react_agent", "data_processor"]'::jsonb, false, true),
        ('wikipedia', '维基百科', '查询维基百科获取词条信息', 'langchain_community', 'langchain_community.tools.wikipedia', 'WikipediaQueryRun', '{"type": "object", "properties": {"top_k_results": {"type": "integer", "default": 3}}}'::jsonb, '{"top_k_results": 3}'::jsonb, 'knowledge', '["knowledge", "wiki"]'::jsonb, '维基百科 百科全书', '["react_agent", "rag_qa"]'::jsonb, false, true),
        ('arxiv', 'arXiv 论文检索', '检索 arXiv 学术论文', 'langchain_community', 'langchain_community.tools.arxiv', 'ArxivQueryRun', '{"type": "object", "properties": {"top_k_results": {"type": "integer", "default": 3}}}'::jsonb, '{"top_k_results": 3}'::jsonb, 'knowledge', '["academic", "paper"]'::jsonb, 'arXiv 论文检索 学术研究', '["react_agent", "rag_qa"]'::jsonb, false, true),
        ('web_scraper', '网页抓取', '抓取网页内容', 'langchain_community', 'langchain_community.document_loaders.web_base', 'WebBaseLoader', '{"type": "object", "properties": {"timeout": {"type": "integer", "default": 10}}}'::jsonb, '{"timeout": 10}'::jsonb, 'data', '["scrape", "web"]'::jsonb, '网页抓取 爬虫', '["data_processor", "content_pipeline"]'::jsonb, false, true),
        ('file_reader', '文件读取', '读取本地文件内容', 'langchain_community', 'langchain_community.document_loaders.generic', 'GenericLoader', '{"type": "object", "properties": {"encoding": {"type": "string", "default": "utf-8"}}}'::jsonb, '{"encoding": "utf-8"}'::jsonb, 'file', '["file", "read"]'::jsonb, '文件读取 本地文件', '["react_agent", "rag_qa"]'::jsonb, false, true),
        ('json_parser', 'JSON 解析', '解析和处理 JSON 数据', 'langchain_core', 'langchain_core.output_parsers.json', 'JsonOutputParser', '{}'::jsonb, '{}'::jsonb, 'data', '["json", "parse"]'::jsonb, 'JSON 解析 数据处理', '["data_processor"]'::jsonb, false, true),
        ('vector_search', '向量检索', '在向量数据库中进行语义检索', 'langchain_core', 'langchain_core.vectorstores.base', 'VectorStoreRetriever', '{"type": "object", "properties": {"top_k": {"type": "integer", "default": 5}}}'::jsonb, '{"top_k": 5}'::jsonb, 'rag', '["vector", "search"]'::jsonb, '向量检索 语义搜索', '["rag_qa"]'::jsonb, false, true)
        ON CONFLICT (key) DO NOTHING
    """))
    
    # 3. 适配器库 - 插入 10 个适配器
    conn.execute(text("""
        INSERT INTO adapter_nodes (key, name, description, adapter_type, input_schema, output_schema, implementation_code, embedding_text, is_builtin, is_active) VALUES
        ('list_first_item', '列表取首项', '从数组/列表中取出第一个元素', 'transform', '{"type": "array", "items": {"type": "any"}}'::jsonb, '{"type": "any"}'::jsonb, 'def transform(data):\n    if isinstance(data, list) and len(data) > 0:\n        return data[0]\n    return data', '列表取首项 数组第一个', true, true),
        ('list_to_string', '列表转字符串', '将数组/列表拼接为字符串', 'format', '{"type": "array", "items": {"type": "string"}}'::jsonb, '{"type": "string"}'::jsonb, 'def transform(data, separator="\\n"):\n    if isinstance(data, list):\n        return separator.join(str(item) for item in data)\n    return str(data)', '列表转字符串 数组拼接', true, true),
        ('string_to_list', '字符串分割', '将字符串按分隔符拆分为数组', 'transform', '{"type": "string"}'::jsonb, '{"type": "array", "items": {"type": "string"}}'::jsonb, 'def transform(data, separator=","):\n    if isinstance(data, str):\n        return [item.strip() for item in data.split(separator)]\n    return [data]', '字符串分割 拆分', true, true),
        ('json_extract', 'JSON 提取', '从 JSON 对象中提取指定路径的字段', 'transform', '{"type": "object"}'::jsonb, '{"type": "any"}'::jsonb, 'def transform(data, path):\n    keys = path.split(".")\n    result = data\n    for key in keys:\n        if isinstance(result, dict):\n            result = result.get(key)\n        else:\n            return None\n    return result', 'JSON 提取 字段提取', true, true),
        ('object_to_string', '对象序列化', '将对象转换为 JSON 字符串格式', 'format', '{"type": "object"}'::jsonb, '{"type": "string"}'::jsonb, 'def transform(data, indent=2):\n    import json\n    return json.dumps(data, ensure_ascii=False, indent=indent)', '对象序列化 JSON 字符串', true, true),
        ('string_to_json', '字符串解析', '将 JSON 字符串解析为对象', 'transform', '{"type": "string"}'::jsonb, '{"type": "object"}'::jsonb, 'def transform(data):\n    import json\n    if isinstance(data, str):\n        return json.loads(data)\n    return data', '字符串解析 JSON 解析', true, true),
        ('filter_empty', '过滤空值', '过滤掉数组中的空值、null、空字符串', 'filter', '{"type": "array"}'::jsonb, '{"type": "array"}'::jsonb, 'def transform(data):\n    if isinstance(data, list):\n        return [item for item in data if item is not None and item != "" and item != []]\n    return data', '过滤空值 去除 null', true, true),
        ('merge_objects', '对象合并', '将多个对象合并为一个', 'aggregate', '{"type": "array", "items": {"type": "object"}}'::jsonb, '{"type": "object"}'::jsonb, 'def transform(data):\n    result = {}\n    if isinstance(data, list):\n        for obj in data:\n            if isinstance(obj, dict):\n                result.update(obj)\n    return result', '对象合并 合并字典', true, true),
        ('array_flatten', '数组扁平化', '将嵌套数组扁平化为一维数组', 'transform', '{"type": "array"}'::jsonb, '{"type": "array"}'::jsonb, 'def transform(data, depth=1):\n    def flatten(arr, d):\n        result = []\n        for item in arr:\n            if isinstance(item, list) and d > 0:\n                result.extend(flatten(item, d - 1))\n            else:\n                result.append(item)\n        return result\n    return flatten(data, depth) if isinstance(data, list) else [data]', '数组扁平化 嵌套数组', true, true),
        ('type_cast', '类型转换', '通用类型转换器', 'transform', '{"type": "any"}'::jsonb, '{"type": "any"}'::jsonb, 'def transform(data, target_type="string"):\n    type_map = {"string": str, "int": int, "float": float, "bool": bool}\n    converter = type_map.get(target_type, str)\n    return converter(data)', '类型转换 转换器', true, true)
        ON CONFLICT (key) DO NOTHING
    """))
    
    # 4. 兼容性规则 - 插入 18 条规则
    conn.execute(text("""
        INSERT INTO schema_compatibility_rules (source_type, target_type, is_compatible, adapter_key, conversion_description) VALUES
        ('string', 'string', true, NULL, '字符串到字符串，直接兼容'),
        ('object', 'object', true, NULL, '对象到对象，直接兼容'),
        ('array', 'array', true, NULL, '数组到数组，直接兼容'),
        ('integer', 'integer', true, NULL, '整数到整数，直接兼容'),
        ('number', 'number', true, NULL, '数字到数字，直接兼容'),
        ('boolean', 'boolean', true, NULL, '布尔到布尔，直接兼容'),
        ('array', 'string', false, 'list_to_string', '将数组拼接为字符串'),
        ('array', 'object', false, 'list_first_item', '从数组取第一个元素'),
        ('string', 'array', false, 'string_to_list', '将字符串拆分为数组'),
        ('string', 'object', false, 'string_to_json', '将 JSON 字符串解析为对象'),
        ('string', 'integer', false, 'type_cast', '将字符串解析为整数'),
        ('string', 'number', false, 'type_cast', '将字符串解析为数字'),
        ('string', 'boolean', false, 'type_cast', '将字符串解析为布尔值'),
        ('object', 'string', false, 'object_to_string', '将对象序列化为 JSON 字符串'),
        ('integer', 'string', true, 'type_cast', '整数自动转换为字符串'),
        ('integer', 'number', true, NULL, '整数直接兼容数字类型'),
        ('number', 'string', true, 'type_cast', '数字自动转换为字符串'),
        ('boolean', 'string', true, 'type_cast', '布尔值自动转换为字符串')
        ON CONFLICT (source_type, target_type) DO NOTHING
    """))


def downgrade() -> None:
    conn = op.get_bind()
    
    # 删除预制数据（通过 key 列表删除）
    # 删除标准工具（通过 key 匹配）
    conn.execute(text("""
        DELETE FROM standard_tools 
        WHERE key IN ('tavily_search', 'duckduckgo_search', 'calculator', 'python_repl', 
                      'wikipedia', 'arxiv', 'web_scraper', 'file_reader', 'json_parser', 'vector_search')
    """))
    
    # 删除适配器节点（通过 key 匹配，保持一致性）
    conn.execute(text("""
        DELETE FROM adapter_nodes 
        WHERE key IN ('list_first_item', 'list_to_string', 'string_to_list', 'json_extract',
                      'object_to_string', 'string_to_json', 'filter_empty', 'merge_objects',
                      'array_flatten', 'type_cast')
    """))
    # 注意：adapter_nodes 表有 is_builtin 字段，但为了保持一致性，这里也使用 key 列表删除
    
    # 删除兼容性规则
    conn.execute(text("DELETE FROM schema_compatibility_rules WHERE source_type IN ('string', 'object', 'array', 'integer', 'number', 'boolean')"))
    
    # 注意：模板库数据可能需要保留，这里不删除

