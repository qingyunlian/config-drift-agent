## 配置漂移自动修复 PR

**来源**: 配置漂移检测Agent自动生成
**对比**: `dev` -> `prod`

### 变更摘要

| 类型 | 数量 |
|---|---|
| 自动同步 | 5 |
| 需人工确认 | 3 |
| 保留差异 | 5 |

### 自动变更项

| 配置项 | 当前值(dev) | 目标值(prod) | 原因 |
|---|---|---|---|
| `database.pool.maxActive` | dev值 | 50 | 性能参数差异：dev=50, prod=20，且dev的值(50.0) > prod的值(20.0)，生产环境通常应具有更大容量
-> 建议: 生产流量通常大于开发环境，database.pool.maxActive在prod为20，dev为50，此漂移不合理 -> 建议统一为50 |
| `database.pool.maxIdle` | dev值 | 10 | 性能参数差异：dev=10, prod=5，且dev的值(10.0) > prod的值(5.0)，生产环境通常应具有更大容量
-> 建议: 生产流量通常大于开发环境，database.pool.maxIdle在prod为5，dev为10，此漂移不合理 -> 建议统一为10 |
| `database.pool.minIdle` | dev值 | 2 | 性能参数差异：dev=2, prod=1，且dev的值(2.0) > prod的值(1.0)，生产环境通常应具有更大容量
-> 建议: 生产流量通常大于开发环境，database.pool.minIdle在prod为1，dev为2，此漂移不合理 -> 建议统一为2 |
| `feature.newLogin.enabled` | dev值 | True | 特性开关 [feature.newLogin.enabled] 在开发环境已启用(True)，生产环境未同步(False)，怀疑是遗漏，建议对齐 |
| `redis.maxActive` | dev值 | 50 | 性能参数差异：dev=50, prod=20，且dev的值(50.0) > prod的值(20.0)，生产环境通常应具有更大容量
-> 建议: 生产流量通常大于开发环境，redis.maxActive在prod为20，dev为50，此漂移不合理 -> 建议统一为50 |

### 需人工确认项

- **`appConfig.maxUploadSize`**: 配置项 [appConfig.maxUploadSize] 在dev中=100，在prod中不存在
- **`appConfig.sessionTimeout`**: 性能参数差异：dev=3600, prod=7200
- **`redis.timeout`**: 性能参数差异：dev=3000, prod=5000

### 回滚方案
1. 如自动同步导致问题，可使用 `git revert` 回滚此PR
2. 或手动将对应配置项恢复为原值