# Order Reconciliation Engine

**AI-Assisted Backend Engineering & MCP Integration**

[![Python Tests](https://github.com/boniyu112-del/order-reconciliation-engine/actions/workflows/python-tests.yml/badge.svg)](https://github.com/boniyu112-del/order-reconciliation-engine/actions/workflows/python-tests.yml)

Compare order amounts, flag mismatches, and retrieve saved reconciliation runs. Codex can run the comparison in memory through MCP. FastAPI also exposes the same Python core to HTTP clients and can persist results in PostgreSQL.

**V1.1 review** -- CONDITIONAL PASS / **Production release** -- NOT APPROVED

## Engineering results

| Version | Recorded result | Verification scope |
| --- | ---: | --- |
| V1.1 | **117/117** | Automated tests on Windows with Python 3.13.14 |
| V1.1 | **3/3** | Real Codex MCP tool calls using local services and simulated orders where applicable |
| V1.1 | **15/15** | Windows benchmark measurements below 5 seconds each |
| V1.1 | **8/8** | Local Docker security regression checks |
| V1.1 | **6/6** | HTTP API key authentication checks |
| V1.2 feature branch | **21/21** | Offline tests covering 12 SQLAlchemy adapter cases and 9 migration contract cases |

Earlier verification covered 69 passing V1.0 regression tests and SHA-256 checks of 14 V1.0 snapshot files.

## V1.2 case study

[Safe Database Migration -- English engineering case study](https://github.com/boniyu112-del/order-reconciliation-engine/blob/feature/v1.2.0-database-migrations/case-studies/SAFE_DATABASE_MIGRATION.md)

The V1.2 milestone covers offline acceptance of the **SQLAlchemy 2.x** metadata adapter only. It checks a fixed five-column projection and converts rows to tuples while leaving transaction control with the caller. Real database migration, Alembic execution, adoption of an existing database, and production deployment remain **NOT APPROVED**.

## V1.1 architecture

```mermaid
flowchart TD
    Codex[Codex] --> Client[MCP Client]
    Client -->|Local STDIO| Server["MCP Server / history_candidate"]
    Server -->|calculate_reconciliation| Core["Python Core / reconcile_orders"]
    Server -->|get_reconciliation_history / authenticated GET| API[FastAPI]
    HTTP[HTTP clients] --> API
    API -->|Compare orders| Core
    API -->|Save or fetch a run| Store[Reconciliation store]
    Store -->|Database connection| DB[(PostgreSQL 17)]
```

The MCP server answers `get_server_info` locally. Its history tool reads a saved result through the API. Only the API persistence path uses the database store.

## AI application engineering

- **Tool design.** Expose deterministic Python calculations to Codex and keep authenticated history access behind the API. The [MCP acceptance report](docs/MCP_ACCEPTANCE_REPORT.md) records what the agent actually returned.
- **AI-assisted development.** Codex assisted with implementation, debugging, and documentation. Human reviewers approved the scope and evaluated the execution evidence at each acceptance gate.
- **SDD and TDD.** Specification-driven development (SDD) links requirements to tasks and acceptance criteria. Test-driven development (TDD) uses failing cases to guide implementation and frozen tests to guard against regressions.

## MCP integration

The 117 tests comprise 81 original V1.1 core tests, 23 API and database extension tests and 13 MCP tests. The first two groups formed the previous 104-test baseline.

Codex Agent requests tools through an MCP Client. The client starts the local MCP Server (`mcp_server.history_candidate`) over STDIO. All three real Agent calls succeeded with simulated orders where applicable.

| Tool | Observed result |
| --- | --- |
| `get_server_info` | V1.1, read-only, ready |
| `calculate_reconciliation` | In-memory comparison, net difference 15 |
| `get_reconciliation_history` | Local API lookup, record 11, net difference 10 |

Both comparisons reported amount mismatches. Production deployment remains **NOT APPROVED**.

## Docker API Deployment

The project includes a locally verified Docker API deployment.

- FastAPI REST API
- PostgreSQL 17 persistence
- API Key authentication
- Docker Compose orchestration
- Non-root API container
- Read-only root filesystem
- Localhost-only API and database ports

Historical Docker API integration results:

- Python automated tests: 104/104 PASS (pre-MCP Docker baseline)
- HTTP authentication checks: 6/6 PASS
- Hardened Docker regression: 8/8 PASS
- PostgreSQL read/write integration: PASS
- API restart and historical record recovery: PASS

Deployment guide:

[Docker Deployment Guide](docs/DEPLOYMENT.md)

Deployment scope: verified local environment only.
Production release remains NOT APPROVED.

## Documentation

- [MCP 使用指南](docs/MCP_GUIDE.md)
- [MCP 阶段验收报告](docs/MCP_ACCEPTANCE_REPORT.md)

- [PRD](docs/v1.1/PRD.md)
- [SPEC](docs/v1.1/SPEC.md)
- [PLAN](docs/v1.1/PLAN.md)
- [TASKS](docs/v1.1/TASKS.md)
- [Final Acceptance Report](docs/v1.1/V11_FINAL_ACCEPTANCE_REPORT.md)

## 中文介绍

本项目是基于 Python 的订单对账引擎，采用 SDD、TDD 和 AI 辅助开发流程。

V1.1 已通过 117 项自动化测试，并完成性能验证、独立评审和快照恢复演练。

当前工程验收结果为 CONDITIONAL PASS，尚未批准生产发布。

## Quick Start / 快速开始

### Requirements / 环境要求

- Python 3.13
- Windows (verified environment)
- Git (optional, for cloning)

The core uses the Python standard library. Run the full suite in the prepared project virtual environment with API, database and MCP dependencies available.

### Clone the Repository / 克隆项目

```powershell
git clone https://github.com/boniyu112-del/order-reconciliation-engine.git
cd order-reconciliation-engine
```

### Run Automated Tests / 运行自动化测试

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Verified result:

- 117 tests passed
- Exit code: 0
- Python 3.13.14 on Windows

### Run Performance Benchmark / 运行性能测试

```powershell
.\.venv\Scripts\python.exe -B -S -m tests.benchmark_orders
```

Latest verified benchmark:

| Scenario | Runs | Maximum duration |
|---|---:|---:|
| A | 5 | 0.0943 s |
| B | 5 | 0.5429 s |
| C | 5 | 0.1371 s |

All 15 measurements passed the verification checks and remained below the 5-second acceptance threshold.

Performance measurements are environment-dependent and are not guaranteed on other machines.

## Project Structure / 项目结构

```text
order-reconciliation-engine/
|-- README.md
|-- AGENTS.md
|-- src/
|   |-- reconciliation.py          # Deterministic comparison
|   |-- reconciliation_store.py    # Save and retrieve runs
|   `-- database.py                # PostgreSQL connections
|-- api/main.py                    # FastAPI routes and authentication
|-- mcp_server/
|   |-- server.py                  # Server information
|   `-- history_candidate.py       # Three-tool STDIO server
|-- Dockerfile
|-- Dockerfile.api.candidate
|-- compose.yaml
|-- compose.api.candidate.yaml
|-- tests/                         # Selected test and benchmark files
|   |-- test_orders.py
|   |-- test_reconciliation.py
|   |-- test_api_auth.py
|   |-- test_reconciliation_store.py
|   |-- test_mcp_calculation.py
|   |-- test_mcp_server.py
|   `-- benchmark_orders.py
`-- docs/
    |-- CHANGE_REQUEST.md
    |-- DEPLOYMENT.md
    |-- MCP_GUIDE.md
    |-- MCP_ACCEPTANCE_REPORT.md
    `-- v1.1/                      # PRD, SPEC, PLAN, TASKS and acceptance report
```

## Engineering Evidence / 工程验证

This portfolio project demonstrates:

- Specification-driven development (SDD)
- Test-driven development (TDD) methodology
- AI-assisted Python engineering
- Automated regression testing
- Deterministic behavior verification
- SHA256-based snapshot integrity verification
- Independent engineering review
- Snapshot recovery rehearsal

**Review status: CONDITIONAL PASS.**

Historical RED/GREEN execution logs and a real JavaScript consumer integration test remain outstanding evidence limitations. The project is not approved for production deployment.

---

## 中文说明

本项目展示从需求定义、技术规格、Python 实现、自动化测试到独立工程评审的完整开发流程。

项目已经在 Windows + Python 3.13.14 环境下完成117项自动化测试及15次性能测量验证。

核心价值不仅在于实现订单对账功能，还在于通过 SDD、TDD、Git 版本控制、SHA256 校验及独立评审提高软件开发过程的可追溯性与可验证性。

**当前状态：工程验收 CONDITIONAL PASS，尚未批准生产发布。**
