# V1.2.0 — SQLAlchemy 2.x 独立适配器 GREEN 正式执行验收报告

**独立 GREEN 实施完成，全部授权测试通过。**

本轮严格限定于新增一个适配器文件，未修改任何既有文件。

| 核心验收项 | 实际结果 |
|---|---|
| 新增适配器生产文件 | 1 |
| 独立适配器测试 | **12/12 PASS** |
| 独立参数化子测试 | **4/4 PASS** |
| 原有冻结测试 | **9/9 PASS** |
| 原有参数化子测试 | **7/7 PASS** |
| 实际进入测试方法主体 | **21/21** |
| 历史独立 RED 失败消除 | **12/12** |
| FAILURES | 0 |
| ERRORS | 0 |
| SKIPPED | 0 |
| 两批测试退出码 | 0、0 |
| 八个冻结文件 SHA-256 | 全部一致 |
| 真实数据库连接 | 0 |
| 真实 SQL 执行 | 0 |
| 未授权文件修改 | 0 |

---

# 一、执行前基线核验

## 1.1 项目及环境

| 检查项 | 实际结果 | 状态 |
|---|---|---|
| 项目 | Order Reconciliation Engine | PASS |
| 当前分支 | `feature/v1.2.0-database-migrations` | PASS |
| HEAD | `c97c0ee0e904ee964b688fbe7f134bc2cc9b59e7` | PASS |
| v1.1.0 | `c97c0ee0e904ee964b688fbe7f134bc2cc9b59e7` | PASS |
| Python | 3.13.14 | PASS |
| SQLAlchemy | 2.1.10 | PASS |
| 独立虚拟环境 | `.venv-migrations` | PASS |
| 工作区基线 | 与独立 RED 验收结果一致 | PASS |
| 适配器文件 | 实施前不存在 | PASS |

## 1.2 冻结文件保护门禁

| 保护范围 | 实施前核验 |
|---|---|
| 四个 A16-R2 GREEN 文件 | 4/4 PASS |
| 三个原始迁移测试文件 | 3/3 PASS |
| 独立适配器 RED 测试文件 | PASS |
| AGENTS.md 及备份 | PASS |
| APPROVALS.md | PASS |
| 正式设计文件 | PASS |
| 依赖声明及锁文件 | PASS |

新增适配器之前，没有发现测试设计缺陷、接口冲突或必须修改冻结文件的情况。

---

# 二、实际新增文件

## 2.1 唯一新增文件

[src/sqlalchemy_metadata_adapter.py](src/sqlalchemy_metadata_adapter.py)

| 属性 | 实际结果 |
|---|---|
| 文件操作 | 新增 |
| 文件大小 | 3,061 字节 |
| 编码 | UTF-8 |
| 公共适配器 | `SQLAlchemyMetadataAdapter` |
| 独立异常类型 | 4 个，含基类 |
| 内部结果对象 | `_MetadataResult` |
| 原有文件修改 | 0 |

### SHA-256

```text
AA9F38E2CFBF8F26AA11F895F500A961A5F38374770C8804B0C9F62AC31A8F11
```

文件创建后、静态检查时及两批测试结束后，SHA-256 保持一致。

## 2.2 当前目录结构

```text
src/
├── database.py                          [保持不变]
├── reconciliation.py                    [保持不变]
├── reconciliation_store.py              [保持不变]
├── migration_guard.py                   [保持不变]
└── sqlalchemy_metadata_adapter.py       [新增]

tests/
├── migration/
│   ├── test_bootstrap.py                 [冻结]
│   ├── test_legacy_schema.py             [冻结]
│   └── test_safety.py                    [冻结]
│
└── migration_adapter/
    └── test_sqlalchemy_metadata_adapter.py [冻结]
```

没有新增其他生产代码或测试文件。

---

# 三、实际实现代码审查

## 3.1 模块依赖

适配器实际导入：

```python
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection
```

静态审查结果：

| 检查项 | 结果 |
|---|---|
| SQLAlchemy `text` | 已使用 |
| SQLAlchemy `Connection` 类型 | 已使用 |
| 创建 Engine | 无 |
| 创建真实 Connection | 无 |
| 导入 psycopg | 无 |
| 导入 Alembic | 无 |
| 导入业务数据库模块 | 无 |
| 读取环境变量 | 无 |
| 自动加载 `.env` | 无 |

