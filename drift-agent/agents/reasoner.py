"""Agent 3: Reasoner - applies business rules + scoring to judge drifts."""
from __future__ import annotations
from typing import Dict, List
from models.schemas import DriftItem, DriftSeverity, DriftCategory, CorrectionAction


class ReasonerAgent:
    """Analyzes drifts and produces correction recommendations."""

    def analyze(
        self,
        drifts: List[DriftItem],
        context: Dict[str, str] | None = None,
    ) -> List[CorrectionAction]:
        """
        Analyze all drifts and generate correction actions.

        Args:
            drifts: List of drifts from ComparatorAgent
            context: Optional context like {"prod_traffic_factor": "10x"}

        Returns:
            List of CorrectionAction
        """
        corrections: List[CorrectionAction] = []
        for drift in drifts:
            action = self._decide_action(drift, context)
            corrections.append(action)
        return corrections

    def _decide_action(
        self,
        drift: DriftItem,
        context: Dict[str, str] | None,
    ) -> CorrectionAction:
        """Decide what to do for a single drift item."""
        key = drift.key

        # SAFE drifts: no action needed
        if drift.severity == DriftSeverity.SAFE:
            return CorrectionAction(
                key=key,
                action="KEEP",
                target_value=drift.prod_value,
                reason=drift.reason,
            )

        # Feature flags: if dev has it enabled and prod doesn't (or missing), auto-sync
        if drift.category == DriftCategory.FEATURE_FLAG:
            if drift.dev_value in (True, "true", "enabled", 1, "1") and (
                drift.prod_value is None
                or drift.prod_value in (False, "false", "disabled", 0, "0")
            ):
                return CorrectionAction(
                    key=key,
                    action="UPDATE_PROD_FROM_DEV",
                    target_value=drift.dev_value,
                    reason=(
                        f"特性开关 [{key}] 在开发环境已启用({drift.dev_value})，"
                        f"生产环境未同步({drift.prod_value})，怀疑是遗漏，建议对齐"
                    ),
                )
            return CorrectionAction(
                key=key,
                action="HUMAN_REVIEW",
                target_value=drift.dev_value,
                reason=drift.reason,
            )

        # Performance: dev > prod for max/pool configs -> suggest sync to dev's value
        if drift.category == DriftCategory.PERFORMANCE_TUNING:
            if drift.severity == DriftSeverity.SUSPICIOUS:
                return CorrectionAction(
                    key=key,
                    action="UPDATE_PROD_FROM_DEV",
                    target_value=drift.dev_value,
                    reason=f"{drift.reason}\n-> 建议: {drift.suggestion}",
                )
            return CorrectionAction(
                key=key,
                action="HUMAN_REVIEW",
                target_value=drift.dev_value if drift.prod_value is not None else drift.prod_value,
                reason=drift.reason,
            )

        # Cache TTL: prod should usually >= dev
        if drift.category == DriftCategory.CACHE_TTL:
            try:
                dev_ttl = float(drift.dev_value)
                prod_ttl = float(drift.prod_value)
            except (ValueError, TypeError, TypeError):
                return CorrectionAction(key, "HUMAN_REVIEW", drift.dev_value, drift.reason)

            if prod_ttl < dev_ttl:
                return CorrectionAction(
                    key=key,
                    action="UPDATE_PROD_FROM_DEV",
                    target_value=drift.dev_value,
                    reason=f"生产环境缓存TTL({prod_ttl}) < 开发环境({dev_ttl})，生产应缓存更久，建议更新为{dev_ttl}",
                )
            else:
                return CorrectionAction(
                    key=key,
                    action="KEEP",
                    target_value=drift.prod_value,
                    reason=f"生产环境缓存TTL({prod_ttl}) >= 开发环境({dev_ttl})，合理",
                )

        # Keys only in one environment
        if drift.dev_value is None:
            return CorrectionAction(
                key=key,
                action="HUMAN_REVIEW",
                target_value=drift.prod_value,
                reason=drift.reason,
            )
        if drift.prod_value is None:
            return CorrectionAction(
                key=key,
                action="HUMAN_REVIEW",
                target_value=drift.dev_value,
                reason=drift.reason,
            )

        # Default: human review
        return CorrectionAction(
            key=key,
            action="HUMAN_REVIEW",
            target_value=drift.dev_value,
            reason=drift.reason,
        )

    def generate_conclusion(
        self,
        drifts: List[DriftItem],
        corrections: List[CorrectionAction],
    ) -> str:
        """Generate a human-readable conclusion paragraph."""
        total = len(drifts)
        suspicious = sum(1 for d in drifts if d.severity == DriftSeverity.SUSPICIOUS)
        safe = sum(1 for d in drifts if d.severity == DriftSeverity.SAFE)
        review = sum(1 for d in drifts if d.severity == DriftSeverity.REVIEW)

        auto_fix = sum(1 for c in corrections if c.action == "UPDATE_PROD_FROM_DEV")
        keep = sum(1 for c in corrections if c.action == "KEEP")

        lines = [
            f"## 漂移检测结论",
            f"",
            f"共检测到 {total} 项配置漂移：",
            f"- [安全项]（预期差异，无需处理）：{safe} 项",
            f"- [需人工确认]：{review} 项",
            f"- [漂移异常]（建议自动修复）：{suspicious} 项",
            f"",
            f"自动修复计划：{auto_fix} 项可自动生成PR同步到生产环境，{keep} 项确认保留差异。",
        ]

        auto_fix_keys = {c.key for c in corrections if c.action == "UPDATE_PROD_FROM_DEV"}
        if auto_fix_keys:
            lines.extend([
                f"",
                f"建议自动修复项：",
            ])
            for d in drifts:
                if d.key in auto_fix_keys:
                    lines.append(f"- `{d.key}`: {d.reason}")
                    if d.suggestion:
                        lines.append(f"  -> {d.suggestion}")

        return "\n".join(lines)
