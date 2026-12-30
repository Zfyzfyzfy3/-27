# zfy · 售前智能导购模块 实现架构

> 本文档描述售前模块（zfy）的代码组织、Agent 编排、数据流与部署拓扑。
> 图表使用 Mermaid 语法，GitHub / VS Code / Typora 可直接渲染。

## 1. 技术栈总览

| 层 | 选型 |
| --- | --- |
| 前端 | React 18 + TypeScript + Vite + Ant Design 5（独立调试端口 5174，最终合并进 `final_frontend`） |
| 接入层 | FastAPI + Uvicorn（端口 8001，前缀 `/api/presale`） |
| Agent 编排 | 开源框架 smolagents 1.26（`ToolCallingAgent` + `@tool`） |
| 大模型 | DeepSeek `deepseek-chat`（OpenAI 兼容接口，function calling） |
| 提示词 | `app/prompts/system.md`（角色 / 工具使用规则 / 回答格式） |
| 工具 | 3 个 MySQL 工具：商品检索、机型详情、机型对比 |
| 数据访问 | SQLAlchemy 2 + PyMySQL（连接池 + `pool_pre_ping`） |
| 数据库 | MySQL 8.0（`gra_tv`：`products` 61 条真实机型 / `product_meta`） |
| 降级 | 无 API Key 或 Agent 异常 → 本地规则引擎（槽位抽取 + 打分排序 + 模板回复） |

## 2. 总体架构

```mermaid
flowchart LR
    subgraph FE["前端层"]
        F1["zfy/frontend 独立调试页<br/>React + Vite + AntD<br/>:5174"]
        F2["final_frontend 售前入口<br/>(后续合并替换 mock)"]
    end

    subgraph API["接入层 FastAPI :8001"]
        R1["POST /api/presale/chat"]
        R2["GET /api/presale/products"]
        R3["GET /api/presale/products/{id}"]
        R4["GET /healthz"]
    end

    subgraph CORE["业务编排层"]
        A1["agent.py<br/>槽位解析 · 会话记忆<br/>追问/对比/降级规则"]
        A2["agent_smol.py<br/>smolagents 执行<br/>推荐解析 · 结果清洗"]
    end

    subgraph AGENT["Agent 运行时"]
        TCA["ToolCallingAgent<br/>system prompt + function calling"]
        DS["DeepSeek API<br/>deepseek-chat"]
    end

    subgraph TOOLS["MySQL 工具层 app/tools.py"]
        T1["search_products<br/>尺寸/预算/系列/关键词检索"]
        T2["get_product_detail<br/>单机型完整参数"]
        T3["compare_products<br/>两款机型并排对比"]
    end

    subgraph DATA["数据层"]
        KB["kb.py<br/>SQL 查询与条件过滤"]
        DB[("MySQL 8.0 gra_tv<br/>products 61 行<br/>product_meta")]
    end

    F1 -->|"fetch /api/presale/*"| R1
    F2 -.->|代理 /api/presale| R1
    F1 --> R2
    R1 --> A1
    R2 --> KB
    R3 --> KB
    R4 --> KB
    A1 -->|有 API Key| A2
    A1 -->|无 Key / 异常| RULE["规则引擎<br/>_select_candidates + 模板"]
    A2 --> TCA
    TCA <-->|多步 tool call| DS
    TCA --> T1 & T2 & T3
    T1 --> KB
    T2 --> KB
    T3 --> KB
    KB --> DB
    RULE --> KB
    A1 -->|会话槽位 内存 dict| MEM[("SlotState<br/>session_id 维度")]
```

**文字版简图**

