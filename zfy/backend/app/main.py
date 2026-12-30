from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db
from .router import router

app = FastAPI(title="售前智能导购 Agent（zfy）")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/healthz")
def healthz():
    db_ok = True
    try:
        db.query_one("SELECT 1 AS ok")
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "module": "presale",
        "owner": "zfy",
        "llm_enabled": bool(config.get_api_key()),
        "agent": "smolagents",
        "db_ok": db_ok,
    }
