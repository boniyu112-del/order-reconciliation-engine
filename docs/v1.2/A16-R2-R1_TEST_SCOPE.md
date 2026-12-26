# V1.2.0 — A16-R2-R1 测试体系扩展范围设计修订报告

| 项目 | 内容 |
|---|---|
| 项目名称 | Order Reconciliation Engine |
| 任务编号 | A16-R2-R1 |
| 修订日期 | 2026-12-25 |
| 所属阶段 | SDD 第十阶段 |
| 原始版本 | A16-R2 |
| 当前版本 | A16-R2-R1 |
| 任务性质 | DESIGN_ONLY |
| 设计状态 | 修订完成，等待人工审核 |
| 审批状态 | PENDING |
| 代码实施 | 未授权、未实施 |
| TDD RED/GREEN | 未执行 |

**本轮三项技术评审要求已纳入修订设计。**

其中，T05 已通过仅收集、不运行测试方法的方式，实际确认六个原始测试方法均可被发现。并发事务和 Sequence 安全要求仍属于设计验收标准，尚未进行数据库实验。

原始 A16-R2 报告完整保留。本报告作为独立修订版提交，未创建或覆盖项目文件。

---

# 一、执行前核验

## 1.1 项目及 Git 基线

| 检查项 | 实际结果 | 状态 |
|---|---|---|
| 项目 | Order Reconciliation Engine | 符合 |
| 工作目录 | `Codex_Lab/order-reconciliation-engine-restore-test` | 符合 |
| 当前分支 | `feature/v1.2.0-database-migrations` | 符合 |
| HEAD | `c97c0ee0e904ee964b688fbe7f134bc2cc9b59e7` | 符合 |
| v1.1.0 基线 | `c97c0ee0e904ee964b688fbe7f134bc2cc9b59e7` | 符合 |
| Python | 3.13.14 | 已核验 |
| 测试框架 | unittest | 已核验 |
| 正式 `AGENTS.md` | Order Reconciliation Engine 项目规则 | 符合 |

## 1.2 设计依据

本次修订沿用以下设计依据，并通过文件 SHA-256 对照确认相关架构文档未发生变化。

| 依据 | 当前状态 |
|---|---|
| `AGENTS.md` | 正式生效 |
| `docs/v1.2/APPROVALS.md` | 保持原有登记 |
| A19 | APPROVED |
| A21 | APPROVED / DESIGN_COMPLETED |
| A22 | APPROVED / DESIGN_COMPLETED |
| A23 | APPROVED / DESIGN_COMPLETED |
| A16-R2 | PENDING |
| A16-R2-R1 | 本轮修订稿，等待审批 |

---

# 二、修订内容总览

| 修订事项 | 原始设计 | R1 修订要求 |
|---|---|---|
| PostgreSQL 事务隔离级别 | 强调获取锁后重新检查 | 明确固定为 `READ COMMITTED` |
| 锁等待后的状态 | 要求重新核验结构 | 明确禁止复用旧查询结果、事务快照及 Inspector 缓存 |
| 双进程并发 | 验证互斥执行 | 增加第二进程实际观察第一进程提交结果的验收 |
| Sequence 回滚语义 | 关注 Sequence 一致性 | 独立区分普通事务回滚与 Sequence 状态 |
| Sequence 安全检查 | 禁止自动重置 | 明确禁止 `nextval`、`setval` 和试插入 |
| T05 测试发现 | 存在目录递归发现风险 | 明确启动目录、收集参数及六个原始方法 |
| 测试结果判定 | 区分设计与执行 | 增加 discovery、RED、GREEN 三者独立判定 |

原始报告中其余未涉及的设计内容继续有效，包括三个测试文件的增量扩展方案、33 个候选测试方向、既有测试编号映射、Mock 边界、依赖要求及审批边界。

本轮未增加正式测试编号。

---

# 三、修订一：A23 并发事务隔离级别

## 3.1 正式设计决策

推荐将以下要求纳入 A16-R2 的强制验收条件。

| 参数 | 设计要求 |
|---|---|
| 数据库 | PostgreSQL 17 |
| 事务隔离级别 | `READ COMMITTED` |
| 物理数据库连接 | 每个迁移进程一条 |
| 外层事务 | 每个迁移进程一个 |
| Advisory Lock | PostgreSQL 事务级锁 |
| Alembic Connection | 复用外部 Connection |
| autocommit | 禁止 |
| 中途 commit | 禁止 |
| 锁前结构判断复用 | 禁止 |
| 锁前 Inspector 缓存复用 | 禁止 |
| 获取锁后重新查询 | 强制 |
| 获取锁失败后继续迁移 | 禁止 |

## 3.2 选择 READ COMMITTED 的原因

PostgreSQL 的 `READ COMMITTED` 隔离级别允许同一事务内后续独立查询观察到查询开始前已经提交的事务结果。

该行为符合本项目的并发迁移要求。

例如，第二个迁移进程在第一个进程提交之前已经启动事务，并等待事务级 Advisory Lock。

