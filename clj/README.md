# clj · 售后1模块

智能小米电视机售后服务 Agent（售后1），负责人：clj。

## 目录结构（规划）

```text
clj/
├── backend/     # 售后1后端（Python + FastAPI），端口 8002
└── frontend/    # 独立调试前端（React + Vite + TS + AntD），端口 5175
```

## 负责内容

- 售后服务问答（退换货、保修政策、订单/售后流程等）
- 后端接口前缀：`/api/aftersale/*`
- 最终把页面迁移进 `final_frontend/` 侧边栏「售后1」入口

## 技术栈（与团队统一）

- 后端：Python 3.11 + FastAPI + Uvicorn + Pydantic
- 前端：React 18 + TypeScript + Vite + Ant Design 5 + React Router 6

## 接口约定

```text
POST /api/aftersale/chat
入参：{ "session_id": "会话ID", "message": "用户问题" }
出参：{ "answer": "回答", "module": "aftersale", "owner": "clj", "session_id": "会话ID" }
GET  /healthz   健康检查
```

## 启动约定

```bash
cd clj/backend  && uvicorn app:app --reload --port 8002
cd clj/frontend && npm run dev   # http://localhost:5175
```

## 待办

- [ ] 后端 Agent 实现（LLM + 售后政策知识库）
- [ ] 前端页面开发与联调
