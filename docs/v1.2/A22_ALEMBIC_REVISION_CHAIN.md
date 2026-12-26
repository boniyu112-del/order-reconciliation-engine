# Order Reconciliation Engine V1.2.0 — A22 Alembic 初始版本链

| 项目 | 内容 |
|---|---|
| 决策编号 | A22 |
| 审批日期 | 2026-12-25 |
| 审批状态 | APPROVED |
| 设计状态 | DESIGN_COMPLETED |
| 实施状态 | 未授权、未实施 |
| 基线 | V1.1.0（c97c0ee） |
| 依据 | 第三轮 SDD、A20-R1 只读核验及本次独立人工审批 |

本决策仅批准设计。第 11 节补充正式约束，测试内容均为验收设计。未授权进入 RED、GREEN、数据库迁移或部署。

相关决策见 [旧数据库兼容策略](A21_LEGACY_DATABASE_COMPATIBILITY.md)、[外部事务与 Advisory Lock](A23_TRANSACTION_AND_ADVISORY_LOCK.md)。

## 1. 设计目标

建立清晰、可验证、支持长期演进的 Alembic 数据库版本链。

支持：

- 全新数据库初始化。
- V1.1 已有数据库接管。
- 已管理数据库重复执行。
- 未来增量数据库变更。
- 环境间结构一致性检查。
- 结构漂移识别。
- 无损应用回退。

---

## 2. 单一初始 revision 可行性

A20-R1 已经确认以下核心事实：

```text
Legacy id type                  bigint
Legacy identity                 ALWAYS
Legacy created_at               timestamptz
Legacy JSON fields              jsonb
Legacy primary key              id
Core schema differences         0
```

当前不存在单独创建结构规范化 revision 的必要证据。

建议首个版本：

```text
Revision ID:
0001_reconciliation_runs

Down Revision:
None

Managed Schema:
public

Initial Head:
0001_reconciliation_runs
```

初始版本链：

```text
<base>
   │
   ▼
0001_reconciliation_runs
   │
   ▼
HEAD
```

### 未来演进示意

```text
<base>
   │
   ▼
0001_reconciliation_runs
   │
   ▼
0002_<approved_change>
   │
   ▼
0003_<approved_change>
```

后续版本仅用于说明版本链方向，本轮不创建任何实际 revision。

---

## 3. Revision 命名与不可变性

推荐格式：

```text
NNNN_short_description
```

要求：

- 四位递增编号。
- 小写 ASCII。
- 使用下划线分词。
- 文件名与 revision ID 保持可追踪关系。
- 初始 revision ID 使用 `0001_reconciliation_runs`。
- 保持在 Alembic 版本字段允许长度范围内，建议项目上限32字符。
- `down_revision` 指向明确父版本。
- V1.2.0 采用单一线性迁移链。
- 已发布 revision 内容不可修改。
- 不复用已经发布或已应用的 revision ID。

建议发布工件保存 revision 文件校验清单。

版本 ID 相同但脚本内容经过修改，应视为发布完整性异常。

---

## 4. Alembic 版本表设计

建议使用：

```text
public.alembic_version
└── version_num
```

设计要求：

| 检查项 | 要求 |
|---|---|
| Schema | 明确固定为 `public` |
| 版本表 | `alembic_version` |
| 版本列 | `version_num` |
| 版本管理方式 | Alembic 标准机制 |
| 当前版本链 | 单一 head |
| 正常已管理状态 | 恰好一条已知有效 revision |
| 业务数据 | 不允许存入 |
| 版本写入权限 | 受控迁移角色 |
| API 角色 | 必要时只读 |

没有版本表的旧数据库识别阶段，先使用系统目录检查对象类型及存在性。

在旧表完整验证之前，不得调用可能自动创建版本管理对象的路径。

未经验证的既有同名版本表不得自动接管、清空或覆盖。

---

## 5. 新数据库首次 Upgrade 流程

