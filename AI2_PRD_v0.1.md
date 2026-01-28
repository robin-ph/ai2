# Product Requirement Document: AI² (The Silent Manager)

**Version:** 0.1 (MVP)
**Date:** 2026-01-28
**Status:** Draft / Ready for Dev
**Platform:** Telegram Bot

---

## 1. 产品概述 (Product Overview)

**AI²** 是一个基于 Telegram 的自动化软件开发代理系统，旨在通过"AI 监督 AI"的架构，实现低人工干预的高质量代码开发。

系统核心理念是将用户从繁琐的 "Accept/Reject" 决策中解放出来，用户仅需关注 **战略目标（里程碑）** 和 **定期汇报（例会）**，具体的编码、测试、纠错由 AI 内部闭环完成。

### 核心价值
* **去官僚化：** 消除每一步操作的确认弹窗，用"预授权 + 结果验收"替代。
* **静默工作：** 除非达到里程碑或触发例会，否则不打扰用户。
* **质量闭环：** 引入 Tester 角色，通过 TDD (测试驱动开发) 保证代码质量。

---

## 2. 系统角色 (Core Roles)

所有角色共用一个 LLM API (推荐 Claude 3.5 Sonnet 或 4.5 Opus)，但在 LangGraph 中拥有不同的 System Prompt 和权限配置。

| 角色 | 职责描述 | 权限/工具 |
| :--- | :--- | :--- |
| **Supervisor**<br>(大脑/网关) | **管理者**。负责拆解需求、制定里程碑、主持例会。它是唯一能决定是否"打扰"用户的角色。 | - Read/Write State<br>- Web Search (受限)<br>- **Master Decision** |
| **Worker**<br>(手脚) | **执行者**。负责编写业务代码、修复 Bug。处于"断网"状态，仅依赖上下文和本地文件。 | - Write Code (Sandbox)<br>- Read Files |
| **Tester**<br>(质检/蓝军) | **找茬者**。不看业务代码，仅根据需求文档 (`SPECS.md`) 编写测试用例或生成攻击性数据。 | - Write Tests (Sandbox)<br>- Run Tests |

---

## 3. 功能需求 (Functional Requirements)

### 3.1 用户交互 (Telegram Interface)

Bot 需支持以下指令和交互方式：

* **指令集：**
    * `/new [需求描述]`：初始化新项目。Supervisor 分析后返回里程碑计划。
    * `/status`：强制获取当前状态报告（含当前里程碑、测试通过率、预算消耗）。
    * `/stop`：紧急熔断，立即杀掉后台所有线程。
    * `/interval [分钟]`：修改强制例会的时间间隔（默认 60 分钟）。
* **文件交互：**
    * 支持接收 `.txt`, `.py`, `.md` 文件作为项目上下文。
    * 支持发送 `.zip` 或代码文件给用户进行最终交付。
* **按钮交互 (Inline Keyboard)：**
    * 用于决策节点：`[批准]`, `[修改]`, `[继续执行]`, `[终止]`。

### 3.2 核心工作流 (The Workflow)

#### A. 规划阶段 (Planning Phase)
1.  用户输入需求。
2.  Supervisor 生成 **里程碑列表 (Milestones)**，例如：`[M1: 核心逻辑, M2: 数据库接入, M3: API接口]`。
3.  用户在 TG 确认计划。

#### B. 闭环开发阶段 (The Autonomous Loop)
1.  **TDD 启动：** Tester 根据当前里程碑生成 `test_suite.py`。
2.  **编码循环：**
    * Worker 编写/修改代码。
    * **系统自动执行** `pytest test_suite.py` (无需人工介入)。
    * **Pass:** 自动流转到 Checkpoint。
    * **Fail:** 错误日志回传给 Worker，Worker 自我修正。
3.  **熔断机制：** 单个 Loop 重试超过 **15 次** 仍未通过测试，Supervisor 暂停任务并呼叫人工介入。