模块导入只定义类型、固定常量和适配逻辑。

---

## 3.2 固定查询精确白名单

模块独立保存已批准的字段元数据查询常量。

实际拒绝逻辑：

```python
if type(statement) is not str or statement != _APPROVED_QUERY:
    raise MetadataQueryRejected("Only the approved column query is allowed")
```

设计要求落实情况：

| 要求 | 实际实现 |
|---|---|
| 限定普通字符串 | 是 |
| 固定查询精确比较 | 是 |
| 不自动清理空白或注释 | 是 |
| 不接受任意动态 SQL | 是 |
| 不接受外部 TextClause 绕过白名单 | 是 |
| 非白名单查询在底层调用前拒绝 | 测试通过 |

固定查询范围保持：

```text
information_schema.columns
public.reconciliation_runs
```

查询投影限定五个元数据属性，按 `ordinal_position` 排序。

本轮没有向任何数据库发送查询。

---

## 3.3 外部 Connection 注入

实际接口：

```python
class SQLAlchemyMetadataAdapter:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection
```

适配器只保存调用方传入的连接引用。

没有创建连接工厂、Engine、Session 或连接池。

---

## 3.4 连接及事务状态检查

实际实现：

```python
connection = self._connection

if connection.closed or connection.invalidated:
    raise MetadataConnectionStateError(
        "Connection is closed or invalidated"
    )

if not connection.in_transaction() or connection.in_nested_transaction():
    raise MetadataConnectionStateError(
        "An active, non-nested transaction is required"
    )
```

### 安全契约

| 条件 | 适配器行为 | 验收证据 |
|---|---|---|
| Connection 已关闭 | 拒绝 | 子测试 PASS |
| Connection 已失效 | 拒绝 | 子测试 PASS |
| 无活动外层事务 | 拒绝 | 测试 PASS |
| 存在嵌套事务 | 拒绝 | 静态审查确认 |
| 活动非嵌套事务 | 允许进入受控元数据调用 | Mock PASS |
| 自行 begin | 禁止 | 源码中不存在 |
| 自行 commit | 禁止 | 测试及静态审查 |
| 自行 rollback | 禁止 | 测试及静态审查 |
| close 外部 Connection | 禁止 | 源码中不存在 |

嵌套事务拒绝逻辑属于已批准的外部事务架构约束。本轮12项冻结测试没有独立覆盖该分支，因此仅记录静态实现证据。

---

## 3.5 SQLAlchemy text() 转换

实际执行入口：

```python
with closing(connection.execute(text(_APPROVED_QUERY))) as result:
```

实现了如下转换：

```text
现有验证器传入 str
          │
          ▼
精确白名单核对
          │
          ▼
连接和事务状态检查
          │
          ▼
SQLAlchemy text()
          │
          ▼
真实 TextClause 对象
          │
          ▼
外部 Connection.execute()
```

本轮测试使用真实 SQLAlchemy `TextClause` 对象和 Mock Connection。

已经实际通过的断言包括：

- 传入底层 Mock 的参数为 `TextClause`。
- 语句文本与批准查询一致。
- 底层 Mock `execute` 调用一次。

没有执行真实 SQL。

---

## 3.6 严格五属性投影检查

实际投影常量：

```python
_PROJECTION = (
    "column_name",
    "data_type",
    "is_nullable",
    "column_default",
    "identity_generation",
)
```

实际验证逻辑：

```python
if tuple(result.keys()) != _PROJECTION:
    raise MetadataResultError(
        "Unexpected column metadata projection"
    )
```

可以拒绝名称、数量或顺序不同的结果投影。

| 场景 | 实际证据 |
|---|---|
| 正确投影 | Mock 测试通过 |
| 默认值及 Identity 投影顺序错误 | Mock 测试通过 |
| 缺失投影 | 静态逻辑支持，未独立执行 |
| 额外投影 | 静态逻辑支持，未独立执行 |
| 重复投影 | 静态逻辑支持，未独立执行 |

未自行扩充剩余候选测试范围。

---

## 3.7 Row 转换与 None 保留

实际核心实现：

