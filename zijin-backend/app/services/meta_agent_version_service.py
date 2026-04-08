"""
Meta-Agent 版本管理服务
"""
import logging
import shutil
import tempfile
from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.models import AtomicAgent, MetaAgentSnapshot
from app.services.gitea_service import GiteaService
from app.services.code_parser_service import CodeParserService

logger = logging.getLogger(__name__)


class MetaAgentVersionService:
    """Meta-Agent 版本管理服务"""

    def __init__(self):
        self.gitea = GiteaService()
        self.parser = CodeParserService()

    def create_design_version(
        self,
        db: Session,
        agent_id: UUID,
        version: str,
        description: Optional[str] = None,
        source: str = "ai_generated",
        created_by: Optional[str] = None,
        # 如果是初始化时，可以直接传入已有的拓扑和 schema
        topology: Optional[dict] = None,
        input_schema: Optional[dict] = None,
        output_schema: Optional[dict] = None,
    ) -> MetaAgentSnapshot:
        """
        创建设计版本

        Args:
            db: 数据库会话
            agent_id: Agent ID
            version: 版本号，如 "v1.0"
            description: 版本说明
            source: 来源，ai_generated 或 human_refined
            created_by: 创建者（用户名或 email）
            topology: 拓扑图（可选，如果不传则从代码解析）
            input_schema: 输入 Schema（可选）
            output_schema: 输出 Schema（可选）

        Returns:
            创建的快照记录
        """
        # 1. 获取 Agent 信息
        agent = db.query(AtomicAgent).filter(AtomicAgent.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        if not agent.repo_url:
            raise ValueError(f"Agent {agent_id} has no repo_url")

        # 2. 构造 tag 名称
        git_tag = f"design/{version}"

        # 3. 检查 tag 是否已存在（先查 DB，避免创建 Gitea tag 后 DB 冲突导致脏状态）
        existing = db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.agent_id == agent_id,
            MetaAgentSnapshot.git_tag == git_tag
        ).first()
        if existing:
            raise ValueError(f"Design version {version} already exists")

        # 4. 获取当前 main 分支 HEAD commit
        commit_sha = self._run_async(self.gitea.get_branch_head(agent.repo_url, "main"))

        # 5. 创建 Git Tag
        try:
            self._run_async(self.gitea.create_tag(
                repo_url=agent.repo_url,
                tag_name=git_tag,
                commit_sha=commit_sha,
                message=f"Design version {version}: {description or ''}"
            ))
        except Exception as e:
            # 如果创建 tag 失败，不要继续创建快照
            logger.error(f"Failed to create git tag {git_tag}: {e}")
            raise ValueError(f"Failed to create git tag: {str(e)}")

        # 6. 如果没有传入拓扑/schema，则从代码解析
        if topology is None or input_schema is None or output_schema is None:
            parsed = self._parse_code_at_commit(agent.repo_url, commit_sha)
            topology = topology or parsed.get("topology", {})
            input_schema = input_schema or parsed.get("input_schema")
            output_schema = output_schema or parsed.get("output_schema")

        # 7. 创建快照记录
        snapshot = MetaAgentSnapshot(
            agent_id=agent_id,
            version=version,
            snapshot_type="design",
            git_tag=git_tag,
            git_commit_sha=commit_sha,
            topology_snapshot=topology,
            input_schema=input_schema,
            output_schema=output_schema,
            dependencies=None,  # 设计版本可能没有完整依赖
            code_stats=None,
            description=description,
            source=source,
            created_by=created_by,
        )

        db.add(snapshot)
        db.commit()
        db.refresh(snapshot)

        return snapshot

    def create_release_version(
        self,
        db: Session,
        agent_id: UUID,
        version: str,
        description: str,
        created_by: str,
        base_commit: Optional[str] = None,
    ) -> MetaAgentSnapshot:
        """
        创建发布版本
        
        警告：此方法包含外部副作用（解析代码、创建 Git tag），且不会自动 commit。
        如果调用者 rollback，可能导致"tag 已创建但 DB 回滚"的不一致状态。
        
        推荐使用场景：
        - 单独事务场景（确保 commit 成功）
        - 可接受孤儿 tag 风险的场景（有后续清理机制）
        
        建议：如果需要在同一个事务中保证一致性，建议将解析和 tag 创建从方法中剥离，
        由调用者在外部完成后再调用纯 DB 操作。

        Args:
            db: 数据库会话（调用者负责事务管理）
            agent_id: Agent ID
            version: 版本号，如 "v1.0"
            description: 版本说明
            created_by: 创建者（用户名或 email）
            base_commit: 基于哪个 commit（默认 main HEAD）

        Returns:
            创建的快照记录（已 flush 但未 commit）
        """
        # 1. 获取 Agent 信息
        agent = db.query(AtomicAgent).filter(AtomicAgent.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        if not agent.repo_url:
            raise ValueError(f"Agent {agent_id} has no repo_url")

        # 2. 确定 commit SHA
        if base_commit:
            commit_sha = base_commit
        else:
            commit_sha = self._run_async(self.gitea.get_branch_head(agent.repo_url, "main"))

        # 3. 构造 tag 名称
        git_tag = f"release/{version}"

        # 4. 检查 tag 是否已存在
        existing = db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.agent_id == agent_id,
            MetaAgentSnapshot.git_tag == git_tag
        ).first()
        if existing:
            raise ValueError(f"Release {version} already exists")

        # 5. 从代码解析拓扑、schema、依赖
        parsed = self._parse_code_at_commit(agent.repo_url, commit_sha)

        # 6. 创建 Git Tag
        self._run_async(self.gitea.create_tag(
            repo_url=agent.repo_url,
            tag_name=git_tag,
            commit_sha=commit_sha,
            message=f"Release {version}: {description}"
        ))

        # 7. 创建快照记录
        snapshot = MetaAgentSnapshot(
            agent_id=agent_id,
            version=version,
            snapshot_type="release",
            git_tag=git_tag,
            git_commit_sha=commit_sha,
            topology_snapshot=parsed.get("topology", {}),
            input_schema=parsed.get("input_schema"),
            output_schema=parsed.get("output_schema"),
            dependencies=parsed.get("dependencies"),
            code_stats=parsed.get("code_stats"),
            description=description,
            source="human_refined",
            created_by=created_by,
        )

        db.add(snapshot)
        db.flush()  # flush 以获取 snapshot.id
        
        # 8. 更新 Agent 的最新发布版本（必须在 flush 之后，确保 snapshot.id 已生成）
        agent.latest_release_version = version
        agent.latest_release_snapshot_id = snapshot.id

        # 注意：不在这里 commit，让调用者决定何时提交
        # 这样可以支持将版本创建和审查记录放在同一个事务中
        # 但请注意：此方法内部包含外部副作用（解析代码 + 创建 Git tag），
        # 如果调用者 rollback，可能导致"tag 已创建但 DB 回滚"的不一致
        # 注意：agent 的更新会在调用者的 commit 时自动 flush，这里不需要单独 flush
        db.refresh(snapshot)

        return snapshot

    def get_versions(
        self,
        db: Session,
        agent_id: UUID,
        snapshot_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[MetaAgentSnapshot], int]:
        """获取版本列表"""
        query = db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.agent_id == agent_id
        )

        if snapshot_type:
            query = query.filter(MetaAgentSnapshot.snapshot_type == snapshot_type)

        # 计算总数
        total = query.count()

        # 分页
        items = query.order_by(MetaAgentSnapshot.created_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()

        return items, total

    def get_version_detail(
        self,
        db: Session,
        agent_id: UUID,
        snapshot_id: UUID,
    ) -> Optional[MetaAgentSnapshot]:
        """获取版本详情"""
        return db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.id == snapshot_id,
            MetaAgentSnapshot.agent_id == agent_id
        ).first()

    def compare_versions(
        self,
        db: Session,
        agent_id: UUID,
        left_snapshot_id: UUID,
        right_snapshot_id: UUID,
    ) -> dict:
        """
        对比两个版本

        Returns:
            {
                "left": {...},
                "right": {...},
                "diff": {
                    "topology": {...},
                    "input_schema": {...},
                    "output_schema": {...},
                    "dependencies": {...},
                    "code_stats": {...}
                },
                "summary": "..."
            }
        """
        # 获取两个快照
        left = db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.id == left_snapshot_id
        ).first()
        right = db.query(MetaAgentSnapshot).filter(
            MetaAgentSnapshot.id == right_snapshot_id
        ).first()

        if not left or not right:
            raise ValueError("Snapshot not found")

        if left.agent_id != agent_id or right.agent_id != agent_id:
            raise ValueError("Snapshot does not belong to this agent")

        # 计算差异
        diff = {
            "topology": self._diff_topology(
                left.topology_snapshot or {},
                right.topology_snapshot or {}
            ),
            "input_schema": self._diff_schema(
                left.input_schema,
                right.input_schema
            ),
            "output_schema": self._diff_schema(
                left.output_schema,
                right.output_schema
            ),
            "dependencies": self._diff_dependencies(
                left.dependencies,
                right.dependencies
            ),
            "code_stats": self._diff_code_stats(
                left.code_stats,
                right.code_stats
            ),
        }

        # 生成摘要
        summary = self._generate_diff_summary(diff)

        return {
            "left": {
                "snapshot_id": str(left.id),
                "version": left.version,
                "snapshot_type": left.snapshot_type,
                "git_tag": left.git_tag,
            },
            "right": {
                "snapshot_id": str(right.id),
                "version": right.version,
                "snapshot_type": right.snapshot_type,
                "git_tag": right.git_tag,
            },
            "diff": diff,
            "summary": summary,
        }

    def get_runtime_info(self, db: Session, agent_id: UUID) -> dict:
        """
        获取运行时信息（main 分支当前状态）
        """
        agent = db.query(AtomicAgent).filter(AtomicAgent.id == agent_id).first()
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        if not agent.repo_url:
            raise ValueError(f"Agent {agent_id} has no repo_url")

        # 获取 main 分支最新 commit
        import asyncio
        latest_commit = self._run_async(self.gitea.get_latest_commit(agent.repo_url, "main"))

        # 实时解析当前代码
        parsed = self._parse_code_at_commit(agent.repo_url, latest_commit["sha"])

        # 获取最新发布版本
        latest_release = None
        release_snapshot = None
        
        # 优先使用 agent.latest_release_snapshot_id（如果已设置）
        if agent.latest_release_snapshot_id:
            release_snapshot = db.query(MetaAgentSnapshot).filter(
                MetaAgentSnapshot.id == agent.latest_release_snapshot_id
            ).first()
        
        # 如果没有找到或 latest_release_snapshot_id 未设置，查询最新的 release 版本
        if not release_snapshot:
            release_snapshot = db.query(MetaAgentSnapshot).filter(
                MetaAgentSnapshot.agent_id == agent_id,
                MetaAgentSnapshot.snapshot_type == "release"
            ).order_by(MetaAgentSnapshot.created_at.desc()).first()
            if release_snapshot:
                logger.debug(f"Found latest release snapshot by query: {release_snapshot.id}, version: {release_snapshot.version}, commit: {release_snapshot.git_commit_sha}")
        
        if release_snapshot:
            latest_release = {
                "snapshot_id": str(release_snapshot.id),
                "version": release_snapshot.version,
                "git_tag": release_snapshot.git_tag,
                "released_at": release_snapshot.created_at.isoformat(),
                "commit_hash": release_snapshot.git_commit_sha,  # 添加 commit_hash 用于比较（使用 git_commit_sha 字段）
            }

        return {
            "agent_id": str(agent.id),
            "agent_key": agent.key,
            "repo_url": agent.repo_url,
            "branch": "main",
            "latest_commit": latest_commit,
            "current_topology": parsed.get("topology"),
            "current_input_schema": parsed.get("input_schema"),
            "current_output_schema": parsed.get("output_schema"),
            "latest_release": latest_release,
        }

    # ========== 私有方法 ==========

    def _run_async(self, coro):
        """运行异步协程"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # 如果事件循环正在运行，使用 run_in_executor
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, coro)
                    return future.result()
            else:
                return loop.run_until_complete(coro)
        except RuntimeError:
            # 没有事件循环，创建新的
            return asyncio.run(coro)

    def _parse_code_at_commit(
        self,
        repo_url: str,
        commit_sha: str
    ) -> dict:
        """
        解析指定 commit 的代码

        Returns:
            {
                "topology": {...},
                "input_schema": {...},
                "output_schema": {...},
                "dependencies": {...},
                "code_stats": {...}
            }
        """
        # 克隆到临时目录
        temp_dir = tempfile.mkdtemp()
        try:
            import asyncio
            # 由于 clone_at_commit 和 parse 都是异步的，需要运行事件循环
            async def do_parse():
                await self.gitea.clone_at_commit(repo_url, commit_sha, temp_dir)
                return await self.parser.parse(temp_dir)
            
            return self._run_async(do_parse())
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def _diff_topology(self, left: dict, right: dict) -> dict:
        """对比拓扑图差异"""
        left_nodes = {n["id"]: n for n in left.get("nodes", [])}
        right_nodes = {n["id"]: n for n in right.get("nodes", [])}

        left_edges = {(e["from"], e["to"]): e for e in left.get("edges", [])}
        right_edges = {(e["from"], e["to"]): e for e in right.get("edges", [])}

        return {
            "added_nodes": [
                right_nodes[id] for id in right_nodes
                if id not in left_nodes
            ],
            "removed_nodes": [
                left_nodes[id] for id in left_nodes
                if id not in right_nodes
            ],
            "modified_nodes": [
                {"id": id, "left": left_nodes[id], "right": right_nodes[id]}
                for id in left_nodes
                if id in right_nodes and left_nodes[id] != right_nodes[id]
            ],
            "added_edges": [
                right_edges[key] for key in right_edges
                if key not in left_edges
            ],
            "removed_edges": [
                left_edges[key] for key in left_edges
                if key not in right_edges
            ],
        }

    def _diff_schema(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比 Schema 差异"""
        left_props = (left or {}).get("properties", {})
        right_props = (right or {}).get("properties", {})

        return {
            "added_fields": [
                {"name": k, "schema": v}
                for k, v in right_props.items()
                if k not in left_props
            ],
            "removed_fields": [
                {"name": k, "schema": v}
                for k, v in left_props.items()
                if k not in right_props
            ],
            "modified_fields": [
                {"name": k, "left": left_props[k], "right": right_props[k]}
                for k in left_props
                if k in right_props and left_props[k] != right_props[k]
            ],
        }

    def _diff_dependencies(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比依赖差异"""
        # 简化实现，实际可以更精细
        left = left or {}
        right = right or {}

        return {
            "changed": left != right,
            "left": left,
            "right": right,
        }

    def _diff_code_stats(
        self,
        left: Optional[dict],
        right: Optional[dict]
    ) -> dict:
        """对比代码统计差异"""
        left = left or {}
        right = right or {}

        return {
            "files_diff": (right.get("total_files", 0) -
                          left.get("total_files", 0)),
            "lines_diff": (right.get("total_lines", 0) -
                          left.get("total_lines", 0)),
            "left": left,
            "right": right,
        }

    def _generate_diff_summary(self, diff: dict) -> str:
        """生成差异摘要"""
        parts = []

        topo = diff.get("topology", {})
        if topo.get("added_nodes"):
            parts.append(f"新增 {len(topo['added_nodes'])} 个节点")
        if topo.get("removed_nodes"):
            parts.append(f"删除 {len(topo['removed_nodes'])} 个节点")
        if topo.get("modified_nodes"):
            parts.append(f"修改 {len(topo['modified_nodes'])} 个节点")

        input_diff = diff.get("input_schema", {})
        if input_diff.get("added_fields"):
            parts.append(f"新增 {len(input_diff['added_fields'])} 个输入参数")
        if input_diff.get("removed_fields"):
            parts.append(f"删除 {len(input_diff['removed_fields'])} 个输入参数")

        output_diff = diff.get("output_schema", {})
        if output_diff.get("added_fields"):
            parts.append(f"新增 {len(output_diff['added_fields'])} 个输出参数")
        if output_diff.get("removed_fields"):
            parts.append(f"删除 {len(output_diff['removed_fields'])} 个输出参数")

        code = diff.get("code_stats", {})
        if code.get("lines_diff", 0) > 0:
            parts.append(f"代码增加 {code['lines_diff']} 行")
        elif code.get("lines_diff", 0) < 0:
            parts.append(f"代码减少 {abs(code['lines_diff'])} 行")

        return "；".join(parts) if parts else "无变更"
