"""
Agent 测试执行器
负责从 Gitea 拉取代码并在隔离环境中执行 Agent 测试
"""
import asyncio
import json
import logging
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.orm import Session

from app.config import settings
from app.db import models
from app.services.gitea_client import GiteaClient
from app.services.gitea_service import GiteaService

logger = logging.getLogger(__name__)


async def execute_agent_test(db: Session, test_run_id: UUID) -> None:
    """
    执行 Agent 测试运行
    
    Args:
        db: 数据库会话
        test_run_id: 测试运行 ID
    """
    test_run = db.query(models.AgentTestRun).filter(models.AgentTestRun.id == test_run_id).first()
    if not test_run:
        logger.error(f"AgentTestRun {test_run_id} not found")
        return
    
    if test_run.status in {"canceled", "completed", "failed", "timeout"}:
        logger.warning(f"AgentTestRun {test_run_id} is already in final state: {test_run.status}")
        return
    
    runner = AgentTestRunner(db, test_run)
    try:
        await runner.run()
    except Exception as exc:
        logger.exception(f"AgentTestRun {test_run_id} execution failed with unexpected error")
        test_run.status = "failed"
        test_run.error_message = str(exc)
        test_run.error_type = type(exc).__name__
        test_run.completed_at = datetime.utcnow()
        db.add(test_run)
        db.add(
            models.AgentTestRunEvent(
                run_id=test_run_id,
                event_type="test_failed",
                payload={"error": str(exc), "error_type": type(exc).__name__},
            )
        )
        db.commit()


