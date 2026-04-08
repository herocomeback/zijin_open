"""
代码生成 API 端点
"""
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.services.code_generator import AgentCodeGenerator, DeploymentResult
from app.services.gitea_client import GiteaClient

router = APIRouter(prefix="/code-generation", tags=["Code Generation"])


def get_gitea_client() -> GiteaClient:
    """获取 Gitea 客户端"""
    return GiteaClient()


class GenerateAndDeployRequest(BaseModel):
    agent_config: Dict
    template_key: str
    target_repo: str  # owner/repo
    branch: Optional[str] = None


class GenerateAndDeployResponse(BaseModel):
    repo_url: str
    branch: str
    files: List[str]
    commit_sha: Optional[str] = None


class PreviewCodeRequest(BaseModel):
    agent_config: Dict
    template_key: str


class PreviewCodeResponse(BaseModel):
    files: Dict[str, str]  # {path: content}


@router.post("/generate-and-deploy", response_model=GenerateAndDeployResponse, dependencies=[Depends(require_admin)])
async def generate_and_deploy(
    request: GenerateAndDeployRequest,
    db: Session = Depends(get_db_session),
    gitea: GiteaClient = Depends(get_gitea_client)
):
    """
    生成 Agent 代码并部署到 Gitea
    
    流程:
    1. 从配置生成代码文件
    2. 创建分支 (可选)
    3. 推送到 Gitea
    4. 返回部署结果
    """
    # 获取模板
    template = db.query(models.AtomicAgentTemplate).filter(
        models.AtomicAgentTemplate.key == request.template_key
    ).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template {request.template_key} not found"
        )
    
    generator = AgentCodeGenerator(gitea)
    try:
        result = await generator.generate_and_deploy(
            agent_config=request.agent_config,
            template=template,
            target_repo=request.target_repo,
            branch=request.branch
        )
        
        return GenerateAndDeployResponse(
            repo_url=result.repo_url,
            branch=result.branch,
            files=result.files,
            commit_sha=result.commit_sha
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate and deploy: {str(e)}"
        )


@router.post("/preview", response_model=PreviewCodeResponse)
async def preview_generated_code(
    request: PreviewCodeRequest,
    db: Session = Depends(get_db_session)
):
    """
    预览生成的代码（不实际部署）
    """
    template = db.query(models.AtomicAgentTemplate).filter(
        models.AtomicAgentTemplate.key == request.template_key
    ).first()
    
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Template {request.template_key} not found"
        )
    
    generator = AgentCodeGenerator(None)  # 不需要 Gitea 客户端用于预览
    files = generator._generate_agent_files(request.agent_config, template)
    
    return PreviewCodeResponse(files=files)