第一个进程提交并释放锁后，第二个进程需要通过新的查询获取最新数据库结构及版本记录。

如果使用持有固定事务快照的隔离策略，第二个进程可能继续依据旧状态进行判断。

| 隔离级别 | A23 推荐情况 | 原因 |
|---|---|---|
| READ COMMITTED | 推荐 | 后续独立查询可以观察最新已提交结果 |
| REPEATABLE READ | 当前方案不采用 | 存在继续使用旧事务快照的风险 |
| SERIALIZABLE | 当前方案不采用 | 需要额外处理序列化失败及重试策略 |

R1 明确将 `READ COMMITTED` 作为当前迁移协调方案的设计前提。

## 3.3 锁获取后的重新查询规则

获取锁后必须重新查询以下信息。

1. 当前数据库身份。
2. 当前 Schema。
3. `public.alembic_version` 是否存在。
4. 当前 revision 集合。
5. `public.reconciliation_runs` 是否存在。
6. 表 OID。
7. 字段类型及顺序。
8. NULL、默认值及 Identity。
9. 主键、索引与约束。
10. Sequence 关联及必要安全元数据。
11. 目标结构是否符合批准的 revision。
12. 是否需要执行实际迁移。

特别规定：

- 锁获取操作和后续结构核验必须使用独立的数据库语句。
- 不允许把获取锁和结构判断合并到同一个依赖旧快照的查询中。
- 不允许使用锁等待前生成的结构判断结果。
- 不允许使用锁等待前缓存的 revision。
- 不允许复用锁等待前的 SQLAlchemy Inspector 缓存。
- 推荐在成功获取锁后创建新的 Inspector。
- 如果复用已有 Inspector，必须清理缓存并证明后续检查实际重新访问数据库。

`READ COMMITTED` 本身无法消除应用层缓存，因此数据库隔离级别和应用层缓存必须分别验收。

---

## 3.4 修订后的并发状态机

```text
START
  │
  ▼
VERIFY_TARGET
  │
  ▼
OPEN_SINGLE_CONNECTION
  │
  ▼
BEGIN READ COMMITTED
  │
  ▼
ACQUIRE_TRANSACTION_ADVISORY_LOCK
  │
  ├── Timeout / Error
  │       │
  │       ▼
  │   ROLLBACK
  │       │
  │       ▼
  │   CLOSE_CONNECTION
  │       │
  │       ▼
  │   BLOCK_API
  │
  ▼
LOCK_ACQUIRED
  │
  ▼
DISCARD_STALE_METADATA
  │
  ▼
READ_CURRENT_REVISION
  │
  ▼
READ_CURRENT_SCHEMA
  │
  ▼
VALIDATE_CURRENT_STATE
  │
  ├── Already migrated ──► NOOP
  │
  ├── Schema mismatch ──► ROLLBACK
  │
  ├── Identity mismatch ► ROLLBACK
  │
  └── Migration allowed
              │
              ▼
       EXECUTE_MIGRATION
              │
              ▼
       VERIFY_FINAL_STATE
              │
              ▼
            COMMIT
              │
              ▼
       RELEASE_LOCK
              │
              ▼
       CLOSE_CONNECTION
```

NOOP 路径同样必须结束外层事务并释放锁。

事务提交结果无法确认时，进入提交结果未知状态，禁止自动启动 API。

---

# 四、双进程并发验收设计修订

## 4.1 测试归属

| 属性 | 内容 |
|---|---|
| 建议测试文件 | `tests/migration/test_safety.py` |
| 设计依据 | A23 |
| 测试分类 | 并发、安全、边界、故障 |
| Mock | 可验证调用顺序及错误处理 |
| PostgreSQL | 必须 |
| 独立迁移进程 | 必须两个 |
| 当前执行状态 | 未执行 |
| 正式测试编号 | 不新增，等待范围审核 |

## 4.2 并发执行时序

```text
时间       Process A                    Process B
────────────────────────────────────────────────────────
t1         建立连接 A
t2         BEGIN READ COMMITTED
t3         获得 Advisory Lock

t4                                      建立连接 B
t5                                      BEGIN READ COMMITTED
t6                                      请求同一 Advisory Lock
t7                                      等待锁

t8         执行初始迁移
t9         创建业务表
t10        登记初始 revision
t11        验证目标结构
t12        COMMIT
t13        事务锁释放

t14                                     获得 Advisory Lock
t15                                     丢弃旧元数据缓存
t16                                     独立查询当前 revision
t17                                     独立查询当前表结构
t18                                     确认 A 的提交结果
t19                                     判定为 NOOP
t20                                     正常结束事务
t21                                     释放锁、关闭连接
```

## 4.3 必须具备的验收证据

