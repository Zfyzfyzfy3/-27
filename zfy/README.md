# zfy · 售前智能导购模块

智能小米电视售前导购 Agent，负责人：zfy。

- **Agent 框架**：开源轻量框架 [smolagents](https://github.com/huggingface/smolagents)（`ToolCallingAgent` + `@tool`）
- **大模型**：DeepSeek `deepseek-chat`（OpenAI 兼容，function calling），可配置 API Key
- **系统提示词**：`app/prompts/system.md`（角色设定 + 工具使用规则 + 回复格式）
- **MySQL 工具**：`search_products` / `get_product_detail` / `compare_products`，直接查询 MySQL 商品库
- **商品数据**：MySQL 8.0（17 个系列 / 61 个真实在售尺寸 SKU，覆盖 2020–2027 款），无 API Key 或 Agent 异常时自动降级本地规则引擎
- **实现架构**：见 [ARCHITECTURE.md](./ARCHITECTURE.md)（总体架构、请求时序、数据模型、部署拓扑）

## 目录结构

```text
zfy/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI 入口（端口 8001）+ CORS
│   │   ├── router.py          # /api/presale/chat、/api/presale/products
│   │   ├── schemas.py         # 请求/响应模型
│   │   ├── config.py          # 读取 .env（DeepSeek + MySQL + Agent 配置）
│   │   ├── db.py              # SQLAlchemy + PyMySQL 连接管理
│   │   ├── kb.py              # 商品库查询：列表、单条、按条件筛选
│   │   ├── tools.py           # smolagents 工具：MySQL 检索 / 详情 / 对比
│   │   ├── agent_smol.py      # smolagents ToolCallingAgent 执行 + 结果解析
│   │   ├── agent.py           # 会话槽位记忆、追问逻辑、降级规则引擎
│   │   └── prompts/system.md  # Agent 系统提示词
│   ├── sql/init.sql           # 建库建表 + 61 条商品数据 + 元信息
│   ├── docker-compose.yml     # 本地测试用 MySQL 8.0 容器
│   ├── tests/test_chat.py     # 冒烟测试（含 MySQL 工具测试）
│   ├── requirements.txt
│   └── .env.example
└── frontend/                  # 售前独立调试前端（端口 5174）
    └── src/
        ├── App.tsx            # 对话界面 + 推荐商品卡片
        ├── api.ts             # POST /api/presale/chat
        ├── types.ts
        └── styles.css
```

## 技术栈

- 后端：Python 3.11 + FastAPI + Uvicorn + Pydantic + SQLAlchemy + PyMySQL
- Agent：smolagents 1.26+（ToolCallingAgent，OpenAIServerModel 对接 DeepSeek）
- 数据库：MySQL 8.0（utf8mb4），本地 Docker 启动测试实例（compose 带 healthcheck）
- 大模型：DeepSeek `deepseek-chat`（`https://api.deepseek.com/v1`，OpenAI 兼容，45s 超时、单次重试）
- 前端：React 18 + TypeScript + Vite + Ant Design 5（支持新对话、推荐卡片、数据来源展示）
- 详细架构与流程图：[ARCHITECTURE.md](./ARCHITECTURE.md)

## 本地 MySQL

```bash
cd zfy/backend
docker compose up -d          # 启动 gra-mysql（3306），首次自动执行 sql/init.sql

# 手动初始化 / 重置数据：
docker exec -i gra-mysql mysql -uroot -proot123 --default-character-set=utf8mb4 < sql/init.sql

# 核对数据
docker exec gra-mysql mysql -uroot -proot123 --default-character-set=utf8mb4 \
  -e "USE gra_tv; SELECT COUNT(*) FROM products;"
```

数据库/账号（默认值，可在 `.env` 覆盖）：

| 项 | 默认值 |
| --- | --- |
| host / port | `127.0.0.1` / `3306` |
| database | `gra_tv` |
| user / password | `gra` / `gra123456` |
| root 密码 | `root123` |

### 表结构

- `products`：`id`、`brand`、`series`、`model`、`size`、`price`、`price_low`、`price_note`、`panel`、`resolution`、`zones`、`peak_nits`、`refresh`、`color`、`memory`、`speaker`、`hdmi`、`os`、`highlights`(JSON)、`best_for`(JSON)、`release`、`source`
- `product_meta`：数据更新时间与来源说明

## 配置

```bash
cd zfy/backend
cp .env.example .env
# 填入 LLM_API_KEY（DeepSeek）；MySQL 默认值与本机测试库一致，可不用改
```

```ini
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=sk-你的deepseek密钥
LLM_MODEL=deepseek-chat
LLM_TIMEOUT=45
AGENT_MAX_STEPS=6

MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=gra
MYSQL_PASSWORD=gra123456
MYSQL_DATABASE=gra_tv
```

- 配置了 Key：走 smolagents Agent（DeepSeek 工具调用），失败自动降级为本地规则模板。
- 未配置 Key：直接走本地规则引擎（槽位抽取 + 商品打分 + 模板回复），接口离线可跑。

## Agent 设计

1. **系统提示词** `app/prompts/system.md`：限定「小米电视售前导购」角色；要求必须调用工具查询真实数据、不得编造型号价格；推荐格式为「系列 尺寸英寸（型号 Lxx）」；对比需给差异和结论。
2. **MySQL 工具**（`app/tools.py`，smolagents `@tool`）：
   - `search_products(size, max_price, series, keyword)`：按尺寸/预算/系列/关键词查询商品库，返回精简参数 JSON；
   - `get_product_detail(product_id)`：查询单个机型完整参数；
   - `compare_products(product_id_1, product_id_2)`：并排输出两款机型参数对比。
3. **执行流程**（`app/agent_smol.py`）：每轮新建 `ToolCallingAgent`，输入「已有需求摘要 + 上一轮推荐机型 + 本轮问题」；DeepSeek 自主多步调用工具后给出自然语言回答（`max_steps` 由 `AGENT_MAX_STEPS` 控制）。
4. **结构化输出**：从回答中的型号/系列+尺寸以及工具调用轨迹里解析出推荐的机型，映射回 MySQL 商品并生成前端推荐卡片（含推荐理由与来源）；解析不到时用规则候选兜底。
5. **多轮记忆**：`agent.py` 按 `session_id` 维护槽位（预算、尺寸、用途、关注系列、上一轮推荐 id），并注入每轮 Agent 输入。

## 启动

```bash
# 1. MySQL
cd zfy/backend && docker compose up -d

# 2. 后端
cd zfy/backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001

# 3. 前端独立调试页
cd zfy/frontend
npm install
npm run dev        # http://127.0.0.1:5174 ，已代理 /api/presale -> 8001
```

## 接口

### POST /api/presale/chat

```json
请求: { "session_id": "s1", "message": "预算3000元，55寸，主要看电影" }
响应: {
  "answer": "...",
  "module": "presale",
  "owner": "zfy",
  "session_id": "s1",
  "recommendations": [
    {
      "id": "xiaomi-s-2025-55",
      "series": "小米电视 S Mini LED 2025",
      "model": "L55MB-S",
      "size": 55,
      "price": 2999,
      "price_low": 2399,
      "tags": ["Mini LED", "408区分区", "4GB+64GB"],
      "reason": "..."
    }
  ],
  "sources": ["IT之家 / 百度百科 / 小米商城"]
}
```

### GET /api/presale/products

查询参数：`size`、`min_price`、`max_price`、`series`、`q`、`limit`（默认 100，对应 SQL 条件查询）。
`GET /api/presale/products/{id}` 查看单个机型详情。

### GET /healthz

返回 `{ "status": "ok", "module": "presale", "owner": "zfy", "llm_enabled": true, "agent": "smolagents", "db_ok": true }`。
数据库不可用时 `status` 为 `degraded`、`db_ok` 为 `false`。

## 商品数据

`sql/init.sql` 共 **61 个 SKU / 17 个系列**，覆盖 2020–2027 款在售与近期机型：

| 系列 | 尺寸（英寸） |
| --- | --- |
| 小米电视 S Pro Mini LED 2026 | 65 / 75 / 85 / 98 |
| 小米电视 S Mini LED 2026 | 55 / 65 / 75 / 85 / 100 |
| 小米电视 S Pro Mini LED 2025 | 65 / 75 / 85 / 100 |
| 小米电视 S Mini LED 2025 | 55 / 65 / 75 / 85 / 98 |
| 小米电视 S Mini LED 2024 | 55 / 65 / 75 / 85 |
| 小米电视 A 竞技版 | 55 / 65 / 75 |
| REDMI 电视 X 2026 | 55 / 65 / 75 / 85 / 98 |
| REDMI 智能电视 A Pro 2027 | 43 / 55 / 75 |
| REDMI 电视 MAX 2027 | 85 / 100 |
| REDMI 智能电视 A Pro 2026 | 43 / 50 / 55 / 65 / 75 |
| REDMI 电视 MAX 2026 | 85 / 100 |
| REDMI 智能电视 A Pro 2025 节能版 | 43 / 50 / 55 / 65 / 70 / 75 |
| REDMI 智能电视 A 2025款 | 50 / 55 / 65 |
| REDMI 智能电视 A 2025 节能版 | 32 / 43 / 50 / 55 / 65 / 70 / 75 |
| Redmi MAX 85 / 100 2025款 | 85 / 100 |
| Redmi MAX 98 | 98 |

数据来自小米商城/小米官网、IT之家、中关村在线、新浪科技、什么值得买等公开信息（采集于 2026-12）。`price` 为官方首发/日常参考价，`price_low` 为近期促销或国补后参考低价，实际以购买页面为准。早期已停产型号（如小米电视 ES/EA、大师 OLED 等）未收录。

## 测试

```bash
cd zfy/backend
# 需先启动 MySQL 并导入 sql/init.sql
python -m pytest tests -q
```

## 待办

- [ ] 迁入 `final_frontend/src/pages/Presale/`，用真实接口替换 mock
- [ ] 增加流式输出（SSE）
- [ ] 会话与消息持久化到 MySQL