```python
for row in result.fetchall():
    if not isinstance(row, Sequence) or isinstance(
        row, (str, bytes, bytearray)
    ):
        raise MetadataResultError(
            "Expected a positional metadata row"
        )

    values = tuple(row)

    if len(values) != len(_PROJECTION):
        raise MetadataResultError(
            "Expected five metadata attributes"
        )

    rows.append(values)
```

### 转换结果

| 属性 | 实际结果 |
|---|---|
| 外层返回容器 | Python list |
| 单行返回容器 | Python tuple |
| 单行属性数量 | 5 |
| `None` 原样保留 | PASS |
| 默认值表达式原样保留 | PASS |
| Identity 属性原样保留 | PASS |
| 字段顺序 | 保留 |
| 自动字符串转换 | 无 |
| 自动修复元数据 | 无 |

现有测试使用 `SyntheticRow(Sequence)`，已经验证非 tuple/list 合成行对象可以转换为普通 Python 五元组。

真实 PostgreSQL 返回的 SQLAlchemy Row 仍需后续集成验收。

---

## 3.8 Result 资源释放

采用标准库：

```python
from contextlib import closing
```

适配器在 `closing(...)` 上下文中完成：

1. 投影检查。
2. 结果读取。
3. 行结构检查。
4. 五元组转换。
5. 内存结果保存。
6. Result 关闭。

然后返回脱离底层游标的内部结果对象：

```python
return _MetadataResult(rows)
```

实际子测试结果：

| 场景 | Result.close | 结果 |
|---|---:|---|
| 正常读取完成 | 1次 | PASS |
| fetchall 合成异常 | 1次 | PASS |

适配器只释放自身获得的 Result，不关闭外部 Connection。

如果 `connection.execute()` 本身失败且尚未返回 Result，则原始异常直接传播。

---

# 四、独立异常类型验收

实际建立以下异常层次：

```text
RuntimeError
└── MetadataAdapterError
    ├── MetadataQueryRejected
    ├── MetadataConnectionStateError
    └── MetadataResultError
```

| 异常类型 | 职责 |
|---|---|
| `MetadataAdapterError` | 适配器异常基类 |
| `MetadataQueryRejected` | 拒绝非批准查询 |
| `MetadataConnectionStateError` | 拒绝不合法连接及事务状态 |
| `MetadataResultError` | 拒绝异常投影或行结构 |

原有 `migration_guard.py` 继续使用 `ValueError` 表示字段契约不兼容。

适配器异常与原始字段验证异常保持明确区别。

查询执行和结果读取异常没有被统一吞掉或替换为普通字段错误。

---

# 五、与现有 migration_guard.py 的兼容性

## 5.1 原接口完整保留

```python
validate_legacy_schema(connection)
```

现有验证器继续使用：

```python
connection.execute(_COLUMNS_QUERY).fetchall()
```

适配器提供与现有验证器一致的最小接口。

```text
validate_legacy_schema(adapter)
             │
             ▼
adapter.execute(str)
             │
             ▼
固定查询及连接状态检查
             │
             ▼
text() → Mock Connection.execute()
             │
             ▼
Result.keys() / fetchall()
             │
             ▼
tuple(row)
             │
             ▼
Result.close()
             │
             ▼
_MetadataResult.fetchall()
             │
             ▼
原有字段契约比较
```

## 5.2 组合测试实际验收

| 组合场景 | 实际结果 |
|---|---|
| 合法四字段元数据 | 返回 True |
| id 类型为 integer | 抛出 ValueError |
| 非法字段错误来源 | `Incompatible type for id` |
| 原有验证器源码修改 | 0 |
| 原有业务接口修改 | 0 |

这两项组合测试均已实际通过。

`validate_legacy_schema()` 返回 True 的职责仍然限定于基础字段契约匹配，不能据此认定旧数据库已经具备接管资格。

---

# 六、测试执行前静态及导入链审查

## 6.1 运行环境

| 项目 | 实际值 |
|---|---|
| Python | 3.13.14 |
| SQLAlchemy | 2.1.10 |
| 解释器 | `.venv-migrations\Scripts\python.exe` |
| 运行参数 | `-I -B` |
| 字节码写入 | 禁止 |
| 测试框架 | unittest |