| 验收项 | 预期结果 |
|---|---|
| 两个进程真实独立 | 独立进程及独立数据库连接 |
| 两个事务隔离级别 | 均为 READ COMMITTED |
| 锁键 | 完全相同 |
| 锁竞争 | B 确实在 A 持锁期间请求锁 |
| 并发排他性 | A 持锁期间 B 不执行迁移 |
| A 提交 | 明确成功 |
| B 获取锁 | 发生在 A 提交并释放锁之后 |
| B 重新查询 | 存在锁后实际数据库查询证据 |
| B 读取版本 | `0001_reconciliation_runs` |
| B 读取结构 | 与 A 已提交结构一致 |
| B 决策 | NOOP |
| 重复建表 | 0 次 |
| 重复 stamp | 0 次 |
| 重复执行初始迁移 | 0 次 |
| 最终业务表 OID | 与 A 创建的表一致 |
| 最终 revision | 唯一且正确 |

建议通过进程间同步事件及数据库会话观察确认实际锁竞争，避免仅依赖固定时间的 `sleep` 判断执行顺序。

## 4.4 新增候选异常场景

以下均为未分配正式编号的候选场景。

| 场景 | 输入条件 | 预期结果 |
|---|---|---|
| 等待期间 A 成功提交 | A 完成迁移 | B 读取新状态并 NOOP |
| 等待期间 A 回滚 | A 迁移失败 | B 重新核验后依据真实状态决策 |
| B 等待超时 | A 长时间持锁 | B 安全退出 |
| B 使用旧 Inspector | 存在锁前缓存 | 必须清理或重新构造 |
| B 读取旧 revision | 注入过期缓存 | 拒绝依据过期信息迁移 |
| A 提交结果未知 | 提交期间连接断开 | 禁止直接认定成功 |
| A 提交后结构漂移 | 非协作 DDL 改变结构 | B 拒绝继续 |
| 隔离级别错误 | 使用 REPEATABLE READ | 迁移前安全终止 |
| 锁后查询失败 | 元数据读取异常 | 回滚并退出 |

## 4.5 并发测试通过标准

并发测试通过必须同时证明：

- 锁互斥成立。
- 第二进程实际等待过锁。
- 第二进程读取了第一进程的已提交结果。
- 第二进程没有重复执行迁移。
- 最终结构与版本一致。
- 不存在未释放事务和连接。
- 不存在绕过锁的执行路径。

仅证明两个进程最终退出码均为 0，不能满足以上验收条件。

---

# 五、修订二：A21/A23 Sequence 安全

## 5.1 PostgreSQL Sequence 事务语义

**PostgreSQL 已有 Sequence 的 `nextval` 和 `setval` 所引起的状态变化，不会随着普通事务 ROLLBACK 自动恢复。**

本项目必须独立验证以下结果。

| 检查对象 | 普通事务回滚后的预期 |
|---|---|
| 事务内未提交的业务表写入 | 回滚 |
| 支持事务的普通 DDL | 回滚 |
| 事务内版本记录写入 | 回滚 |
| 事务级 Advisory Lock | 事务结束时释放 |
| 已有 Sequence 的 `nextval` | 不保证恢复 |
| 已有 Sequence 的 `setval` | 不随普通回滚撤销 |

应同时注意，事务中新建的 Sequence 对象随创建事务回滚而消失，与已有 Sequence 的值变化属于不同情况。

因此，A21 和 A23 的失败恢复验收必须拆分为独立检查。

```text
Transaction rollback verification
Sequence state verification
```

不得通过其中一项推导另一项通过。

---

## 5.2 Sequence 安全不变量

以下行为在旧数据库安全核验和接管过程中明确禁止。

| 行为 | 允许情况 |
|---|---|
| 使用 `nextval()` 探测下一 ID | 禁止 |
| 使用 `setval()` 自动修复 | 禁止 |
| 向业务表试插入后回滚 | 禁止 |
| 利用 Identity 自动生成测试 ID | 禁止 |
| 自动执行 Sequence RESTART | 禁止 |
| 自动修改 increment | 禁止 |
| 自动修改 cache | 禁止 |
| 自动修改 Sequence 所有权 | 禁止 |
| 自动删除和重建 Sequence | 禁止 |
| 读取获准的安全元数据 | 需独立数据库授权 |
| 核验历史最大 ID | 需独立数据访问授权 |

即使设置了事务回滚保护，也不能通过试插入判断 Sequence 安全性。

---

## 5.3 Sequence 独立核验项目

| 核验属性 | 核验目的 |
|---|---|
| Sequence 名称 | 确认目标对象 |
| Sequence OID | 防止对象被重建或替换 |
| 所属 Schema | 防止错误对象匹配 |
| Identity 关联字段 | 确认关联 `reconciliation_runs.id` |
| Identity 模式 | 确认 `ALWAYS` |
| 所有权及内部依赖 | 确认正确的 Identity 依赖 |
| 数据类型 | 确认 BIGINT |
| `start_value` | 起始值 |
| `increment_by` | 正确的递增策略 |
| `min_value` | 最小边界 |
| `max_value` | 最大边界 |
| `cycle` | 防止循环重用 ID |
| `cache_size` | 评估缓存对推断的影响 |
| `last_value` | 当前持久化序列状态 |
| `is_called` | 判断下一候选值计算规则 |
| 历史最大 ID | 判断潜在冲突 |
| 有效权限 | 确认核验及运行所需权限 |
| 并发写入状态 | 判断核验结果是否稳定 |

