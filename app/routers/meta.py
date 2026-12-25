# -*- coding: utf-8 -*-
"""元信息接口：表结构（供前端可视化）、接口映射、健康检查、统计。"""
from fastapi import APIRouter

from app.db import crud
from app.db.database import scalar
from app.db.schema import build_ddl, schema_payload

router = APIRouter(prefix="/api", tags=["元信息"])

# 每个路由模块对应的实现分层与涉及的表
MODULE_INFO = {
    "app.routers.rooms": dict(
        layer="接口层 · 会议室",
        tables=["meeting_room", "reservation"],
        crud=["list_rooms", "available_rooms", "room_availability"],
    ),
    "app.routers.reservations": dict(
        layer="接口层 · 预约",
        tables=["reservation", "sys_user", "meeting_room", "check_in_record",
                "reservation_attendee", "reservation_equipment"],
        crud=["create_reservation", "list_reservations", "cancel_reservation",
              "checkin", "finish_reservation", "book_equipment", "auto_release_no_show"],
    ),
    "app.routers.approvals": dict(
        layer="接口层 · 审批",
        tables=["approval_record", "reservation", "sys_user"],
        crud=["list_approvals", "approve", "approval_history"],
    ),
    "app.routers.equipment": dict(
        layer="接口层 · 设备",
        tables=["equipment"],
        crud=["list_equipment", "equipment_availability"],
    ),
    "app.routers.meta": dict(
        layer="接口层 · 元信息",
        tables=["sys_user", "meeting_room", "reservation", "approval_record",
                "equipment", "check_in_record"],
        crud=["schema_payload", "build_ddl"],
    ),
    "app.routers.chat": dict(
        layer="接口层 · 问答",
        tables=["knowledge/*.md（Markdown 知识库，不查库）"],
        crud=["MarkdownRetriever.search", "LLMClient.chat"],
    ),
}



@router.get("/schema", summary="表结构定义（8 张表 + 9 条关系）")
def get_schema():
    """前端 /er 页面直接渲染这个结果，和建表 DDL 同源。"""
    payload = schema_payload()
    payload["ok"] = True
    return payload


@router.get("/schema/ddl", summary="建表 SQL")
def get_ddl():
    return {"ok": True, "data": build_ddl()}


@router.get("/health", summary="健康检查")
def health():
    return {"ok": True, "status": "up"}


@router.get("/stats", summary="数据量统计")
def stats():
    return {
        "ok": True,
        "data": {
            "users": scalar("SELECT COUNT(*) FROM sys_user"),
            "rooms": scalar("SELECT COUNT(*) FROM meeting_room"),
            "reservations": scalar("SELECT COUNT(*) FROM reservation"),
            "pending": scalar("SELECT COUNT(*) FROM reservation WHERE reserve_status = 0"),
            "equipment": scalar("SELECT COUNT(*) FROM equipment"),
            "approvals": scalar("SELECT COUNT(*) FROM approval_record"),
            "checkins": scalar("SELECT COUNT(*) FROM check_in_record WHERE checkin_result > 0"),
        },
    }


@router.get("/users", summary="用户列表")
def users():
    return {"ok": True, "data": crud.list_users()}


@router.get("/interface-map", summary="接口定义与实现映射（供 /api-map 页面渲染）")
def interface_map():
    """反射各路由模块的真实定义，再挂上「实现文件 / 业务函数 / 涉及表」。

    定义来自代码本身而非手写文档，不会和实现走样。
    注意：FastAPI 新版本 include_router 是惰性的，app.routes 拿不到子路由，
    所以直接遍历各模块的 APIRouter.routes。
    """
    import importlib

    modules = [
        "app.routers.rooms",
        "app.routers.reservations",
        "app.routers.approvals",
        "app.routers.equipment",
        "app.routers.meta",
        "app.routers.chat",
    ]
    rows = []
    for mod_name in modules:
        mod = importlib.import_module(mod_name)
        info = MODULE_INFO.get(mod_name, {})
        for route in mod.router.routes:
            fn = route.endpoint
            rows.append({
                "method": "/".join(sorted(m for m in route.methods if m not in ("HEAD", "OPTIONS"))),
                "path": route.path,
                "summary": route.summary or "",
                "handler": fn.__name__,
                "module": mod_name,
                "file": mod_name.replace("app.", "app/").replace(".", "/") + ".py",
                "layer": info.get("layer", ""),
                "tables": info.get("tables", []),
                "crud": info.get("crud", []),
                "tag": (route.tags or ["其他"])[0],
            })

    order = ["会议室", "预约", "审批", "设备", "元信息", "问答"]
    rows.sort(key=lambda r: (order.index(r["tag"]) if r["tag"] in order else 99, r["path"]))
    return {
        "ok": True,
        "data": rows,
        "summary": {
            "route_count": len(rows),
            "module_count": len({r["module"] for r in rows}),
            "table_count": len({t for r in rows for t in r["tables"] if not t.startswith("knowledge")}),
        },
    }
