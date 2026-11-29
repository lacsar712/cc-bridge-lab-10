"""失败测甲 · 混走廊铸入禁——铸入混线闸。

骨签 bridge-10-混走廊铸入禁。混走廊铸入须当场拒回刷：
- 走廊编号与铸入资产同源，拒因可见；
- 脏走廊影只进归档，本线正式账单独联查；
- 铸入详情写得出走廊归属，页面绑定本走廊铸入集合。
"""
from __future__ import annotations

import pytest

from app.db import 连接
from app.services.时间 import 此刻

夹具名 = "锁定样例_混走廊铸入.json"
根哈希 = "0xrootmix000000000000000000000000000000"
见证 = "witness-mix-abcdefghijklmnopqrstuvwxyz012345"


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


async def _装载事故(client) -> list[dict]:
    r = await client.post("/api/locks/fixture", json={
        "走廊编号": "CR-ETH-BSC", "夹具名": 夹具名,
    })
    assert r.status == 200, await r.text()
    data = await r.json()
    assert data["成功"] == 3
    return (await (await client.get("/api/locks?走廊编号=CR-ETH-BSC")).json())["列表"]


def _插脏锁(编号: str, 走廊编号: str, 资产: str, 状态: str = "已证"):
    """绕过装载闸，直接造走廊编号与资产不同源的脏走廊影。"""
    conn = 连接()
    try:
        conn.execute(
            "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (编号, 走廊编号, "BAT-MIX", "0xdirty" + 编号.replace("-", "").lower() + "0000000000",
             99.0, 资产, 300999, 状态, 此刻(), "事故脏锁：走廊与资产不同源"),
        )
        conn.commit()
    finally:
        conn.close()


@pytest.mark.asyncio
async def test_a1_事故夹具可装载且锁定归本走廊(app_client):
    client = await app_client()
    try:
        await _登录(client)
        locks = await _装载事故(client)
        哈希集 = {x["源交易哈希"] for x in locks}
        assert "0xmixa000300030003000300030003000300030003" in 哈希集
        assert all(x["走廊编号"] == "CR-ETH-BSC" for x in locks if x["批次号"] != "BAT-SEED")
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_a2_混走廊铸入当场拒且拒因点名走廊(app_client):
    client = await app_client()
    try:
        await _登录(client)
        locks = await _装载事故(client)
        锁 = next(x for x in locks if x["源交易哈希"] == "0xmixa000300030003000300030003000300030003")
        await _批准(client, 锁["编号"])

        r = await client.post("/api/mints", json={
            "锁定编号": 锁["编号"],
            "走廊编号": "CR-BSC-ARB",
            "目标交易哈希": "0xmintmix00010001000100010001000100010001",
            "金额": 55.0,
            "资产符号": "USDT",
        })
        assert r.status == 400
        错误 = (await r.json())["错误"]
        assert "走廊" in 错误, f"拒因必须点名走廊不符，实际：{错误}"

        # 拒回刷：正式账无此行，锁定状态未被改道
        mints = (await (await client.get("/api/mints")).json())["列表"]
        assert all(m["锁定编号"] != 锁["编号"] for m in mints)
        锁后 = (await (await client.get(f"/api/locks?走廊编号=CR-ETH-BSC")).json())["列表"]
        assert next(x for x in 锁后 if x["编号"] == 锁["编号"])["状态"] == "已证"

        # 脏走廊影进归档，单独联查
        arch = await client.get("/api/mints/archive")
        assert arch.status == 200
        影 = (await arch.json())["列表"]
        assert len(影) == 1
        assert 影[0]["锁定编号"] == 锁["编号"]
        assert 影[0]["走廊编号"] == "CR-ETH-BSC"
        assert 影[0]["影子走廊编号"] == "CR-BSC-ARB"
        assert "走廊" in 影[0]["拒因"]
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_a3_同资产但走廊暗示不符照样拒(app_client):
    """资产与锁一致、只带错走廊暗示，旧逻辑会放过，这是最阴的混线。"""
    client = await app_client()
    try:
        await _登录(client)
        locks = await _装载事故(client)
        锁 = next(x for x in locks if x["源交易哈希"] == "0xmixa000100010001000100010001000100010001")
        await _批准(client, 锁["编号"])

        r = await client.post("/api/mints", json={
            "锁定编号": 锁["编号"],
            "走廊编号": "CR-BASE-OP",
            "目标交易哈希": "0xmintmix00020002000200020002000200020002",
            "金额": 100.0,
        })
        assert r.status == 400
        assert "走廊" in (await r.json())["错误"]

        mints = (await (await client.get("/api/mints")).json())["列表"]
        assert all(m["锁定编号"] != 锁["编号"] for m in mints)
        影 = (await (await client.get("/api/mints/archive")).json())["列表"]
        assert len(影) == 1 and 影[0]["影子走廊编号"] == "CR-BASE-OP"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_a4_本线铸入成功且详情与名单绑定本走廊(app_client):
    client = await app_client()
    try:
        await _登录(client)
        locks = await _装载事故(client)
        锁 = next(x for x in locks if x["源交易哈希"] == "0xmixa000200020002000200020002000200020002")
        await _批准(client, 锁["编号"])

        r = await client.post("/api/mints", json={
            "锁定编号": 锁["编号"],
            "走廊编号": "CR-ETH-BSC",
            "目标交易哈希": "0xmintok000300030003000300030003000300030003",
            "金额": 200.0,
        })
        assert r.status == 200, await r.text()
        铸 = await r.json()
        assert 铸["走廊编号"] == "CR-ETH-BSC", "铸入详情必须写得出走廊归属"

        本线 = (await (await client.get("/api/mints?走廊编号=CR-ETH-BSC")).json())["列表"]
        assert any(m["编号"] == 铸["编号"] for m in 本线)
        别线 = (await (await client.get("/api/mints?走廊编号=CR-BSC-ARB")).json())["列表"]
        assert all(m["编号"] != 铸["编号"] for m in 别线)

        归档 = (await (await client.get("/api/mints/archive")).json())["列表"]
        assert all(m["编号"] != 铸["编号"] for m in 归档)
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_a5_脏走廊影锁自身铸入也被同源闸拦下(app_client):
    """锁行被污染（走廊 ETH-BSC/USDC 却挂 USDT）时，同资产铸入不得混进本线。"""
    client = await app_client()
    try:
        await _登录(client)
        _插脏锁("LK-DIRTY1", "CR-ETH-BSC", "USDT")

        r = await client.post("/api/mints", json={
            "锁定编号": "LK-DIRTY1",
            "走廊编号": "CR-ETH-BSC",
            "目标交易哈希": "0xmintdirty00040004000400040004000400040004",
            "金额": 99.0,
            "资产符号": "USDT",
        })
        assert r.status == 400
        错误 = (await r.json())["错误"]
        assert "走廊" in 错误 or "同源" in 错误

        mints = (await (await client.get("/api/mints")).json())["列表"]
        assert all(m["锁定编号"] != "LK-DIRTY1" for m in mints)
    finally:
        await client.close()
