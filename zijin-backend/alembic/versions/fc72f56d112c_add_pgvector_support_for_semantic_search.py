"""
Add pgvector support for semantic search

Revision ID: fc72f56d112c
Revises: 20251206_seed_support_data
Create Date: 2025-12-06 16:37:43.661450

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import text


# revision identifiers, used by Alembic.
revision = 'fc72f56d112c'
down_revision = '20251206_seed_support_data'
branch_labels = None
depends_on = None


def upgrade() -> None:
    """
    安装 pgvector 扩展，为表添加 embedding 向量字段和索引
    
    支持的向量维度：1536（OpenAI text-embedding-3-small）
    """
    conn = op.get_bind()
    
    # 1. 安装 pgvector 扩展
    # 注意：如果 PostgreSQL 镜像不支持 pgvector，需要切换到支持 pgvector 的镜像
    # 例如：pgvector/pgvector:pg15 或 ankane/pgvector:v0.5.0
    try:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        print("✅ pgvector extension installed")
    except Exception as e:
        print(f"⚠️  Warning: Failed to install pgvector extension: {e}")
        print("   提示：如果 PostgreSQL 镜像不支持 pgvector，请切换到支持 pgvector 的镜像")
        print("   推荐镜像：pgvector/pgvector:pg15 或 ankane/pgvector:v0.5.0")
        raise
    
    # 2. 为 atomic_agent_templates 表添加 embedding 字段
    conn.execute(text("""
        ALTER TABLE atomic_agent_templates 
        ADD COLUMN IF NOT EXISTS embedding vector(1536)
    """))
    
    # 3. 为 standard_tools 表添加 embedding 字段
    conn.execute(text("""
        ALTER TABLE standard_tools 
        ADD COLUMN IF NOT EXISTS embedding vector(1536)
    """))
    
    # 4. 为 adapter_nodes 表添加 embedding 字段
    conn.execute(text("""
        ALTER TABLE adapter_nodes 
        ADD COLUMN IF NOT EXISTS embedding vector(1536)
    """))
    
    # 5. 为 atomic_agents 表添加 embedding 字段（用于 Plan-Agent 检索）
    conn.execute(text("""
        ALTER TABLE atomic_agents 
        ADD COLUMN IF NOT EXISTS embedding vector(1536)
    """))
    
    # 6. 创建向量索引（使用 HNSW 索引，性能更好）
    # HNSW 参数：m=16（每个节点的连接数），ef_construction=64（构建时的搜索范围）
    
    # atomic_agent_templates 索引
    try:
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_atomic_agent_templates_embedding_hnsw 
            ON atomic_agent_templates 
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """))
    except Exception as e:
        # 如果 HNSW 不支持，降级到 ivfflat
        print(f"⚠️  HNSW index not supported, using ivfflat: {e}")
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_atomic_agent_templates_embedding_ivfflat 
            ON atomic_agent_templates 
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)
        """))
    
    # standard_tools 索引
    try:
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_standard_tools_embedding_hnsw 
            ON standard_tools 
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """))
    except Exception as e:
        print(f"⚠️  HNSW index not supported, using ivfflat: {e}")
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_standard_tools_embedding_ivfflat 
            ON standard_tools 
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)
        """))
    
    # adapter_nodes 索引
    try:
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_adapter_nodes_embedding_hnsw 
            ON adapter_nodes 
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """))
    except Exception as e:
        print(f"⚠️  HNSW index not supported, using ivfflat: {e}")
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_adapter_nodes_embedding_ivfflat 
            ON adapter_nodes 
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)
        """))
    
    # atomic_agents 索引
    try:
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_atomic_agents_embedding_hnsw 
            ON atomic_agents 
            USING hnsw (embedding vector_cosine_ops)
            WITH (m = 16, ef_construction = 64)
        """))
    except Exception as e:
        print(f"⚠️  HNSW index not supported, using ivfflat: {e}")
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_atomic_agents_embedding_ivfflat 
            ON atomic_agents 
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 100)
        """))
    
    print("✅ Vector columns and indexes created successfully")


def downgrade() -> None:
    """回滚：删除向量字段和索引，卸载扩展"""
    conn = op.get_bind()
    
    # 删除索引
    conn.execute(text("DROP INDEX IF EXISTS idx_atomic_agent_templates_embedding_hnsw"))
    conn.execute(text("DROP INDEX IF EXISTS idx_atomic_agent_templates_embedding_ivfflat"))
    conn.execute(text("DROP INDEX IF EXISTS idx_standard_tools_embedding_hnsw"))
    conn.execute(text("DROP INDEX IF EXISTS idx_standard_tools_embedding_ivfflat"))
    conn.execute(text("DROP INDEX IF EXISTS idx_adapter_nodes_embedding_hnsw"))
    conn.execute(text("DROP INDEX IF EXISTS idx_adapter_nodes_embedding_ivfflat"))
    conn.execute(text("DROP INDEX IF EXISTS idx_atomic_agents_embedding_hnsw"))
    conn.execute(text("DROP INDEX IF EXISTS idx_atomic_agents_embedding_ivfflat"))
    
    # 删除向量字段
    conn.execute(text("ALTER TABLE atomic_agent_templates DROP COLUMN IF EXISTS embedding"))
    conn.execute(text("ALTER TABLE standard_tools DROP COLUMN IF EXISTS embedding"))
    conn.execute(text("ALTER TABLE adapter_nodes DROP COLUMN IF EXISTS embedding"))
    conn.execute(text("ALTER TABLE atomic_agents DROP COLUMN IF EXISTS embedding"))
    
    # 注意：不卸载扩展，因为可能被其他表使用
    # conn.execute(text("DROP EXTENSION IF EXISTS vector"))

