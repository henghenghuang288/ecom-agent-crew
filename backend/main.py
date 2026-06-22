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


@app.get("/api/health")
def health():
    return {"status": "ok", "live_mode": is_live()}


@app.post("/api/run")
async def run(body: RunRequest):
    product = body.product.strip() or "未命名产品"
    return await run_pipeline(product, body.description.strip(), body.market.strip() or "美国")


_FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/", StaticFiles(directory=_FRONTEND_DIR, html=True), name="frontend")