class AgentTestRunner:
    """Agent 测试执行器"""

    def __init__(self, db: Session, test_run: models.AgentTestRun):
        self.db = db
        self.test_run = test_run
        self.agent = db.query(models.AtomicAgent).filter(
            models.AtomicAgent.id == test_run.agent_id
        ).first()
        if not self.agent:
            raise ValueError(f"Agent {test_run.agent_id} not found")
        
        self.llm_calls: List[Dict] = []
        self.start_time: Optional[datetime] = None

    async def run(self) -> None:
        """执行测试"""
        self.start_time = datetime.utcnow()
        self._update_status("running")
        self._record_event("test_started")

        temp_dir = None
        try:
            # 1. 从 Gitea 拉取代码
            temp_dir = await self._fetch_code()

            # 2. 执行 Agent
            result = await self._execute_agent(temp_dir)

            # 3. 记录成功结果
            self._update_result(
                status="completed",
                output=result.get("output"),
                stdout=result.get("stdout"),
                stderr=result.get("stderr"),
            )
            self._record_event("test_completed")

        except asyncio.TimeoutError:
            self._update_result(status="timeout", error_message="执行超时")
            self._record_event("test_timeout")
        except Exception as exc:
            self._update_result(
                status="failed",
                error_message=str(exc),
                error_type=type(exc).__name__,
            )
            self._record_event("test_failed", {"error": str(exc)})
        finally:
            # 清理临时目录
            if temp_dir and temp_dir.exists():
                try:
                    shutil.rmtree(temp_dir, ignore_errors=True)
                    logger.debug(f"Cleaned up temp directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"Failed to cleanup temp directory {temp_dir}: {e}")

            # 计算执行时间
            if self.start_time:
                elapsed = (datetime.utcnow() - self.start_time).total_seconds() * 1000
                self.test_run.execution_time_ms = int(elapsed)

            self.test_run.completed_at = datetime.utcnow()
            self.test_run.updated_at = datetime.utcnow()
            self.db.commit()

    async def _fetch_code(self) -> Path:
        """从 Gitea 拉取代码到临时目录"""
        fetch_start = datetime.utcnow()

        repo_url = self.agent.repo_url
        if not repo_url:
            raise ValueError("Agent 未关联 Gitea 仓库")

        # 创建临时目录
        temp_dir = Path(tempfile.mkdtemp(prefix=f"agent_test_{self.agent.key}_"))

        # 解析仓库信息
        owner, repo = self._parse_repo_url(repo_url)
        
        # 使用 GiteaClient 获取代码
        gitea_client = GiteaClient()
        # 设置 base_url
        parsed_url = urlparse(repo_url)
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
        gitea_client.base_url = base_url
        
        # 定义分支和 commit_sha
        branch = self.test_run.branch or "main"
        commit_sha = self.test_run.commit_sha
        
        # 更新 commit_sha（如果从分支获取）
        if not commit_sha:
            try:
                # 使用 GiteaService 的方法获取分支 HEAD
                gitea_service = GiteaService()
                branch_head = await gitea_service.get_branch_head(repo_url, branch)
                self.test_run.commit_sha = branch_head
                commit_sha = branch_head
                self.db.commit()
            except Exception as e:
                logger.warning(f"Failed to get branch head for {branch}: {e}")
        
        ref_to_use = commit_sha or branch

        logger.info(f"Fetching code from {repo_url} at ref: {ref_to_use}")

        # 递归获取所有代码文件
        code_files = await self._fetch_files_recursive(gitea_client, owner, repo, ref_to_use, "")

        if not code_files:
            raise ValueError(f"未能从 {repo_url} 获取代码文件")

        # 写入文件
        for file_path, content in code_files.items():
            full_path = temp_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding="utf-8")
            logger.debug(f"Written file: {full_path}")

        # 记录拉取耗时
        fetch_elapsed = (datetime.utcnow() - fetch_start).total_seconds() * 1000
        self.test_run.code_fetch_time_ms = int(fetch_elapsed)

        logger.info(f"Successfully fetched {len(code_files)} files to {temp_dir} in {fetch_elapsed:.0f}ms")

        return temp_dir

    async def _fetch_files_recursive(
        self, gitea_client: GiteaClient, owner: str, repo: str, ref: str, path: str
    ) -> Dict[str, str]:
        """递归获取目录下的所有代码文件"""
        code_files = {}
        
        try:
            tree_data = await gitea_client.get_tree(owner, repo, ref, path)
            items = tree_data if isinstance(tree_data, list) else [tree_data] if isinstance(tree_data, dict) else []
            
            for item in items:
                if not isinstance(item, dict):
                    continue
                
                item_type = item.get("type", "")
                item_name = item.get("name", "")
                item_path = item.get("path", item_name)
                
                if item_type == "file":
                    # 只获取代码相关文件
                    if item_path and (
                        item_path.endswith((".py", ".yaml", ".yml", ".txt", ".md", ".json", ".toml", ".ini", ".cfg")) or
                        item_path in ["Dockerfile", "docker-compose.yml", ".gitignore", "README", "LICENSE"]
                    ):
                        file_size = item.get("size", 0)
                        if file_size > 0 and file_size < 1024 * 1024:  # 小于 1MB
                            if item_path not in code_files:
                                try:
                                    file_data = await gitea_client.get_file(owner, repo, item_path, ref)
                                    content = file_data.get('content', '')
                                    if content:
                                        code_files[item_path] = content
                                except Exception as e:
                                    logger.debug(f"Failed to fetch file {item_path}: {e}")
                elif item_type == "dir":
                    # 递归获取子目录
                    sub_files = await self._fetch_files_recursive(gitea_client, owner, repo, ref, item_path)
                    code_files.update(sub_files)
        except Exception as e:
            logger.debug(f"Failed to fetch directory {path}: {e}")
        
        return code_files

    async def _execute_agent(self, code_dir: Path) -> Dict[str, Any]:
        """在隔离环境中执行 Agent"""

        # 构建执行脚本
        executor_script = self._generate_executor_script(code_dir)
        script_path = code_dir / "_executor.py"
        script_path.write_text(executor_script, encoding="utf-8")

        # LLM 调用追踪文件
        trace_file = code_dir / "_llm_trace.jsonl"

        # 准备环境变量
        env = os.environ.copy()
        env.update({
            "LLM_GATEWAY_URL": settings.LLM_GATEWAY_BASE_URL.replace("/admin", ""),  # 去掉 /admin 后缀
            "LLM_GATEWAY_CREDENTIAL_ID": str(self.test_run.credential_id) if self.test_run.credential_id else "",
            "PYTHONPATH": str(code_dir),
            "AGENT_TEST_RUN_ID": str(self.test_run.id),
            "ZIJIN_LLM_TRACE_FILE": str(trace_file),  # 启用 LLM 追踪
        })

        # 如果有节点级配置覆盖，也需要传递给 SDK
        if self.test_run.node_config_overrides:
            env["ZIJIN_NODE_CONFIG_OVERRIDES"] = json.dumps(self.test_run.node_config_overrides)

        # 执行
        timeout = self.test_run.timeout_seconds or settings.AGENT_TEST_DEFAULT_TIMEOUT
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(script_path),
            cwd=str(code_dir),
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise

        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")

        # 读取 LLM 调用追踪
        if trace_file.exists():
            self._load_llm_trace(trace_file)

        # 解析输出
        if proc.returncode != 0:
            raise RuntimeError(f"Agent 执行失败 (exit code {proc.returncode}): {stderr}")

        # 从 stdout 中解析 JSON 结果
        result = self._parse_executor_output(stdout)
        result["stdout"] = stdout
        result["stderr"] = stderr

        return result

    def _generate_executor_script(self, code_dir: Path) -> str:
        """生成执行脚本"""
        input_json = json.dumps(self.test_run.test_input, ensure_ascii=False)
        ctx_json = json.dumps({
            "agent_key": self.agent.key,
            "agent_version": str(self.test_run.version_id) if self.test_run.version_id else None,
            "test_run_id": str(self.test_run.id),
        }, ensure_ascii=False)

        code_dir_str = str(code_dir).replace("\\", "\\\\")  # 转义反斜杠，用于 Windows 路径

        return f'''import sys
import json
import traceback
from pathlib import Path

code_dir = Path(r"{code_dir_str}")
sys.path.insert(0, str(code_dir))

try:
    from main import invoke

    payload = {input_json}
    ctx = {ctx_json}

    result = invoke(payload, ctx=ctx)

    print("__AGENT_RESULT_START__")
    print(json.dumps({{"output": result}}, ensure_ascii=False))
    print("__AGENT_RESULT_END__")

except Exception as e:
    print("__AGENT_ERROR_START__", file=sys.stderr)
    traceback.print_exc()
    print("__AGENT_ERROR_END__", file=sys.stderr)
    sys.exit(1)
'''

    def _parse_executor_output(self, stdout: str) -> Dict[str, Any]:
        """解析执行器输出"""
        start_marker = "__AGENT_RESULT_START__"
        end_marker = "__AGENT_RESULT_END__"

        start_idx = stdout.find(start_marker)
        end_idx = stdout.find(end_marker)

        if start_idx == -1 or end_idx == -1:
            return {"output": None}

        json_str = stdout[start_idx + len(start_marker):end_idx].strip()
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse executor output: {e}")
            return {"output": None}

    def _load_llm_trace(self, trace_file: Path) -> None:
        """加载 LLM 调用追踪"""
        try:
            with open(trace_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            self.llm_calls.append(json.loads(line))
                        except json.JSONDecodeError as e:
                            logger.warning(f"Failed to parse LLM trace line: {e}")
        except Exception as e:
            logger.warning(f"Failed to load LLM trace: {e}")

    def _parse_repo_url(self, repo_url: str) -> Tuple[str, str]:
        """解析仓库 URL，提取 owner 和 repo"""
        # 支持格式：http://gitea:3000/owner/repo.git 或 http://gitea:3000/owner/repo
        parsed = urlparse(repo_url)
        path = parsed.path.strip("/")
        if path.endswith(".git"):
            path = path[:-4]
        parts = path.split("/")
        if len(parts) >= 2:
            return parts[-2], parts[-1]
        raise ValueError(f"无法解析仓库 URL: {repo_url}")

    def _update_status(self, status: str) -> None:
        """更新状态"""
        self.test_run.status = status
        if status == "running":
            self.test_run.started_at = datetime.utcnow()
        self.test_run.updated_at = datetime.utcnow()
        self.db.commit()

    def _update_result(
        self,
        status: str,
        output: Any = None,
        error_message: str = None,
        error_type: str = None,
        stdout: str = None,
        stderr: str = None,
    ) -> None:
        """更新执行结果"""
        self.test_run.status = status
        self.test_run.output = output
        self.test_run.error_message = error_message
        self.test_run.error_type = error_type
        self.test_run.stdout = stdout
        self.test_run.stderr = stderr
        self.test_run.llm_calls = self.llm_calls
        self.test_run.total_tokens = sum(
            c.get("usage", {}).get("total_tokens", 0) for c in self.llm_calls
        )
        self.test_run.total_cost_usd = sum(
            c.get("cost_usd", 0) for c in self.llm_calls
        )
        self.test_run.updated_at = datetime.utcnow()
        self.db.commit()

    def _record_event(self, event_type: str, payload: Dict = None) -> None:
        """记录事件"""
        evt = models.AgentTestRunEvent(
            run_id=self.test_run.id,
            event_type=event_type,
            payload=payload,
        )
        self.db.add(evt)
        self.db.flush()