测试执行前，已解析适配器、验证器和全部四个测试文件的 Python AST。

确认适配器源码中不存在以下调用：

```text
create_engine()
connect()
begin()
commit()
rollback()
connection.close()
exec_driver_sql()
```

也不存在 Sequence 函数调用、Alembic 命令和业务数据库导入。

## 6.2 实际测试主体统计方式

为避免将 discovery 成功或 `setUp()` 启动误认为实际测试主体执行，本轮使用临时内存级观察机制，分别记录：

- unittest 实际启动的方法数量。
- 方法主体实际进入次数。
- 实际进入的唯一方法数量。
- 成功的参数化子测试 ID。
- FAILURES、ERRORS、SKIPPED。

未写入持久化测试脚本，未修改冻结测试断言。

---

# 七、独立适配器 GREEN 真实测试输出

## 7.1 测试发现

```text
discovery tests\migration_adapter 12 []
```

发现12个方法，发现错误为0。

## 7.2 实际 unittest 输出

```text
test_closed_or_invalidated_connection_blocks_execution (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_closed_or_invalidated_connection_blocks_execution) ... ok
test_fixed_query_becomes_text_clause (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_fixed_query_becomes_text_clause) ... ok
test_guard_accepts_valid_columns (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_guard_accepts_valid_columns) ... ok
test_guard_rejects_invalid_columns (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_guard_rejects_invalid_columns) ... ok
test_missing_outer_transaction_blocks_execution (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_missing_outer_transaction_blocks_execution) ... ok
test_non_allowlisted_query_is_rejected (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_non_allowlisted_query_is_rejected) ... ok
test_none_is_preserved (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_none_is_preserved) ... ok
test_out_of_order_projection_is_rejected (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_out_of_order_projection_is_rejected) ... ok
test_query_error_propagates (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_query_error_propagates) ... ok
test_result_is_released_on_success_and_failure (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_result_is_released_on_success_and_failure) ... ok
test_rows_become_builtin_five_tuples (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_rows_become_builtin_five_tuples) ... ok
test_transaction_stays_with_caller (test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_transaction_stays_with_caller) ... ok

----------------------------------------------------------------------
Ran 12 tests in 0.016s

OK
```

实际测试主体统计：

```text
ran bodies unique subtests failures errors skipped 12 12 12 4 0 0 0
```

**实际退出码：0。**

---

# 八、四个独立参数化子测试实际执行证据

实际记录的成功子测试 ID：

```text
test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_closed_or_invalidated_connection_blocks_execution (state='closed')

test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_closed_or_invalidated_connection_blocks_execution (state='invalidated')

test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_result_is_released_on_success_and_failure (fetch_failure=False)

test_sqlalchemy_metadata_adapter.SQLAlchemyMetadataAdapterTests.test_result_is_released_on_success_and_failure (fetch_failure=True)
```

| 序号 | 参数化场景 | 预期行为 | 实际结果 |
|---:|---|---|---|
| 1 | `state='closed'` | 拒绝关闭连接，不调用 execute | PASS |
| 2 | `state='invalidated'` | 拒绝失效连接，不调用 execute | PASS |
| 3 | `fetch_failure=False` | 正常读取并关闭 Result | PASS |
| 4 | `fetch_failure=True` | 保留原始读取异常并关闭 Result | PASS |

前一轮 RED 在 `setUp()` 阶段失败，本轮四个子测试均已实际进入测试主体并通过。

**参数化子测试验收：4/4 PASS。**

---

# 九、12条独立 RED 失败逐项闭环

