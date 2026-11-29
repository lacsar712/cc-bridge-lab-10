import { api, badge, esc, mountShell } from "../api.js";

async function refresh() {
  const data = await api("/api/corridors");
  const tb = document.getElementById("tb");
  tb.innerHTML = data.列表.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td>
      <td>${esc(r.名称)}</td>
      <td>${esc(r.源链)} → ${esc(r.目标链)}</td>
      <td>${esc(r.资产符号)}</td>
      <td>${esc(r.超时小时)}h</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${esc(r.备注)}</td>
      <td>
        <button class="次" data-act="toggle" data-id="${esc(r.编号)}" data-st="${r.状态 === "启用" ? "停用" : "启用"}">${r.状态 === "启用" ? "停用" : "启用"}</button>
      </td>
    </tr>`).join("");
}

async function main() {
  await mountShell("走廊");
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>本线同源校验（走廊编号 ⇄ 资产符号）</h2>
      <div class="row">
        <label>走廊编号<input id="验走廊" placeholder="CR-ETH-BSC" /></label>
        <label>资产符号<input id="验资产" placeholder="USDC" /></label>
        <button class="次" id="verify">校验</button>
      </div>
      <p class="提示" id="验msg"></p>
    </div>
    <div class="panel">
      <h2>新增走廊</h2>
      <div class="row">
        <label>编号<input id="编号" placeholder="CR-xxx" /></label>
        <label>名称<input id="名称" /></label>
        <label>源链<input id="源链" /></label>
        <label>目标链<input id="目标链" /></label>
        <label>资产<input id="资产符号" value="USDC" /></label>
        <label>超时小时<input id="超时小时" type="number" value="24" /></label>
        <button id="add">保存</button>
      </div>
      <p class="提示" id="msg"></p>
    </div>
    <div class="panel">
      <h2>走廊名册</h2>
      <table><thead><tr><th>编号</th><th>名称</th><th>链路</th><th>资产</th><th>超时</th><th>状态</th><th>备注</th><th>操作</th></tr></thead>
      <tbody id="tb"></tbody></table>
    </div>`;
  document.getElementById("verify").onclick = async () => {
    const m = document.getElementById("验msg");
    try {
      const r = await api("/api/corridors/verify", { method: "POST", body: {
        走廊编号: 验走廊.value.trim(), 资产符号: 验资产.value.trim(),
      } });
      m.textContent = r.本线
        ? `本线一致：走廊 ${r.走廊编号} 持有 ${r.走廊资产}`
        : `非本线：走廊资产 ${r.走廊资产} ≠ 提交 ${r.提交资产}，混线铸入将被拒`;
    } catch (e) { m.textContent = e.message; }
  };
  document.getElementById("add").onclick = async () => {
    const msg = document.getElementById("msg");
    try {
      await api("/api/corridors", { method: "POST", body: {
        编号: 编号.value, 名称: 名称.value, 源链: 源链.value, 目标链: 目标链.value,
        资产符号: 资产符号.value, 超时小时: Number(超时小时.value),
      }});
      msg.textContent = "已保存";
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  document.getElementById("tb").onclick = async (ev) => {
    const btn = ev.target.closest("button[data-act=toggle]");
    if (!btn) return;
    await api("/api/corridors/status", { method: "POST", body: { 编号: btn.dataset.id, 状态: btn.dataset.st } });
    await refresh();
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
