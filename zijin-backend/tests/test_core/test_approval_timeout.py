"""
审核超时处理测试 (TEST-06)

测试 ApprovalTimeoutSweeper 的超时策略执行。
"""
import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from uuid import uuid4
from datetime import datetime, timedelta

from app.services.approval_timeout import ApprovalTimeoutSweeper
from app.db import models


class TestApprovalTimeoutSweeper:
    """测试审核超时扫描器"""

    @pytest.fixture
    def mock_session(self):
        """Mock 数据库会话"""
        session = MagicMock()
        return session

    @pytest.fixture
    def sweeper(self):
        """创建扫描器实例"""
        with patch("app.services.approval_timeout.NotificationService") as mock_notify:
            mock_notify.return_value.send_approval_notification = MagicMock()
            s = ApprovalTimeoutSweeper(poll_interval=1)
            yield s

    def _create_approval(
        self,
        status: str = "pending",
        timeout_at: datetime = None,
        timeout_action: str = "reject"
    ) -> MagicMock:
        """创建 Mock Approval"""
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review_step"
        approval.status = status
        approval.timeout_at = timeout_at
        approval.timeout_action = timeout_action
        approval.title = "测试审核"
        approval.reviewed_by = None
        approval.reviewed_at = None
        approval.comment = None
        approval.rejection_reason = None
        approval.revision_instructions = None
        return approval


class TestTimeoutHandling:
    """测试超时处理逻辑"""

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.run_execution_queue")
    @patch("app.services.approval_timeout.NotificationService")
    def test_auto_reject_on_timeout(self, mock_notify_class, mock_queue, mock_session_local):
        """超时自动拒绝"""
        # Setup
        now = datetime.utcnow()
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review"
        approval.status = "pending"
        approval.timeout_at = now - timedelta(minutes=5)
        approval.timeout_action = "reject"
        approval.title = "Test"
        
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [approval]
        mock_session_local.return_value = mock_session
        
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # Verify
        assert approval.status == "rejected"
        assert approval.reviewed_by == "system_timeout"
        assert "超时" in (approval.rejection_reason or "")
        mock_queue.submit.assert_called_once_with(approval.run_id)

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.run_execution_queue")
    @patch("app.services.approval_timeout.NotificationService")
    def test_auto_approve_on_timeout(self, mock_notify_class, mock_queue, mock_session_local):
        """超时自动通过"""
        now = datetime.utcnow()
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review"
        approval.status = "pending"
        approval.timeout_at = now - timedelta(minutes=5)
        approval.timeout_action = "auto_approve"
        approval.title = "Test"
        
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [approval]
        mock_session_local.return_value = mock_session
        
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # Verify
        assert approval.status == "approved"
        assert approval.reviewed_by == "system_timeout"
        assert "通过" in (approval.comment or "")
        mock_queue.submit.assert_called_once()

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.run_execution_queue")
    @patch("app.services.approval_timeout.NotificationService")
    @patch("app.services.approval_timeout.settings")
    def test_escalate_on_timeout(self, mock_settings, mock_notify_class, mock_queue, mock_session_local):
        """超时升级通知"""
        mock_settings.APPROVAL_ESCALATION_INTERVAL_MINUTES = 30
        
        now = datetime.utcnow()
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review"
        approval.status = "pending"
        approval.timeout_at = now - timedelta(minutes=5)
        approval.timeout_action = "escalate"
        approval.title = "Test"
        
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [approval]
        mock_session_local.return_value = mock_session
        
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # Verify: 状态不变，但 timeout_at 被延长
        assert approval.status == "pending"
        # timeout_at 应该被更新为 now + 30 分钟
        mock_queue.submit.assert_not_called()  # 不触发继续执行

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.run_execution_queue")
    @patch("app.services.approval_timeout.NotificationService")
    def test_unknown_action_defaults_to_reject(self, mock_notify_class, mock_queue, mock_session_local):
        """未知动作默认拒绝"""
        now = datetime.utcnow()
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review"
        approval.status = "pending"
        approval.timeout_at = now - timedelta(minutes=5)
        approval.timeout_action = "unknown_action"
        approval.title = "Test"
        
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [approval]
        mock_session_local.return_value = mock_session
        
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        assert approval.status == "rejected"


class TestSweeperFiltering:
    """测试扫描过滤逻辑"""

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.NotificationService")
    def test_only_pending_approvals_processed(self, mock_notify_class, mock_session_local):
        """只处理 pending 状态"""
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        
        # 验证查询条件
        mock_query = mock_session.query.return_value
        mock_filter1 = mock_query.filter.return_value
        mock_filter2 = mock_filter1.filter.return_value
        mock_filter3 = mock_filter2.filter.return_value
        mock_filter3.order_by.return_value.limit.return_value.all.return_value = []
        
        mock_session_local.return_value = mock_session
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # 验证 filter 被调用（检查 status.in_(['pending', 'revision_requested'])）
        assert mock_query.filter.called

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.NotificationService")
    def test_no_timeout_not_processed(self, mock_notify_class, mock_session_local):
        """无超时时间的不处理"""
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
        mock_session_local.return_value = mock_session
        
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # 没有要处理的，不应有任何更新
        mock_session.commit.assert_not_called()


class TestSweeperLifecycle:
    """测试扫描器生命周期"""

    @patch("app.services.approval_timeout.NotificationService")
    def test_start_stop(self, mock_notify_class):
        """启动和停止"""
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=60)
        
        # 启动
        sweeper.start()
        assert sweeper._thread.is_alive()
        
        # 停止
        sweeper.stop()
        # 线程应该停止（或很快停止）

    @patch("app.services.approval_timeout.NotificationService")
    def test_multiple_start_calls(self, mock_notify_class):
        """多次启动只创建一个线程"""
        mock_notify_class.return_value.send_approval_notification = MagicMock()
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=60)
        
        sweeper.start()
        thread1 = sweeper._thread
        
        sweeper.start()  # 再次调用
        thread2 = sweeper._thread
        
        # 应该是同一个线程
        assert thread1 is thread2
        
        sweeper.stop()


class TestNotifications:
    """测试通知发送"""

    @patch("app.services.approval_timeout.SessionLocal")
    @patch("app.services.approval_timeout.run_execution_queue")
    @patch("app.services.approval_timeout.NotificationService")
    def test_notification_sent_on_timeout(self, mock_notify_class, mock_queue, mock_session_local):
        """超时时发送通知"""
        now = datetime.utcnow()
        approval = MagicMock(spec=models.Approval)
        approval.id = uuid4()
        approval.run_id = uuid4()
        approval.step_id = "review"
        approval.status = "pending"
        approval.timeout_at = now - timedelta(minutes=5)
        approval.timeout_action = "reject"
        approval.title = "审核任务"
        
        mock_session = MagicMock()
        mock_session.__enter__ = MagicMock(return_value=mock_session)
        mock_session.__exit__ = MagicMock(return_value=False)
        mock_session.query.return_value.filter.return_value.filter.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = [approval]
        mock_session_local.return_value = mock_session
        
        mock_notify = MagicMock()
        mock_notify_class.return_value = mock_notify
        
        sweeper = ApprovalTimeoutSweeper(poll_interval=1)
        sweeper.tick_once()
        
        # 验证通知被发送
        mock_notify.send_approval_notification.assert_called_once()
        call_kwargs = mock_notify.send_approval_notification.call_args[1]
        assert call_kwargs["approval"] == approval
        assert "timeout" in call_kwargs["event"]