```text
浏览器(5174) ──HTTP──> FastAPI(/api/presale, 8001) ──> agent.answer()
                                                          │
                                ┌─────────────────────────┴─────────────────────────┐
                                │ 有 DeepSeek Key                                    │ 无 Key / 异常
                                ▼                                                    ▼
                     agent_smol (smolagents ToolCallingAgent)                 本地规则引擎
                                │ 多步 function calling                             │ 槽位 + 打分排序 + 模板
                                ▼                                                    │
                     DeepSeek API ──tool_call──> tools.py (3 个工具)               │
                                                      │                              │
                                                      ▼                              ▼
                                             kb.py ──SQLAlchemy──> MySQL 8.0 (gra_tv)
```

## 3. 目录与模块职责

```text
zfy/
├── ARCHITECTURE.md            # 本架构文档
├── README.md                  # 使用说明
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口、CORS、/healthz（含 db_ok）
│   │   ├── router.py          # 4 个 HTTP 接口
│   │   ├── schemas.py         # Pydantic 请求/响应模型
│   │   ├── config.py          # .env 读取：DeepSeek / MySQL / Agent 参数
│   │   ├── db.py              # SQLAlchemy Engine 与 query_all/query_one
│   │   ├── kb.py              # 商品库查询与 JSON 字段归一化
│   │   ├── tools.py           # smolagents @tool：3 个 MySQL 工具
│   │   ├── agent_smol.py      # Agent 构建/执行、推荐解析、答案清洗
│   │   ├── agent.py           # 槽位解析、会话记忆、追问/对比、规则降级
│   │   └── prompts/system.md  # 导购 System Prompt
│   ├── sql/init.sql           # 建库建表 + 61 条商品数据 + 元信息
│   ├── docker-compose.yml     # 本地 MySQL 8.0（带 healthcheck）
│   ├── tests/test_chat.py     # 接口/工具/槽位解析 测试
│   ├── requirements.txt
│   └── .env.example
└── frontend/                  # 售前独立调试前端（5174）
    └── src/
        ├── App.tsx            # 对话、推荐卡片、来源展示、新对话
        ├── api.ts             # POST /api/presale/chat
        ├── types.ts           # 前后端数据类型
        └── styles.css
```

| 模块 | 职责 |
| --- | --- |
| `agent.py` | 入口编排；从用户输入抽取槽位（预算/尺寸/用途/系列）并按 `session_id` 合并为会话状态；信息不足时先追问；有 Key 时交给 `agent_smol`，否则走本地规则（规则模式含机型/尺寸对比） |
| `agent_smol.py` | 每轮创建 `ToolCallingAgent`，注入 `system.md` + 会话摘要 + 上一轮推荐机型；采集工具调用轨迹，结合回答中出现型号/系列+尺寸解析出推荐卡片、理由与来源；清洗模型输出中的 Markdown 符号 |
| `tools.py` | 暴露给 LLM 的 3 个 MySQL 工具，全部走参数化 SQL；`search_products` 额外返回 `within_budget` 供模型判断预算是否可满足 |
| `kb.py` / `db.py` | 商品列表、单条、条件过滤；`os` 列别名映射为 `system`，JSON 字段解析为数组 |
| `router.py` | `/chat`、`/products`（支持 `size/min_price/max_price/series/q/limit`）、`/products/{id}`、`/healthz` |
| 前端 `App.tsx` | 对话气泡、推荐机型卡片、数据来源、输入中动画、快捷问题、新对话（重置 session_id） |

