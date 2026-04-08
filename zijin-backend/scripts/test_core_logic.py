#!/usr/bin/env python3
"""
核心逻辑测试脚本（不依赖 LLM Gateway）
在容器中直接运行：python scripts/test_core_logic.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.embedding_service import _rrf_merge, _keyword_search
from app.services.schema_analyzer import analyze_schema_difference, recommend_adapters_enhanced
from app.db.base import SessionLocal
from app.db import models
from sqlalchemy import text

def test_rrf_merge():
    """测试 RRF 融合算法"""
    print("🧪 测试 RRF 融合算法...")
    semantic_results = [
        {"id": "1", "key": "tool1", "score": 0.9},
        {"id": "2", "key": "tool2", "score": 0.8},
        {"id": "3", "key": "tool3", "score": 0.7},
    ]
    keyword_results = [
        {"id": "2", "key": "tool2", "score": 0.85},
        {"id": "4", "key": "tool4", "score": 0.75},
        {"id": "1", "key": "tool1", "score": 0.6},
    ]
    
    merged = _rrf_merge(
        semantic_results,
        keyword_results,
        semantic_weight=0.7,
        keyword_weight=0.3,
        top_k=3
    )
    
    assert len(merged) == 3
    assert merged[0]["id"] == "2"  # tool2 应该排名最高
    print("  ✅ RRF 融合算法测试通过")
    return True

def test_schema_analysis():
    """测试 Schema 差异分析"""
    print("🧪 测试 Schema 差异分析...")
    source_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string"},
            "count": {"type": "integer"},
        },
        "required": ["text"]
    }
    
    target_schema = {
        "type": "object",
        "properties": {
            "items": {"type": "array"},
            "count": {"type": "number"},
        },
        "required": ["items"]
    }
    
    diff = analyze_schema_difference(source_schema, target_schema)
    
    assert "compatibility" in diff
    assert diff["compatibility"] != "compatible"
    assert len(diff["missing_fields"]) > 0
    print(f"  ✅ Schema 差异分析测试通过 (兼容性: {diff['compatibility']})")
    return True

def test_keyword_search():
    """测试关键字搜索（使用真实数据库）"""
    print("🧪 测试关键字搜索...")
    db = SessionLocal()
    try:
        # 检查是否有数据
        count = db.execute(text("SELECT COUNT(*) FROM standard_tools")).scalar()
        if count == 0:
            print("  ⚠️  数据库中没有工具数据，跳过测试")
            return True
        
        results = _keyword_search(
            table_name="standard_tools",
            query_text="搜索",
            top_k=5,
            db=db,
        )
        
        print(f"  ✅ 关键字搜索测试通过 (找到 {len(results)} 个结果)")
        if results:
            print(f"     最高分: {results[0]['score']:.4f}, Key: {results[0]['key']}")
        return True
    except Exception as e:
        print(f"  ❌ 关键字搜索测试失败: {e}")
        return False
    finally:
        db.close()

def test_pgvector_search():
    """测试 pgvector 搜索（使用预存的 embedding）"""
    print("🧪 测试 pgvector 搜索...")
    from app.services.embedding_service import search_similar_by_pgvector
    
    db = SessionLocal()
    try:
        # 检查是否有带 embedding 的数据
        count = db.execute(text("""
            SELECT COUNT(*) FROM standard_tools 
            WHERE embedding IS NOT NULL
        """)).scalar()
        
        if count == 0:
            print("  ⚠️  数据库中没有带 embedding 的数据，跳过测试")
            return True
        
        # 使用简单的查询向量
        query_embedding = [0.1] * 1536
        
        results = search_similar_by_pgvector(
            query_embedding=query_embedding,
            table_name="standard_tools",
            top_k=5,
            db=db,
        )
        
        print(f"  ✅ pgvector 搜索测试通过 (找到 {len(results)} 个结果)")
        if results:
            print(f"     最高分: {results[0]['score']:.4f}, Key: {results[0]['key']}")
        return True
    except Exception as e:
        print(f"  ❌ pgvector 搜索测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

def test_adapter_recommendation():
    """测试适配器推荐"""
    print("🧪 测试适配器推荐...")
    db = SessionLocal()
    try:
        # 获取可用适配器
        adapters = db.query(models.AdapterNode).filter(
            models.AdapterNode.is_active == True
        ).limit(5).all()
        
        if not adapters:
            print("  ⚠️  数据库中没有适配器，跳过测试")
            return True
        
        source_schema = {
            "type": "object",
            "properties": {"text": {"type": "string"}},
        }
        target_schema = {
            "type": "object",
            "properties": {"items": {"type": "array"}},
        }
        
        recommendations = recommend_adapters_enhanced(
            source_schema=source_schema,
            target_schema=target_schema,
            available_adapters=adapters,
            strategy="balanced",
            top_k=3,
        )
        
        print(f"  ✅ 适配器推荐测试通过 (推荐 {len(recommendations)} 个适配器)")
        if recommendations:
            print(f"     最佳适配器: {recommendations[0].adapter_key} (适配度: {recommendations[0].fitness_score:.2f})")
        return True
    except Exception as e:
        print(f"  ❌ 适配器推荐测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

def main():
    """运行所有测试"""
    print("=" * 60)
    print("核心逻辑测试（不依赖 LLM Gateway）")
    print("=" * 60)
    print()
    
    tests = [
        ("RRF 融合算法", test_rrf_merge),
        ("Schema 差异分析", test_schema_analysis),
        ("关键字搜索", test_keyword_search),
        ("pgvector 搜索", test_pgvector_search),
        ("适配器推荐", test_adapter_recommendation),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"  ❌ {name} 测试异常: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
        print()
    
    # 总结
    print("=" * 60)
    print("测试总结")
    print("=" * 60)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {status}: {name}")
    
    print()
    print(f"总计: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！")
        return 0
    else:
        print("⚠️  部分测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())