其中 `is_called` 的直接核验及历史最大 ID 的核验应分别明确授权范围，不允许因为获得系统目录读取授权就自动扩大到业务表。

---

## 5.4 Sequence 候选值判断规则

在以下条件全部成立时：

- 正向递增。
- `increment_by = 1`。
- `cache_size = 1`。
- `cycle = false`。
- 无并发 Sequence 消费。
- Sequence 状态已经获准并可靠读取。

可进行纯计算推断。

```text
is_called = false

candidate_next_id = last_value
```

```text
is_called = true

candidate_next_id = last_value + increment_by
```

以上仅用于分析和测试预期计算，不实际调用 Sequence。

### 候选安全判断

| 判断条件 | 预期判定 |
|---|---|
| 下一候选值大于历史最大 ID，且仍在有效范围内 | 满足该项安全条件 |
| 下一候选值等于历史最大 ID | 冲突，阻止接管 |
| 下一候选值小于历史最大 ID | 存在冲突风险，阻止接管 |
| 下一候选值超过 `max_value` | Sequence 耗尽，阻止接管 |
| `is_called` 未知 | UNKNOWN |
| 历史最大 ID 未核验 | DEFERRED |
| Sequence 关联错误 | FAIL |
| 存在并发消费 | 无法稳定判断，阻止接管 |
| 存在非预期缓存或循环策略 | 需要额外设计评审 |

当历史业务表为空时，必须依据已获准且可靠的空表证据单独判断。不得把缺失最大 ID 的查询结果直接解释为已确认空表。

---

## 5.5 与 A20-R1 历史结果的对应关系

依据此前 A20-R1 核验结果，本节未重新连接数据库。

| 项目 | 历史核验结果 | 当前判定 |
|---|---|---|
| PostgreSQL | 17.12 | 已知 |
| Identity | ALWAYS | 已知 |
| Sequence | `reconciliation_runs_id_seq` | 已知 |
| Sequence OID | 16396 | 已知 |
| 表 OID | 16397 | 已知 |
| increment | 1 | 已知 |
| cache | 1 | 已知 |
| cycle | false | 已知 |
| last_value | 11，历史观测值 | 已知历史结果 |
| is_called | 未核验 | UNKNOWN |
| 历史最大 ID | 未核验 | DEFERRED |
| 实际下一 ID | 尚不能确认 | UNKNOWN |
| Sequence 冲突风险 | 尚不能排除 | UNKNOWN |

即使此前观察到 `last_value = 11`，仍无法直接确定下一 ID 为 12。

| 假设条件 | 理论候选值 |
|---|---:|
| `last_value = 11` 且 `is_called = false` | 11 |
| `last_value = 11` 且 `is_called = true` | 12 |

以上属于条件分析，不能作为真实数据库已经完成核验的凭证。

---

# 六、Sequence 测试扩展修订

## 6.1 `test_legacy_schema.py` 候选场景

以下场景均使用合成输入描述，不涉及实际数据库访问。

| 候选场景 | 分类 | 输入条件 | 预期结果 | Mock | 隔离 PG |
|---|---|---|---|---|---|
| 正常递增 | 正常 | last=11、called=true、maxID=11 | 候选值12 | 可以 | 需补充 |
| 未调用状态 | 边界 | last=11、called=false、maxID=10 | 候选值11 | 可以 | 需补充 |
| 下一值冲突 | 安全 | last=11、called=false、maxID=11 | 拒绝接管 | 可以 | 需补充 |
| Sequence 落后 | 安全 | last=5、called=true、maxID=11 | 阻止接管 | 可以 | 需补充 |
| Sequence 耗尽 | 边界 | last=最大值、called=true | 阻止接管 | 可以 | 需补充 |
| is_called 缺失 | 故障 | 状态不可用 | UNKNOWN | 可以 | 需补充 |
| 历史最大 ID 缺失 | 安全 | 无核验授权 | DEFERRED | 可以 | 否 |
| 非预期缓存 | 边界 | cache 大于1 | 转入额外审核 | 可以 | 需补充 |
| 循环序列 | 安全 | cycle=true | 拒绝按当前规则接管 | 可以 | 需补充 |
| Sequence 关联异常 | 安全 | 关联其他字段 | 拒绝接管 | 可以 | 必须 |
| Sequence 并发变化 | 并发 | 核验期间发生消费 | 禁止依据旧状态接管 | 部分 | 必须 |

所有异常路径均禁止自动调整 Sequence。

## 6.2 `test_safety.py` 候选场景

