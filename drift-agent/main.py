#!/usr/bin/env python3
"""Configuration Drift Detection & Auto-Correction Agent.

Demo: provide two JSON config snippets, get back a full drift report.
"""
from __future__ import annotations
import argparse
import io
import json
import sys
from typing import Dict, Any, Optional

# Force UTF-8 for stdout on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from agents.collector import CollectorAgent
from agents.comparator import ComparatorAgent
from agents.reasoner import ReasonerAgent
from agents.executor import ExecutorAgent
from models.schemas import DriftReport


class DriftDetector:
    """Orchestrates the multi-agent drift detection pipeline."""

    def __init__(self) -> None:
        self.collector = CollectorAgent()
        self.comparator = ComparatorAgent()
        self.reasoner = ReasonerAgent()
        self.executor = ExecutorAgent()

    def run(
        self,
        dev_json: str,
        prod_json: str,
        dev_env: str = "dev",
        prod_env: str = "prod",
        context: Optional[Dict[str, str]] = None,
    ) -> DriftReport:
        """Full pipeline: collect -> compare -> reason -> execute plan."""

        # Step 1: Collect
        dev_config = self.collector.collect_from_json_text(dev_json, dev_env)
        prod_config = self.collector.collect_from_json_text(prod_json, prod_env)

        print(self.collector.format_source_summary(dev_config, dev_env))
        print(self.collector.format_source_summary(prod_config, prod_env))
        print()

        # Step 2: Compare
        drifts = self.comparator.compare(dev_config, prod_config, dev_env, prod_env)

        # Step 3: Reason
        corrections = self.reasoner.analyze(drifts, context)

        # Step 4: Build report
        report = DriftReport(
            env_a=dev_env,
            env_b=prod_env,
            config_a_count=len(dev_config),
            config_b_count=len(prod_config),
            drifts=drifts,
            corrections=corrections,
        )

        return report

    def print_report(self, report: DriftReport) -> None:
        """Print full report to stdout."""
        # Diff table
        print(self.executor.format_diff_table(report))
        print()

        # Conclusion
        print(self.reasoner.generate_conclusion(report.drifts, report.corrections))
        print()

        # PR description
        print("---")
        print("## 自动生成的 PR 描述")
        print()
        print(self.executor.generate_pr_description(report))
        print()

        # API update plan
        api_plan = self.executor.generate_api_update_plan(report)
        print("---")
        print("## API 更新计划")
        print()
        print(f"配置中心: {api_plan['config_center']}")
        print(f"操作数: {api_plan['total_operations']}")
        for op in api_plan["operations"]:
            print(f"  - {op['operation']} {op['key']} = {op['value']} | {op['reason']}")


def demo_preset() -> None:
    """Run with built-in demo data."""
    dev_config = json.dumps({
        "app": {
            "name": "my-service",
            "version": "2.3.0",
        },
        "database": {
            "url": "jdbc:mysql://dev-db:3306/app",
            "password": "dev_pass_123",
            "pool": {
                "maxActive": 50,
                "maxIdle": 10,
                "minIdle": 2,
            },
        },
        "redis": {
            "host": "dev-redis:6379",
            "maxActive": 50,
            "timeout": 3000,
        },
        "feature": {
            "newLogin": {
                "enabled": True,
            },
            "darkMode": {
                "enabled": True,
            },
        },
        "cache": {
            "ttl": 30,
        },
        "log": {
            "level": "DEBUG",
        },
        "appConfig": {
            "sessionTimeout": 3600,
            "maxUploadSize": 100,
        },
    }, indent=2)

    prod_config = json.dumps({
        "app": {
            "name": "my-service",
            "version": "2.3.0",
        },
        "database": {
            "url": "jdbc:mysql://prod-db:3306/app",
            "password": "prod_pass_456",
            "pool": {
                "maxActive": 20,
                "maxIdle": 5,
                "minIdle": 1,
            },
        },
        "redis": {
            "host": "prod-redis:6379",
            "maxActive": 20,
            "timeout": 5000,
        },
        "feature": {
            "newLogin": {
                "enabled": False,
            },
            "darkMode": {
                "enabled": True,
            },
        },
        "cache": {
            "ttl": 60,
        },
        "log": {
            "level": "INFO",
        },
        "appConfig": {
            "sessionTimeout": 7200,
        },
    }, indent=2)

    detector = DriftDetector()
    report = detector.run(dev_config, prod_config, context={"prod_traffic": "10x"})
    detector.print_report(report)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="配置漂移检测与自动校正 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 使用内置演示数据
  python main.py demo

  # 从文件读取配置
  python main.py --dev dev.json --prod prod.json

  # 直接传入 JSON 字符串
  python main.py --dev-json '{"key":"val1"}' --prod-json '{"key":"val2"}'
        """,
    )
    parser.add_argument("mode", nargs="?", default="demo", choices=["demo"],
                        help="运行模式（默认 demo）")
    parser.add_argument("--dev", type=str, help="开发环境配置文件路径")
    parser.add_argument("--prod", type=str, help="生产环境配置文件路径")
    parser.add_argument("--dev-json", type=str, help="开发环境配置 JSON 字符串")
    parser.add_argument("--prod-json", type=str, help="生产环境配置 JSON 字符串")
    parser.add_argument("--dev-env", type=str, default="dev", help="开发环境名称")
    parser.add_argument("--prod-env", type=str, default="prod", help="生产环境名称")

    args = parser.parse_args()

    if args.mode == "demo":
        demo_preset()
        return

    # File mode
    dev_config: Optional[str] = None
    prod_config: Optional[str] = None

    if args.dev and args.prod:
        with open(args.dev, "r") as f:
            dev_config = f.read()
        with open(args.prod, "r") as f:
            prod_config = f.read()
    elif args.dev_json and args.prod_json:
        dev_config = args.dev_json
        prod_config = args.prod_json
    else:
        parser.print_help()
        sys.exit(1)

    detector = DriftDetector()
    report = detector.run(
        dev_config, prod_config,
        dev_env=args.dev_env,
        prod_env=args.prod_env,
    )
    detector.print_report(report)


if __name__ == "__main__":
    main()