| 序号 | 核心测试方向 | RED 结果 | GREEN 实际证据 | 最终状态 |
|---:|---|---|---|---|
| 1 | TextClause 转换 | 适配器缺失 | 真实 TextClause 类型及内容一致 | PASS |
| 2 | 非批准查询拒绝 | 适配器缺失 | 抛出 MetadataQueryRejected | PASS |
| 3 | 标准五元组转换 | 适配器缺失 | SyntheticRow 转换为内建 tuple | PASS |
| 4 | 投影错误拒绝 | 适配器缺失 | 错误顺序被拒绝 | PASS |
| 5 | None 保留 | 适配器缺失 | Python None 身份保留 | PASS |
| 6 | 无外层事务拒绝 | 适配器缺失 | 无事务时阻断执行 | PASS |
| 7 | 关闭及失效连接 | 适配器缺失 | 两个状态分支均通过 | PASS |
| 8 | 事务所有权 | 适配器缺失 | 未调用 commit 或 rollback | PASS |
| 9 | 查询异常传播 | 适配器缺失 | 保留原始异常对象 | PASS |
| 10 | Result 资源释放 | 适配器缺失 | 正常及故障路径均释放 | PASS |
| 11 | 合法字段组合 | 适配器缺失 | 原验证器返回 True | PASS |
| 12 | 非法字段组合 | 适配器缺失 | 原验证器产生指定 ValueError | PASS |

## RED 与 GREEN 对照

| 指标 | 独立 RED | 独立 GREEN |
|---|---:|---:|
| 发现测试方法 | 12 | 12 |
| 测试启动 | 12 | 12 |
| 实际进入测试主体 | 0 | 12 |
| 成功测试方法 | 0 | 12 |
| 参数化分支实际通过 | 0 | 4 |
| FAILURES | 12 | 0 |
| ERRORS | 0 | 0 |
| SKIPPED | 0 | 0 |
| 退出码 | 1 | 0 |

**12条历史独立 RED 失败全部消除。**

---

# 十、原有冻结测试真实回归输出

## 10.1 原有测试发现

```text
discovery tests\migration 9 []
```

保持原有测试发现目录及文件匹配范围。

## 10.2 实际 unittest 输出

```text
test_alembic_configuration_exists (test_bootstrap.MigrationBootstrapTests.test_alembic_configuration_exists) ... ok
test_initial_migration_exists (test_bootstrap.MigrationBootstrapTests.test_initial_migration_exists) ... ok
test_migration_environment_exists (test_bootstrap.MigrationBootstrapTests.test_migration_environment_exists) ... ok
test_single_initial_head (test_bootstrap.MigrationBootstrapTests.test_single_initial_head) ... ok
test_incompatible_schema_is_rejected (test_legacy_schema.LegacySchemaTests.test_incompatible_schema_is_rejected) ... ok
test_single_column_mismatch_is_rejected (test_legacy_schema.LegacySchemaTests.test_single_column_mismatch_is_rejected) ... ok
test_valid_legacy_schema_is_accepted (test_legacy_schema.LegacySchemaTests.test_valid_legacy_schema_is_accepted) ... ok
test_incompatible_schema_never_writes (test_safety.MigrationSafetyTests.test_incompatible_schema_never_writes) ... ok
test_valid_columns_checked_without_writes_or_commit (test_safety.MigrationSafetyTests.test_valid_columns_checked_without_writes_or_commit) ... ok

----------------------------------------------------------------------
Ran 9 tests in 0.019s

OK
```

实际测试主体统计：

```text
ran bodies unique subtests failures errors skipped 9 9 9 7 0 0 0
```

**实际退出码：0。**

## 10.3 原有七个参数化子测试

| 序号 | 字段 | 属性 | 真实结果 |
|---:|---|---|---|
| 1 | id | type | PASS |
| 2 | id | identity | PASS |
| 3 | created_at | type | PASS |
| 4 | created_at | nullable | PASS |
| 5 | created_at | default | PASS |
| 6 | request_data | type | PASS |
| 7 | result_data | type | PASS |

**原有冻结测试回归：9/9 PASS，参数化子测试：7/7 PASS。**

---

# 十一、两批测试综合统计

| 指标 | 独立适配器 | 原有冻结测试 | 合计 |
|---|---:|---:|---:|
| 测试模块 | 1 | 3 | 4 |
| 测试类 | 1 | 3 | 4 |
| 发现方法 | 12 | 9 | 21 |
| 实际启动方法 | 12 | 9 | 21 |
| 实际进入方法主体 | 12 | 9 | 21 |
| 唯一方法主体 | 12 | 9 | 21 |
| 成功方法 | 12 | 9 | 21 |
| 参数化子测试 | 4 | 7 | 11 |
| FAILURES | 0 | 0 | 0 |
| ERRORS | 0 | 0 | 0 |
| SKIPPED | 0 | 0 | 0 |
| Discovery errors | 0 | 0 | 0 |
| 退出码 | 0 | 0 | 均为0 |

