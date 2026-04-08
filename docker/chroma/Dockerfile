FROM python:3.10-slim

WORKDIR /chroma

# 配置 pip 使用阿里云镜像源
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL}

# 安装运行 Chromadb Server 所需依赖，强制 numpy < 2 以兼容 0.4.22
# 先安装 numpy，再安装 chromadb，避免依赖解析问题
RUN pip config set global.index-url ${PIP_INDEX_URL} \
    && pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir "numpy<2.0.0,>=1.21.0" \
    && pip install --no-cache-dir "chromadb[hnswlib]==0.4.22"

EXPOSE 8001

# 默认数据目录（与 docker volume 对齐）
ENV CHROMA_DB_PATH=/chroma/chroma

VOLUME ["/chroma/chroma"]

CMD ["chroma", "run", "--host", "0.0.0.0", "--port", "8001", "--path", "/chroma/chroma"]