```text
确认获授权的新数据库目标
           │
           ▼
验证 revision 图及发布工件
           │
           ▼
获取迁移锁
           │
           ▼
确认新库初始化资格
           │
           ▼
执行初始 revision
           │
           ├── 创建 reconciliation_runs
           ├── 建立 Identity
           ├── 建立主键及索引
           └── 建立版本管理记录
           │
           ▼
验证实际数据库结构
           │
           ▼
验证唯一目标 revision
           │
           ▼
提交事务
```

### 最终预期结构

| 字段 | 类型 | 生成策略 |
|---|---|---|
| `id` | bigint | GENERATED ALWAYS AS IDENTITY |
| `created_at` | timestamptz | NOT NULL DEFAULT now() |
| `request_data` | jsonb | NOT NULL |
| `result_data` | jsonb | NOT NULL |

主键：

```text
reconciliation_runs_pkey
PRIMARY KEY (id)
```

初始 migration 的新建表操作只允许用于已经确认的全新数据库。

发现任何同名对象冲突时必须停止。

---

## 6. 旧数据库基线登记流程

推荐流程：

```text
确认旧数据库接管授权
           │
           ▼
验证目标数据库身份
           │
           ▼
获取迁移锁
           │
           ▼
确认无版本管理对象冲突
           │
           ▼
重新验证全部目标业务表结构
           │
           ▼
核验历史数据及备份安全门禁
           │
           ▼
登记明确的初始 revision
           │
           ▼
重新检查版本及结构
           │
           ▼
提交事务
```

建议基线登记使用固定目标：

```text
0001_reconciliation_runs
```

禁止直接将旧数据库标记为随未来迁移变化的 `head`。

否则后续增加 revision 后，可能跳过旧数据库实际尚未执行的结构变更。

对于 V1.2.0 尚未产生后续 revision 的版本链，完成初始登记即可达到当前目标版本。

未来增加新版本后，基线标记与后续升级必须按已批准的 revision 路径分别判断。

---

## 7. Revision 状态机

| 状态编号 | 状态 | 触发条件 | 行为 |
|---|---|---|---|
| A22-S01 | UNMANAGED_NEW | 新库、目标业务表不存在 | 初始化 |
| A22-S02 | UNMANAGED_LEGACY | 合法旧表，无版本记录 | 等待接管门禁 |
| A22-S03 | CURRENT | 唯一版本正确、结构正确 | NOOP |
| A22-S04 | BEHIND | 已知历史版本且对应结构正确 | 执行授权升级 |
| A22-S05 | UNKNOWN_REVISION | 版本不属于批准版本链 | 拒绝执行 |
| A22-S06 | MULTIPLE_HEADS | 非预期多 head | 拒绝执行 |
| A22-S07 | EMPTY_VERSION | 版本表存在但无有效记录 | 人工审核 |
| A22-S08 | SCHEMA_DRIFT | 版本与真实结构不一致 | 拒绝执行 |
| A22-S09 | INVALID_CHAIN | 缺少父版本、重复ID、循环等 | 拒绝执行 |
| A22-S10 | ARTIFACT_MISMATCH | 发布脚本校验不一致 | 拒绝执行 |

### 版本与结构联合判断

| 当前 revision | 实际业务表结构 | 处理 |
|---|---|---|
| 无 | 新库 | 初始化 |
| 无 | 完全匹配旧库 | 经完整验证后接管 |
| 无 | 不匹配 | 拒绝 |
| 0001 | 完全匹配 | NOOP |
| 0001 | 表缺失 | 拒绝 |
| 0001 | Identity 异常 | 拒绝 |
| 未知版本 | 任意 | 拒绝 |
| 多条版本记录 | 任意 | 拒绝 |

禁止通过重新明确 stamp 正确的版本号掩盖结构漂移。

---

## 8. 多环境迁移一致性

建议未来所有数据库环境采用相同的已发布迁移工件。

| 核验维度 | 新建测试环境 | 历史旧库 | 正式环境 |
|---|---|---|---|
| 初始 revision ID | 相同 | 相同 | 相同 |
| Revision 文件校验值 | 相同 | 相同 | 相同 |
| 目标业务表结构 | 相同 | 相同 | 相同 |
| 数据库身份 | 独立 | 独立 | 独立 |
| 历史记录数量 | 独立 | 独立 | 独立 |
| Sequence 当前值 | 独立 | 独立 | 独立 |
| 数据完整性证据 | 独立 | 独立 | 独立 |
| 备份恢复凭证 | 独立 | 独立 | 独立 |