共21个独立测试方法和11个内嵌参数化子测试分支。

没有将子测试重复计入独立方法总数。

---

# 十二、所有受保护文件 SHA-256 对照

以下每个哈希均经过实施前及测试结束后重新读取，两个阶段的哈希完全一致。

## 12.1 独立适配器 RED 测试文件

[tests/migration_adapter/test_sqlalchemy_metadata_adapter.py](tests/migration_adapter/test_sqlalchemy_metadata_adapter.py)

**实施前**

```text
B1BCCA43D2AF50364A8D1A3BF32886DF600D86F84629E3E4C08B10BC2DE3C9D8
```

**实施后**

```text
B1BCCA43D2AF50364A8D1A3BF32886DF600D86F84629E3E4C08B10BC2DE3C9D8
```

结果：**完全一致。**

## 12.2 四个原有 GREEN 文件

| 文件 | 实施前后 SHA-256 | 核验 |
|---|---|---|
| `alembic.ini` | `D5BC114FE68813E83B863A6F45D816A6354FBFEDE50FB0597CDB41DFC2DEDFD0` | PASS |
| `migrations/env.py` | `4351168982C731937230F37280CB3BCB6B9B0D32A5DF0427AD3860D6C58D889C` | PASS |
| `0001_reconciliation_runs.py` | `A9086C695E8455AF4B00706B0A02842B6A426CE68F783C99F360A49BDF7D5C25` | PASS |
| `src/migration_guard.py` | `0F137C42045D2D8C7D0AA8746255C3E5F875807606F9DF5607B83CC72676FC82` | PASS |

## 12.3 三个原有冻结测试文件

| 文件 | 实施前后 SHA-256 | 核验 |
|---|---|---|
| `test_bootstrap.py` | `2AA9CB81B5ED34B10AAE7F998E373064F64940817A4BA77E164EE50D03204F14` | PASS |
| `test_legacy_schema.py` | `D5AF736243C12E051E4A324ADF8168BEBD10FAAB8BEE2831877F8E59D02E2C46` | PASS |
| `test_safety.py` | `BCCEE17136A1F8AE2E6CC49E93A88B22ECBC158121C209522DF58FB72039928A` | PASS |

## 12.4 治理及正式设计文件

| 文件 | 实施前后 SHA-256 | 核验 |
|---|---|---|
| `AGENTS.md` | `644F2B6C2E92C60C9B84F3A0977011A5133726907547D5C9D15B12BBAEFB93D0` | PASS |
| `AGENTS.md.bak.20261225` | `F0BAB6C44E370B560A837D6BC256445963BA87D7A707B9DF6D4515FB3F25C689` | PASS |
| `APPROVALS.md` | `3C04FDE7441EDD55E0A3874B183D07BAD805E8B88774E22C1085C14899729A82` | PASS |
| `A16-R2_TEST_SCOPE.md` | `C096C80240E43FED64284D85D4520B676F571C870A13A8F1A88DC72936D1E0C1` | PASS |
| `A16-R2-R1_TEST_SCOPE.md` | `BBA53BC214E06CA541DA22973360130E92AF49CF4E9B216B89C2817A74E0308C` | PASS |
| `A21_LEGACY_DATABASE_COMPATIBILITY.md` | `9BF8BDF463F5BE65E576EE5820EBB8A263A481CCD140B14EBF146090B3079327` | PASS |
| `A22_ALEMBIC_REVISION_CHAIN.md` | `C2E276C20C22DEDB422EE90CF97766C351837064FCEE1923C957863371AD53AA` | PASS |
| `A23_TRANSACTION_AND_ADVISORY_LOCK.md` | `986E8873C61DE1A97FFF68ABB1419EE5837F1A714D1A990C9C4B8D9C1B327B7A` | PASS |

## 12.5 依赖及 Git 忽略配置

