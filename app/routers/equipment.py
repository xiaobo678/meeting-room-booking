# -*- coding: utf-8 -*-
"""设备相关接口。"""
from fastapi import APIRouter

from app.db import crud

router = APIRouter(prefix="/api/equipment", tags=["设备"])


@router.get("", summary="设备库存列表")
def list_equipment():
    return {"ok": True, "data": crud.list_equipment()}


@router.get("/availability", summary="某时段的设备剩余库存")
def availability(start: str, end: str):
    return {"ok": True, "data": crud.equipment_availability(start, end)}
