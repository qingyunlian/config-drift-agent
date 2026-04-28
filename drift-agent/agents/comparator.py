"""Agent 2: Comparator - compares configurations between environments."""
from __future__ import annotations
from typing import Dict, List, Set
from models.schemas import DriftItem, DriftSeverity, DriftCategory, ConfigItem


# Sensitive key patterns that are expected to differ between environments
SAFE_DRIFT_PATTERNS = {
    "password", "passwd", "secret", "token", "api_key", "apikey",
    "credential", "jwt_secret", "private_key",
}

# Connection strings expected to differ
CONNECTION_STRINGS = {
    "db.url", "database.url", "database.host", "db.host",
    "redis.host", "redis.url", "mq.host", "mq.url",
    "endpoint", "host", "port", "connection_string",
}

# Feature flags that might need synchronization
FEATURE_FLAG_PATTERNS = {
    "feature", "flag", "toggle", "enabled", "release",
}

# Performance / tuning parameters that should be consistent (match both snake_case and camelCase)
PERFORMANCE_KEYS = {
    "pool", "timeout", "ttl", "max_active", "max_idle",
    "min_idle", "max_wait", "thread", "batch_size",
    "maxactive", "maxidle", "minidle", "maxwait",
}


class ComparatorAgent:
    """Compares two config dicts and produces drift items."""

    def compare(
        self,
        dev_config: Dict[str, Any],
        prod_config: Dict[str, Any],
        dev_env_name: str = "dev",
        prod_env_name: str = "prod",
    ) -> List[DriftItem]:
        """Compare two flattened configs item by item."""
        all_keys: Set[str] = set(dev_config.keys()) | set(prod_config.keys())
        drifts: List[DriftItem] = []

        # Keys only in one env
        only_in_dev = set(dev_config.keys()) - set(prod_config.keys())
        only_in_prod = set(prod_config.keys()) - set(dev_config.keys())

        for key in sorted(only_in_dev):
            drifts.append(self._classify_drift(
                key, dev_config[key], None, dev_env_name, prod_env_name
            ))

        for key in sorted(only_in_prod):
            drifts.append(self._classify_drift(
                key, None, prod_config[key], dev_env_name, prod_env_name
            ))

        # Keys in both but with different values
        for key in sorted(all_keys - only_in_dev - only_in_prod):
            dv = dev_config[key]
            pv = prod_config[key]
            if dv != pv:
                drifts.append(self._classify_drift(
                    key, dv, pv, dev_env_name, prod_env_name
                ))

        return drifts

    def _classify_drift(
        self,
        key: str,
        dev_value: object,
        prod_value: object,
        dev_env: str,
        prod_env: str,
    ) -> DriftItem:
        """Classify a single drift item's severity and category."""
        key_lower = key.lower()
        severity = DriftSeverity.SUSPICIOUS
        category = DriftCategory.UNKNOWN
        reason = ""
        suggestion = ""

        # 1. Check for password / secret (always safe drift)
        if any(p in key_lower for p in SAFE_DRIFT_PATTERNS):
            severity = DriftSeverity.SAFE
            category = DriftCategory.PASSWORD_SECRET
            reason = f"检测到密钥/凭证类配置，不同环境的该值应为独立密钥，属于预期隔离"
            suggestion = "无需同步，请确保证书管理流程独立管理各环境密钥"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 2. Check for connection strings
        if any(key_lower.startswith(p) or key_lower.endswith(p) for p in CONNECTION_STRINGS):
            severity = DriftSeverity.SAFE
            category = DriftCategory.CONNECTION_STRING
            dv_str = str(dev_value) if dev_value is not None else "无"
            pv_str = str(prod_value) if prod_value is not None else "无"
            reason = f"连接地址/端口类配置：{dev_env}={dv_str}, {prod_env}={pv_str}，不同环境指向不同服务属于预期行为"
            suggestion = "无需同步，各环境连接地址天然不同"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 3. Check for feature flags
        is_feature = any(p in key_lower for p in FEATURE_FLAG_PATTERNS)
        if is_feature:
            dev_status = "启用" if dev_value is True or dev_value == "true" else "关闭"
            prod_status = "启用" if prod_value is True or prod_value == "true" else "关闭"
            if dev_value is None:
                severity = DriftSeverity.REVIEW
                category = DriftCategory.FEATURE_FLAG
                reason = f"特性开关 [{key}] 在{dev_env}中不存在，在{prod_env}中={prod_value}，可能是{dev_env}遗漏添加"
                suggestion = f"请确认该特性是否应在{dev_env}中同步启用"
            elif prod_value is None:
                severity = DriftSeverity.REVIEW
                category = DriftCategory.FEATURE_FLAG
                reason = f"特性开关 [{key}] 在{dev_env}中={dev_value}，在{prod_env}中不存在，可能是{prod_env}遗漏同步"
                suggestion = f"请确认是否需要将此项同步至{prod_env}"
            elif dev_status != prod_status:
                severity = DriftSeverity.SUSPICIOUS
                category = DriftCategory.FEATURE_FLAG
                reason = f"特性开关 [{key}] 在{dev_env}={dev_status}({dev_value}), {prod_env}={prod_status}({prod_value})，状态不一致"
                suggestion = f"建议对齐：若仅为{dev_env}测试，保留差异；若应全量发布，生成PR将{prod_env}同步为{dev_value}"
                if dev_value is True or dev_value == "true":
                    suggestion += f"，或将{prod_env}更新为{dev_value}"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 4. Log level
        if "log" in key_lower and ("level" in key_lower or "debug" in key_lower):
            severity = DriftSeverity.SAFE
            category = DriftCategory.LOG_LEVEL
            reason = f"日志级别差异：{dev_env}={dev_value}, {prod_env}={prod_value}，开发环境通常使用更详细的日志级别"
            suggestion = f"属于预期差异，{prod_env}可保持{prod_value}以减少日志量"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 5. Cache TTL
        if "cache" in key_lower and "ttl" in key_lower:
            severity = DriftSeverity.SUSPICIOUS
            category = DriftCategory.CACHE_TTL
            reason = f"缓存TTL差异：{dev_env}={dev_value}, {prod_env}={prod_value}"
            suggestion = f"缓存TTL不一致可能导致行为差异，建议统一。一般{prod_env}的TTL应 >= {dev_env}的TTL（生产环境缓存更久）"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 6. Performance tuning
        if any(p in key_lower for p in PERFORMANCE_KEYS):
            severity = DriftSeverity.REVIEW
            category = DriftCategory.PERFORMANCE_TUNING
            reason = f"性能参数差异：{dev_env}={dev_value}, {prod_env}={prod_value}"
            try:
                dv_num = float(dev_value) if dev_value is not None else 0
                pv_num = float(prod_value) if prod_value is not None else 0
            except (ValueError, TypeError):
                dv_num = pv_num = 0

            if dv_num > 0 and pv_num > 0:
                ratio = dv_num / pv_num if pv_num > 0 else 0
                if "max" in key_lower or "pool" in key_lower:
                    if ratio > 1.5:
                        suggestion = (
                            f"注意：{dev_env}的值是{prod_env}的{ratio:.1f}倍。若为连接池/最大连接数，"
                            f"{prod_env}通常应 >= {dev_env}（生产流量更大），建议将{prod_env}更新为{dv_num:.0f}"
                        )
                    elif ratio < 0.5:
                        suggestion = (
                            f"注意：{prod_env}的值是{dev_env}的{1/ratio:.1f}倍，这是合理的（生产环境需要更多资源）"
                        )
                    else:
                        suggestion = "差异在合理范围内，建议结合生产流量评估"
                elif "timeout" in key_lower:
                    if pv_num > dv_num:
                        suggestion = f"{prod_env}超时时间更长，通常合理（生产环境网络状况更复杂）"
                    else:
                        suggestion = f"建议{prod_env}超时时间 >= {dev_env}"
            else:
                suggestion = "建议根据实际环境需求独立调优"

            # If dev is lower than prod for max/pool settings, flag as suspicious
            if any(kw in key_lower for kw in ["max", "pool", "size", "thread"]) and dv_num > pv_num:
                severity = DriftSeverity.SUSPICIOUS
                reason += f"，且{dev_env}的值({dv_num}) > {prod_env}的值({pv_num})，生产环境通常应具有更大容量"
                suggestion = (
                    f"生产流量通常大于开发环境，{key}在{prod_env}为{pv_num:.0f}，{dev_env}为{dv_num:.0f}，"
                    f"此漂移不合理 -> 建议统一为{dv_num:.0f}"
                )

            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 7. Timeout
        if "timeout" in key_lower or "retry" in key_lower:
            severity = DriftSeverity.REVIEW
            category = DriftCategory.TIMEOUT
            reason = f"超时/重试配置差异：{dev_env}={dev_value}, {prod_env}={prod_value}"
            try:
                dv_num = float(dev_value) if dev_value is not None else 0
                pv_num = float(prod_value) if prod_value is not None else 0
            except (ValueError, TypeError):
                dv_num = pv_num = 0
            if pv_num >= dv_num:
                suggestion = f"{prod_env}超时时间 >= {dev_env}，通常是合理的设计"
            else:
                suggestion = f"建议{prod_env}的超时时间不应少于{dev_env}"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 8. Threshold values
        if any(p in key_lower for p in ["threshold", "limit", "rate", "ratio", "quota"]):
            severity = DriftSeverity.REVIEW
            category = DriftCategory.THRESHOLD
            reason = f"阈值配置差异：{dev_env}={dev_value}, {prod_env}={prod_value}"
            suggestion = "需要人工评估各环境的阈值需求是否不同"
            return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)

        # 9. Default / unclassified
        if dev_value is None:
            severity = DriftSeverity.REVIEW
            reason = f"配置项 [{key}] 在{dev_env}中不存在，在{prod_env}中={prod_value}"
            suggestion = f"请确认是否需要在{dev_env}中添加此项"
        elif prod_value is None:
            severity = DriftSeverity.REVIEW
            reason = f"配置项 [{key}] 在{dev_env}中={dev_value}，在{prod_env}中不存在"
            suggestion = f"请确认是否需要将此项添加至{prod_env}"
        else:
            severity = DriftSeverity.REVIEW
            reason = f"配置项 [{key}] 值不一致：{dev_env}={dev_value}, {prod_env}={prod_value}"
            suggestion = "请人工评估是否需要对齐"

        return DriftItem(key, dev_value, prod_value, severity, category, reason, suggestion)
