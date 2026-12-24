# -*- coding: utf-8 -*-
"""初始化演示数据：第一次启动时自动写入，方便直接打开页面看效果。"""
from datetime import datetime, timedelta

from app.db.database import execute, scalar, connect

T = "%Y-%m-%d %H:%M:%S"


def _d(days: int, hh: int, mm: int = 0) -> str:
    d = datetime.now() + timedelta(days=days)
    return d.replace(hour=hh, minute=mm, second=0, microsecond=0).strftime(T)


def seed_if_empty() -> None:
    if scalar("SELECT COUNT(*) FROM sys_user"):
        return

    users = [
        ("张伟", "研发部", "后端工程师", "zhangwei@corp.com", "13800000001", "APPLICANT", 1),
        ("李娜", "行政部", "行政主管", "lina@corp.com", "13800000002", "APPROVER", 1),
        ("王强", "市场部", "市场专员", "wangqiang@corp.com", "13800000003", "APPLICANT", 1),
        ("陈静", "研发部", "研发经理", "chenjing@corp.com", "13800000004", "APPLICANT", 1),
        ("刘洋", "行政部", "行政专员", "liuyang@corp.com", "13800000005", "ADMIN", 1),
        ("赵敏", "财务部", "会计", "zhaomin@corp.com", "13800000006", "APPLICANT", 1),
    ]
    rooms = [
        ("A301", "三层东侧", 10, "嵌入式投影、白板", 1),
        ("A305", "三层西侧", 20, "投影+幕布、视频会议终端", 1),
        ("B201", "二层会议室区", 8, "电视屏、白板", 1),
        ("贵宾厅", "一层大堂", 30, "全套音视频、可分割", 1),
        ("C102", "四层", 6, "白板", 2),
    ]
    equipments = [
        ("投影仪", "投影仪", "1080P / HDMI", 6, 1),
        ("无线话筒", "话筒", "一拖二", 4, 1),
        ("移动白板", "白板", "90x150cm", 3, 1),
        ("视频会议终端", "终端", "支持腾讯会议/飞书", 2, 1),
        ("激光笔", "配件", "红色", 10, 1),
    ]

    with connect() as conn:
        conn.executemany(
            "INSERT INTO sys_user (user_name,dept_name,job_title,email,phone,role_code,account_status) VALUES (?,?,?,?,?,?,?)",
            users,
        )
        conn.executemany(
            "INSERT INTO meeting_room (room_name,location,capacity,fixed_facility,room_status) VALUES (?,?,?,?,?)",
            rooms,
        )
        conn.executemany(
            "INSERT INTO equipment (equipment_name,equipment_type,spec,total_qty,equipment_status) VALUES (?,?,?,?,?)",
            equipments,
        )

        # 预约：待审批 / 已通过 / 已完成(含签到) / 已驳回(含审批记录)
        conn.execute(
            """INSERT INTO reservation (user_id,room_id,topic,start_time,end_time,expect_num,reserve_status,cancel_reason,create_time)
               VALUES (?,?,?,?,?,?,?,NULL,?)""",
            (1, 4, "季度技术评审会", _d(1, 14), _d(1, 17), 25, 0, _d(0, 9)),
        )
        conn.execute(
            """INSERT INTO reservation (user_id,room_id,topic,start_time,end_time,expect_num,reserve_status,cancel_reason,create_time)
               VALUES (?,?,?,?,?,?,?,NULL,?)""",
            (3, 1, "市场活动复盘", _d(1, 9), _d(1, 10), 8, 1, _d(0, 10)),
        )
        conn.execute(
            """INSERT INTO reservation (user_id,room_id,topic,start_time,end_time,expect_num,reserve_status,cancel_reason,create_time)
               VALUES (?,?,?,?,?,?,?,NULL,?)""",
            (1, 2, "需求评审会", _d(-1, 14), _d(-1, 15), 15, 4, _d(-2, 10)),
        )
        conn.execute(
            """INSERT INTO reservation (user_id,room_id,topic,start_time,end_time,expect_num,reserve_status,cancel_reason,create_time)
               VALUES (?,?,?,?,?,?,?,NULL,?)""",
            (6, 3, "财务月结沟通", _d(2, 10), _d(2, 11), 6, 2, _d(0, 11)),
        )

        # 审批记录：第 1 条预约待审批（空），第 4 条预约已被驳回
        conn.execute(
            """INSERT INTO approval_record (reservation_id,approver_id,approval_action,approval_time,approval_comment)
               VALUES (?,?,?,?,?)""",
            (4, 2, "REJECT", _d(0, 15), "同期财务结账占用 B201，请改期"),
        )

        # 签到记录：已完成的预约，准时签到
        conn.execute(
            """INSERT INTO check_in_record (reservation_id,checkin_time,checkin_method,checkin_result)
               VALUES (?,?,?,?)""",
            (3, _d(-1, 14), 1, 1),
        )
        # 已通过但未签到 -> 留给「超时未签到自动退订」演示
        conn.execute(
            """INSERT INTO check_in_record (reservation_id,checkin_time,checkin_method,checkin_result)
               VALUES (?,NULL,NULL,?)""",
            (2, 0),
        )

        # 参会人
        conn.executemany(
            "INSERT INTO reservation_attendee (reservation_id,user_id,attend_status) VALUES (?,?,?)",
            [(3, 1, 1), (3, 4, 1), (3, 6, 2), (1, 2, 0)],
        )

        # 设备领用（3 台投影仪 + 2 支话筒）
        conn.executemany(
            "INSERT INTO reservation_equipment (reservation_id,equipment_id,quantity) VALUES (?,?,?)",
            [(3, 1, 3), (3, 2, 2), (2, 5, 1)],
        )
