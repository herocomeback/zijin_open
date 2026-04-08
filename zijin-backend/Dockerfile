FROM docker.1ms.run/library/python:3.10-slim

WORKDIR /app

ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}

# 安装系统依赖（git 用于代码解析和版本管理）
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

# 安装构建依赖（可选：按需精简）
RUN pip config set global.index-url ${PIP_INDEX_URL} \
    && pip install --no-cache-dir --upgrade pip

COPY . .

RUN pip install --no-cache-dir .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
