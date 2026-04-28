"""Data models for configuration drift detection."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class DriftSeverity(Enum):
    SAFE = "SAFE"
    REVIEW = "需人工确认"
    SUSPICIOUS = "漂移异常"


class DriftCategory(Enum):
    """Categorize why a drift exists."""
    PASSWORD_SECRET = "密码/密钥隔离"
    CONNECTION_STRING = "连接串环境差异"
    FEATURE_FLAG = "特性开关遗漏同步"
    PERFORMANCE_TUNING = "性能参数差异"
    LOG_LEVEL = "日志级别差异"
    THRESHOLD = "阈值配置差异"
    TIMEOUT = "超时配置差异"
    CACHE_TTL = "缓存TTL差异"
    UNKNOWN = "未分类"


@dataclass
class ConfigItem:
    """A flattened key-value pair with environment tag."""
    key: str
    value: Any
    env: str

    def __hash__(self) -> int:
        return hash((self.key, self.env))


@dataclass
class DriftItem:
    """A drift found between two environments for the same key."""
    key: str
    dev_value: Any
    prod_value: Any
    severity: DriftSeverity
    category: DriftCategory = DriftCategory.UNKNOWN
    reason: str = ""
    suggestion: str = ""


@dataclass
class CorrectionAction:
    """What action to take for a drift item."""
    key: str
    action: str  # "UPDATE_PROD_FROM_DEV", "UPDATE_DEV_FROM_PROD", "KEEP", "HUMAN_REVIEW"
    target_value: Any
    reason: str


@dataclass
class DriftReport:
    """Full report of a drift detection run."""
    env_a: str
    env_b: str
    config_a_count: int
    config_b_count: int
    drifts: List[DriftItem] = field(default_factory=list)
    corrections: List[CorrectionAction] = field(default_factory=list)

    @property
    def suspicious_count(self) -> int:
        return sum(1 for d in self.drifts if d.severity == DriftSeverity.SUSPICIOUS)

    @property
    def review_count(self) -> int:
        return sum(1 for d in self.drifts if d.severity == DriftSeverity.REVIEW)

    @property
    def safe_count(self) -> int:
        return sum(1 for d in self.drifts if d.severity == DriftSeverity.SAFE)


def flatten_config(data: Dict[str, Any], parent_key: str = "") -> Dict[str, Any]:
    """Flatten nested dict into dot-notation key-value pairs."""
    items: Dict[str, Any] = {}
    for k, v in data.items():
        full_key = f"{parent_key}.{k}" if parent_key else k
        if isinstance(v, dict):
            items.update(flatten_config(v, full_key))
        else:
            items[full_key] = v
    return items
