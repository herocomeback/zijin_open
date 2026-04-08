"""
Gitea API 客户端
用于代理 Gitea API 调用，支持代码浏览功能
"""
import base64
import logging
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def parse_repo_url(repo_url: str) -> Tuple[str, str, str]:
    """
    解析仓库 URL，返回 (base_url, owner, repo)
    
    支持的格式：
    - 内部 Gitea: http://gitea:3000/{owner}/{repo}
    - GitHub: https://github.com/{owner}/{repo}
    - GitLab: https://gitlab.com/{owner}/{repo}
    """
    parsed = urlparse(repo_url)
    
    # 内部 Gitea
    if "gitea" in parsed.netloc or parsed.netloc.startswith("localhost") or parsed.netloc.startswith("127.0.0.1"):
        # http://gitea:3000/zijin/scribe_blog
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2:
            return base_url, path_parts[0], path_parts[1]
        raise ValueError(f"Invalid Gitea URL format: {repo_url}")
    
    # GitHub
    if "github.com" in parsed.netloc:
        # https://github.com/owner/repo
        base_url = "https://api.github.com"
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2:
            return base_url, path_parts[0], path_parts[1]
        raise ValueError(f"Invalid GitHub URL format: {repo_url}")
    
    # GitLab
    if "gitlab.com" in parsed.netloc:
        # https://gitlab.com/owner/repo
        base_url = f"https://{parsed.netloc}/api/v4"
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2:
            return base_url, path_parts[0], path_parts[1]
        raise ValueError(f"Invalid GitLab URL format: {repo_url}")
    
    raise ValueError(f"Unsupported repo URL: {repo_url}")


