# -27 · 小米电视 Agent 智能客服系统

毕业设计项目：基于 Agent 的小米电视**售前**、**售后1**、**售后2** 智能问答系统。
三人协作，后端各写各的（Python），前端统一技术栈，最终拼接到统一前端应用。

## 分工与目录结构（规划）

```text
gra/
├── zfy/                    # 成员 zfy：售前模块
│   ├── backend/             # 售前后端，端口 8001，前缀 /api/presale
│   └── frontend/            # 独立调试前端，端口 5174
├── clj/                     # 成员 clj：售后1模块
│   ├── backend/             # 售后1后端，端口 8002，前缀 /api/aftersale
│   └── frontend/            # 独立调试前端，端口 5175
├── wgze/                    # 成员 wgze：售后2模块
│   ├── backend/             # 售后2后端，端口 8003，前缀 /api/repair
│   └── frontend/            # 独立调试前端，端口 5176
├── final_frontend/          # 最终拼接的统一前端（侧边栏：售前 / 售后1 / 售后2）
└── README.md
```

## 技术栈

### 后端（三人统一）

| 类别 | 选型 |
| --- | --- |
| 语言 | Python 3.11 |
| Web 框架 | FastAPI |
| ASGI 服务器 | Uvicorn |
| 数据校验 | Pydantic |
| 依赖管理 | requirements.txt（各模块独立维护） |
| Agent / LLM | 待定（LangChain / LangGraph 等，三人后续统一） |
| 知识库 / RAG | 待定（向量库与检索方案后续统一） |

### 前端（统一技术栈）

| 类别 | 选型 |
| --- | --- |
| 框架 | React 18 |
| 语言 | TypeScript |
| 构建工具 | Vite |
| UI 组件库 | Ant Design 5 |
| 路由 | React Router 6 |

## 模块与路由约定

`final_frontend` 侧边栏提供三个入口，分别对应三个独立页面与三个不同后端：

| 页面路由 | 菜单 | 接口前缀 | 后端端口 | 负责人 |
| --- | --- | --- | --- | --- |
| `/presale` | 售前 | `/api/presale/*` | 8001 | zfy |
| `/aftersale` | 售后1 | `/api/aftersale/*` | 8002 | clj |
| `/repair` | 售后2 | `/api/repair/*` | 8003 | wgze |
| - | 统一前端 | - | 5173 | 合并后共同维护 |

统一前端通过 Vite 代理按接口前缀把请求分发到对应成员的后端；各成员也可在独立调试前端（5174/5175/5176）单独联调自己的后端。

## 接口契约（约定）

三个模块统一实现：

```text
POST /api/<module>/chat
入参：{ "session_id": "会话ID", "message": "用户问题" }
出参：{ "answer": "回答", "module": "presale|aftersale|repair", "owner": "负责人", "session_id": "会话ID" }
GET  /healthz   健康检查
```

新增字段需三方与前端同步后再改。

## 协作约定

- 各自只改自己的 `zfy/`、`clj/`、`wgze/` 目录，互不冲突。
- 最终合并时，各自把页面迁移进 `final_frontend/src/pages/`，接口统一走 `src/api/`。
- 功能开发在特性分支上进行，提交到分支后提 MR，不直接推 main。
