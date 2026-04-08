"""
原子 Agent 代码解析与注册（基于 atomic_* 表）
"""
import shutil
import tempfile
import subprocess
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.atomic import AtomicAgentVersionRead, AtomicParsePreview
from app.services.atomic_parser import parse_agent_source


router = APIRouter()


@router.post(
    "/ingest",
    response_model=AtomicAgentVersionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def ingest_atomic_agent(
    version: str = Form(...),
    key: str = Form(...),
    module: Optional[str] = Form(None),
    repo_url: Optional[str] = Form(None),
    repo_ref: Optional[str] = Form(None),
    commit_hash: Optional[str] = Form(None),
    status_value: str = Form("beta"),
    is_latest: bool = Form(True),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db_session),
):
    """
    解析 Agent 代码包（上传 zip 或基于 repo_url）并注册到 atomic_* 表。

    - 仅支持单版本注册；key/version 冲突返回 409。
    - is_latest=true 时自动取消其他版本的 is_latest。
    """
    workdir = Path(tempfile.mkdtemp(prefix="atomic_ingest_"))
    try:
        source_dir = await _prepare_source_dir(workdir, repo_url, repo_ref, file)

        parsed = parse_agent_source(source_dir)
        # parsed: {
        #   "metadata": {...},
        #   "global_input_schema": {},
        #   "global_output_schema": {},
        #   "nodes": [...],
        #   "edges": [...],
        #   "topology_json": {...},
        #   "fingerprint": "...",
        #   "docker_image": None,
        #   "minio_snapshot_path": None,
        # }

        agent = (
            db.query(models.AtomicAgent)
            .filter(models.AtomicAgent.key == key)
            .first()
        )
        if not agent:
            agent = models.AtomicAgent(
                key=key,
                module=module or parsed["metadata"].get("module"),
                name=parsed["metadata"].get("name"),
                description=parsed["metadata"].get("description"),
                repo_url=repo_url,
            )
            db.add(agent)
            db.flush()

        # 版本冲突检测
        existing = (
            db.query(models.AtomicAgentVersion)
            .filter(
                models.AtomicAgentVersion.agent_id == agent.id,
                models.AtomicAgentVersion.version == version,
            )
            .first()
        )
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Version already exists")

        ver = models.AtomicAgentVersion(
            agent_id=agent.id,
            version=version,
            commit_hash=commit_hash,
            status=status_value,
            is_latest=is_latest,
            global_input_schema=parsed.get("global_input_schema"),
            global_output_schema=parsed.get("global_output_schema"),
            topology_json=parsed.get("topology_json"),
            docker_image=parsed.get("docker_image"),
            minio_snapshot_path=parsed.get("minio_snapshot_path"),
            fingerprint=parsed.get("fingerprint"),
        )
        db.add(ver)
        db.flush()

        # 写节点/IO/Prompt/配置/边
        node_key_to_id: Dict[str, Any] = {}
        for node in parsed.get("nodes", []):
            db_node = models.AtomicAgentNode(
                version_id=ver.id,
                node_key=node["node_key"],
                node_type=node["node_type"],
                name=node.get("name"),
                description=node.get("description"),
                position_x=node.get("position_x"),
                position_y=node.get("position_y"),
            )
            db.add(db_node)
            db.flush()
            node_key_to_id[node["node_key"]] = db_node.id

            for io in node.get("inputs", []):
                db.add(
                    models.AtomicAgentNodeIO(
                        node_id=db_node.id,
                        field_name=io["field_name"],
                        field_type=io["field_type"],
                        direction="INPUT",
                        is_required=io.get("is_required", False),
                        default_value=io.get("default_value"),
                        description=io.get("description"),
                        examples=io.get("examples"),
                    )
                )
            for io in node.get("outputs", []):
                db.add(
                    models.AtomicAgentNodeIO(
                        node_id=db_node.id,
                        field_name=io["field_name"],
                        field_type=io["field_type"],
                        direction="OUTPUT",
                        is_required=io.get("is_required", False),
                        default_value=io.get("default_value"),
                        description=io.get("description"),
                        examples=io.get("examples"),
                    )
                )
            for pr in node.get("prompts", []):
                db.add(
                    models.AtomicNodePrompt(
                        node_id=db_node.id,
                        prompt_type=pr["prompt_type"],
                        content=pr["content"],
                        variables=pr.get("variables"),
                    )
                )
            if node.get("configuration"):
                cfg = node["configuration"]
                db.add(
                    models.AtomicNodeConfiguration(
                        node_id=db_node.id,
                        model_alias=cfg.get("model_alias"),
                        temperature=cfg.get("temperature"),
                        max_tokens=cfg.get("max_tokens"),
                        top_p=cfg.get("top_p"),
                        extra_params=cfg.get("extra_params"),
                        enabled=cfg.get("enabled", True),
                    )
                )

        for edge in parsed.get("edges", []):
            if edge["source_node"] not in node_key_to_id or edge["target_node"] not in node_key_to_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid edge {edge['source_node']}->{edge['target_node']}",
                )
            db.add(
                models.AtomicAgentEdge(
                    version_id=ver.id,
                    source_node=edge["source_node"],
                    target_node=edge["target_node"],
                    condition_expr=edge.get("condition_expr"),
                    edge_type=edge.get("edge_type", "default"),
                )
            )

        if is_latest:
            db.query(models.AtomicAgentVersion).filter(
                models.AtomicAgentVersion.agent_id == agent.id,
                models.AtomicAgentVersion.id != ver.id,
            ).update({"is_latest": False})

        db.commit()
        db.refresh(ver)

        # 生成并存储 embedding（后台任务，不阻塞响应）
        try:
            from app.services.embedding_service import (
                generate_embedding_text_for_agent,
                generate_and_store_embedding,
            )
            import threading
            
            embedding_text = generate_embedding_text_for_agent(
                key=agent.key,
                name=agent.name,
                description=agent.description,
                module=agent.module,
            )
            
            # 使用后台线程异步执行 embedding 存储
            def _store_embedding():
                try:
                    import asyncio
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(
                        generate_and_store_embedding(
                            collection_name="atomic_agents",
                            document_id=str(agent.id),
                            text=embedding_text,
                            db=db,
                            metadata={
                                "key": agent.key,
                                "name": agent.name or "",
                                "description": agent.description or "",
                                "module": agent.module or "",
                            },
                        )
                    )
                    loop.close()
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Failed to store embedding for agent {agent.key}: {e}")
            
            # 在后台线程中执行
            thread = threading.Thread(target=_store_embedding, daemon=True)
            thread.start()
        except Exception as e:
            # 记录错误但不影响导入流程
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to generate embedding for agent {agent.key}: {e}")

        # 构造响应
        return AtomicAgentVersionRead(
            id=ver.id,
            version=ver.version,
            commit_hash=ver.commit_hash,
            status=ver.status,
            is_latest=ver.is_latest,
            global_input_schema=ver.global_input_schema,
            global_output_schema=ver.global_output_schema,
            topology_json=ver.topology_json,
            docker_image=ver.docker_image,
            minio_snapshot_path=ver.minio_snapshot_path,
            fingerprint=ver.fingerprint,
            created_at=ver.created_at.isoformat() if ver.created_at else None,
            published_at=ver.published_at.isoformat() if ver.published_at else None,
            nodes=[],  # 可按需扩展为完整嵌套
            edges=[],
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@router.post(
    "/ingest/preview",
    response_model=AtomicParsePreview,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def preview_atomic_agent(
    repo_url: Optional[str] = Form(None),
    repo_ref: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
):
    """
    仅解析 Agent 代码包，不写入数据库，用于前端预览。
    """
    workdir = Path(tempfile.mkdtemp(prefix="atomic_preview_"))
    try:
        source_dir = await _prepare_source_dir(workdir, repo_url, repo_ref, file)
        parsed = parse_agent_source(source_dir)
        return AtomicParsePreview.model_validate(parsed)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _clone_repo(repo_url: str, ref: Optional[str], dest: Path) -> None:
    args = ["git", "clone", "--depth", "1"]
    if ref:
        args.extend(["--branch", ref])
    args.extend([repo_url, str(dest)])
    try:
        subprocess.run(args, check=True, capture_output=True)
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to clone repo: {exc.stderr.decode() if exc.stderr else exc}",
        )


async def _prepare_source_dir(
    workdir: Path, repo_url: Optional[str], repo_ref: Optional[str], file: Optional[UploadFile]
) -> Path:
    if not file and not repo_url:
        raise HTTPException(status_code=400, detail="Either upload file or provide repo_url")

    source_dir = workdir / "source"
    source_dir.mkdir(parents=True, exist_ok=True)

    if repo_url:
        _clone_repo(repo_url, repo_ref, source_dir)
        return source_dir

    bundle_path = workdir / "bundle.zip"
    if not file:
        raise HTTPException(status_code=400, detail="Upload file required when repo_url is missing")
    content = await file.read()
    bundle_path.write_bytes(content)
    with zipfile.ZipFile(bundle_path, "r") as zf:
        zf.extractall(source_dir)
    return source_dir
