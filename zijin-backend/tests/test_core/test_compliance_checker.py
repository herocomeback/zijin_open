"""
合规检查 Agent 测试 (TEST-05)

测试敏感词检测和合规报告生成。
"""
import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.core.compliance import ComplianceChecker
from app.core.invoker import AgentContext
from app.db import models


class TestComplianceChecker:
    """测试合规检查器"""

    @pytest.fixture
    def mock_db(self):
        """Mock 数据库会话"""
        db = MagicMock()
        db.query.return_value.filter.return_value.all.return_value = []
        return db

    @pytest.fixture
    def checker(self, mock_db):
        """创建检查器实例"""
        return ComplianceChecker(db=mock_db)

    @pytest.fixture
    def context(self):
        """创建 Agent 上下文"""
        return AgentContext(
            run_id=uuid4(),
            site_id=uuid4(),
            agent_id="compliance_checker"
        )

    @pytest.mark.asyncio
    async def test_no_content_passes(self, checker, context):
        """无内容时通过"""
        result = await checker.run(context, {"content": None})
        
        assert result["status"] == "passed"
        assert result["flagged"] is False

    @pytest.mark.asyncio
    async def test_empty_content_passes(self, checker, context):
        """空内容通过"""
        result = await checker.run(context, {"content": ""})
        
        assert result["status"] == "passed"
        assert result["flagged"] is False

    @pytest.mark.asyncio
    async def test_non_string_content_passes(self, checker, context):
        """非字符串内容通过"""
        result = await checker.run(context, {"content": 12345})
        
        assert result["status"] == "passed"

    @pytest.mark.asyncio
    async def test_clean_content_passes(self, mock_db, context):
        """干净内容通过"""
        # 无敏感词库
        mock_db.query.return_value.filter.return_value.all.return_value = []
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "这是一段正常的文章内容。"})
        
        assert result["status"] == "passed"
        assert result["flagged"] is False
        assert result["violations"] == []

    @pytest.mark.asyncio
    async def test_literal_word_detected(self, mock_db, context):
        """检测字面量敏感词"""
        # Mock 敏感词库
        word_list = MagicMock(spec=models.SensitiveWordList)
        word_list.words = ["敏感词A", "敏感词B"]
        word_list.regex_patterns = []
        word_list.category = "政治"
        word_list.action = "block"
        word_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [word_list]
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "这段文字包含敏感词A和其他内容"})
        
        assert result["status"] == "blocked"
        assert result["flagged"] is True
        assert len(result["violations"]) == 1
        assert result["violations"][0]["word"] == "敏感词A"
        assert result["violations"][0]["action"] == "block"

    @pytest.mark.asyncio
    async def test_regex_pattern_detected(self, mock_db, context):
        """检测正则表达式敏感词"""
        word_list = MagicMock(spec=models.SensitiveWordList)
        word_list.words = []
        word_list.regex_patterns = [r"\d{11}"]  # 匹配 11 位数字（手机号）
        word_list.category = "隐私"
        word_list.action = "warn"
        word_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [word_list]
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "联系电话：13912345678"})
        
        assert result["status"] == "warning"
        assert result["flagged"] is True
        assert len(result["violations"]) == 1
        assert result["violations"][0]["type"] == "regex"

    @pytest.mark.asyncio
    async def test_case_insensitive_matching(self, mock_db, context):
        """大小写不敏感匹配"""
        word_list = MagicMock(spec=models.SensitiveWordList)
        word_list.words = ["BLOCKED"]
        word_list.regex_patterns = []
        word_list.category = "spam"
        word_list.action = "block"
        word_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [word_list]
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "This content is blocked"})
        
        assert result["flagged"] is True

    @pytest.mark.asyncio
    async def test_multiple_violations(self, mock_db, context):
        """多个违规"""
        word_list = MagicMock(spec=models.SensitiveWordList)
        word_list.words = ["违规词1", "违规词2"]
        word_list.regex_patterns = []
        word_list.category = "其他"
        word_list.action = "warn"
        word_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [word_list]
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "这里有违规词1和违规词2"})
        
        assert len(result["violations"]) == 2

    @pytest.mark.asyncio
    async def test_block_takes_precedence_over_warn(self, mock_db, context):
        """block 优先于 warn"""
        warn_list = MagicMock(spec=models.SensitiveWordList)
        warn_list.words = ["警告词"]
        warn_list.regex_patterns = []
        warn_list.category = "轻微"
        warn_list.action = "warn"
        warn_list.id = uuid4()
        
        block_list = MagicMock(spec=models.SensitiveWordList)
        block_list.words = ["禁用词"]
        block_list.regex_patterns = []
        block_list.category = "严重"
        block_list.action = "block"
        block_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [warn_list, block_list]
        checker = ComplianceChecker(db=mock_db)
        
        result = await checker.run(context, {"content": "包含警告词和禁用词"})
        
        assert result["status"] == "blocked"

    @pytest.mark.asyncio
    async def test_invalid_regex_skipped(self, mock_db, context):
        """无效正则被跳过"""
        word_list = MagicMock(spec=models.SensitiveWordList)
        word_list.words = []
        word_list.regex_patterns = ["[invalid(regex"]  # 无效正则
        word_list.category = "test"
        word_list.action = "block"
        word_list.id = uuid4()
        
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = [word_list]
        checker = ComplianceChecker(db=mock_db)
        
        # 不应抛出异常
        result = await checker.run(context, {"content": "正常内容"})
        
        assert result["status"] == "passed"


