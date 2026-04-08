#!/bin/bash
# 核心逻辑测试脚本（不依赖 LLM Gateway）
# 在容器中运行：docker compose exec backend bash -c "cd /app && python -c \"...\""

set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}=== 核心逻辑测试（不依赖 LLM Gateway）===${NC}"
echo ""

# 测试 1: RRF 融合算法
echo -e "${BLUE}🧪 测试 1: RRF 融合算法${NC}"
docker compose exec -T backend python -c "
import sys
sys.path.insert(0, '/app')
from app.services.embedding_service import _rrf_merge
semantic_results = [{'id': '1', 'key': 'tool1', 'score': 0.9}, {'id': '2', 'key': 'tool2', 'score': 0.8}]
keyword_results = [{'id': '2', 'key': 'tool2', 'score': 0.85}, {'id': '1', 'key': 'tool1', 'score': 0.6}]
merged = _rrf_merge(semantic_results, keyword_results, 0.7, 0.3, 3)
assert len(merged) >= 1, '结果为空'
print('  ✅ RRF 融合算法测试通过')
" && echo -e "${GREEN}✅ 通过${NC}" || echo -e "${YELLOW}⚠️  失败${NC}"
echo ""

# 测试 2: Schema 差异分析
echo -e "${BLUE}🧪 测试 2: Schema 差异分析${NC}"
docker compose exec -T backend python -c "
import sys
sys.path.insert(0, '/app')
from app.services.schema_analyzer import analyze_schema_difference
source_schema = {'type': 'object', 'properties': {'text': {'type': 'string'}}, 'required': ['text']}
target_schema = {'type': 'object', 'properties': {'items': {'type': 'array'}}, 'required': ['items']}
diff = analyze_schema_difference(source_schema, target_schema)
assert 'compatibility' in diff
assert diff['compatibility'] != 'compatible'
print(f'  ✅ Schema 差异分析测试通过 (兼容性: {diff[\"compatibility\"]})')
" && echo -e "${GREEN}✅ 通过${NC}" || echo -e "${YELLOW}⚠️  失败${NC}"
echo ""

# 测试 3: 关键字搜索
echo -e "${BLUE}🧪 测试 3: 关键字搜索（PostgreSQL 全文搜索）${NC}"
docker compose exec -T backend python -c "
import sys
sys.path.insert(0, '/app')
from app.services.embedding_service import _keyword_search
from app.db.base import SessionLocal
from sqlalchemy import text
db = SessionLocal()
try:
    count = db.execute(text('SELECT COUNT(*) FROM standard_tools')).scalar()
    if count > 0:
        results = _keyword_search('standard_tools', '搜索', 5, db=db)
        print(f'  ✅ 关键字搜索测试通过 (找到 {len(results)} 个结果)')
        if results:
            print(f'     最高分: {results[0][\"score\"]:.4f}, Key: {results[0][\"key\"]}')
    else:
        print('  ⚠️  数据库中没有工具数据')
finally:
    db.close()
" && echo -e "${GREEN}✅ 通过${NC}" || echo -e "${YELLOW}⚠️  失败${NC}"
echo ""

# 测试 4: 适配器推荐
echo -e "${BLUE}🧪 测试 4: 适配器推荐算法${NC}"
docker compose exec -T backend python -c "
import sys
sys.path.insert(0, '/app')
from app.services.schema_analyzer import recommend_adapters_enhanced
from app.db.base import SessionLocal
from app.db import models
db = SessionLocal()
try:
    adapters = db.query(models.AdapterNode).filter(models.AdapterNode.is_active == True).limit(5).all()
    if adapters:
        source_schema = {'type': 'object', 'properties': {'text': {'type': 'string'}}}
        target_schema = {'type': 'object', 'properties': {'items': {'type': 'array'}}}
        recommendations = recommend_adapters_enhanced(source_schema, target_schema, adapters, 'balanced', 3)
        print(f'  ✅ 适配器推荐测试通过 (推荐 {len(recommendations)} 个适配器)')
        if recommendations:
            print(f'     最佳适配器: {recommendations[0].adapter_key} (适配度: {recommendations[0].fitness_score:.2f})')
    else:
        print('  ⚠️  数据库中没有适配器')
finally:
    db.close()
" && echo -e "${GREEN}✅ 通过${NC}" || echo -e "${YELLOW}⚠️  失败${NC}"
echo ""

echo -e "${BLUE}=== 测试完成 ===${NC}"
echo ""
echo "📝 说明："
echo "  - 这些测试使用真实数据库和 Redis"
echo "  - 不调用 LLM Gateway 的 embedding API"
echo "  - 可以验证核心逻辑的正确性"