必须区分以下概念：

```text
Revision 一致
    ↓
表示数据库声明采用相同迁移版本

Schema 一致
    ↓
表示受管理对象实际结构满足相同契约

Data 一致
    ↓
需要独立的数据来源及完整性验证
```

同一个 revision 无法证明两个数据库拥有相同记录。

---

## 9. Upgrade 与 Downgrade 安全边界

### 9.1 Upgrade

允许：

- 首次创建获批准的新库结构。
- 执行已审核的增量 revision。
- 已完成迁移时安全 NOOP。
- 迁移失败时回滚未提交事务。

禁止：

- 自动删除旧表后重新创建。
- 未经审批转换历史 JSONB。
- 自动修复未知结构。
- 自动调整历史主键或 Sequence。
- 跳过缺失的版本及必要前置条件。

### 9.2 初始 Downgrade

对初始 revision：

```text
0001_reconciliation_runs → base
```

建议明确拒绝默认破坏性降级。

不得自动：

- 删除 `reconciliation_runs`。
- 清空历史记录。
- 删除关联 Identity Sequence。
- 清空版本记录制造未迁移假象。
- 修改历史数据以适配旧程序。

如果未来确实需要移除 Alembic 管理，应单独审批受控解除管理方案，并保留数据对象。

### 9.3 应用回退

A20-R1 表明初始目标业务表结构与 V1.1 结构匹配。

因此建议优先验证如下回退策略：

```text
V1.2 应用镜像
       │
       ▼
V1.1 应用镜像
       │
       ▼
保留实际业务表及版本管理对象
```

该方案避免初始版本降级导致历史数据损失。

V1.1.0 真实应用兼容性仍需 T65、T66 在经批准的隔离环境中验证。

---

## 10. 备选方案、异常处理及验收

### 10.1 备选方案

| 方案 | 优点 | 风险 | 结论 |
|---|---|---|---|
| 单一初始 revision | 版本链简单，新旧库目标一致 | 依赖严格旧库验证 | **推荐** |
| 旧库基线加规范化 revision | 适合结构存在差异的旧库 | 当前会增加无必要版本 | 暂不推荐 |
| 不同环境采用不同初始 revision | 可分别定制 | 长期版本链分叉 | 不推荐 |
| 直接 stamp head | 操作简单 | 未来可能跳过真实迁移 | 禁止 |
| 业务程序自动建表 | 初期方便 | 版本来源分散 | 不推荐 |

### 10.2 安全不变量

| 编号 | 要求 |
|---|---|
| A22-I01 | 单一批准初始 revision |
| A22-I02 | 已发布 revision 不可修改 |
| A22-I03 | 不跳过未实际执行的后续版本 |
| A22-I04 | 版本状态与实际结构必须相互验证 |
| A22-I05 | 同版本不代表同数据 |
| A22-I06 | 初始 downgrade 不得造成数据丢失 |
| A22-I07 | 未知版本或多 head 不得静默修复 |
| A22-I08 | 不手工篡改版本表规避迁移失败 |

### 10.3 测试验收标准

| 测试编号 | 验收要求 |
|---|---|
| T01–T04 | Alembic 配置、初始 revision、唯一 head 正确 |
| T07–T14 | 全新数据库首次升级结构正确 |
| T15–T17 | 已有合法数据库安全登记 |
| T31–T34 | 重复执行版本记录唯一，历史数据及序列不变 |
| T35–T39 | 异常版本、空版本及漂移被拒绝 |
| T42–T47 | 版本写入及失败恢复符合事务要求 |
| T49 | 破坏性初始 downgrade 被拒绝 |
| T65–T66 | V1.1 应用兼容 |

建议另行补充：