class TestRiskScoreCalculation:
    """测试风险分数计算"""

    def test_no_violations_zero_score(self):
        """无违规时分数为 0"""
        checker = ComplianceChecker(db=MagicMock())
        score = checker._calculate_risk_score([])
        assert score == 0.0

    def test_none_violations_zero_score(self):
        """None 违规时分数为 0"""
        checker = ComplianceChecker(db=MagicMock())
        score = checker._calculate_risk_score(None)
        assert score == 0.0

    def test_block_high_score(self):
        """block 动作高分"""
        checker = ComplianceChecker(db=MagicMock())
        violations = [{"action": "block"}]
        score = checker._calculate_risk_score(violations)
        assert score == 80.0

    def test_warn_medium_score(self):
        """warn 动作中等分"""
        checker = ComplianceChecker(db=MagicMock())
        violations = [{"action": "warn"}]
        score = checker._calculate_risk_score(violations)
        assert score == 40.0

    def test_multiple_violations_cumulative(self):
        """多违规累计分数"""
        checker = ComplianceChecker(db=MagicMock())
        violations = [
            {"action": "block"},  # 80
            {"action": "warn"},   # 40
        ]
        score = checker._calculate_risk_score(violations)
        # 80 + 40 = 120, 但 max 100
        assert score == 100.0

    def test_unknown_action_default_score(self):
        """未知动作默认分数"""
        checker = ComplianceChecker(db=MagicMock())
        violations = [{"action": "unknown"}]
        score = checker._calculate_risk_score(violations)
        assert score == 30.0  # 默认权重


class TestComplianceReportPersistence:
    """测试合规报告持久化"""

    @pytest.mark.asyncio
    async def test_report_created_on_check(self):
        """检查时创建报告"""
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = []
        
        # Mock Run 查询
        mock_run = MagicMock()
        mock_run.plan_id = uuid4()
        mock_db.query.return_value.filter.return_value.first.return_value = mock_run
        
        checker = ComplianceChecker(db=mock_db)
        context = AgentContext(
            run_id=uuid4(),
            site_id=uuid4(),
            agent_id="compliance_checker"
        )
        
        await checker.run(context, {"content": "测试内容"})
        
        # 验证 add 被调用（添加报告和事件）
        assert mock_db.add.call_count >= 1
        mock_db.commit.assert_called()

    @pytest.mark.asyncio
    async def test_report_persistence_error_handling(self):
        """报告持久化错误处理"""
        mock_db = MagicMock()
        mock_db.query.return_value.filter.return_value.all.return_value = []
        mock_db.query.return_value.filter.return_value.filter.return_value.all.return_value = []
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.commit.side_effect = Exception("DB Error")
        
        checker = ComplianceChecker(db=mock_db)
        context = AgentContext(
            run_id=uuid4(),
            site_id=uuid4(),
            agent_id="compliance_checker"
        )
        
        # 不应抛出异常，应静默处理
        result = await checker.run(context, {"content": "测试内容"})
        
        assert result["status"] == "passed"
        mock_db.rollback.assert_called()

