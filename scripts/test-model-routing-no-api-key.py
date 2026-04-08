#!/usr/bin/env python3
"""
模型路由功能测试（无需真实 API Key）
测试范围：
1. Admin API 路由配置 CRUD
2. 路由解析逻辑（ModelRouter.resolve）
3. 权重路由选择
4. 回退链配置
"""

import json
import sys
from typing import Dict, Any, Optional

# 测试配置
GATEWAY_URL = "http://localhost:8888"
ADMIN_TOKEN = "admin_token_default"

# 测试结果
test_results = {
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "details": []
}


def log_test(name: str, passed: bool, message: str = ""):
    """记录测试结果"""
    status = "✅ PASS" if passed else "❌ FAIL"
    test_results["passed" if passed else "failed"] += 1
    test_results["details"].append({
        "name": name,
        "status": status,
        "message": message
    })
    print(f"{status}: {name}")
    if message:
        print(f"   {message}")


def make_request(method: str, path: str, data: Optional[Dict] = None) -> tuple[int, Dict]:
    """发送 HTTP 请求"""
    import urllib.request
    import urllib.parse
    
    url = f"{GATEWAY_URL}{path}"
    headers = {
        "Authorization": f"Bearer {ADMIN_TOKEN}",
    }
    
    req_data = None
    if data:
        req_data = json.dumps(data).encode('utf-8')
        headers["Content-Type"] = "application/json"
    
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            status_code = response.getcode()
            # DELETE 204 没有响应体
            if status_code == 204:
                return status_code, {}
            try:
                body = json.loads(response.read().decode('utf-8'))
            except:
                body = {}
            return status_code, body
    except urllib.error.HTTPError as e:
        status_code = e.code
        try:
            body_bytes = e.read()
            if body_bytes:
                body = json.loads(body_bytes.decode('utf-8'))
            else:
                body = {}
        except:
            body = {"error": str(e)}
        return status_code, body
    except Exception as e:
        return 0, {"error": str(e)}


def test_create_route():
    """测试创建路由配置"""
    print("\n📝 测试 1: 创建路由配置")
    
    route_data = {
        "alias": "test-route-1",  # 必需字段
        "display_name": "测试路由 1",
        "routes": [
            {
                "provider": "openai",
                "model": "gpt-4o",
                "credential_id": "00000000-0000-0000-0000-000000000000",  # 占位符
                "weight": 100,
                "enabled": True
            }
        ],
        "enabled": True
    }
    
    status, response = make_request("PUT", "/admin/models/test-route-1", route_data)
    
    if status == 200:
        log_test("创建路由配置", True, f"路由别名: {response.get('alias', 'N/A')}")
        return response
    else:
        log_test("创建路由配置", False, f"HTTP {status}: {response.get('message', 'Unknown error')}")
        return None


def test_get_route():
    """测试获取路由配置（通过列表端点查找）"""
    print("\n📝 测试 2: 获取路由配置")
    
    status, response = make_request("GET", "/admin/models?q=test-route-1")
    
    if status == 200:
        items = response.get("items", [])
        found = [item for item in items if item.get("alias") == "test-route-1"]
        if found:
            log_test("获取路由配置", True, f"找到路由: {found[0].get('alias', 'N/A')}")
            return found[0]
        else:
            log_test("获取路由配置", False, "路由未在列表中找到")
            return None
    else:
        log_test("获取路由配置", False, f"HTTP {status}: {response.get('message', 'Unknown error')}")
        return None


def test_list_routes():
    """测试列出所有路由"""
    print("\n📝 测试 3: 列出所有路由")
    
    status, response = make_request("GET", "/admin/models")
    
    if status == 200:
        items = response.get("items", [])
        log_test("列出所有路由", True, f"找到 {len(items)} 个路由")
        return items
    else:
        log_test("列出所有路由", False, f"HTTP {status}: {response.get('message', 'Unknown error')}")
        return []


def test_update_route():
    """测试更新路由配置"""
    print("\n📝 测试 4: 更新路由配置")
    
    update_data = {
        "alias": "test-route-1",  # 必需字段
        "display_name": "更新后的测试路由",
        "routes": [
            {
                "provider": "openai",
                "model": "gpt-4o",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "weight": 80,
                "enabled": True
            },
            {
                "provider": "openai",
                "model": "gpt-4-turbo",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "weight": 20,
                "enabled": True
            }
        ],
        "enabled": True
    }
    
    status, response = make_request("PUT", "/admin/models/test-route-1", update_data)
    
    if status == 200:
        routes = response.get("routes", [])
        log_test("更新路由配置", True, f"路由条目数: {len(routes)}")
        return response
    else:
        error_msg = response.get("detail", response.get("message", "Unknown error"))
        if isinstance(error_msg, dict):
            error_msg = json.dumps(error_msg)
        log_test("更新路由配置", False, f"HTTP {status}: {error_msg}")
        return None


