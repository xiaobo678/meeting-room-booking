# -*- coding: utf-8 -*-
"""会议室预约系统 —— 项目启动入口。

直接运行：  python main.py
然后访问：  http://127.0.0.1:8000/        （聊天助手）
            http://127.0.0.1:8000/er      （表结构 / ER 可视化）
            http://127.0.0.1:8000/docs    （自动生成的接口文档）
"""
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import STATIC_DIR
from app.db.crud import BizError
from app.db.database import init_db
from app.db.seed import seed_if_empty
from app.routers import approvals, chat, equipment, meta, reservations, rooms


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_if_empty()
    yield


app = FastAPI(
    title="会议室预约系统",
    version="1.0.0",
    description="会议室预约 / 审批 / 设备领用 / 签到退订 一体化后端，附 Markdown 知识库问答。",
    lifespan=lifespan,
)

app.include_router(rooms.router)
app.include_router(reservations.router)
app.include_router(approvals.router)
app.include_router(equipment.router)
app.include_router(meta.router)
app.include_router(chat.router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.exception_handler(BizError)
async def biz_error_handler(_: Request, exc: BizError):
    """业务校验失败统一返回 {ok:false, message}，前端直接弹提示。"""
    return JSONResponse(status_code=exc.status_code, content={"ok": False, "message": exc.message})


@app.get("/", include_in_schema=False)
def chat_page():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/er", include_in_schema=False)
def er_page():
    return FileResponse(STATIC_DIR / "er.html")


@app.get("/api-map", include_in_schema=False)
def api_map_page():
    return FileResponse(STATIC_DIR / "api-map.html")


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
