"""Agent 1: Collector - fetches configuration from various sources."""
from __future__ import annotations
import json
from typing import Any, Dict, Optional
from pathlib import Path
from models.schemas import flatten_config


class CollectorAgent:
    """Collects configuration data from git repos, config centers, or direct input."""

    def collect_from_dict(self, data: Dict[str, Any], env: str) -> Dict[str, Any]:
        """Flatten a raw dict into dot-notation key-value pairs."""
        return flatten_config(data)

    def collect_from_json_file(self, filepath: str, env: str) -> Dict[str, Any]:
        """Load config from a JSON file and flatten it."""
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {filepath}")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return flatten_config(data)

    def collect_from_json_text(self, text: str, env: str) -> Dict[str, Any]:
        """Parse a JSON string and flatten it."""
        data = json.loads(text)
        return flatten_config(data)

    @staticmethod
    def format_source_summary(data: Dict[str, Any], env: str) -> str:
        """Return a human-readable summary of collected configs."""
        keys = list(data.keys())
        return (
            f"[{env}] 共收集 {len(keys)} 个配置项\n"
            f"  示例: {', '.join(keys[:5])}{' ...' if len(keys) > 5 else ''}"
        )
