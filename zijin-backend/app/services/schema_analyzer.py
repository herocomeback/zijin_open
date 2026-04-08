"""
Schema 差异分析服务：分析两个 JSON Schema 的差异，用于适配器推荐
"""
import logging
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AdapterRecommendation(BaseModel):
    """适配器推荐结果"""
    adapter_id: str
    adapter_key: str
    adapter_name: str
    fitness_score: float      # 适配度分数 (0-1)
    conversion_cost: float    # 转换成本 (0-1, 越低越好)
    recommendation_reason: str  # 推荐理由
    missing_fields: List[Dict[str, Any]]   # 缺失字段
    type_mismatches: List[Dict[str, Any]]  # 类型不匹配


def analyze_schema_difference(
    source_schema: Dict[str, Any],
    target_schema: Dict[str, Any],
) -> Dict[str, Any]:
    """
    分析两个 JSON Schema 的差异
    
    Returns:
        差异分析结果，包含：
        - compatibility: "compatible" | "incompatible" | "partial"
        - differences: 差异列表
        - missing_fields: 缺失字段列表
        - type_mismatches: 类型不匹配列表
        - conversion_cost: 转换成本分数（0-1，越高越难转换）
    """
    differences = []
    missing_fields = []
    type_mismatches = []
    
    source_props = source_schema.get("properties", {})
    target_props = target_schema.get("properties", {})
    
    # 检查缺失字段
    for field_name, target_field in target_props.items():
        if field_name not in source_props:
            missing_fields.append({
                "field": field_name,
                "target_type": target_field.get("type", "unknown"),
                "description": target_field.get("description", ""),
            })
    
    # 检查类型不匹配
    for field_name, source_field in source_props.items():
        if field_name in target_props:
            source_type = source_field.get("type")
            target_type = target_props[field_name].get("type")
            
            if source_type != target_type:
                type_mismatches.append({
                    "field": field_name,
                    "source_type": source_type,
                    "target_type": target_type,
                })
                differences.append({
                    "type": "type_mismatch",
                    "field": field_name,
                    "source": source_type,
                    "target": target_type,
                })
    
    # 计算转换成本
    conversion_cost = _calculate_conversion_cost(
        missing_fields=missing_fields,
        type_mismatches=type_mismatches,
        total_source_fields=len(source_props),
        total_target_fields=len(target_props),
    )
    
    # 判断兼容性
    if not missing_fields and not type_mismatches:
        compatibility = "compatible"
    elif len(missing_fields) <= len(target_props) * 0.2 and not type_mismatches:
        compatibility = "partial"  # 少量缺失字段，可能可以转换
    else:
        compatibility = "incompatible"
    
    return {
        "compatibility": compatibility,
        "differences": differences,
        "missing_fields": missing_fields,
        "type_mismatches": type_mismatches,
        "conversion_cost": conversion_cost,
    }


def _calculate_conversion_cost(
    missing_fields: List[Dict[str, Any]],
    type_mismatches: List[Dict[str, Any]],
    total_source_fields: int,
    total_target_fields: int,
) -> float:
    """
    计算转换成本分数（0-1，越高越难转换）
    """
    if total_target_fields == 0:
        return 0.0
    
    # 缺失字段成本（按比例）
    missing_cost = len(missing_fields) / max(total_target_fields, 1)
    
    # 类型不匹配成本（每个不匹配增加成本）
    mismatch_cost = len(type_mismatches) * 0.2
    
    # 字段数量差异成本
    field_diff_cost = abs(total_source_fields - total_target_fields) / max(total_source_fields + total_target_fields, 1) * 0.1
    
    total_cost = min(missing_cost + mismatch_cost + field_diff_cost, 1.0)
    return round(total_cost, 2)


