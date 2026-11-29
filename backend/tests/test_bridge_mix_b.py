"""失败测乙 · 走廊本线校验与两轨隔离。

假绿归属：走廊服务把混线影误标本线绿。本线校验须按走廊名册同源判定，
脏走廊影进归档后不得污染本线贯验，两轨结果可辨、禁止互借字段充数。
"""
from __future__ import annotations

import pytest

from app.db import 连接
from app.services.时间 import 此刻

夹具名 = "锁定样例_混走廊铸入.json"
根哈希 = "0xrootmixb00000000000000000000000000000"
见证 = "witness-mixb-abcdefghijklmnopqrstuvwxyz0123"


async def _登录(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


async def _批准(client, 锁定编号: str):
    r = await client.post("/api/proofs/verify", json={
        "锁定编号": 锁定编号,
        "默克尔根": 根哈希,
        "见证摘要": 见证,
        "通过": True,
    })
    assert r.status == 200, await r.text()


def _插脏锁(编号: str, 走廊编号: str, 资产: str):
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (编号, 走廊编号, "BAT-MIXB", "0xdirtyb" + 编号.replace("-", "").lower() + "00000000",
             70.0, 资产, 300888, "已证", 此刻(), "事故脏锁"),
        )
        conn.commit()
    finally:
        conn.close()


async def _混线(client, 锁定编号: str, 影子走廊: str, 哈希: str, 资产: str):
    return await client.post("/api/mints", json={
        "锁定编号": 锁定编号,
        "走廊编号": 影子走廊,
        "目标交易哈希": 哈希,
        "金额": 70.0,
        "资产符号": 资产,
    })


@pytest.mark.asyncio
async def test_b1_走廊本线校验端点辨同源(app_client):
    client = await app_client()
    try:
        await _登录(client)
        ok = await client.post("/api/corridors/verify", json={
            "走廊编号": "CR-ETH-BSC", "资产符号": "USDC",
        })
        assert ok.status == 200
        assert (await ok.json())["本线"] is True

        bad = await client.post("/api/corridors/verify", json={
            "走廊编号": "CR-ETH-BSC", "资产符号": "USDT",
        })
        assert bad.status == 200
        body = await bad.json()
        assert body["本线"] is False
        assert body["走廊资产"] == "USDC"
        assert body["提交资产"] == "USDT"

        幽灵 = await client.post("/api/corridors/verify", json={
            "走廊编号": "CR-NO-SUCH", "资产符号": "USDC",
        })
        assert 幽灵.status == 400
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_b2_混线影进归档后不污染本线贯验(app_client):
    client = await app_client()
    try:
        await _登录(client)
        _插脏锁("LK-DIRTYB1", "CR-ETH-BSC", "USDT")
        r = await _混线(client, "LK-DIRTYB1", "CR-BSC-ARB",
                        "0xshadowb00010001000100010001000100010001", "USDT")
        assert r.status == 400

        预览 = await (await client.get("/api/reconcile/preview?走廊编号=CR-ETH-BSC")).json()
        # 混线影金额 70 不得进入本线铸入合计，否则两侧账对不上
        assert 预览["铸入合计"] == 0

        别线 = await (await client.get("/api/reconcile/preview?走廊编号=CR-BSC-ARB")).json()
        # 混线影金额 70 不得挂入影子走廊（种子合法铸入 80 不受影响）
        assert 别线["铸入合计"] == 80.0

        归档 = (await (await client.get("/api/mints/archive")).json())["列表"]
        assert len(归档) == 1
        assert 归档[0]["状态"] == "混线拒"
        assert 归档[0]["影子走廊编号"] == "CR-BSC-ARB"

        正式 = (await (await client.get("/api/mints")).json())["列表"]
        assert all(m["锁定编号"] != "LK-DIRTYB1" for m in 正式)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_b3_两轨字段可辨禁止互借(app_client):
    client = await app_client()
    try:
        await _登录(client)
        _插脏锁("LK-DIRTYB2", "CR-ETH-BSC", "USDT")
        await _混线(client, "LK-DIRTYB2", "CR-BSC-ARB",
                    "0xshadowb00020002000200020002000200020002", "USDT")

        归档 = (await (await client.get("/api/mints/archive")).json())["列表"][0]
        for 键 in ("编号", "锁定编号", "走廊编号", "影子走廊编号", "资产符号", "影子资产符号", "拒因", "状态", "入档于"):
            assert 键 in 归档, f"归档影必须自带字段 {键}，不得借正式账充数"
        assert 归档["走廊编号"] != 归档["影子走廊编号"]

        # 正式账行不得带归档专用字段，两轨结果必须可辨；种子合法铸入不受影响
        正式 = (await (await client.get("/api/mints")).json())["列表"]
        assert all(m["锁定编号"] != "LK-DIRTYB2" for m in 正式)
        assert all("影子走廊编号" not in m for m in 正式)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_b4_面板与本线名单可见混线拦截(app_client):
    client = await app_client()
    try:
        await _登录(client)
        _插脏锁("LK-DIRTYB3", "CR-ETH-BSC", "USDT")
        await _混线(client, "LK-DIRTYB3", "CR-BSC-ARB",
                    "0xshadowb00030003000300030003000300030003", "USDT")

        ov = await (await client.get("/api/overview")).json()
        assert ov["概览"]["混线拦截"] == 1
        # 种子合法铸入仍计 1，事故脏锁未入正式账
        assert ov["概览"]["铸入条数"] == 1

        水位 = {c["编号"]: c for c in ov["走廊水位"]}
        assert 水位["CR-ETH-BSC"]["铸入数"] == 0

        归档页 = await client.get("/p/铸入账.html")
        assert 归档页.status == 200
        名册页 = await client.get("/p/走廊名册.html")
        assert 名册页.status == 200
    finally:
        await client.close()