| 文件 | 实施前后 SHA-256 | 核验 |
|---|---|---|
| `.gitignore` | `C6D26C99E5AFDCCA3A0CE1C16D7B82C3D798C285773447820CA1AC4B04A911D6` | PASS |
| `requirements/migrations.in` | `8C2A889EE9D8A7D38634DDC72DB3F3D5677435AE7C75AA0F6B1FE35F50C5EEE1` | PASS |
| `requirements/migrations-win-amd64-py313.lock` | `83B89410EB5BE6A45B04BE7E7F288867E5EEBE47C9DFBC3802431445546F124F` | PASS |

**全部19个已核验既有文件 SHA-256 保持一致。**

---

# 十三、Git 工作区执行前后差异

## 13.1 本轮唯一新增变化

```diff
+ ?? src/sqlalchemy_metadata_adapter.py
```

已对比实施前后的 Git 状态、文件哈希及原有环境元数据。

移除上述唯一新增状态后，其余核验输出与实施前一致。

## 13.2 当前工作区

```text
 M .gitignore
 M AGENTS.md
?? AGENTS.md.bak.20261225
?? alembic.ini
?? docs/v1.2/A16-R2-R1_TEST_SCOPE.md
?? docs/v1.2/A16-R2_TEST_SCOPE.md
?? docs/v1.2/A21_LEGACY_DATABASE_COMPATIBILITY.md
?? docs/v1.2/A22_ALEMBIC_REVISION_CHAIN.md
?? docs/v1.2/A23_TRANSACTION_AND_ADVISORY_LOCK.md
?? docs/v1.2/APPROVALS.md
?? migrations/env.py
?? migrations/versions/0001_reconciliation_runs.py
?? requirements/migrations-win-amd64-py313.lock
?? requirements/migrations.in
?? src/migration_guard.py
?? src/sqlalchemy_metadata_adapter.py
?? tests/migration/test_bootstrap.py
?? tests/migration/test_legacy_schema.py
?? tests/migration/test_safety.py
?? tests/migration_adapter/test_sqlalchemy_metadata_adapter.py
```

| 检查项 | 实际结果 |
|---|---:|
| 新增授权生产文件 | 1 |
| 修改既有生产文件 | 0 |
| 修改测试文件 | 0 |
| 新增测试文件 | 0 |
| 修改治理文件 | 0 |
| 修改依赖锁文件 | 0 |
| 删除文件 | 0 |
| 非授权工作区变化 | 0 |
| Git 暂存 | 0 |
| Git 提交 | 0 |
| HEAD 变化 | 0 |
| v1.1.0 变化 | 0 |

---

# 十四、剩余风险及验收边界

## 14.1 已获得的实际证据

| 能力 | 当前状态 |
|---|---|
| SQLAlchemy TextClause 构造 | 已验证 |
| 固定查询白名单 | 已验证核心拒绝路径 |
| 外部 Mock Connection 注入 | 已验证 |
| 合成行对象标准化 | 已验证 |
| 五属性投影顺序检查 | 已验证 |
| Python None 保留 | 已验证 |
| 事务所有权保护 | 已验证核心 Mock 路径 |
| Result 正常及异常释放 | 已验证 |
| 原始查询异常传播 | 已验证 |
| 现有验证器组合兼容 | 已验证 |
| 原始冻结测试回归 | 已验证 |

## 14.2 尚未获得实际证据的能力

| 能力 | 当前状态 |
|---|---|
| PostgreSQL 真实 Connection | NOT_EXECUTED |
| 真实 SQLAlchemy CursorResult | NOT_EXECUTED |
| PostgreSQL 实际 Row | NOT_EXECUTED |
| PostgreSQL 元数据查询 | NOT_EXECUTED |
| 数据库服务端只读事务 | NOT_EXECUTED |
| 实际物理连接复用 | NOT_EXECUTED |
| 实际 READ COMMITTED | NOT_EXECUTED |
| Advisory Lock | NOT_EXECUTED |
| 真实并发与锁后重新查询 | NOT_EXECUTED |
| 真实事务回滚 | NOT_EXECUTED |
| Alembic 迁移运行 | NOT_EXECUTED |
| 正式数据库接管 | NO-GO |

### 需要保留的技术风险

1. **真实 Row 兼容性**  
   当前通过合成 Sequence 行对象验证，仍需后续 PostgreSQL 集成授权。

2. **服务端事务安全**  
   `in_transaction()` 无法独立证明数据库服务端处于只读模式，也无法证明 DBAPI 未启用 autocommit。

