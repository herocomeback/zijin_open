# Zijin Backend - 紫金平台后端服务

## 概述

这是紫金平台的后端服务，负责处理所有业务逻辑、数据管理和外部集成。

## 本地运行

### 环境准备

1. 确保已安装 Python 3.10 及以上版本
2. 创建虚拟环境：

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 安装依赖

```bash
pip install -e ".[dev]"
```

### 运行应用

```bash
uvicorn app.main:app --reload
```

应用将在 `http://localhost:8000` 启动。

## API 文档

启动应用后，访问以下地址查看 API 文档：

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 运行测试

```bash
pytest
```

## 项目结构

详见根目录 `《紫金平台·绝对规范》`。