def score_adapter_fitness(
    adapter: Dict[str, Any],
    source_schema: Dict[str, Any],
    target_schema: Dict[str, Any],
    schema_diff: Dict[str, Any],
) -> float:
    """
    评估适配器与 Schema 差异的匹配度
    
    Args:
        adapter: 适配器信息（包含 adapter_type, input_schema, output_schema 等）
        source_schema: 源 Schema
        target_schema: 目标 Schema
        schema_diff: Schema 差异分析结果
    
    Returns:
        匹配度分数（0-1，越高越匹配）
    """
    score = 0.5  # 基础分数
    
    adapter_type = adapter.get("adapter_type", "")
    adapter_input = adapter.get("input_schema", {})
    adapter_output = adapter.get("output_schema", {})
    
    # 检查适配器类型是否匹配差异类型
    type_mismatches = schema_diff.get("type_mismatches", [])
    if type_mismatches:
        # 如果适配器支持类型转换
        if adapter_type in ["type_converter", "schema_adapter", "universal"]:
            score += 0.3
    
    # 检查适配器输入是否匹配源 Schema
    adapter_input_props = adapter_input.get("properties", {})
    source_props = source_schema.get("properties", {})
    input_match_ratio = _calculate_schema_match_ratio(adapter_input_props, source_props)
    score += input_match_ratio * 0.2
    
    # 检查适配器输出是否匹配目标 Schema
    adapter_output_props = adapter_output.get("properties", {})
    target_props = target_schema.get("properties", {})
    output_match_ratio = _calculate_schema_match_ratio(adapter_output_props, target_props)
    score += output_match_ratio * 0.2
    
    return min(score, 1.0)


def _calculate_schema_match_ratio(
    schema1_props: Dict[str, Any],
    schema2_props: Dict[str, Any],
) -> float:
    """
    计算两个 Schema 的匹配度（0-1）
    """
    if not schema1_props or not schema2_props:
        return 0.0
    
    # 计算字段交集
    common_fields = set(schema1_props.keys()) & set(schema2_props.keys())
    total_fields = set(schema1_props.keys()) | set(schema2_props.keys())
    
    if not total_fields:
        return 0.0
    
    # 基础匹配度（字段名匹配）
    field_match = len(common_fields) / len(total_fields)
    
    # 类型匹配度
    type_matches = 0
    for field in common_fields:
        type1 = schema1_props[field].get("type")
        type2 = schema2_props[field].get("type")
        if type1 == type2:
            type_matches += 1
    
    type_match = type_matches / len(common_fields) if common_fields else 0.0
    
    # 综合匹配度
    return (field_match + type_match) / 2


def recommend_adapters(
    adapters: List[Dict[str, Any]],
    source_schema: Dict[str, Any],
    target_schema: Dict[str, Any],
    top_k: int = 5,
) -> List[Tuple[Dict[str, Any], float]]:
    """
    推荐适配器，按匹配度排序
    
    Args:
        adapters: 适配器列表
        source_schema: 源 Schema
        target_schema: 目标 Schema
        top_k: 返回前 k 个
    
    Returns:
        (适配器, 匹配度分数) 的列表，按分数降序
    """
    # 分析 Schema 差异
    schema_diff = analyze_schema_difference(source_schema, target_schema)
    
    # 为每个适配器评分
    scored_adapters = []
    for adapter in adapters:
        score = score_adapter_fitness(
            adapter=adapter,
            source_schema=source_schema,
            target_schema=target_schema,
            schema_diff=schema_diff,
        )
        scored_adapters.append((adapter, score))
    
    # 按分数降序排序
    scored_adapters.sort(key=lambda x: x[1], reverse=True)
    
    return scored_adapters[:top_k]