## 4. 请求时序（有 API Key，Agent 模式）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant FE as 前端 (5174)
    participant API as FastAPI /chat
    participant AG as agent.py
    participant SM as agent_smol.py
    participant TCA as smolagents ToolCallingAgent
    participant DS as DeepSeek API
    participant TL as tools.py (MySQL 工具)
    participant DB as MySQL gra_tv

    U->>FE: 输入问题
    FE->>API: POST /api/presale/chat {session_id, message}
    API->>AG: answer(req)
    AG->>AG: 槽位解析 + 合并会话 SlotState
    alt 无任何需求信息且非知识类问题
        AG-->>FE: 追问预算/距离/用途（不调用 LLM）
    else 信息足够
        AG->>SM: run_chat(状态摘要, 问题, 上一轮推荐, 兜底候选)
        SM->>TCA: 新建 Agent 并 run(task)
        loop 1~N 步（AGENT_MAX_STEPS，默认 6）
            TCA->>DS: messages + tools schema
            DS-->>TCA: tool_call(search_products / compare_products / get_product_detail)
            TCA->>TL: 调用工具
            TL->>DB: 参数化 SELECT
            DB-->>TL: 商品行
            TL-->>TCA: 精简 JSON 结果
        end
        TCA->>DS: 汇总工具结果生成回答
        DS-->>TCA: final_answer
        TCA-->>SM: RunResult(output + steps 轨迹)
        SM->>SM: 清洗答案；从回答与轨迹解析推荐机型/理由/来源
        SM-->>AG: ChatResponse
        AG->>AG: 更新 state.last_ids（供下一轮“这两款对比”）
        AG-->>FE: ChatResponse（answer + recommendations + sources）
    end
    FE-->>U: 渲染回答气泡、推荐卡片、数据来源
```

**降级路径**：未配置 `LLM_API_KEY`、或 Agent 调用抛异常（超时 / 解析失败 / 工具错误）时，`agent.py` 捕获异常并记录日志，自动走本地规则引擎：
- 商品检索打分：`_select_candidates()`（系列 → 尺寸 → 预算过滤，再按尺寸匹配、预算、用途、性价比、分区数打分）；
- 规则推荐：`_rule_reply()` 输出 Top3 与参数亮点；
- 对比：`_rule_compare()` 对两款机型输出参数差异与结论；
- 返回结构保持完全一致，前端无感知。

## 5. 会话状态与多轮记忆

```text
SlotState (按 session_id 存在进程内存 dict，LRU 上限 2000)
├── budget    : int | None          # 预算上限（元）
├── size      : int | None          # 尺寸（英寸）
├── usages    : list[str]           # 游戏/观影/小空间/性价比/画质/巨幕/老人小孩
├── series    : list[str]           # s_pro / s / x / a_pro / a / max
└── last_ids  : list[str]           # 上一轮推荐机型 id（用于“这两款对比”）
```

- 每轮把 `SlotState` 摘要 + 上一轮推荐机型 id 作为 task 上下文注入 Agent，实现跨轮记住预算/尺寸/偏好；
- 用户说「重新选 / 换个需求 / 清空」会重置槽位；
- 输入解析支持：「4000 元 / 4 千 / 预算 3000 左右 / 4000-5000 / 55-65寸 / 2026 款」（过滤年份误识别）、「红米电视 X」等系列写法。

## 6. 数据模型（MySQL `gra_tv`）

```mermaid
erDiagram
    PRODUCTS {
        varchar id PK "如 xiaomi-s-2026-65"
        varchar brand "小米 / REDMI"
        varchar series "系列名，如 小米电视 S Mini LED 2026"
        varchar model "型号，如 L65MC-S"
        int size "尺寸(英寸)"
        int price "参考价(元)"
        int price_low "近期补贴参考低价(元)"
        varchar price_note "价格说明"
        varchar panel "背光/面板"
        varchar resolution "分辨率"
        int zones "背光分区数"
        int peak_nits "峰值亮度 nits"
        varchar refresh "刷新率"
        varchar color "色域/色准"
        varchar memory "内存+存储"
        varchar speaker "音响"
        varchar hdmi "HDMI 接口"
        varchar os "操作系统(对外别名 system)"
        json highlights "亮点列表"
        json best_for "适合场景列表"
        varchar release "上市时间"
        varchar source "数据来源"
    }
    PRODUCT_META {
        varchar k PK "updated / source_note"
        varchar v "值"
    }