- Revision 文件内容被修改时拒绝发布。
- 重复 revision ID。
- 父 revision 缺失。
- 非预期版本链分叉。
- 两个相同 revision 数据库包含不同记录时，不误判为相同数据。

### 10.4 A22 独立审批事项

已批准以下设计原则：

1. 采用单一初始 revision。
2. 初始 revision ID 为 `0001_reconciliation_runs`。
3. `down_revision = None`。
4. 使用 `public.alembic_version`。
5. 新库使用 upgrade。
6. 旧库仅在 A21 全部接管条件满足后登记明确初始 revision。
7. 采用单一线性迁移链。
8. 已发布 revision 保持不可变。

初始 downgrade 的正式政策仍由 A26 独立审批。

## 11. 发布凭证与版本安全补充

| 冻结项 | 批准值 |
|---|---|
| 初始 revision 数量 | 1 |
| revision | 0001_reconciliation_runs |
| down_revision | None |
| 版本表 | public.alembic_version |

每个已发布 revision 文件必须纳入 SHA-256 发布凭证。按发布版本记录 revision、父版本、相对路径、文件字节哈希及对应发布工件。部署前使用受控发布凭证核对实际文件、完整父链及唯一 head。文件缺失、额外未批准版本、摘要不符或凭证不可验证时，在数据库写入前终止。不得用待验证目录重新生成的摘要替代原始发布凭证。已发布 revision 不得随意修改，修正通过另行审批的新 revision 表达。

新库初始化通过 upgrade 执行建表。旧库 baseline 接管仅在 A21 所有门禁通过后登记固定初始版本，不执行初始建表。禁止直接 stamp 未来版本跳过迁移，禁止手工改写、清空或重标版本记录掩盖结构漂移。相同版本号不能证明结构或数据相同，须分别验证。

初始 downgrade 不得破坏历史业务表、历史数据或关联序列。第 9 节的具体处理路径仍由 A26 独立审批，本决策未授予降级权限。本次归档不包含实际 revision 脚本或其发布凭证。

## 附录 A　第三轮验收映射与未编号候选场景

以下为对已批准 T01–T100 候选范围的架构映射及补充建议。

| 架构主题 | 已有测试范围 | 主要验收门禁 |
|---|---|---|
| A21 旧库识别 | T15–T30 | 非法结构拒绝写入 |
| A21 特殊差异 | T68–T77 | 特殊对象及未知结构拒绝接管 |
| A21 数据保护 | T17、T33、T86–T92 | 历史记录及恢复验证 |
| A22 初始版本链 | T01–T14 | 新库建表及唯一 revision |
| A22 重复执行 | T31–T39 | 结构正确、版本唯一 |
| A22 降级保护 | T49 | 不删除历史表 |
| A23 事务失败 | T40–T47 | 原子回滚及安全恢复 |
| A23 并发锁 | T55–T56 | 非并发执行及安全超时 |
| A23 连接生命周期 | T78–T85 | 共享连接、事务及锁 |
| Docker 启动保护 | T50–T54、T57–T58、T93–T100 | 迁移未成功时 API 禁止服务 |
| V1.1 回归 | T59–T67 | 既有业务契约保留 |

#### 建议追加的专项验收场景

以下内容尚未正式加入已批准的100项测试矩阵，不自行分配新的正式测试编号。

| 候选场景 | 所属设计 |
|---|---|
| `sql_practice` 在迁移前后保持原状 | A21 |
| 旧业务表接管前后 OID 一致 | A21 |
| 完整字段匹配但主键缺失时拒绝 | A21 |
| 相同表结构但数据库身份错误时拒绝 | A21 |
| Sequence 的两种 is_called 状态 | A21 |
| 已发布 revision 内容发生变化 | A22 |
| 两库 revision 相同但数据独立 | A22 |
| 初始化模式与旧库接管模式交叉误用 | A21/A22 |
| `stamp` 和 `upgrade` 使用同一物理事务 | A23 |
| 非事务性 Sequence 副作用保护 | A23 |
| 非授权入口尝试绕过迁移锁 | A23 |
| 在锁等待期间数据库结构发生变化 | A23 |

本轮没有执行上述测试。
