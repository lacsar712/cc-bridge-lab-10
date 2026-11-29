"""失败测丙 · 争用——混线双铸入与本线并发各留脏行。

假绿归属：贯验串线。SQLite 每调用一连接，检查-写入窗口内并发会双留。
- 混线并发：两路都拒，只允许归档各留脏影，正式账零行、锁定不改道；
- 本线并发：同锁双铸入最多一成，依赖正式账唯一约束兜底，禁双已铸入。
"""
from __future__ import annotations

import threading

import pytest

import app.db as db
from app.db import 连接
from app.seed import 确保种子
from app.services import 铸入 as 铸入服
from app.services.时间 import 此刻


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(db, "数据目录", data)
    monkeypatch.setattr(db, "库路径", data / "桥索.db")
    确保种子()
    return data


def _插锁(编号: str, 走廊编号: str, 资产: str, 状态: str = "已证"):
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (编号, 走廊编号, "BAT-MIXC", "0xmixc" + 编号.replace("-", "").lower() + "00000000000",
             60.0, 资产, 300777, 状态, 此刻(), "争用事故锁"),
        )
        conn.commit()
    finally:
        conn.close()


def _并发两路(payload_a: dict, payload_b: dict):
    结果 = {}

    def 跑(名, payload):
        try:
            结果[名] = ("ok", 铸入服.记账(payload))
        except Exception as exc:  # noqa: BLE001 - 争用下两路都要可断言
            结果[名] = ("err", str(exc))

    t1 = threading.Thread(target=跑, args=("a", payload_a))
    t2 = threading.Thread(target=跑, args=("b", payload_b))
    t1.start(); t2.start()
    t1.join(15); t2.join(15)
    assert not t1.is_alive() and not t2.is_alive()
    return 结果


def test_c1_混线双铸入两路皆败只留归档脏影(库):
    _插锁("LK-MIXC1", "CR-ETH-BSC", "USDT")
    payload_a = {
        "锁定编号": "LK-MIXC1", "走廊编号": "CR-BSC-ARB",
        "目标交易哈希": "0xmixcshadow010001000100010001000100010001",
        "金额": 60.0, "资产符号": "USDT",
    }
    payload_b = {
        "锁定编号": "LK-MIXC1", "走廊编号": "CR-OP-ETH",
        "目标交易哈希": "0xmixcshadow020002000200020002000200020002",
        "金额": 60.0, "资产符号": "WETH",
    }
    结果 = _并发两路(payload_a, payload_b)
    assert 结果["a"][0] == "err" and "走廊" in 结果["a"][1]
    assert 结果["b"][0] == "err" and "走廊" in 结果["b"][1]

    conn = 连接()
    try:
        assert conn.execute(
            "SELECT COUNT(*) AS c FROM 铸入账 WHERE 锁定编号='LK-MIXC1'"
        ).fetchone()["c"] == 0
        影数 = conn.execute(
            "SELECT COUNT(*) AS c FROM 混线归档 WHERE 锁定编号='LK-MIXC1' AND 状态='混线拒'"
        ).fetchone()["c"]
        assert 影数 == 2
        状态 = conn.execute("SELECT 状态 FROM 锁定收据 WHERE 编号='LK-MIXC1'").fetchone()["状态"]
        assert 状态 == "已证"
    finally:
        conn.close()


def test_c2_本线同锁并发只允许一条正式铸入(库):
    _插锁("LK-MIXC2", "CR-ETH-BSC", "USDC")
    base = {
        "锁定编号": "LK-MIXC2", "走廊编号": "CR-ETH-BSC",
        "金额": 60.0, "资产符号": "USDC",
    }
    payload_a = {**base, "目标交易哈希": "0xmixcline0100010001000100010001000100010001"}
    payload_b = {**base, "目标交易哈希": "0xmixcline0200020002000200020002000200020002"}
    结果 = _并发两路(payload_a, payload_b)

    成败 = sorted(名 for 名, v in 结果.items() if v[0] == "ok")
    失败 = sorted(名 for 名, v in 结果.items() if v[0] == "err")
    assert len(成败) == 1 and len(失败) == 1
    assert "重复" in 结果[失败[0]][1] or "已铸入" in 结果[失败[0]][1]

    conn = 连接()
    try:
        行数 = conn.execute(
            "SELECT COUNT(*) AS c FROM 铸入账 WHERE 锁定编号='LK-MIXC2' AND 状态='已铸入'"
        ).fetchone()["c"]
        assert 行数 == 1
        状态 = conn.execute("SELECT 状态 FROM 锁定收据 WHERE 编号='LK-MIXC2'").fetchone()["状态"]
        assert 状态 == "已铸"
    finally:
        conn.close()
