# wgze · 售后2模块

智能小米电视机售后维修/服务 Agent（售后2），负责人：wgze。

## 目录结构（规划）

```text
wgze/
├── backend/     # 售后2后端（Python + FastAPI），端口 8003
└── frontend/    # 独立调试前端（React + Vite + TS + AntD），端口 5176
```

## 负责内容

- 售后2问答（故障排查、维修流程、报修指导等）
- 后端接口前缀：`/api/repair/*`
- 最终把页面迁移进 `final_frontend/` 侧边栏「售后2」入口

## 技术栈（与团队统一）

- 后端：Python 3.11 + FastAPI + Uvicorn + Pydantic
- 前端：React 18 + TypeScript + Vite + Ant Design 5 + React Router 6

## 接口约定

```text
POST /api/repair/chat
入参：{ "session_id": "会话ID", "message": "用户问题" }
出参：{ "answer": "回答", "module": "repair", "owner": "wgze", "session_id": "会话ID" }
GET  /healthz   健康检查
```

## 启动约定

```bash
cd wgze/backend  && uvicorn app:app --reload --port 8003
cd wgze/frontend && npm run dev   # http://localhost:5176
```

## 待办

- [ ] 后端 Agent 实现（LLM + 故障排查知识库）
- [ ] 前端页面开发与联调