def recommend_adapters_enhanced(
    source_schema: Dict[str, Any],
    target_schema: Dict[str, Any],
    available_adapters: List[Any],  # AdapterNode 模型对象
    strategy: str = "balanced",  # balanced / low_cost / high_fit
    top_k: int = 3
) -> List[AdapterRecommendation]:
    """
    增强的适配器推荐
    
    Args:
        source_schema: 源 Schema
        target_schema: 目标 Schema
        available_adapters: 可用适配器列表（AdapterNode 模型对象）
        strategy: 推荐策略
            - balanced: 综合考虑适配度和成本
            - low_cost: 优先低转换成本
            - high_fit: 优先高适配度
        top_k: 返回前 k 个
    
    Returns:
        推荐结果列表
    """
    candidates = []
    
    for adapter in available_adapters:
        # 获取适配器的 input_schema 和 output_schema
        adapter_input_schema = adapter.input_schema if hasattr(adapter, 'input_schema') else {}
        adapter_output_schema = adapter.output_schema if hasattr(adapter, 'output_schema') else {}
        
        # 分析兼容性（源 Schema -> 适配器输入）
        analysis = analyze_schema_difference(
            source_schema=source_schema,
            target_schema=adapter_input_schema
        )
        
        # 计算适配度分数
        adapter_dict = {
            "adapter_type": getattr(adapter, 'adapter_type', ''),
            "input_schema": adapter_input_schema,
            "output_schema": adapter_output_schema,
        }
        fitness = score_adapter_fitness(
            adapter=adapter_dict,
            source_schema=source_schema,
            target_schema=target_schema,
            schema_diff=analysis,
        )
        
        # 计算转换成本
        cost = _calculate_conversion_cost(
            missing_fields=analysis.get("missing_fields", []),
            type_mismatches=analysis.get("type_mismatches", []),
            total_source_fields=len(source_schema.get("properties", {})),
            total_target_fields=len(adapter_input_schema.get("properties", {}))
        )
        
        # 生成推荐理由
        reason = _generate_recommendation_reason(adapter, analysis, fitness, cost)
        
        candidates.append(AdapterRecommendation(
            adapter_id=str(adapter.id) if hasattr(adapter, 'id') else "",
            adapter_key=getattr(adapter, 'key', ''),
            adapter_name=getattr(adapter, 'name', ''),
            fitness_score=round(fitness, 2),
            conversion_cost=round(cost, 2),
            recommendation_reason=reason,
            missing_fields=analysis.get("missing_fields", []),
            type_mismatches=analysis.get("type_mismatches", [])
        ))
    
    # 根据策略排序
    if strategy == "low_cost":
        candidates.sort(key=lambda x: x.conversion_cost)
    elif strategy == "high_fit":
        candidates.sort(key=lambda x: -x.fitness_score)
    else:  # balanced
        candidates.sort(key=lambda x: x.fitness_score - x.conversion_cost * 0.5, reverse=True)
    
    return candidates[:top_k]


def _generate_recommendation_reason(
    adapter: Any,
    analysis: Dict[str, Any],
    fitness: float,
    cost: float
) -> str:
    """生成人类可读的推荐理由"""
    reasons = []
    
    if fitness >= 0.8:
        reasons.append(f"适配度高({fitness:.0%})")
    elif fitness >= 0.5:
        reasons.append(f"适配度中等({fitness:.0%})")
    else:
        reasons.append(f"适配度较低({fitness:.0%})")
    
    if cost <= 0.2:
        reasons.append("转换成本低")
    elif cost <= 0.5:
        reasons.append("转换成本中等")
    else:
        reasons.append("转换成本较高")
    
    missing_fields = analysis.get("missing_fields", [])
    if not missing_fields:
        reasons.append("字段完全匹配")
    else:
        reasons.append(f"缺少{len(missing_fields)}个字段")
    
    adapter_type = getattr(adapter, 'adapter_type', '')
    if adapter_type == "transform":
        reasons.append("支持字段转换")
    elif adapter_type == "filter":
        reasons.append("支持数据过滤")
    elif adapter_type == "universal":
        reasons.append("通用适配器")
    
    return "；".join(reasons) if reasons else "无特殊推荐理由"