| 候选场景 | 预期安全行为 | 验收方式 |
|---|---|---|
| 结构校验调用 nextval | 测试失败 | Mock 调用审计 |
| 结构校验调用 setval | 测试失败 | Mock 调用审计 |
| 通过试插入验证 Identity | 测试失败 | 写操作审计 |
| 使用 SELECT 包装 Sequence 修改函数 | 测试失败 | 调用及语句语义审计 |
| 使用 WITH 包装修改操作 | 测试失败 | 调用及语句语义审计 |
| 普通事务回滚成功 | 独立记录事务结果 | 隔离 PostgreSQL |
| 回滚后 Sequence 未独立核验 | 保持 UNKNOWN | Mock |
| 旧库接管前后 Sequence 状态不一致 | 阻止宣告成功 | 隔离 PostgreSQL |
| Sequence 权限不足 | 安全退出 | Mock 与隔离 PostgreSQL |
| 未获准读取历史最大 ID | DEFERRED | Mock |

现有 `test_safety.py` 通过 SQL 字符串是否以 `SELECT` 或 `WITH` 开头进行初步判断。

此检查无法充分证明语句无副作用。R1 要求后续增量设计增加受控元数据查询范围、调用参数审计及独立状态核验。

## 6.3 回滚与 Sequence 验收矩阵

| 事务回滚 | Sequence 状态 | 总体判定 |
|---|---|---|
| PASS | PASS | 两项满足，继续其他门禁 |
| PASS | FAIL | FAIL |
| PASS | UNKNOWN | BLOCKED |
| PASS | DEFERRED | BLOCKED |
| FAIL | PASS | FAIL |
| FAIL | UNKNOWN | FAIL |
| UNKNOWN | PASS | BLOCKED |
| UNKNOWN | UNKNOWN | BLOCKED |

不得将 Sequence 状态未知自动转换为 PASS。

针对已有 Sequence 的回滚行为，当前设计禁止主动消费序列进行验证。未来隔离环境的测试仍须遵守本轮禁止 `nextval`、`setval` 和试插入的要求，优先采用合成状态、故障注入和获准的只读前后对照。

---

# 七、修订三：T05 unittest 测试发现

## 7.1 当前真实目录结构

已核验：

```text
tests/
└── migration/
    ├── test_bootstrap.py
    ├── test_legacy_schema.py
    └── test_safety.py
```

当前 `tests/migration/` 中未发现 `__init__.py`。

在 Python 3.13 环境中，依赖上级目录递归发现非包子目录存在漏收集风险。

本次采用直接指定迁移测试目录的方式进行发现核验，无需创建 `__init__.py`。

## 7.2 T05 正式推荐发现参数

| 参数 | 明确要求 |
|---|---|
| 工作目录 | 项目 Git 根目录 |
| Python | `.\.venv\Scripts\python.exe` |
| Python 版本 | 3.13.14 |
| 测试框架 | unittest |
| 启动目录 start_dir | `tests/migration` |
| 文件匹配 pattern | `test_*.py` |
| top_level_dir | 不显式指定，使用发现起始目录 |
| 测试类 | `unittest.TestCase` 子类 |
| 测试方法前缀 | `test` |
| 当前预期方法数量 | 6 |
| 测试发现错误 | 0 |

## 7.3 本轮实际执行的发现方式

本轮仅使用 `unittest.TestLoader.discover()` 构建测试集合和读取测试 ID。

等价的收集逻辑如下。

```python
import unittest

loader = unittest.TestLoader()

suite = loader.discover(
    start_dir="tests/migration",
    pattern="test_*.py",
)

print(loader.errors)
print(suite.countTestCases())
```

未调用以下执行入口：

- `unittest.main()`
- `TextTestRunner.run()`
- `TestSuite.run()`
- 任意原始测试方法

本次发现过程使用项目解释器的 `-I -B` 参数，禁止生成 Python 字节码缓存。

`-I` 仅用于此次独立收集核验。未来正式执行测试时，还需确认项目根目录的 `src` 模块导入路径，避免隔离模式导致导入失败。

## 7.4 实际发现结果

| 检查项 | 实际结果 |
|---|---:|
| 测试模块 | 3 |
| 测试类 | 3 |
| 测试方法 | 6 |
| Loader errors | 0 |
| 测试方法执行 | 0 |
| RED 执行 | 0 |
| GREEN 执行 | 0 |

### 六个原始方法逐项确认

| 文件 | 测试类 | 测试方法 | 发现结果 |
|---|---|---|---|
| test_bootstrap.py | MigrationBootstrapTests | `test_alembic_configuration_exists` | 已发现 |
| test_bootstrap.py | MigrationBootstrapTests | `test_initial_migration_exists` | 已发现 |
| test_bootstrap.py | MigrationBootstrapTests | `test_migration_environment_exists` | 已发现 |
| test_legacy_schema.py | LegacySchemaTests | `test_incompatible_schema_is_rejected` | 已发现 |
| test_legacy_schema.py | LegacySchemaTests | `test_valid_legacy_schema_is_accepted` | 已发现 |
| test_safety.py | MigrationSafetyTests | `test_incompatible_schema_never_writes` | 已发现 |

辅助方法 `get_validator()` 未被当作独立测试收集，符合预期。

**T05 收集核验结果为 6/6，发现错误为 0。**

