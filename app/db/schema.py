# -*- coding: utf-8 -*-
"""表结构定义 —— 整个项目唯一的事实来源。

为什么要单独抽一个文件：
1. 建表 DDL 从这里生成，不用手写 CREATE TABLE；
2. /api/schema 直接把这里的内容返回给前端可视化；
3. ER 图的字段清单也来自这里。
三处共用一份定义，改字段只改一个地方。

建模主线：外键统一落在「多」的一端。
    用户 1:N 预约 / 会议室 1:N 预约 / 预约 1:N 审批、签到、参会人
    预约 M:N 设备、预约 M:N 参会人 -> 用复合主键中间表落地
"""

# 字段结构：
#   name 英文名 / cn 中文含义 / type 逻辑类型 / pk 主键 / fk 外键指向 / nullable / note
TABLES = [
    dict(
        name="sys_user",
        cn="用户表",
        row_desc="一行 = 一个员工账号（申请人 / 审批人 / 管理员共用一张表）",
        columns=[
            dict(name="user_id", cn="用户ID", type="BIGINT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="user_name", cn="姓名", type="VARCHAR(50)", pk=False, fk=None, nullable=False),
            dict(name="dept_name", cn="部门", type="VARCHAR(50)", pk=False, fk=None, nullable=True, note="规范做法是 dept_id → 部门表"),
            dict(name="job_title", cn="职位", type="VARCHAR(50)", pk=False, fk=None, nullable=True),
            dict(name="email", cn="邮箱", type="VARCHAR(100)", pk=False, fk=None, nullable=False, note="唯一，可作登录名"),
            dict(name="phone", cn="联系电话", type="VARCHAR(20)", pk=False, fk=None, nullable=True, note="用字符串，不能用数字类型"),
            dict(name="role_code", cn="用户角色", type="VARCHAR(20)", pk=False, fk=None, nullable=False, note="APPLICANT / APPROVER / ADMIN"),
            dict(name="account_status", cn="账号状态", type="TINYINT", pk=False, fk=None, nullable=False, note="1 启用 0 停用"),
        ],
        unique=[["email"]],
        relations=[
            dict(type="1:N", target="reservation", via="user_id", desc="一个用户可发起多次预约"),
            dict(type="1:N", target="approval_record", via="approver_id", desc="一个用户可审批多次"),
            dict(type="1:N", target="reservation_attendee", via="user_id", desc="一个用户可参加多个会"),
        ],
    ),
    dict(
        name="meeting_room",
        cn="会议室表",
        row_desc="一行 = 一间可被预约的物理会议室",
        columns=[
            dict(name="room_id", cn="会议室ID", type="INT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="room_name", cn="会议室名称", type="VARCHAR(50)", pk=False, fk=None, nullable=False, note="唯一"),
            dict(name="location", cn="地点", type="VARCHAR(100)", pk=False, fk=None, nullable=False),
            dict(name="capacity", cn="容纳人数", type="SMALLINT", pk=False, fk=None, nullable=False, note="CHECK > 0，审批要比对预计人数"),
            dict(name="fixed_facility", cn="固定设施说明", type="VARCHAR(255)", pk=False, fk=None, nullable=True, note="仅描述，可借设备见 equipment"),
            dict(name="room_status", cn="状态", type="TINYINT", pk=False, fk=None, nullable=False, note="1 可用 2 维修 0 停用"),
        ],
        unique=[["room_name"]],
        relations=[
            dict(type="1:N", target="reservation", via="room_id", desc="一间会议室可有多段预约"),
        ],
    ),
    dict(
        name="reservation",
        cn="预约表",
        row_desc="一行 = 一次会议占用一间会议室的一个时间区间（核心表）",
        columns=[
            dict(name="reservation_id", cn="预约ID", type="BIGINT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="user_id", cn="申请人ID", type="BIGINT", pk=False, fk="sys_user.user_id", nullable=False, note="1:N 的外键落在多的一端"),
            dict(name="room_id", cn="会议室ID", type="INT", pk=False, fk="meeting_room.room_id", nullable=False, note="时段冲突检测的关键列"),
            dict(name="topic", cn="会议主题", type="VARCHAR(100)", pk=False, fk=None, nullable=False),
            dict(name="start_time", cn="开始时间", type="DATETIME", pk=False, fk=None, nullable=False),
            dict(name="end_time", cn="结束时间", type="DATETIME", pk=False, fk=None, nullable=False, note="CHECK end_time > start_time"),
            dict(name="expect_num", cn="预计人数", type="SMALLINT", pk=False, fk=None, nullable=False, note="审批判断是否超容"),
            dict(name="reserve_status", cn="预约状态", type="TINYINT", pk=False, fk=None, nullable=False, note="0待审批 1已通过 2已驳回 3已取消 4已完成 5超时退订"),
            dict(name="cancel_reason", cn="取消原因", type="VARCHAR(255)", pk=False, fk=None, nullable=True),
            dict(name="create_time", cn="创建时间", type="DATETIME", pk=False, fk=None, nullable=False),
        ],
        index=[["room_id", "start_time", "end_time"], ["user_id"]],
        relations=[
            dict(type="1:N", target="approval_record", via="reservation_id", desc="一次预约可产生多条审批记录"),
            dict(type="1:N", target="check_in_record", via="reservation_id", desc="一次预约一条签到结果"),
            dict(type="1:N", target="reservation_attendee", via="reservation_id", desc="一次预约邀请多人"),
            dict(type="1:N", target="reservation_equipment", via="reservation_id", desc="一次预约领用多种设备"),
        ],
    ),
    dict(
        name="equipment",
        cn="设备表",
        row_desc="一行 = 一种可借用的设备库存（不是一台实物）",
        columns=[
            dict(name="equipment_id", cn="设备ID", type="INT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="equipment_name", cn="设备名称", type="VARCHAR(50)", pk=False, fk=None, nullable=False),
            dict(name="equipment_type", cn="设备类型", type="VARCHAR(30)", pk=False, fk=None, nullable=False, note="投影仪 / 话筒 / 白板"),
            dict(name="spec", cn="规格", type="VARCHAR(100)", pk=False, fk=None, nullable=True),
            dict(name="total_qty", cn="库存数量", type="SMALLINT", pk=False, fk=None, nullable=False, note="判断「够不够借」"),
            dict(name="equipment_status", cn="状态", type="TINYINT", pk=False, fk=None, nullable=False, note="1 可借 0 报修"),
        ],
        relations=[
            dict(type="1:N", target="reservation_equipment", via="equipment_id", desc="一种设备可被多次领用"),
        ],
    ),
    dict(
        name="reservation_equipment",
        cn="预约设备表",
        row_desc="一行 = 某次预约领用了某种设备多少件（M:N 中间表）",
        columns=[
            dict(name="reservation_id", cn="预约ID", type="BIGINT", pk=True, fk="reservation.reservation_id", nullable=False, note="复合主键 + 外键"),
            dict(name="equipment_id", cn="设备ID", type="INT", pk=True, fk="equipment.equipment_id", nullable=False, note="复合主键 + 外键"),
            dict(name="quantity", cn="领用数量", type="SMALLINT", pk=False, fk=None, nullable=False, note="数量属于「这次领用」，不能放设备表"),
        ],
        relations=[],
    ),
    dict(
        name="reservation_attendee",
        cn="参会人表",
        row_desc="一行 = 一位员工被邀请参加一次会议（M:N 中间表）",
        columns=[
            dict(name="reservation_id", cn="预约ID", type="BIGINT", pk=True, fk="reservation.reservation_id", nullable=False, note="复合主键 + 外键"),
            dict(name="user_id", cn="参会人ID", type="BIGINT", pk=True, fk="sys_user.user_id", nullable=False, note="复合主键 + 外键"),
            dict(name="attend_status", cn="参会状态", type="TINYINT", pk=False, fk=None, nullable=False, note="0 待回复 1 接受 2 拒绝"),
        ],
        relations=[],
    ),
    dict(
        name="approval_record",
        cn="审批记录表",
        row_desc="一行 = 一次审批动作（一次预约可以有多行）",
        columns=[
            dict(name="approval_id", cn="审批ID", type="BIGINT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="reservation_id", cn="预约ID", type="BIGINT", pk=False, fk="reservation.reservation_id", nullable=False),
            dict(name="approver_id", cn="审批人ID", type="BIGINT", pk=False, fk="sys_user.user_id", nullable=False, note="存 ID 不存姓名，改名不影响历史"),
            dict(name="approval_action", cn="审批动作", type="VARCHAR(20)", pk=False, fk=None, nullable=False, note="PASS / REJECT"),
            dict(name="approval_time", cn="审批时间", type="DATETIME", pk=False, fk=None, nullable=False),
            dict(name="approval_comment", cn="审批意见", type="VARCHAR(255)", pk=False, fk=None, nullable=True),
        ],
        index=[["reservation_id"]],
        relations=[],
    ),
    dict(
        name="check_in_record",
        cn="签到记录表",
        row_desc="一行 = 一次预约的签到结果（对应流程图「按时签到?」分支）",
        columns=[
            dict(name="checkin_id", cn="签到ID", type="BIGINT", pk=True, fk=None, nullable=False, auto=True, note="自增主键"),
            dict(name="reservation_id", cn="预约ID", type="BIGINT", pk=False, fk="reservation.reservation_id", nullable=False, note="唯一，一次预约只有一条"),
            dict(name="checkin_time", cn="签到时间", type="DATETIME", pk=False, fk=None, nullable=True),
            dict(name="checkin_method", cn="签到方式", type="TINYINT", pk=False, fk=None, nullable=True, note="1 扫码 2 刷卡"),
            dict(name="checkin_result", cn="签到结果", type="TINYINT", pk=False, fk=None, nullable=False, note="0 未签到 1 准时 2 迟到"),
        ],
        unique=[["reservation_id"]],
        relations=[],
    ),
]

# 表之间的连线，供前端 ER 图与关系清单使用
RELATIONS = [
    dict(parent="sys_user", child="reservation", column="user_id", card="1:N", desc="发起"),
    dict(parent="meeting_room", child="reservation", column="room_id", card="1:N", desc="占用"),
    dict(parent="reservation", child="approval_record", column="reservation_id", card="1:N", desc="审批"),
    dict(parent="sys_user", child="approval_record", column="approver_id", card="1:N", desc="审批人"),
    dict(parent="reservation", child="check_in_record", column="reservation_id", card="1:N", desc="签到"),
    dict(parent="reservation", child="reservation_attendee", column="reservation_id", card="1:N", desc="邀请"),
    dict(parent="sys_user", child="reservation_attendee", column="user_id", card="1:N", desc="参会"),
    dict(parent="reservation", child="reservation_equipment", column="reservation_id", card="1:N", desc="领用"),
    dict(parent="equipment", child="reservation_equipment", column="equipment_id", card="1:N", desc="被领用"),
]

# 逻辑类型 -> SQLite 落库类型
_SQLITE_TYPE = {
    "BIGINT": "INTEGER",
    "INT": "INTEGER",
    "SMALLINT": "INTEGER",
    "TINYINT": "INTEGER",
    "DATETIME": "TEXT",
}


def sqlite_type(t: str) -> str:
    if t.startswith("VARCHAR"):
        return "TEXT"
    return _SQLITE_TYPE.get(t, "TEXT")


def table_by_name(name: str) -> dict:
    for t in TABLES:
        if t["name"] == name:
            return t
    raise KeyError(name)


def build_ddl() -> list:
    """根据上面的定义生成建表语句。"""
    stmts = []
    for t in TABLES:
        cols = []
        pk_cols = [c["name"] for c in t["columns"] if c["pk"]]
        composite = len(pk_cols) > 1

        for c in t["columns"]:
            line = f'    {c["name"]} {sqlite_type(c["type"])}'
            is_single_pk = c["pk"] and not composite
            if is_single_pk:
                line += " PRIMARY KEY AUTOINCREMENT"
            else:
                line += "" if c["nullable"] else " NOT NULL"
            cols.append(line)

        if composite:
            cols.append(f'    PRIMARY KEY ({", ".join(pk_cols)})')
        for u in t.get("unique", []):
            cols.append(f'    UNIQUE ({", ".join(u)})')
        for c in t["columns"]:
            if c.get("fk"):
                parent, pcol = c["fk"].split(".")
                cols.append(f'    FOREIGN KEY ({c["name"]}) REFERENCES {parent}({pcol})')

        body = ",\n".join(cols)
        stmt = f'CREATE TABLE IF NOT EXISTS {t["name"]} (\n{body}\n);'
        stmts.append(stmt)

        for idx in t.get("index", []):
            stmts.append(
                f'CREATE INDEX IF NOT EXISTS idx_{t["name"]}_{"_".join(idx)} '
                f'ON {t["name"]} ({", ".join(idx)});'
            )
    return stmts


def schema_payload() -> dict:
    """给前端可视化用的完整结构。"""
    return {
        "tables": [
            {
                "name": t["name"],
                "cn": t["cn"],
                "row_desc": t["row_desc"],
                "columns": [
                    {
                        "name": c["name"],
                        "cn": c["cn"],
                        "type": c["type"],
                        "pk": bool(c["pk"]),
                        "fk": c.get("fk"),
                        "nullable": bool(c["nullable"]),
                        "note": c.get("note", ""),
                    }
                    for c in t["columns"]
                ],
                "relations": t.get("relations", []),
            }
            for t in TABLES
        ],
        "relations": RELATIONS,
        "summary": {
            "table_count": len(TABLES),
            "relation_count": len(RELATIONS),
            "field_count": sum(len(t["columns"]) for t in TABLES),
            "junction_tables": [
                t["name"] for t in TABLES if len([c for c in t["columns"] if c["pk"]]) > 1
            ],
        },
    }