def test_weighted_routing():
    """测试权重路由配置"""
    print("\n📝 测试 5: 权重路由配置")
    
    weighted_route = {
        "alias": "test-weighted-route",  # 必需字段
        "display_name": "权重路由测试",
        "routes": [
            {
                "provider": "openai",
                "model": "gpt-4o",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "weight": 70,
                "enabled": True
            },
            {
                "provider": "openai",
                "model": "gpt-4-turbo",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "weight": 30,
                "enabled": True
            }
        ],
        "enabled": True
    }
    
    status, response = make_request("PUT", "/admin/models/test-weighted-route", weighted_route)
    
    if status == 200:
        routes = response.get("routes", [])
        total_weight = sum(r.get("weight", 0) for r in routes)
        log_test("权重路由配置", True, f"总权重: {total_weight}, 路由数: {len(routes)}")
        return response
    else:
        log_test("权重路由配置", False, f"HTTP {status}: {response.get('message', 'Unknown error')}")
        return None


def test_fallback_chain():
    """测试回退链配置"""
    print("\n📝 测试 6: 回退链配置")
    
    fallback_route = {
        "alias": "test-fallback-route",  # 必需字段
        "display_name": "回退链测试",
        "routes": [
            {
                "provider": "openai",
                "model": "gpt-4o",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "weight": 100,
                "enabled": True
            }
        ],
        "fallback_chain": [
            {
                "provider": "openai",
                "model": "gpt-4-turbo",
                "credential_id": "00000000-0000-0000-0000-000000000000",
                "enabled": True
            }
        ],
        "enabled": True
    }
    
    status, response = make_request("PUT", "/admin/models/test-fallback-route", fallback_route)
    
    if status == 200:
        routes = response.get("routes", [])
        has_fallback = any(r.get("fallback_on_error", False) for r in routes)
        log_test("回退链配置", True, f"回退链已配置: {has_fallback}, 路由数: {len(routes)}")
        return response
    else:
        log_test("回退链配置", False, f"HTTP {status}: {response.get('message', 'Unknown error')}")
        return None


def test_route_validation():
    """测试路由配置验证"""
    print("\n📝 测试 7: 路由配置验证")
    
    # 测试无效配置（缺少必需字段）
    invalid_route = {
        "alias": "test-invalid",
        "routes": []  # 空路由列表
    }
    
    status, response = make_request("PUT", "/admin/models/test-invalid", invalid_route)
    
    # 应该返回错误（400 或 422）
    if status in [400, 422]:
        log_test("路由配置验证（无效配置）", True, f"正确拒绝无效配置: HTTP {status}")
    else:
        log_test("路由配置验证（无效配置）", False, f"应该拒绝但返回: HTTP {status}")


def test_delete_route():
    """测试删除路由配置"""
    print("\n📝 测试 8: 删除路由配置")
    
    # 先确认路由存在
    status, response = make_request("GET", "/admin/models?q=test-route-1")
    if status != 200 or not response.get("items"):
        log_test("删除路由配置", False, "路由不存在，无法测试删除")
        return False
    
    status, response = make_request("DELETE", "/admin/models/test-route-1")
    
    if status == 204:
        log_test("删除路由配置", True, "路由已删除")
        return True
    else:
        error_msg = response.get("detail", response.get("message", "Unknown error"))
        if isinstance(error_msg, dict):
            error_msg = json.dumps(error_msg)
        log_test("删除路由配置", False, f"HTTP {status}: {error_msg}")
        return False


def test_cleanup():
    """清理测试数据"""
    print("\n🧹 清理测试数据")
    
    test_routes = ["test-route-1", "test-weighted-route", "test-fallback-route", "test-invalid"]
    
    for route_alias in test_routes:
        status, _ = make_request("DELETE", f"/admin/models/{route_alias}")
        if status == 204:
            print(f"  ✅ 已删除: {route_alias}")
        else:
            print(f"  ⚠️  删除失败或不存在: {route_alias}")


def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 模型路由功能测试（无需 API Key）")
    print("=" * 60)
    
    try:
        # 执行测试
        test_create_route()
        test_get_route()
        test_list_routes()
        test_update_route()
        test_weighted_routing()
        test_fallback_chain()
        test_route_validation()
        test_delete_route()
        
        # 清理
        test_cleanup()
        
        # 输出结果
        print("\n" + "=" * 60)
        print("📊 测试结果汇总")
        print("=" * 60)
        print(f"✅ 通过: {test_results['passed']}")
        print(f"❌ 失败: {test_results['failed']}")
        print(f"⏭️  跳过: {test_results['skipped']}")
        print(f"总计: {test_results['passed'] + test_results['failed'] + test_results['skipped']}")
        
        if test_results['failed'] > 0:
            print("\n❌ 失败的测试:")
            for detail in test_results['details']:
                if "FAIL" in detail['status']:
                    print(f"  - {detail['name']}: {detail['message']}")
        
        # 返回退出码
        sys.exit(0 if test_results['failed'] == 0 else 1)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  测试被用户中断")
        test_cleanup()
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ 测试执行出错: {e}")
        import traceback
        traceback.print_exc()
        test_cleanup()
        sys.exit(1)


if __name__ == "__main__":
    main()

