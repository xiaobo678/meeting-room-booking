# -*- coding: utf-8 -*-
"""元信息接口：表结构（供前端可视化）、健康检查、统计。"""
from fastapi import APIRouter

from app.db import crud
from app.db.database import scalar
from app.db.schema import build_ddl, schema_payload

router = APIRouter(prefix="/api", tags=["元信息"])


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
