#!/usr/bin/env python3
"""Generate DRIFT_FIX_PR.md from the demo data."""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

from agents.collector import CollectorAgent
from agents.comparator import ComparatorAgent
from agents.reasoner import ReasonerAgent
from agents.executor import ExecutorAgent

dev_config = json.dumps({
    "app": {"name": "my-service", "version": "2.3.0"},
    "database": {
        "url": "jdbc:mysql://dev-db:3306/app",
        "password": "dev_pass_123",
        "pool": {"maxActive": 50, "maxIdle": 10, "minIdle": 2},
    },
    "redis": {"host": "dev-redis:6379", "maxActive": 50, "timeout": 3000},
    "feature": {"newLogin": {"enabled": True}, "darkMode": {"enabled": True}},
    "cache": {"ttl": 30},
    "log": {"level": "DEBUG"},
    "appConfig": {"sessionTimeout": 3600, "maxUploadSize": 100},
}, indent=2)

prod_config = json.dumps({
    "app": {"name": "my-service", "version": "2.3.0"},
    "database": {
        "url": "jdbc:mysql://prod-db:3306/app",
        "password": "prod_pass_456",
        "pool": {"maxActive": 20, "maxIdle": 5, "minIdle": 1},
    },
    "redis": {"host": "prod-redis:6379", "maxActive": 20, "timeout": 5000},
    "feature": {"newLogin": {"enabled": False}, "darkMode": {"enabled": True}},
    "cache": {"ttl": 60},
    "log": {"level": "INFO"},
    "appConfig": {"sessionTimeout": 7200},
}, indent=2)

collector = CollectorAgent()
comparator = ComparatorAgent()
reasoner = ReasonerAgent()
executor = ExecutorAgent()

dev_cfg = collector.collect_from_json_text(dev_config, "dev")
prod_cfg = collector.collect_from_json_text(prod_config, "prod")
drifts = comparator.compare(dev_cfg, prod_cfg)
corrections = reasoner.analyze(drifts)

from models.schemas import DriftReport
report = DriftReport("dev", "prod", len(dev_cfg), len(prod_cfg), drifts, corrections)

pr_content = executor.generate_pr_description(report)
with open("DRIFT_FIX_PR.md", "w", encoding="utf-8") as f:
    f.write(pr_content)

print("DRIFT_FIX_PR.md generated successfully.")
print(f"Total: {len(drifts)} drifts, {len(corrections)} corrections")
