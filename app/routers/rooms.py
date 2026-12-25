# -*- coding: utf-8 -*-
"""会议室相关接口。"""
from fastapi import APIRouter

from app.db import crud

router = APIRouter(prefix="/api/rooms", tags=["会议室"])


@router.get("", summary="会议室列表")
def list_rooms():
    return {"ok": True, "data": crud.list_rooms()}


@router.get("/available", summary="查询某时段可用的会议室（冲突检测）")
def available_rooms(start: str, end: str, min_capacity: int = 0):
    """对应流程图第 2 步「核对会议室占用时段」。"""
    return {"ok": True, "data": crud.available_rooms(start, end, min_capacity)}


@router.get("/availability", summary="按天返回每间会议室的占用与空闲区段（空闲看板）")
def room_availability(day: str):
    """一次拿到当天所有会议室的 busy / free 区段，前端直接画时间轴。"""
    return {"ok": True, "data": crud.room_availability(day)}
