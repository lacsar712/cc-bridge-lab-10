"""混线归档：被拒的混走廊铸入脏影只进此轨，与正式铸入账分轨。"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services.时间 import 此刻


def 列表() -> list[dict]:
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT * FROM 混线归档 ORDER BY 入档于 DESC, 编号 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 记影(payload: dict) -> dict:
    """落一条混线脏影。独立连接独立提交，随后调用方抛拒因。"""
    编号 = "MX-" + uuid.uuid4().hex[:8].upper()
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 混线归档(编号, 锁定编号, 走廊编号, 影子走廊编号, 目标交易哈希, 金额, "
            "资产符号, 影子资产符号, 拒因, 状态, 入档于, 备注) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                编号,
                str(payload["锁定编号"]),
                str(payload["走廊编号"]),
                str(payload["影子走廊编号"]),
                str(payload["目标交易哈希"]),
                float(payload["金额"]),
                str(payload["资产符号"]),
                str(payload["影子资产符号"]),
                str(payload["拒因"]),
                "混线拒",
                此刻(),
                str(payload.get("备注", "")),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"编号": 编号, "状态": "混线拒"}


def 拦截数() -> int:
    conn = 连接()
    try:
        return int(conn.execute(
            "SELECT COUNT(*) AS c FROM 混线归档 WHERE 状态='混线拒'"
        ).fetchone()["c"])
    finally:
        conn.close()
