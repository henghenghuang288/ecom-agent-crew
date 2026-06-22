"""
跨境电商运营多 Agent 助手 — FastAPI 后端

接口:
  POST /api/run     传入产品信息,跑完整三 Agent 流水线,返回各 Agent 产出 + trace
  GET  /api/health  返回当前是否为在线智能模式
"""

import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .crew import run_pipeline
from .llm_client import is_live

app = FastAPI(title="跨境电商运营多 Agent 助手")


class RunRequest(BaseModel):
    product: str
    description: str = ""
    market: str = "美国"


@app.get("/api/info")
def info():
    """项目信息接口——面试官打开API第一眼就能看到这是什么。"""
    return {
        "name": "跨境电商运营多 Agent 助手",
        "name_en": "E-commerce Operations Multi-Agent",
        "version": "1.0.0",
        "description": "给一个产品，三个AI角色接力：选品分析→营销文案→客服预案",
        "description_en": "Three AI agents in sequence: product analysis → copywriting → customer support FAQ",
        "architecture": "multi-agent orchestration, sequential pipeline",
        "github": "https://github.com/henghenghuang288/ecom-agent-crew",
        "endpoints": [
                "/api/health",
                "/api/run"
        ]
}


@app.get("/api/health")
def health():
    return {"status": "ok", "live_mode": is_live()}


@app.post("/api/run")
async def run(body: RunRequest):
    product = body.product.strip() or "未命名产品"
    return await run_pipeline(product, body.description.strip(), body.market.strip() or "美国")


_FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
