# Order Reconciliation Engine V1.1

[![Python Tests](https://github.com/boniyu112-del/order-reconciliation-engine/actions/workflows/python-tests.yml/badge.svg)](https://github.com/boniyu112-del/order-reconciliation-engine/actions/workflows/python-tests.yml)

Python | SDD | TDD | AI-Assisted Development

A Python-based order reconciliation engine developed using structured software engineering practices.

## Engineering Results

- V1.1: 117 automated tests passed
- V1.0: 69 regression tests passed
- 15 Windows performance measurements verified
- 14 V1.0 snapshot files verified using SHA256
- Independent review: CONDITIONAL PASS
- Production release: NOT APPROVED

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
├── README.md
├── AGENTS.md
├── src/
│   └── reconciliation.py
├── tests/
│   ├── test_orders.py
│   ├── test_reconciliation.py
│   └── benchmark_orders.py
└── docs/
    ├── CHANGE_REQUEST.md
    └── v1.1/
        ├── PRD.md
        ├── SPEC.md
        ├── PLAN.md
        ├── TASKS.md
        └── V11_FINAL_ACCEPTANCE_REPORT.md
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
