#!/usr/bin/env python3
"""
向量索引健康监控脚本

检查：
1. 索引大小
2. 查询延迟
3. 召回率（可选）
"""
import sys
import time
from typing import Dict, List
from sqlalchemy import text, create_engine
from app.config import settings
from app.db.base import SessionLocal

def check_index_health() -> Dict:
    """检查向量索引健康状态"""
    db = SessionLocal()
    try:
        results = {
            "timestamp": time.time(),
            "tables": {},
            "overall_health": "healthy",
        }
        
        tables = [
            "atomic_agent_templates",
            "standard_tools",
            "adapter_nodes",
            "atomic_agents",
        ]
        
        for table_name in tables:
            table_info = {
                "total_records": 0,
                "records_with_embedding": 0,
                "embedding_coverage": 0.0,
                "index_size": None,
                "query_latency_ms": None,
            }
            
            # 1. 检查记录数和 embedding 覆盖率
            query = text(f"""
                SELECT 
                    COUNT(*) as total,
                    COUNT(embedding) as with_embedding
                FROM {table_name}
            """)
            result = db.execute(query).fetchone()
            if result:
                table_info["total_records"] = result.total
                table_info["records_with_embedding"] = result.with_embedding
                if result.total > 0:
                    table_info["embedding_coverage"] = result.with_embedding / result.total
            
            # 2. 检查索引大小
            index_query = text(f"""
                SELECT pg_size_pretty(pg_relation_size(indexname::regclass)) as size
                FROM pg_indexes
                WHERE tablename = '{table_name}' 
                  AND indexname LIKE '%embedding%'
                LIMIT 1
            """)
            index_result = db.execute(index_query).fetchone()
            if index_result:
                table_info["index_size"] = index_result.size
            
            # 3. 测试查询延迟（如果有 embedding 数据）
            if table_info["records_with_embedding"] > 0:
                test_query_text = "test query"
                start_time = time.time()
                try:
                    # 生成测试向量（简化，实际应调用 embedding 服务）
                    test_query = text(f"""
                        SELECT id, key
                        FROM {table_name}
                        WHERE embedding IS NOT NULL
                        LIMIT 1
                    """)
                    db.execute(test_query).fetchone()
                    table_info["query_latency_ms"] = (time.time() - start_time) * 1000
                except Exception as e:
                    table_info["query_latency_ms"] = None
                    table_info["query_error"] = str(e)
            
            # 判断健康状态
            if table_info["embedding_coverage"] < 0.5:
                table_info["health"] = "warning"
                results["overall_health"] = "degraded"
            elif table_info["query_latency_ms"] and table_info["query_latency_ms"] > 500:
                table_info["health"] = "warning"
                results["overall_health"] = "degraded"
            else:
                table_info["health"] = "healthy"
            
            results["tables"][table_name] = table_info
        
        return results
    finally:
        db.close()


def print_health_report(results: Dict):
    """打印健康报告"""
    print("=" * 60)
    print("向量索引健康监控报告")
    print("=" * 60)
    print(f"时间: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(results['timestamp']))}")
    print(f"总体状态: {results['overall_health']}")
    print()
    
    for table_name, info in results["tables"].items():
        print(f"表: {table_name}")
        print(f"  总记录数: {info['total_records']}")
        print(f"  有 embedding 的记录: {info['records_with_embedding']}")
        print(f"  Embedding 覆盖率: {info['embedding_coverage']:.1%}")
        if info["index_size"]:
            print(f"  索引大小: {info['index_size']}")
        if info["query_latency_ms"]:
            print(f"  查询延迟: {info['query_latency_ms']:.2f} ms")
        print(f"  健康状态: {info['health']}")
        print()


if __name__ == "__main__":
    try:
        results = check_index_health()
        print_health_report(results)
        
        # 如果健康状态不是 healthy，返回非零退出码
        if results["overall_health"] != "healthy":
            sys.exit(1)
    except Exception as e:
        print(f"监控检查失败: {e}", file=sys.stderr)
        sys.exit(1)