#### C. 管控机制 (Control Mechanisms)
1.  **里程碑交付：** 当一个里程碑的所有测试通过时，Supervisor 暂停，向 TG 推送交付报告和代码文件，等待用户点击 `[进入下一阶段]`。
2.  **强制例会 (Mandatory Stand-up)：**
    * 设定定时器（如每 60 分钟）。
    * 时间一到，无论当前在做什么，Supervisor 必须挂起任务。
    * 向 TG 推送 **状态简报**（进度、阻碍、预算）。
    * 用户确认后继续。

### 3.3 安全与环境 (Safety & Infrastructure)

* **沙箱环境：** 所有 AI 生成的代码必须在 **Docker 容器** 或 **E2B Sandbox** 中运行，严禁在宿主机直接执行。
* **网络策略：**
    * **Worker:** 默认禁止联网 (Allowlist: None)。
    * **Supervisor:** 允许联网查阅文档 (Allowlist: docs.python.org, github.com 等)。
* **预算控制：** 每个 Session 设置 Token/Cost 上限（如 $2.00），防止死循环造成的资金损失。

---

## 4. 技术架构 (Technical Stack)

* **LLM Provider:** Anthropic API (Claude 3.5 Sonnet / 4.5 Opus)
    * *Note:* 需利用 Prompt Caching 降低长 Context 成本。
* **Orchestration:** **LangGraph**
    * 使用 StateGraph 管理循环与状态。
    * 使用 `SqliteSaver` 进行持久化存储（支持暂停/恢复）。
* **Backend:** Python 3.11+ (FastAPI)
* **Interface:** `python-telegram-bot` (Async Mode)
* **Sandbox:** E2B Code Interpreter SDK (推荐) 或 Local Docker
* **Database:** SQLite (存储会话状态和 Checkpoints)

---

## 5. 开发路线图 (Development Roadmap)

### Phase 1: 基础设施 (Day 1)
* [ ] 申请 Telegram Bot Token。
* [ ] 搭建 Python 本地服务，打通 TG Webhook (Hello World)。
* [ ] 配置 LangGraph 基础图结构和 SQLite 存储。
* [ ] 跑通 E2B 沙箱环境，实现"AI 写代码 -> 运行 -> 获取结果"的链路。

### Phase 2: 核心闘环 (Day 2-3)
* [ ] 实现 Supervisor / Worker / Tester 的 System Prompts。
* [ ] 构建 LangGraph 循环：`Code -> Test -> Fix -> Loop`。
* [ ] 实现 TDD 逻辑：测试不通过不准往前走。

### Phase 3: 交互与管控 (Day 4-5)
* [ ] 实现"里程碑规划"逻辑。
* [ ] 实现"强制例会"的时间检查逻辑 (`interrupt_before`)。
* [ ] 完善 TG 消息推送格式（Markdown 渲染、文件发送）。

### Phase 4: 测试与交付 (Day 6)
* [ ] 实战测试：开发一个贪吃蛇游戏。
* [ ] 验证异常处理：断网、死循环、API 超时。
* [ ] 编写 `README.md` 和部署脚本。

---

## 6. 附录：核心 Prompt 设定 (Draft)

**Supervisor:**
> "你是项目经理。你的职责不是写代码，而是根据 `SPECS.md` 审核 Worker 的产出。只有当 Tester 的测试全部通过，且代码符合规范时，你才能 Approve。如果时间超过了 {interval} 分钟，你必须立刻停止工作向用户汇报。"

**Worker:**
> "你是高级 Python 工程师。你**没有联网权限**。你的唯一任务是编写能通过 `test_suite.py` 的代码。如果报错，分析 Traceback 并自我修正，不要问人类。"

**Tester:**
> "你是 QA 工程师。你的任务是根据需求文档编写极具攻击性的测试用例。如果 Worker 的代码有逻辑漏洞（如除以零、空输入），你的测试必须能让它报错。"
