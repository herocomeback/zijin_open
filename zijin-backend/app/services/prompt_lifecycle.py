"""
Prompt 生命周期管理服务
"""
import hashlib
import logging
from enum import Enum
from typing import Optional
from sqlalchemy.orm import Session

from app.db import models

logger = logging.getLogger(__name__)


class PromptLifecycleState(str, Enum):
    """Prompt 生命周期状态"""
    PL_1_DRAFT = "draft"
    PL_2_ACTIVE = "active"
    PL_3_TESTING = "testing"
    PL_4_DEPRECATED = "deprecated"
    PL_5_ARCHIVED = "archived"


# 状态转换规则
ALLOWED_TRANSITIONS = {
    PromptLifecycleState.PL_1_DRAFT: [
        PromptLifecycleState.PL_2_ACTIVE,
        PromptLifecycleState.PL_5_ARCHIVED
    ],
    PromptLifecycleState.PL_2_ACTIVE: [
        PromptLifecycleState.PL_3_TESTING,
        PromptLifecycleState.PL_4_DEPRECATED
    ],
    PromptLifecycleState.PL_3_TESTING: [
        PromptLifecycleState.PL_2_ACTIVE,
        PromptLifecycleState.PL_4_DEPRECATED
    ],
    PromptLifecycleState.PL_4_DEPRECATED: [
        PromptLifecycleState.PL_5_ARCHIVED,
        PromptLifecycleState.PL_2_ACTIVE  # 允许恢复
    ],
    PromptLifecycleState.PL_5_ARCHIVED: []  # 终态
}


class InvalidTransitionError(Exception):
    """无效的状态转换错误"""
    pass


class PromptLifecycleManager:
    """Prompt 生命周期管理器"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def transition(
        self,
        prompt_id: str,
        target_state: PromptLifecycleState,
        reason: Optional[str] = None,
        operator: Optional[str] = None
    ) -> bool:
        """
        执行状态转换
        
        Args:
            prompt_id: Prompt ID
            target_state: 目标状态
            reason: 转换原因
            operator: 操作人
        
        Returns:
            是否转换成功
        
        Raises:
            InvalidTransitionError: 不允许的状态转换
        """
        prompt = self.db.query(models.Prompt).filter(models.Prompt.id == prompt_id).first()
        if not prompt:
            raise ValueError(f"Prompt {prompt_id} not found")
        
        current_state = PromptLifecycleState(prompt.status) if prompt.status else PromptLifecycleState.PL_1_DRAFT
        
        # 验证转换是否允许
        if target_state not in ALLOWED_TRANSITIONS.get(current_state, []):
            raise InvalidTransitionError(
                f"Cannot transition from {current_state} to {target_state}"
            )
        
        # 执行转换
        prompt.status = target_state.value
        
        # 记录历史
        self._record_transition(prompt, current_state, target_state, reason, operator)
        
        # 触发副作用
        self._handle_transition_effects(prompt, current_state, target_state)
        
        self.db.commit()
        return True
    
    def _record_transition(self, prompt, from_state, to_state, reason, operator):
        """记录状态转换历史"""
        # 使用 AgentConfigHistory 表记录（如果存在）
        # 否则可以记录到日志或单独的 history 表
        try:
            history = models.AgentConfigHistory(
                agent_id=prompt.id,  # 复用表
                version=prompt.version or "1.0.0",
                change_type=f"lifecycle:{from_state.value}->{to_state.value}",
                config_snapshot={"prompt_content": prompt.user_prompt_template or ""},
                changed_by=operator or "system",
                change_reason=reason or ""
            )
            self.db.add(history)
        except Exception as e:
            logger.warning(f"Failed to record transition history: {e}")
    
    def _handle_transition_effects(self, prompt, from_state, to_state):
        """处理状态转换的副作用"""
        if to_state == PromptLifecycleState.PL_2_ACTIVE:
            # 激活时更新 fingerprint
            prompt.fingerprint = self._generate_fingerprint(prompt)
        
        elif to_state == PromptLifecycleState.PL_4_DEPRECATED:
            # 弃用时解绑所有 active 绑定
            try:
                self.db.query(models.AgentPromptBinding).filter(
                    models.AgentPromptBinding.prompt_id == prompt.id,
                    models.AgentPromptBinding.binding_type == "active"
                ).update({"binding_type": "deprecated"})
            except Exception as e:
                logger.warning(f"Failed to update bindings: {e}")
    
    def _generate_fingerprint(self, prompt) -> str:
        """生成 Prompt fingerprint"""
        content = f"{prompt.system_prompt or ''}\n{prompt.user_prompt_template or ''}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]


def validate_prompt_fingerprint(prompt: models.Prompt, expected: str) -> bool:
    """
    验证 Prompt fingerprint 是否匹配
    用于检测 Prompt 是否被篡改
    """
    content = f"{prompt.system_prompt or ''}\n{prompt.user_prompt_template or ''}"
    actual = hashlib.sha256(content.encode()).hexdigest()[:16]
    return actual == expected


def batch_update_fingerprints(db: Session) -> int:
    """
    批量更新所有 active Prompt 的 fingerprint
    用于迁移或修复
    """
    prompts = db.query(models.Prompt).filter(models.Prompt.status == "active").all()
    
    for prompt in prompts:
        content = f"{prompt.system_prompt or ''}\n{prompt.user_prompt_template or ''}"
        prompt.fingerprint = hashlib.sha256(content.encode()).hexdigest()[:16]
    
    db.commit()
    return len(prompts)