```

数据规模：**61 个 SKU / 17 个系列**（2020–2027 款在售与近期机型），初始化脚本 `sql/init.sql`；Docker 首次启动自动导入。

## 7. HTTP 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/presale/chat` | 导购对话；入参 `{session_id, message}`；返回 `{answer, module, owner, session_id, recommendations[], sources[]}` |
| GET | `/api/presale/products` | 查询参数 `size / min_price / max_price / series / q / limit(默认100)`，返回 `{total, items, meta}` |
| GET | `/api/presale/products/{id}` | 单机型详情，不存在返回 404 |
| GET | `/healthz` | 返回 `status(ok/degraded)、llm_enabled、agent、db_ok` |

## 8. 部署与运行拓扑

```text
┌──────────────────────── 本机 / 单机开发环境 ─────────────────────────┐
│                                                                      │
│  final_frontend :5173 ──proxy /api/presale──┐                        │
│  zfy/frontend   :5174 ──proxy /api/presale──┼──> FastAPI :8001       │
│                                             │      │                 │
│                                             │      ├─> DeepSeek API (HTTPS)
│                                             │      │                 │
│                                             │      ▼                 │
│                                             └─> MySQL :3306 (docker) │
│                                                  gra-mysql 容器      │
└──────────────────────────────────────────────────────────────────────┘
```

- 启动 MySQL：`cd zfy/backend && docker compose up -d`（首次自动执行 `sql/init.sql`）；
- 启动后端：`uvicorn app.main:app --reload --port 8001`；
- 启动前端：`cd zfy/frontend && npm run dev`（5174）；
- 配置：`cp .env.example .env` 填 `LLM_API_KEY`，MySQL 默认值可直接用。

## 9. 关键设计决策与已做的打磨

1. **Agent 与业务分层**：`agent_smol.py` 只负责「调用框架 + 解析结果」，槽位/会话/降级都留在 `agent.py`，更换 Agent 框架或模型不影响接口与前端。
2. **推荐卡片结构化**：DeepSeek 输出自然语言，后端从回答中的「型号 / 系列+尺寸」以及工具调用轨迹（`RunResult.steps`）双路解析推荐机型，映射回 MySQL 生成卡片，避免要求模型输出严格 JSON 导致的解析失败。
3. **真实数据驱动**：所有型号、价格、参数只来自 MySQL 工具返回，system prompt 明确禁止编造；工具返回的 `within_budget` 字段帮助模型判断预算满足情况。
4. **稳定降级**：任何 Agent 异常自动回退规则引擎；`/healthz` 同时暴露 `llm_enabled` 与 `db_ok`，方便排查。
5. **超时与重试**：`OpenAIServerModel` 注入 `timeout=LLM_TIMEOUT`、`max_retries=1`，避免模型接口卡死拖住请求。
6. **输出清洗与体验**：去除模型偶发的 Markdown 加粗/标题符号；前端支持「新对话」重置会话、展示数据来源。
7. **槽位解析鲁棒性**：支持预算范围/「左右」/「4 千」写法，过滤「2026 款」年份误判，补齐「红米电视 X」等系列识别。
8. **会话淘汰**：`session_id` 维度内存状态采用访问即续期（类 LRU），上限 2000，避免长跑内存增长。
9. **工具安全**：全部 SQL 使用参数绑定；`limit` 上限 100；`min_price/max_price` 服务端过滤。

## 10. 后续优化方向

- [ ] 会话与消息持久化到 MySQL（当前进程内存，重启/多 worker 会丢）
- [ ] SSE 流式输出（打字机效果）
- [ ] 非结构化知识（评测、安装、常见问题）接入 RAG 向量检索
- [ ] 商品价格定时更新任务 / 简单管理接口
- [ ] 接口鉴权与限流（部署到公网时）
- [ ] LLM 调用的 mock 化集成测试（当前测试覆盖无 Key 规则链路与工具层）
- [ ] 合并进 `final_frontend/src/pages/Presale/` 统一入口
