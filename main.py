# -*- coding: utf-8 -*-
"""会议室预约系统 —— 项目启动入口。

直接运行：  python main.py    （或双击 start.bat）
本机访问：  http://127.0.0.1:8000/
同事访问：  http://本机局域网IP:8000/   （启动时控制台会打印出来）
其他页面：  /er 表结构可视化    /api-map 接口与实现    /docs 接口文档
"""
from contextlib import asynccontextmanager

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
    import os
    import socket

    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")          # 0.0.0.0 = 同一局域网内的同事也能访问
    port = int(os.getenv("PORT", "8000"))
    reload = os.getenv("RELOAD", "0") == "1"      # 对外提供服务时不要开热重载

    def lan_ips() -> list:
        ips = set()
        try:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            probe.connect(("8.8.8.8", 80))
            ips.add(probe.getsockname()[0])
            probe.close()
        except OSError:
            pass
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if not ip.startswith("127."):
                    ips.add(ip)
        except OSError:
            pass
        return sorted(ips)

    lines = ["", "会议室预约系统已启动：", f"  本机访问   http://127.0.0.1:{port}/"]
    lines += [f"  同事访问   http://{ip}:{port}/" for ip in lan_ips()]
    lines += [
        "  说明：同事需与本机在同一局域网；首次访问若被防火墙拦截，请允许 Python 通过。",
        "  停止服务：在本窗口按 Ctrl+C",
        "",
    ]
    print("\n".join(lines), flush=True)

    uvicorn.run("main:app", host=host, port=port, reload=reload)
