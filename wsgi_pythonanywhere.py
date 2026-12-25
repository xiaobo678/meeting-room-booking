# -*- coding: utf-8 -*-
"""PythonAnywhere 部署入口：把 FastAPI(ASGI) 适配成 WSGI。

用法（PythonAnywhere 的 Web 页面 → WSGI configuration file）：

    import sys
    path = "/home/你的用户名/meeting-room-booking"
    if path not in sys.path:
        sys.path.insert(0, path)
    from wsgi_pythonanywhere import application

WSGI 下 FastAPI 的 lifespan 不会触发，所以这里手动建表并写入演示数据。
"""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 数据库默认放在项目目录，PythonAnywhere 的磁盘是持久的
os.environ.setdefault("DB_PATH", str(PROJECT_ROOT / "meeting.db"))

from a2wsgi import ASGIMiddleware  # noqa: E402

from app.db.database import init_db  # noqa: E402
from app.db.seed import seed_if_empty  # noqa: E402
from main import app  # noqa: E402

init_db()
seed_if_empty()

application = ASGIMiddleware(app)
