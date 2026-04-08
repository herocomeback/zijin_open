"""
鲁班发布工具
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.db import models

logger = logging.getLogger(__name__)


class LubanPublisher:
    """鲁班发布工具 - 负责发布和部署"""

    def __init__(self, db: Session):
        self._db = db

    def publish_run_output(
        self,
        run: models.Run,
        content: Any,
        *,
        artifact_type: str = "final_output",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> models.Artifact:
        """
        发布产物并创建投递任务（P1: 鲁班投递）

        1. 保存 Artifact 到数据库
        2. 根据 Site.delivery_targets 创建投递任务
        """
        # 1. 保存 Artifact
        artifact = models.Artifact(
            run_id=run.id,
            node_id="run_finalize",
            artifact_type=artifact_type,
            uri=f"inline://{run.id}/{artifact_type}",
            meta={**(metadata or {}), "content": content},
            delivery_status="pending",
        )
        self._db.add(artifact)
        self._db.flush()
        self._db.refresh(artifact)

        # 2. 创建投递任务
        site = self._db.query(models.Site).filter(models.Site.id == run.site_id).first()
        if site and site.delivery_targets:
            for target in site.delivery_targets:
                if not isinstance(target, dict):
                    logger.warning(f"Invalid delivery target format: {target}")
                    continue

                target_type = target.get("type")
                if not target_type:
                    logger.warning(f"Missing 'type' in delivery target: {target}")
                    continue

                # 创建投递任务（配置快照）
                task = models.DeliveryTask(
                    artifact_id=artifact.id,
                    site_id=site.id,
                    target_type=target_type,
                    target_config=target,  # 快照配置
                    max_attempts=target.get("retry", 3),
                    priority=target.get("priority", 0),
                )
                self._db.add(task)

            self._db.commit()
            logger.info(f"Created {len(site.delivery_targets)} delivery tasks for artifact {artifact.id}")
        else:
            # 没有投递目标，标记为跳过
            artifact.delivery_status = "skipped"
            self._db.commit()
            logger.info(f"No delivery targets configured for site {run.site_id}, artifact {artifact.id} marked as skipped")

        return artifact

    def deliver_to_target(self, target_config: Optional[Dict[str, Any]], content: Any) -> None:
        """预留：将内容投递到外部目标。已由 Worker 异步处理，此方法保留用于兼容。"""
        _ = (target_config, content)
        logger.warning("deliver_to_target is deprecated, use publish_run_output instead")
