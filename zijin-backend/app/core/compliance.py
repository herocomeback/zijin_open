import logging
import re
from typing import Any, Dict, List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.invoker import BaseAgent, AgentContext
from app.db import models

logger = logging.getLogger(__name__)

class ComplianceChecker(BaseAgent):
    """
    合规检查 Agent
    
    检查输入文本是否包含敏感词库中的词汇。
    输出合规状态和违规词汇。
    """
    
    def __init__(self, db: Session):
        self.db = db

    async def run(self, context: AgentContext, inputs: Dict[str, Any]) -> Dict[str, Any]:
        content = inputs.get("content")
        if not content or not isinstance(content, str):
            return {
                "status": "passed",
                "flagged": False,
                "message": "No text content provided"
            }

        word_entries = self._load_word_entries(context.site_id)
        legacy_entries = self._load_legacy_words() if not word_entries else []

        found_words: List[Dict[str, Any]] = []
        content_lower = content.lower()

        for entry in word_entries:
            if entry["type"] == "literal":
                token = entry["token"]
                if token.lower() in content_lower:
                    found_words.append({
                        "word": token,
                        "category": entry["category"],
                        "action": entry["action"],
                        "list_id": str(entry["list_id"]),
                        "type": "literal",
                    })
            else:
                pattern = entry["token"]
                try:
                    if re.search(pattern, content, flags=re.IGNORECASE):
                        found_words.append({
                            "word": pattern,
                            "category": entry["category"],
                            "action": entry["action"],
                            "list_id": str(entry["list_id"]),
                            "type": "regex",
                        })
                except re.error:
                    logger.warning("Invalid regex in word list %s: %s", entry["list_id"], pattern)

        if not found_words and legacy_entries:
            for sw in legacy_entries:
                if sw.word.lower() in content_lower:
                    found_words.append({
                        "word": sw.word,
                        "category": sw.category,
                        "action": "block" if sw.level == "block" else "warn",
                        "type": "legacy",
                    })

        is_blocked = any(w.get("action") == "block" for w in found_words)
        is_warned = len(found_words) > 0

        status = "passed"
        if is_blocked:
            status = "blocked"
        elif is_warned:
            status = "warning"

        result = {
            "status": status,
            "flagged": is_warned,
            "violations": found_words,
            "details": f"Found {len(found_words)} violations.",
            "metrics": {
                "total_cost_usd": 0.005,  # Simulated cost
                "latency_ms": 150,
                "input_tokens": len(content),
                "output_tokens": 10,
            }
        }
        self._persist_report(context, inputs, result)
        return result

    def _load_word_entries(self, site_id):
        if not self.db:
            return []
        query = self.db.query(models.SensitiveWordList).filter(models.SensitiveWordList.status == "active")
        if site_id:
            query = query.filter(
                or_(
                    models.SensitiveWordList.site_id == site_id,
                    models.SensitiveWordList.site_id.is_(None),
                )
            )
        lists = query.all()
        entries: List[Dict[str, Any]] = []
        for lst in lists:
            for token in lst.words or []:
                entries.append(
                    {
                        "type": "literal",
                        "token": token,
                        "category": lst.category,
                        "action": lst.action,
                        "list_id": lst.id,
                    }
                )
            for pattern in lst.regex_patterns or []:
                entries.append(
                    {
                        "type": "regex",
                        "token": pattern,
                        "category": lst.category,
                        "action": lst.action,
                        "list_id": lst.id,
                    }
                )
        return entries

    def _load_legacy_words(self):
        if not self.db:
            return []
        return self.db.query(models.SensitiveWord).all()

    def _persist_report(self, context: AgentContext, inputs: Dict[str, Any], result: Dict[str, Any]) -> None:
        if not self.db:
            return
        try:
            run = self.db.query(models.Run).filter(models.Run.id == context.run_id).first()
            report = models.ComplianceReport(
                run_id=context.run_id,
                site_id=context.site_id,
                plan_id=run.plan_id if run else None,
                artifact_id=inputs.get("artifact_id"),
                is_compliant=result.get("status") in {"passed", "warning"},
                violations=result.get("violations"),
                risk_score=self._calculate_risk_score(result.get("violations")),
                checker_version="internal:compliance_checker",
                summary=result.get("details"),
            )
            self.db.add(report)
            self.db.add(
                models.RunEvent(
                    run_id=context.run_id,
                    node_id=context.agent_id,
                    event_type="compliance_report_created",
                    payload={
                        "report_id": str(report.id),
                        "is_compliant": report.is_compliant,
                        "risk_score": report.risk_score,
                    },
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception("Failed to persist compliance report for run %s", context.run_id)

    def _calculate_risk_score(self, violations: Optional[List[Dict[str, Any]]]) -> float:
        if not violations:
            return 0.0
        weights = {
            "block": 80,
            "warn": 40,
            "replace": 50,
        }
        total = sum(weights.get(v.get("action"), 30) for v in violations)
        return min(100.0, float(total))