## 7.5 未来正式执行入口

以下命令仅作为未来取得 RED 执行授权后的候选入口，本轮未运行。

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests/migration -p "test_*.py" -v
```

应从项目根目录启动，保留项目模块的正常导入能力。

本轮没有修改任何原有测试入口，也没有创建 `__init__.py`。

---

# 八、T05 测试发现验收标准

## 8.1 当前基线

| 验收要求 | 实际结果 | 状态 |
|---|---|---|
| 正确使用项目解释器 | Python 3.13.14 | 已确认 |
| 正确指定 start_dir | tests/migration | 已确认 |
| 正确指定 pattern | test_*.py | 已确认 |
| 收集三个测试文件 | 3 | 已确认 |
| 收集三个测试类 | 3 | 已确认 |
| 收集六个原始方法 | 6 | 已确认 |
| 无导入发现错误 | 0 | 已确认 |
| 无新增文件 | 0 | 已确认 |
| 无测试方法运行 | 0 | 已确认 |

## 8.2 后续增量扩展规则

未来新增获批测试后，不能始终将测试总数量固定为六个。

建议采用以下验收逻辑：

```text
Original test IDs ⊆ Discovered test IDs

Discovered test IDs
    =
Original test IDs
    ∪
Approved incremental test IDs
```

同时要求：

- 六个原始测试 ID 始终存在。
- 不得通过删除旧测试替换新测试。
- 不得通过减少测试数量掩盖失败。
- 不得存在重复测试 ID。
- 不得存在 discovery 导入错误。
- 不得将收集到零个测试解释为成功。
- 后续新增方法必须有对应的已批准范围。

## 8.3 三种状态分别记录

| 状态 | 当前结果 |
|---|---|
| Discovery | 已确认六个方法可收集 |
| RED | NOT_EXECUTED |
| GREEN | NOT_EXECUTED |

测试发现成功不能证明断言通过、迁移实现存在或数据库迁移功能正确。

---

# 九、三个测试文件的修订后职责

## 9.1 test_bootstrap.py

原始八个候选方向继续保留。

| 候选方向 | R1 补充 |
|---|---|
| 新库初始化 | 必须受正确事务及锁保护 |
| 初始 revision 唯一性 | 保持原要求 |
| revision 链完整性 | 保持原要求 |
| alembic_version 登记 | 提交后须能被新查询观察 |
| 重复初始化 NOOP | 必须根据最新状态判断 |
| 阻止未来 revision 跳跃 | 保持原要求 |
| revision SHA-256 不一致 | 写操作前终止 |
| 初始化失败回滚 | 独立核验事务结果及相关 Sequence 对象状态 |

## 9.2 test_legacy_schema.py

保留原始十二个候选方向，重点补充：

- `is_called` 分支。
- `last_value` 与历史最大 ID 比较。
- Sequence 耗尽边界。
- 非预期缓存策略。
- Sequence 关联异常。
- 并发消费风险。
- Sequence 未授权检查的 DEFERRED 状态。
- 禁止自动修复。
- 禁止通过试插入推断安全性。

## 9.3 test_safety.py

保留原始十三个候选方向，重点补充：

- 显式 READ COMMITTED 验收。
- 锁等待后新查询验收。
- 锁前 Inspector 缓存失效。
- 两个进程间已提交状态可见性。
- 普通事务回滚与 Sequence 状态独立验收。
- 禁止有副作用的 SELECT。
- 禁止有副作用的 WITH。
- 禁止自动调用 Sequence 修改函数。
- 提交结果未知时禁止 API 启动。

三个文件仍采用原始增量扩展设计，本轮没有实施任何扩展。

---

# 十、与 A19 及 T01–T100 的关系

A19 已批准的候选测试范围继续有效。

| 修订事项 | 处理方式 |
|---|---|
| T05 测试发现 | 明确原有检查的收集方式及验收标准 |
| 原始六个方法 | 保持现有身份及内容 |
| READ COMMITTED | 作为既有并发事务设计的验收细化 |
| 等锁后重新查询 | 作为 A23 并发设计的验收细化 |
| Inspector 缓存失效 | 未编号候选补充 |
| 双进程提交可见性 | 未编号候选补充 |
| Sequence 回滚独立判断 | 作为既有安全要求的验收细化 |
| Sequence 边界组合 | 未编号候选补充 |
| 新增正式测试编号 | 0 |
| 修改原有正式编号 | 0 |

原始报告中的 T01–T100 映射保持有效。

对于尚不能证明已经包含在原有编号具体定义中的细化场景，维持候选状态，等待独立审批，不自行纳入已批准测试范围。

---

# 十一、Mock 与隔离 PostgreSQL 测试边界

| 验收内容 | 静态检查 | Mock | 隔离 PostgreSQL |
|---|---|---|---|
| 测试发现 | 可以 | 无需 | 无需 |
| 原始方法完整性 | 可以 | 无需 | 无需 |
| READ COMMITTED 参数要求 | 部分 | 可以 | 必须验证实际生效 |
| Advisory Lock 调用顺序 | 部分 | 可以 | 必须验证排他性 |
| 锁等待后重新查询 | 部分 | 可以 | 必须验证可见性 |
| Inspector 缓存失效 | 部分 | 可以 | 建议实际验证 |
| 两个独立进程竞争 | 不足 | 不足 | 必须 |
| Sequence 候选值计算 | 可以 | 可以 | 需验证元数据适配 |
| 禁止 nextval、setval | 部分 | 可以 | 需获准进行状态对照 |
| 事务真实回滚 | 不足 | 可验证控制流程 | 必须 |
| Sequence 前后状态 | 不足 | 可验证处理逻辑 | 必须 |
| 提交结果未知 | 不足 | 可以故障注入 | 建议隔离验证 |

Mock 用于判断程序控制逻辑是否符合设计。

真实事务隔离、数据库锁竞争、提交可见性及 Sequence 状态仍然需要获得独立授权的 PostgreSQL 隔离环境。

---

# 十二、推荐 RED 阶段执行顺序修订

以下是未来取得授权后的推荐顺序，本轮不执行。

| 顺序 | 内容 | 前置条件 |
|---|---|---|
| 1 | 保存三个原始文件完整性基线 | 已完成只读核验 |
| 2 | 确认原始六个测试可被发现 | 本轮已完成收集核验 |
| 3 | 首次运行原始六个测试，记录真实失败 | RED 授权 |
| 4 | Bootstrap 静态及 revision 测试 | 测试修改授权 |
| 5 | 旧数据库结构单变量差异测试 | 测试修改授权 |
| 6 | Sequence 纯计算与安全门禁 Mock 测试 | 候选范围批准 |
| 7 | 禁止 nextval、setval、试插入测试 | 候选范围批准 |
| 8 | 单连接、单事务及隔离级别 Mock 测试 | 候选范围批准 |
| 9 | Advisory Lock 顺序及缓存失效测试 | 候选范围批准 |
| 10 | 隔离 PostgreSQL 事务回滚测试 | A24、A25 及实际执行授权 |
| 11 | 隔离 Sequence 状态前后核验 | 明确数据库核验授权 |
| 12 | 双进程真实并发测试 | 隔离 PostgreSQL 并发授权 |
| 13 | 提交结果未知与 API 启动保护测试 | A27 及相关执行授权 |
| 14 | 汇总 RED 证据并提交人工审核 | 禁止自动进入 GREEN |

需要特别保留原始报告中的文件保护约束。未来如果审批允许直接增量修改三个文件，必须先保存原始哈希并明确记录修改后的新哈希。如果要求原始文件长期保持字节级不变，则需要独立审批新增测试文件方案。

---

# 十三、风险及修订后的安全控制

| 风险 | 等级 | R1 控制措施 |
|---|---|---|
| 第二迁移进程使用旧事务快照 | 高 | READ COMMITTED，锁后独立查询 |
| Inspector 缓存导致错误结构识别 | 高 | 锁后重新构造或清除缓存 |
| 假并发测试未真正形成锁竞争 | 高 | 同步事件及等待证据 |
| Sequence 修改后误认为已回滚 | 严重 | 独立验收 Sequence 状态 |
| 使用试插入探测 ID | 高 | 明确禁止 |
| Sequence 与历史 ID 冲突 | 严重 | 独立核验 is_called、最大 ID 及耗尽边界 |
| 非协作业务写入 | 高 | 维护窗口及后续权限、表锁设计 |
| 测试收集遗漏 | 高 | 显式 discovery 启动目录 |
| 测试数量为零仍返回成功 | 高 | 检查原始测试 ID 集合 |
| Discovery 被误判为 GREEN | 高 | 三类状态分别登记 |
| 未经批准扩充测试编号 | 中 | 保持候选场景无正式新增编号 |

其中，测试发现遗漏风险已通过本轮实际收集核验得到缓解。

其余涉及数据库行为的风险仍需要后续隔离实验验证。

---

# 十四、原始文件完整性验收

## 14.1 三个原始测试文件 SHA-256

以下哈希与本轮核验前原有记录一致。

### tests/migration/test_bootstrap.py

```text
A3DE5D4C571CE38601B6B1F45F9870E6167C6C2860AAA47DF52674AF41ABDAFA
```

### tests/migration/test_legacy_schema.py

```text
CAA664E8B7CCDF9CFB49BA2BE4AAD2175125EE1D41F31E503EEB1B5DFBC6A5E9
```

### tests/migration/test_safety.py

```text
29D33C5A3B72C086BC883E1CF9CD5B1294D9C3B3CEDCC9BEA0B854FB70E5B340
```

| 文件 | 核验前后 SHA-256 | 文件修改 |
|---|---|---|
| test_bootstrap.py | 一致 | 0 |
| test_legacy_schema.py | 一致 | 0 |
| test_safety.py | 一致 | 0 |

## 14.2 其他受保护文件

| 文件 | 原有哈希与当前哈希对照 |
|---|---|
| AGENTS.md | 一致 |
| AGENTS.md.bak.20261225 | 一致 |
| docs/v1.2/APPROVALS.md | 一致 |
| A21_LEGACY_DATABASE_COMPATIBILITY.md | 一致 |
| A22_ALEMBIC_REVISION_CHAIN.md | 一致 |
| A23_TRANSACTION_AND_ADVISORY_LOCK.md | 一致 |

`APPROVALS.md` 当前 SHA-256：

```text
95E0416FB4DE11938E3ADC9A0F25C8A9C0F491318A160A119489488D0A2B7BAE
```

九个已记录受保护文件均与原有完整性基线一致。

---

# 十五、Git 工作区核验

当前工作区：

```text
 M AGENTS.md
