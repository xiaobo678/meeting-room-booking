# -*- coding: utf-8 -*-
"""审批相关接口：待审批列表 / 通过或驳回 / 审批历史。"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.db import crud

router = APIRouter(prefix="/api/approvals", tags=["审批"])


class ApprovalIn(BaseModel):
    approver_id: int = Field(..., description="审批人ID")
    action: str = Field(..., description="PASS 通过 / REJECT 驳回")
    comment: str = ""


@router.get("/pending", summary="待审批预约列表")
def pending():
    return {"ok": True, "data": crud.list_approvals(crud.ST_PENDING)}


@router.post("/{rid}", summary="审批一次预约（通过 / 驳回）")
def approve(rid: int, body: ApprovalIn):
    data = crud.approve(rid, body.approver_id, body.action, body.comment)
    return {"ok": True, "data": data}


@router.get("/{rid}/history", summary="某次预约的审批记录（1 次预约可有多条）")
def history(rid: int):
    return {"ok": True, "data": crud.approval_history(rid)}