3. **固定查询维护**  
   适配器和验证器分别维护固定查询。未来任何一侧发生变化都需要重新核对及审批。

4. **资源释放二次异常**  
   当前使用 `contextlib.closing`。如果结果读取失败的同时 `Result.close()` 也抛出异常，清理异常可能成为向上传播的主要异常。该组合故障尚未独立测试。

5. **正式旧库接管**  
   当前字段验证通过依然不代表数据库身份、主键、约束、Sequence 或历史数据完整性已获确认。

---

# 十五、安全操作审计

| 操作 | 实际次数 |
|---|---:|
| 新增适配器文件 | 1 |
| 修改现有文件 | 0 |
| 静态语法及导入链审查 | 已完成 |
| 独立 GREEN 测试批次 | 1 |
| 原冻结测试回归批次 | 1 |
| 实际进入测试方法主体 | 21 |
| 成功参数化子测试 | 11 |
| 修改测试断言 | 0 |
| 跳过测试 | 0 |
| 创建真实 Engine | 0 |
| 创建真实 Connection | 0 |
| 数据库连接 | 0 |
| 真实 SQL 执行 | 0 |
| DDL / DML | 0 |
| Sequence 操作 | 0 |
| Advisory Lock 实际运行 | 0 |
| Alembic CLI | 0 |
| stamp / upgrade / downgrade | 0 |
| Docker 操作 | 0 |
| 安装、升级或卸载依赖 | 0 |
| Git 写操作 | 0 |
| 修改审批登记 | 0 |
| 未授权文件变化 | 0 |

测试使用了离线 SQLAlchemy 对象及 Mock 方法调用，没有向数据库发送语句。

---

# 十六、保留审批状态

| 事项 | 状态 |
|---|---|
| SQLAlchemy 独立适配器架构 | APPROVED |
| 首批12项测试范围 | APPROVED |
| 独立 RED | APPROVED |
| 独立 GREEN 实施 | COMPLETED |
| 独立 GREEN 技术验收 | PASS |
| 独立 GREEN 人工验收 | PENDING |
| 剩余30项适配器候选 | PENDING |
| 原有20项未编号专项候选 | PENDING |
| A25–A33 | 全部 PENDING |
| 正式数据库迁移 | NO-GO |

初始 revision 状态继续保持：

```text
DEVELOPMENT_ONLY
NOT_RELEASED
NOT_EXECUTABLE
```

没有解除 `migrations/env.py` 的执行阻断，没有修改初始 revision。

---

# 十七、最终执行结论

```text
V1.2.0 — SQLALCHEMY METADATA ADAPTER
INDEPENDENT TDD GREEN
──────────────────────────────────────────────
Architecture approval           APPROVED
RED acceptance                  APPROVED
GREEN authorization             APPROVED
GREEN implementation            COMPLETED

New production files            1
Existing files modified         0

Adapter methods discovered      12
Adapter method bodies executed  12
Adapter methods passed          12/12
Adapter subtests passed         4/4

Frozen methods discovered       9
Frozen method bodies executed   9
Frozen methods passed           9/9
Frozen subtests passed          7/7

Total method bodies executed    21/21
Total subtests passed           11/11

Failures                        0
Errors                          0
Skipped                         0
Discovery errors                0
Exit codes                      0 / 0

Historical RED failures closed  12/12
Protected core files unchanged  8/8
All verified files unchanged    19/19

Real engines created            0
Real connections created        0
Database connections            0
Real SQL executions             0
Alembic executions              0
Docker operations               0
Git write operations            0
Unauthorized changes            0

Original candidates             20 PENDING
Remaining adapter candidates    30 PENDING
A25–A33                         PENDING

PostgreSQL integration          NOT_EXECUTED
Formal database migration       NO-GO

Technical GREEN acceptance      PASS
Human GREEN acceptance          PENDING
──────────────────────────────────────────────
```

**SQLAlchemy 2.x 独立适配器 GREEN 实施及授权范围内的技术验收正式完成。**

新增适配器文件已保留在工作区，未暂存、未提交。

本阶段立即停止，等待人工验收，不自动进入 PostgreSQL 集成、Alembic 实际运行或其他后续阶段。