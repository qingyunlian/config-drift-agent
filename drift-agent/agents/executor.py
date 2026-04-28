"""Agent 4: Executor - generates PR descriptions or API call plans."""
from __future__ import annotations
from typing import List, Dict
from models.schemas import DriftReport, CorrectionAction


class ExecutorAgent:
    """Generates actionable correction plans from drift analysis."""

    def generate_pr_description(
        self,
        report: DriftReport,
        show_diff_style: bool = True,
    ) -> str:
        """Generate a GitHub PR description for syncing configurations."""
        auto_fixes = [c for c in report.corrections if c.action == "UPDATE_PROD_FROM_DEV"]
        human_reviews = [c for c in report.corrections if c.action == "HUMAN_REVIEW"]
        keeps = [c for c in report.corrections if c.action == "KEEP"]

        lines = [
            f"## 配置漂移自动修复 PR",
            f"",
            f"**来源**: 配置漂移检测Agent自动生成",
            f"**对比**: `{report.env_a}` -> `{report.env_b}`",
            f"",
            f"### 变更摘要",
            f"",
            f"| 类型 | 数量 |",
            f"|---|---|",
            f"| 自动同步 | {len(auto_fixes)} |",
            f"| 需人工确认 | {len(human_reviews)} |",
            f"| 保留差异 | {len(keeps)} |",
            f"",
        ]

        if auto_fixes:
            lines.extend([
                f"### 自动变更项",
                f"",
                f"| 配置项 | 当前值({report.env_a}) | 目标值({report.env_b}) | 原因 |",
                f"|---|---|---|---|",
            ])
            for c in auto_fixes:
                lines.append(
                    f"| `{c.key}` | {report.env_a}值 | {c.target_value} | {c.reason} |"
                )

        if human_reviews:
            lines.extend([
                f"",
                f"### 需人工确认项",
                f"",
            ])
            for c in human_reviews:
                lines.append(f"- **`{c.key}`**: {c.reason}")

        lines.extend([
            f"",
            f"### 回滚方案",
            f"1. 如自动同步导致问题，可使用 `git revert` 回滚此PR",
            f"2. 或手动将对应配置项恢复为原值",
        ])

        return "\n".join(lines)

    def generate_api_update_plan(
        self,
        report: DriftReport,
        config_center: str = "apollo",
    ) -> Dict[str, object]:
        """Generate a structured api update plan for config center operations."""
        auto_fixes = [c for c in report.corrections if c.action == "UPDATE_PROD_FROM_DEV"]

        operations = []
        for fix in auto_fixes:
            ops = {
                "operation": "update",
                "key": fix.key,
                "value": fix.target_value,
                "namespace": "application",
                "reason": fix.reason,
            }
            operations.append(ops)

        return {
            "config_center": config_center,
            "total_operations": len(operations),
            "operations": operations,
            "rollback_instructions": "保留变更前快照，可通过 revert API 回滚",
        }

    def format_diff_table(self, report: DriftReport) -> str:
        """Format a drift report as a markdown diff table."""
        if not report.drifts:
            return "未检测到配置漂移，两个环境配置完全一致。"

        lines = [
            f"## 配置漂移检测报告",
            f"",
            f"- **环境对比**: `{report.env_a}` <-> `{report.env_b}`",
            f"- **{report.env_a} 配置数**: {report.config_a_count}",
            f"- **{report.env_b} 配置数**: {report.config_b_count}",
            f"- **漂移项总计**: {len(report.drifts)} 项",
            f"  - [安全差异]: {report.safe_count}",
            f"  - [需人工确认]: {report.review_count}",
            f"  - [异常漂移]: {report.suspicious_count}",
            f"",
            f"---",
            f"",
            f"### 漂移详情",
            f"",
            f"| 配置项 | {report.env_a}值 | {report.env_b}值 | 严重程度 | 分类 | 说明 |",
            f"|---|---|---|---|---|---|",
        ]

        # Sort: suspicious first, then review, then safe
        severity_order = {
            "SUSPICIOUS": 0, "REVIEW": 1, "SAFE": 2,
            "漂移异常": 0, "需人工确认": 1, "SAFE": 2,
        }

        sorted_drifts = sorted(
            report.drifts,
            key=lambda d: (
                severity_order.get(d.severity.value, 99),
                d.key,
            ),
        )

        for d in sorted_drifts:
            severity_badge = {
                "SAFE": "SAFE",
                "需人工确认": "REVIEW",
                "漂移异常": "SUSPICIOUS",
            }.get(d.severity.value, d.severity.value)

            dev_str = f"`{d.dev_value}`" if d.dev_value is not None else "--(不存在)"
            prod_str = f"`{d.prod_value}`" if d.prod_value is not None else "--(不存在)"
            cat_str = d.category.value

            reason_short = d.reason[:80] + "..." if len(d.reason) > 80 else d.reason

            lines.append(
                f"| `{d.key}` | {dev_str} | {prod_str} | {severity_badge} | {cat_str} | {reason_short} |"
            )

        lines.append("")
        return "\n".join(lines)