?? AGENTS.md.bak.20261225
?? docs/v1.2/A21_LEGACY_DATABASE_COMPATIBILITY.md
?? docs/v1.2/A22_ALEMBIC_REVISION_CHAIN.md
?? docs/v1.2/A23_TRANSACTION_AND_ADVISORY_LOCK.md
?? docs/v1.2/APPROVALS.md
?? tests/migration/test_bootstrap.py
?? tests/migration/test_legacy_schema.py
?? tests/migration/test_safety.py
```

以上均为此前已经存在的工作区状态，与上一轮记录一致。

| 检查项 | 本轮结果 |
|---|---:|
| 新增项目文件 | 0 |
| 修改项目文件 | 0 |
| 删除项目文件 | 0 |
| 新增测试入口 | 0 |
| 创建 `__init__.py` | 0 |
| 新增 Git 暂存内容 | 0 |
| HEAD 变化 | 0 |
| v1.1.0 基线变化 | 0 |

---

# 十六、安全操作次数审计

| 操作 | 实际次数 |
|---|---:|
| 数据库连接 | 0 |
| SQL 执行 | 0 |
| nextval | 0 |
| setval | 0 |
| 业务表试插入 | 0 |
| Docker 操作 | 0 |
| 依赖安装 | 0 |
| Alembic 执行 | 0 |
| 测试文件修改 | 0 |
| AGENTS.md 修改 | 0 |
| APPROVALS.md 修改 | 0 |
| 架构文件修改 | 0 |
| Git 写操作 | 0 |
| unittest discovery 仅收集 | 1 |
| 实际测试方法执行 | 0 |
| RED 执行 | 0 |
| GREEN 执行 | 0 |

---

# 十七、待人工审批事项

建议分别审核以下设计内容。

| 审批内容 | 建议 | 当前状态 |
|---|---|---|
| A16-R2-R1 修订设计 | 建议批准 | PENDING |
| READ COMMITTED 强制验收 | 建议批准 | 待审核 |
| 锁后重新查询及缓存失效 | 建议批准 | 待审核 |
| 双进程提交可见性验收 | 建议批准 | 待审核 |
| Sequence 独立回滚安全验收 | 建议批准 | 待审核 |
| 禁止 nextval、setval、试插入 | 建议批准 | 待审核 |
| T05 显式发现方式 | 建议批准 | 待审核 |
| 未编号候选场景纳入正式范围 | 单独审核 | 未授权 |
| 测试文件增量修改 | 单独授权 | 未授权 |
| RED 实际执行 | 单独授权 | 未授权 |
| PostgreSQL 隔离测试 | 单独授权 | 未授权 |

本轮没有修改任何正式审批记录，也没有自行批准编号或审批事项。

---

# 十八、最终验收结论

| 验收内容 | 结果 |
|---|---|
| 原始 A16-R2 报告保留 | 完成 |
| READ COMMITTED 设计补充 | 完成 |
| Advisory Lock 后重新读取设计 | 完成 |
| Inspector 缓存失效设计 | 完成 |
| 第二进程读取第一进程提交结果的验收标准 | 完成 |
| Sequence 非普通事务回滚语义 | 完成 |
| 禁止 Sequence 修改及试插入 | 完成 |
| Sequence 独立状态验收设计 | 完成 |
| T05 启动目录及发现方式 | 完成 |
| 六个原始测试方法发现 | **6/6 已确认** |
| 原始三个测试文件完整性 | 一致 |
| APPROVALS.md 完整性 | 一致 |
| 正式架构文件完整性 | 一致 |
| 数据库行为实际验证 | 未执行 |
| RED/GREEN | 未执行 |

## 最终状态

```text
A16-R2-R1
────────────────────────────────────
Design revision       COMPLETED
Original report       PRESERVED
Test discovery        6/6 CONFIRMED
Discovery errors      0
Test execution        NOT_EXECUTED
Database validation   NOT_EXECUTED
File modification     0
Approval status       PENDING
Implementation        NOT_AUTHORIZED
Alembic baseline      NO-GO
────────────────────────────────────
```

**A16-R2-R1 修订报告已提交，等待人工审核。**

本阶段到此停止，不自动进入设计归档、测试文件修改、TDD RED、GREEN 或数据库迁移阶段。