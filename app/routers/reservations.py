# -*- coding: utf-8 -*-
"""预约相关接口：创建 / 查询 / 取消 / 签到 / 结束 / 领用设备。"""
from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.db import crud

router = APIRouter(prefix="/api/reservations", tags=["预约"])


class ReservationIn(BaseModel):
    user_id: int = Field(..., description="申请人ID")
    room_id: int = Field(..., description="会议室ID")
    topic: str = Field(..., min_length=1, max_length=100, description="会议主题")
    start_time: str = Field(..., description="开始时间，如 2026-12-25 09:00")
    end_time: str = Field(..., description="结束时间")
    expect_num: int = Field(1, ge=1, description="预计人数")
    attendee_ids: List[int] = Field(default_factory=list, description="参会人ID列表")


class CancelIn(BaseModel):
    reason: str = ""


class CheckinIn(BaseModel):
    method: int = Field(1, description="1 扫码 2 刷卡")
    checkin_time: Optional[str] = None


class EquipmentItem(BaseModel):
    equipment_id: int
    quantity: int = 1


class EquipmentIn(BaseModel):
    items: List[EquipmentItem] = Field(default_factory=list)


@router.get("", summary="预约列表")
def list_reservations(status: Optional[int] = None, user_id: Optional[int] = None):
    return {"ok": True, "data": crud.list_reservations(status, user_id)}


@router.get("/{rid}", summary="预约详情")
def get_reservation(rid: int):
    res = crud.get_reservation(rid)
    if not res:
        raise crud.BizError("预约不存在", 404)
    res["attendees"] = crud.list_attendees(rid)
    res["approvals"] = crud.approval_history(rid)
    return {"ok": True, "data": res}


@router.post("", summary="创建预约（自动冲突检测 + 判定是否需要审批）")
def create_reservation(body: ReservationIn):
    data = body.model_dump()
    created = crud.create_reservation(data)
    return {"ok": True, "data": created}


@router.post("/{rid}/cancel", summary="取消预约并释放时段")
def cancel(rid: int, body: CancelIn):
    return {"ok": True, "data": crud.cancel_reservation(rid, body.reason)}


@router.post("/{rid}/checkin", summary="会前签到")
def checkin(rid: int, body: CheckinIn):
    return {"ok": True, "data": crud.checkin(rid, body.method, body.checkin_time)}


@router.post("/{rid}/finish", summary="会议结束 / 提前签退")
def finish(rid: int):
    return {"ok": True, "data": crud.finish_reservation(rid)}


@router.post("/{rid}/equipment", summary="领用设备（校验库存余量）")
def book_equipment(rid: int, body: EquipmentIn):
    items = [i.model_dump() for i in body.items]
    if not items:
        raise crud.BizError("请至少选择一种设备")
    return {"ok": True, "data": crud.book_equipment(rid, items)}


@router.get("/{rid}/attendees", summary="参会人列表")
def attendees(rid: int):
    return {"ok": True, "data": crud.list_attendees(rid)}


@router.post("/ops/auto-release", summary="触发「超时未签到自动退订」巡检")
def auto_release():
    return {"ok": True, "data": crud.auto_release_no_show()}
