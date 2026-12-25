# -*- coding: utf-8 -*-
"""业务数据操作：把「流程图上的每一步」翻译成 SQL。

核心规则都集中在这里，接口层只负责收参数、返结果。
"""
from datetime import datetime, timedelta

from app.config import CHECKIN_GRACE_MINUTES
from app.db.database import execute, query, query_one, scalar

# 预约状态
ST_PENDING = 0     # 待审批
ST_APPROVED = 1    # 已通过
ST_REJECTED = 2    # 已驳回
ST_CANCELED = 3    # 已取消
ST_DONE = 4        # 已完成
ST_NO_SHOW = 5     # 超时未签到，自动退订

STATUS_TEXT = {
    ST_PENDING: "待审批",
    ST_APPROVED: "已通过",
    ST_REJECTED: "已驳回",
    ST_CANCELED: "已取消",
    ST_DONE: "已完成",
    ST_NO_SHOW: "超时退订",
}

TIME_FMT = "%Y-%m-%d %H:%M:%S"


class BizError(Exception):
    """业务校验失败，接口层转成 400/409。"""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def now() -> datetime:
    return datetime.now()


def parse_time(text: str) -> datetime:
    """支持 2026-12-25 09:00 与 2026-12-25 09:00:00 两种写法。"""
    text = (text or "").strip().replace("T", " ")
    for fmt in (TIME_FMT, "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise BizError(f"时间格式无法识别：{text}，请用 2026-12-25 09:00")


def fmt(dt: datetime) -> str:
    return dt.strftime(TIME_FMT)


# ---------------------------------------------------------------- 用户 / 会议室
def list_users() -> list:
    return query("SELECT * FROM sys_user ORDER BY user_id")


def list_rooms() -> list:
    return query("SELECT * FROM meeting_room ORDER BY room_id")


def get_room(room_id: int):
    return query_one("SELECT * FROM meeting_room WHERE room_id = ?", (room_id,))


def available_rooms(start: str, end: str, min_capacity: int = 0) -> list:
    """流程图第 2 步：核对会议室占用时段 —— 返回该时段内没有被占用的会议室。"""
    s, e = parse_time(start), parse_time(end)
    if e <= s:
        raise BizError("结束时间必须晚于开始时间")
    sql = """
        SELECT r.*
        FROM meeting_room r
        WHERE r.room_status = 1
          AND r.capacity >= ?
          AND r.room_id NOT IN (
              SELECT room_id FROM reservation
              WHERE reserve_status IN (0, 1)
                AND start_time < ? AND end_time > ?
          )
        ORDER BY r.capacity
    """
    return query(sql, (min_capacity, fmt(e), fmt(s)))


# 空闲看板按这个时间窗展示：08:00 - 20:00
DAY_START_HOUR = 8
DAY_END_HOUR = 20


def room_availability(day: str) -> dict:
    """按天返回每间会议室的占用区段与空闲区段，供空闲看板渲染。

    只统计会占用时段的状态（待审批 0 / 已通过 1），
    并把跨天的预约裁剪到当天时间窗内，避免前端再算一遍。
    """
    d = parse_time(day).replace(hour=0, minute=0, second=0, microsecond=0)
    win_start = d.replace(hour=DAY_START_HOUR)
    win_end = d.replace(hour=DAY_END_HOUR)
    if win_end <= win_start:
        win_end = win_start + timedelta(hours=12)

    rows = query(
        """SELECT reservation_id, room_id, topic, start_time, end_time, reserve_status
           FROM reservation
           WHERE reserve_status IN (0, 1)
             AND start_time < ? AND end_time > ?
           ORDER BY start_time""",
        (fmt(win_end), fmt(win_start)),
    )

    busy_map: dict = {}
    for row in rows:
        s = max(parse_time(row["start_time"]), win_start)
        e = min(parse_time(row["end_time"]), win_end)
        if e <= s:
            continue
        busy_map.setdefault(row["room_id"], []).append((s, e, row))

    total_minutes = int((win_end - win_start).total_seconds() // 60)
    current = now()

    rooms = []
    for room in list_rooms():
        segments = busy_map.get(room["room_id"], [])
        busy = [
            dict(
                reservation_id=r["reservation_id"],
                topic=r["topic"],
                start=s.strftime("%H:%M"),
                end=e.strftime("%H:%M"),
                status_text=STATUS_TEXT[r["reserve_status"]],
            )
            for s, e, r in segments
        ]

        free_slots, cursor = [], win_start
        for s, e, _ in segments:
            if s > cursor:
                free_slots.append({"start": cursor.strftime("%H:%M"), "end": s.strftime("%H:%M")})
            cursor = max(cursor, e)
        if cursor < win_end:
            free_slots.append({"start": cursor.strftime("%H:%M"), "end": win_end.strftime("%H:%M")})

        busy_minutes = sum(int((e - s).total_seconds() // 60) for s, e, _ in segments)
        free_minutes = max(total_minutes - busy_minutes, 0)

        rooms.append({
            **room,
            "date": d.strftime("%Y-%m-%d"),
            "busy": busy,
            "free_slots": free_slots,
            "busy_minutes": busy_minutes,
            "free_minutes": free_minutes,
            "free_ratio": round(free_minutes / total_minutes, 3) if total_minutes else 0,
            "now_busy": any(s <= current < e for s, e, _ in segments),
        })

    return {
        "date": d.strftime("%Y-%m-%d"),
        "window": {"start": f"{DAY_START_HOUR:02d}:00", "end": f"{DAY_END_HOUR:02d}:00"},
        "total_minutes": total_minutes,
        "rooms": rooms,
    }


def has_conflict(room_id: int, start: str, end: str, exclude_id: int = 0) -> bool:
    """区间重叠判断：已有.start < 新.end 且 已有.end > 新.start。"""
    row = query_one(
        """SELECT reservation_id FROM reservation
           WHERE room_id = ? AND reservation_id <> ?
             AND reserve_status IN (0, 1)
             AND start_time < ? AND end_time > ?
           LIMIT 1""",
        (room_id, exclude_id, end, start),
    )
    return row is not None


# ---------------------------------------------------------------- 预约
def need_approval(room: dict, minutes: int, expect_num: int) -> tuple:
    """流程图第 3 步「需要审批?」的判定规则，返回 (是否需要, 原因)。"""
    if expect_num > room["capacity"]:
        raise BizError(
            f"预计人数 {expect_num} 超过 {room['room_name']} 容纳人数 {room['capacity']}，请改选更大的会议室"
        )
    if minutes > 120:
        return True, "会议时长超过 2 小时，需行政审批"
    if room["capacity"] >= 20:
        return True, "使用大会议室，需行政审批"
    return False, ""


def create_reservation(data: dict) -> dict:
    """创建预约：冲突检测 -> 是否需要审批 -> 落库 -> 写参会人。"""
    s, e = parse_time(data["start_time"]), parse_time(data["end_time"])
    if e <= s:
        raise BizError("结束时间必须晚于开始时间")
    if s < now() - timedelta(minutes=1):
        raise BizError("不能预约已经过去的时间段")

    room = get_room(int(data["room_id"]))
    if not room:
        raise BizError("会议室不存在", 404)
    if room["room_status"] != 1:
        raise BizError(f"{room['room_name']} 当前状态为不可用，无法预约")

    if has_conflict(room["room_id"], fmt(s), fmt(e)):
        raise BizError("该会议室在此时间段已被占用，请重新选择会议室或时段", 409)

    minutes = int((e - s).total_seconds() // 60)
    expect_num = int(data.get("expect_num") or 1)
    need, reason = need_approval(room, minutes, expect_num)

    status = ST_PENDING if need else ST_APPROVED
    rid = execute(
        """INSERT INTO reservation
           (user_id, room_id, topic, start_time, end_time, expect_num,
            reserve_status, cancel_reason, create_time)
           VALUES (?,?,?,?,?,?,?,NULL,?)""",
        (
            int(data["user_id"]), room["room_id"], data["topic"].strip(),
            fmt(s), fmt(e), expect_num, status, fmt(now()),
        ),
    )

    for uid in data.get("attendee_ids") or []:
        execute(
            "INSERT OR IGNORE INTO reservation_attendee (reservation_id, user_id, attend_status) VALUES (?,?,0)",
            (rid, int(uid)),
        )

    # 已通过但未签到 -> 预建签到记录，保证「超时未签到」可判定
    if status == ST_APPROVED:
        execute(
            "INSERT OR IGNORE INTO check_in_record (reservation_id, checkin_time, checkin_method, checkin_result) VALUES (?,NULL,NULL,0)",
            (rid,),
        )

    return {
        "reservation_id": rid,
        "need_approval": need,
        "approval_reason": reason,
        "reserve_status": status,
        "status_text": STATUS_TEXT[status],
    }


def _reservation_view(row: dict) -> dict:
    row = dict(row)
    row["status_text"] = STATUS_TEXT.get(row["reserve_status"], "未知")
    return row


def list_reservations(status: int = None, user_id: int = None) -> list:
    sql = """SELECT r.*, u.user_name AS applicant, m.room_name, m.location, m.capacity
             FROM reservation r
             JOIN sys_user u ON u.user_id = r.user_id
             JOIN meeting_room m ON m.room_id = r.room_id
             WHERE 1 = 1"""
    params = []
    if status is not None:
        sql += " AND r.reserve_status = ?"
        params.append(status)
    if user_id is not None:
        sql += " AND r.user_id = ?"
        params.append(user_id)
    sql += " ORDER BY r.start_time DESC"
    return [_reservation_view(r) for r in query(sql, tuple(params))]


def get_reservation(rid: int):
    row = query_one(
        """SELECT r.*, u.user_name AS applicant, m.room_name, m.location, m.capacity
           FROM reservation r
           JOIN sys_user u ON u.user_id = r.user_id
           JOIN meeting_room m ON m.room_id = r.room_id
           WHERE r.reservation_id = ?""",
        (rid,),
    )
    return _reservation_view(row) if row else None


def cancel_reservation(rid: int, reason: str) -> dict:
    res = get_reservation(rid)
    if not res:
        raise BizError("预约不存在", 404)
    if res["reserve_status"] in (ST_CANCELED, ST_NO_SHOW, ST_DONE):
        raise BizError(f"当前状态为「{res['status_text']}」，无法取消")
    execute(
        "UPDATE reservation SET reserve_status = ?, cancel_reason = ? WHERE reservation_id = ?",
        (ST_CANCELED, reason or "申请人主动取消", rid),
    )
    return {"reservation_id": rid, "reserve_status": ST_CANCELED, "status_text": STATUS_TEXT[ST_CANCELED]}


# ---------------------------------------------------------------- 审批
def list_approvals(status: int = ST_PENDING) -> list:
    """待审批列表：直接复用预约表，状态=0。"""
    return list_reservations(status=status)


def approval_history(rid: int) -> list:
    return query(
        """SELECT a.*, u.user_name AS approver_name
           FROM approval_record a JOIN sys_user u ON u.user_id = a.approver_id
           WHERE a.reservation_id = ? ORDER BY a.approval_id""",
        (rid,),
    )


def approve(rid: int, approver_id: int, action: str, comment: str = "") -> dict:
    action = (action or "").upper()
    if action not in ("PASS", "REJECT"):
        raise BizError("审批动作只能是 PASS 或 REJECT")

    res = get_reservation(rid)
    if not res:
        raise BizError("预约不存在", 404)
    if res["reserve_status"] != ST_PENDING:
        raise BizError(f"该预约当前状态为「{res['status_text']}」，不在待审批状态")

    execute(
        """INSERT INTO approval_record
           (reservation_id, approver_id, approval_action, approval_time, approval_comment)
           VALUES (?,?,?,?,?)""",
        (rid, approver_id, action, fmt(now()), comment),
    )

    new_status = ST_APPROVED if action == "PASS" else ST_REJECTED
    execute("UPDATE reservation SET reserve_status = ? WHERE reservation_id = ?", (new_status, rid))

    if new_status == ST_APPROVED:
        execute(
            "INSERT OR IGNORE INTO check_in_record (reservation_id, checkin_time, checkin_method, checkin_result) VALUES (?,NULL,NULL,0)",
            (rid,),
        )

    return {
        "reservation_id": rid,
        "approval_action": action,
        "reserve_status": new_status,
        "status_text": STATUS_TEXT[new_status],
    }


# ---------------------------------------------------------------- 签到 / 退订
def checkin(rid: int, method: int = 1, when: str = None) -> dict:
    """流程图「会前签到 -> 按时签到?」分支。"""
    res = get_reservation(rid)
    if not res:
        raise BizError("预约不存在", 404)
    if res["reserve_status"] != ST_APPROVED:
        raise BizError(f"当前状态为「{res['status_text']}」，只有已通过的预约才能签到")

    t = parse_time(when) if when else now()
    deadline = parse_time(res["start_time"]) + timedelta(minutes=CHECKIN_GRACE_MINUTES)
    result = 1 if t <= deadline else 2  # 1 准时 2 迟到

    execute(
        """INSERT INTO check_in_record (reservation_id, checkin_time, checkin_method, checkin_result)
           VALUES (?,?,?,?)
           ON CONFLICT(reservation_id) DO UPDATE SET
             checkin_time = excluded.checkin_time,
             checkin_method = excluded.checkin_method,
             checkin_result = excluded.checkin_result""",
        (rid, fmt(t), method, result),
    )
    return {
        "reservation_id": rid,
        "checkin_time": fmt(t),
        "checkin_result": result,
        "checkin_result_text": "准时" if result == 1 else "迟到",
    }


def auto_release_no_show() -> dict:
    """流程图「超时未签到，自动退订 -> 释放会议室」。实际项目里由定时任务调用。"""
    limit = fmt(now() - timedelta(minutes=CHECKIN_GRACE_MINUTES))
    rows = query(
        """SELECT r.reservation_id FROM reservation r
           LEFT JOIN check_in_record c ON c.reservation_id = r.reservation_id
           WHERE r.reserve_status = 1
             AND r.start_time < ?
             AND (c.checkin_result IS NULL OR c.checkin_result = 0)""",
        (limit,),
    )
    for r in rows:
        execute(
            "UPDATE reservation SET reserve_status = ?, cancel_reason = ? WHERE reservation_id = ?",
            (ST_NO_SHOW, "超时未签到，系统自动退订并释放会议室", r["reservation_id"]),
        )
    return {"released": len(rows), "reservation_ids": [r["reservation_id"] for r in rows]}


def finish_reservation(rid: int) -> dict:
    """会议结束 / 提前签退。"""
    res = get_reservation(rid)
    if not res:
        raise BizError("预约不存在", 404)
    if res["reserve_status"] != ST_APPROVED:
        raise BizError(f"当前状态为「{res['status_text']}」，无法结束")
    execute("UPDATE reservation SET reserve_status = ? WHERE reservation_id = ?", (ST_DONE, rid))
    return {"reservation_id": rid, "reserve_status": ST_DONE, "status_text": STATUS_TEXT[ST_DONE]}


# ---------------------------------------------------------------- 设备
def list_equipment() -> list:
    return query("SELECT * FROM equipment ORDER BY equipment_id")


def equipment_used(equipment_id: int, start: str, end: str) -> int:
    return scalar(
        """SELECT COALESCE(SUM(re.quantity), 0)
           FROM reservation_equipment re
           JOIN reservation r ON r.reservation_id = re.reservation_id
           WHERE re.equipment_id = ? AND r.reserve_status IN (0, 1)
             AND r.start_time < ? AND r.end_time > ?""",
        (equipment_id, end, start),
    )


def equipment_availability(start: str, end: str) -> list:
    """某时段内每种设备的已借出数与剩余数，供设备余量模块使用。"""
    s, e = parse_time(start), parse_time(end)
    if e <= s:
        raise BizError("结束时间必须晚于开始时间")

    result = []
    for eq in list_equipment():
        used = equipment_used(eq["equipment_id"], fmt(s), fmt(e))
        result.append({
            **eq,
            "used_qty": used,
            "remaining_qty": max(eq["total_qty"] - used, 0),
        })
    return result


def book_equipment(rid: int, items: list) -> dict:
    """领用设备：校验库存余量后写中间表（quantity 就在这里落地）。"""
    res = get_reservation(rid)
    if not res:
        raise BizError("预约不存在", 404)
    if res["reserve_status"] not in (ST_PENDING, ST_APPROVED):
        raise BizError("该预约已结束或已取消，无法领用设备")

    done = []
    for item in items:
        eid, qty = int(item["equipment_id"]), int(item.get("quantity") or 1)
        if qty <= 0:
            raise BizError("领用数量必须大于 0")
        eq = query_one("SELECT * FROM equipment WHERE equipment_id = ?", (eid,))
        if not eq:
            raise BizError(f"设备 {eid} 不存在", 404)
        if eq["equipment_status"] != 1:
            raise BizError(f"{eq['equipment_name']} 当前不可借用")

        already = equipment_used(eid, res["start_time"], res["end_time"])
        if already + qty > eq["total_qty"]:
            raise BizError(
                f"{eq['equipment_name']} 该时段仅剩 {eq['total_qty'] - already} 件可借，不足以领用 {qty} 件", 409
            )

        execute(
            """INSERT INTO reservation_equipment (reservation_id, equipment_id, quantity)
               VALUES (?,?,?)
               ON CONFLICT(reservation_id, equipment_id) DO UPDATE SET quantity = quantity + excluded.quantity""",
            (rid, eid, qty),
        )
        done.append({"equipment_id": eid, "quantity": qty, "name": eq["equipment_name"]})
    return {"reservation_id": rid, "items": done}


def list_attendees(rid: int) -> list:
    return query(
        """SELECT a.user_id, u.user_name, a.attend_status
           FROM reservation_attendee a JOIN sys_user u ON u.user_id = a.user_id
           WHERE a.reservation_id = ?""",
        (rid,),
    )