class GiteaClient:
    """Gitea API 客户端"""
    
    def __init__(self):
        self.base_url = settings.GITEA_URL
        self.token = settings.GITEA_ADMIN_TOKEN
    
    def _headers(self) -> Dict[str, str]:
        """构建请求头"""
        headers = {}
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        return headers
    
    async def get_tree(
        self,
        owner: str,
        repo: str,
        ref: str = "main",
        path: str = ""
    ) -> Dict:
        """
        获取目录树
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            ref: 分支/tag/commit（默认 main）
            path: 子目录路径（默认根目录）
        
        Returns:
            目录树数据
        """
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.get(
                    url,
                    params=params,
                    headers=self._headers()
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Failed to fetch tree from Gitea: {e}")
                raise
    
    async def get_file(
        self,
        owner: str,
        repo: str,
        path: str,
        ref: str = "main"
    ) -> Dict:
        """
        获取文件内容
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            path: 文件路径
            ref: 分支/tag/commit（默认 main）
        
        Returns:
            文件数据（包含 content, encoding, size 等）
        """
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.get(
                    url,
                    params=params,
                    headers=self._headers()
                )
                response.raise_for_status()
                data = response.json()
                
                # Gitea 返回 base64 编码内容，需要解码
                if isinstance(data, dict) and data.get("content"):
                    content = data["content"]
                    # 移除 base64 编码中的换行符
                    content = content.replace("\n", "")
                    try:
                        decoded_content = base64.b64decode(content).decode("utf-8")
                        data["content"] = decoded_content
                    except Exception as e:
                        logger.warning(f"Failed to decode base64 content: {e}")
                        data["content"] = content
                
                return data
            except httpx.HTTPStatusError as e:
                # 404 是正常情况（文件不存在），不需要记录错误
                if e.response.status_code != 404:
                    logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Failed to fetch file from Gitea: {e}")
                raise
    
    async def get_refs(
        self,
        owner: str,
        repo: str
    ) -> Dict:
        """
        获取分支和标签列表
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
        
        Returns:
            {"branches": [...], "tags": [...]}
        """
        branches_url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/branches"
        tags_url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/tags"
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                branches_response = await client.get(
                    branches_url,
                    headers=self._headers()
                )
                branches_response.raise_for_status()
                
                tags_response = await client.get(
                    tags_url,
                    headers=self._headers()
                )
                tags_response.raise_for_status()
                
                return {
                    "branches": branches_response.json(),
                    "tags": tags_response.json()
                }
            except httpx.HTTPStatusError as e:
                logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Failed to fetch refs from Gitea: {e}")
                raise
    
    async def create_repo(
        self,
        name: str,
        description: str = "",
        private: bool = True,
        organization: Optional[str] = None
    ) -> Dict:
        """
        创建新仓库
        API: POST /api/v1/user/repos 或 POST /api/v1/orgs/{org}/repos
        
        Args:
            name: 仓库名称
            description: 仓库描述
            private: 是否私有
            organization: 组织名称（如果提供，则在组织下创建）
        
        Returns:
            仓库信息
        """
        # 如果有组织，使用组织 API；否则使用用户 API
        if organization:
            url = f"{self.base_url}/api/v1/orgs/{organization}/repos"
        else:
            url = f"{self.base_url}/api/v1/user/repos"
        
        payload = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": True,
            "default_branch": "main"
        }
        
        headers = self._headers()
        # 如果没有 token，尝试使用 Basic Auth（如果配置了用户名密码）
        if not headers.get("Authorization") and hasattr(settings, 'GITEA_USERNAME') and hasattr(settings, 'GITEA_PASSWORD'):
            import base64
            auth_str = f"{settings.GITEA_USERNAME}:{settings.GITEA_PASSWORD}"
            headers["Authorization"] = f"Basic {base64.b64encode(auth_str.encode()).decode()}"
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(
                    url,
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                if e.response.status_code == 404:
                    logger.error(f"Gitea API endpoint not found. URL: {url}. Please check GITEA_URL and ensure Gitea is running.")
                elif e.response.status_code == 401:
                    logger.error(f"Gitea API authentication failed. Please configure GITEA_ADMIN_TOKEN or GITEA_USERNAME/GITEA_PASSWORD.")
                raise
            except Exception as e:
                logger.error(f"Failed to create repo: {e}")
                raise
    
    async def create_or_update_file(
        self,
        owner: str,
        repo: str,
        file_path: str,
        content: str,
        message: str,
        branch: str = "main",
        sha: Optional[str] = None
    ) -> Dict:
        """
        创建或更新文件
        API: POST/PUT /api/v1/repos/{owner}/{repo}/contents/{filepath}
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            file_path: 文件路径
            content: 文件内容（字符串）
            message: 提交消息
            branch: 分支名（默认 main）
            sha: 文件 SHA（更新时需要提供）
        
        Returns:
            文件操作结果
        """
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/contents/{file_path}"
        
        # Base64 编码内容
        content_b64 = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        
        payload = {
            "content": content_b64,
            "message": message,
            "branch": branch
        }
        
        if sha:
            payload["sha"] = sha
            method = "PUT"
        else:
            method = "POST"
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.request(
                    method,
                    url,
                    json=payload,
                    headers=self._headers()
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Failed to create/update file: {e}")
                raise
    
    async def push_directory(
        self,
        owner: str,
        repo: str,
        files: Dict[str, str],  # {path: content}
        message: str,
        branch: str = "main"
    ) -> List[Dict]:
        """
        批量推送目录结构
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            files: 文件字典 {路径: 内容}
            message: 提交消息
            branch: 分支名（默认 main）
        
        Returns:
            推送结果列表
        """
        results = []
        for file_path, content in files.items():
            # 检查文件是否存在
            existing = None
            try:
                existing = await self.get_file(owner, repo, file_path, branch)
            except httpx.HTTPStatusError as e:
                # 文件不存在（404）是正常情况，不需要记录错误
                if e.response.status_code != 404:
                    logger.warning(f"Failed to check file existence for {file_path}: {e.response.status_code}")
            except Exception:
                # 其他异常，静默处理（文件不存在是正常情况）
                pass
            
            sha = existing.get("sha") if existing else None
            
            result = await self.create_or_update_file(
                owner, repo, file_path, content, message, branch, sha
            )
            results.append(result)
        
        return results
    
    async def create_branch(
        self,
        owner: str,
        repo: str,
        branch_name: str,
        from_branch: str = "main"
    ) -> Dict:
        """
        创建新分支
        API: POST /api/v1/repos/{owner}/{repo}/branches
        
        Args:
            owner: 仓库所有者
            repo: 仓库名
            branch_name: 新分支名
            from_branch: 源分支（默认 main）
        
        Returns:
            分支信息
        """
        url = f"{self.base_url}/api/v1/repos/{owner}/{repo}/branches"
        
        # 获取源分支的最新 commit SHA
        refs = await self.get_refs(owner, repo)
        source_sha = None
        for ref in refs.get("branches", []):
            if ref.get("name") == from_branch:
                source_sha = ref.get("commit", {}).get("sha")
                break
        
        if not source_sha:
            raise ValueError(f"Source branch '{from_branch}' not found")
        
        payload = {
            "new_branch_name": branch_name,
            "old_branch_name": from_branch
        }
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(
                    url,
                    json=payload,
                    headers=self._headers()
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Gitea API error: {e.response.status_code} - {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Failed to create branch: {e}")
                raise

