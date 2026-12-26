# Order Reconciliation Engine V1.2.0 审批登记

本次人工审批日期为 2026-12-25。来源为用户在 V12-T02 第二轮架构审批、Draft R2 一致性核验及 GOV-05 / GOV-06 正式治理实施任务中的明确决定。本次日期不追溯为各历史事项的首次批准日期。

审批状态与执行状态分别记录。设计与测试范围的批准不授予实施、数据库访问或部署权限。下表的“—”表示本登记未作执行完成认定。

**A20 仍为 PENDING。未授权连接真实旧数据库或执行任何 SQL。**

## 已批准事项

| 编号 | 审批状态 | 执行状态 | 批准范围及限制 |
|---|---|---|---|
| A18-R2 | APPROVED | — | 独立处理 AGENTS.md 项目归属 |
| A03-R2 | APPROVED | — | 新库主键采用 BIGINT GENERATED ALWAYS AS IDENTITY，不推断旧库结构 |
| A17-R2 | APPROVED | — | 仅批准 M01–M60 只读检查方案，实际访问另见 A20 |
| A19 | APPROVED | — | T01–T100 候选验收范围，未授权编写或执行测试 |
| GOV-01 | APPROVED | — | 确认项目规则归属 |
| GOV-02 | APPROVED | — | 确认 Draft R2 的 12 节长期规则 |
| GOV-03 | APPROVED | — | 确认阶段化 SDD、TDD 和人工审批流程 |
| GOV-04 | APPROVED | — | 确认数据库、Docker 和 Git 安全限制 |
| GOV-05 | APPROVED | COMPLETED | 备份原件并以 Draft R2 覆盖根目录 AGENTS.md，已核验内容及受保护文件 |
| GOV-06 | APPROVED | COMPLETED | 创建并核验 docs/v1.2/APPROVALS.md |
| A21 | APPROVED | DESIGN_COMPLETED | [旧数据库结构兼容策略](A21_LEGACY_DATABASE_COMPATIBILITY.md)。2026-12-25 人工独立批准设计并归档，原状态 PENDING。实施状态为未授权、未实施。 |
| A22 | APPROVED | DESIGN_COMPLETED | [初始 revision 版本链](A22_ALEMBIC_REVISION_CHAIN.md)。2026-12-25 人工独立批准设计并归档，原状态 PENDING。实施状态为未授权、未实施。 |
| A23 | APPROVED | DESIGN_COMPLETED | [外部事务与 Advisory Lock 模型](A23_TRANSACTION_AND_ADVISORY_LOCK.md)。2026-12-25 人工独立批准设计并归档，原状态 PENDING。实施状态为未授权、未实施。 |
| A16-R2-R1 | APPROVED | DESIGN_COMPLETED | 2026-12-25 人工批准[测试设计修订稿](A16-R2-R1_TEST_SCOPE.md)，2026-12-26 确认范围冻结并归档。实施未授权，测试未执行。 |
| SQLAlchemy 2.x 独立适配器 GREEN | APPROVED | COMPLETED | 2026-12-26 [人工验收](SQLALCHEMY_ADAPTER_GREEN_ACCEPTANCE.md)通过。仅限首批 12 项离线适配器测试及冻结回归。原有 20 项未编号候选、其余 30 项适配器候选和 A25–A33 均保持 PENDING。 |

### A16-R2-R1 测试设计与范围冻结

[原始报告](A16-R2_TEST_SCOPE.md)与修订稿分别保留提交时的状态。修订部分以 R1 为准，历史 PENDING 以本登记的后续决定为准。A16-R2 的测试文件增量修改仍待审批。

- 并发事务采用 READ COMMITTED。获取事务级 Advisory Lock 后独立重查版本与结构，禁止复用锁前快照或 Inspector 缓存。第二进程须观察第一进程的已提交结果，版本和结构均匹配才可 NOOP。
- Sequence 状态独立核验。普通事务回滚不能证明序列值恢复，禁止以 nextval、setval 或试插入验证安全性。
- T05 从项目根目录以 unittest discovery 收集 `tests/migration` 下的 `test_*.py`。历史记录为六个原始方法全部被发现，仅证明可收集。本次未运行发现、RED、GREEN 或其他测试。
- A19 的 T01–T100 候选验收体系保持不变。未获批编号及未编号补充场景仍为候选，不新增、重排或转正。仅批准设计和范围冻结，未授权代码修改、测试执行、依赖安装、数据库访问、迁移、Docker 或部署。

## 保持待审批的事项

沿用第二轮架构评审编号和后续人工决定。本次未授权执行下列事项。

| 编号 | 审批状态 | 执行状态 | 事项 |
|---|---|---|---|
| A16-R2 | PENDING | — | 现有迁移测试文件增量扩展 |
| A20 | PENDING | 未授权、未执行 | 实际旧数据库只读核验 |
| A24 | PENDING | — | 依赖安装与锁定 |
| A25 | PENDING | — | 隔离 PostgreSQL 测试环境 |
| A26 | PENDING | — | 初始 downgrade 策略 |
| A27 | PENDING | — | 部署成功资格机制 |
| A28 | PENDING | — | 数据库实例身份验证 |
| A29 | PENDING | — | 维护窗口 |
| A30 | PENDING | — | 备份及恢复验收 |
| A31 | PENDING | — | RPO 与 RTO |
| A32 | PENDING | — | 数据库权限分离 |
| A33 | PENDING | — | 正式旧数据库迁移 |
