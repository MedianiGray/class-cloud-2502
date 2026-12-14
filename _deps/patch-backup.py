# -*- coding: utf-8 -*-
"""第 3 步：本机键登记表 + 一键全量备份 / 恢复（写回令牌永不导出）"""
import re, io, sys
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
APPLY = len(sys.argv) > 1 and sys.argv[1] == 'apply'
lines = io.open(P, 'rb').read().decode('utf-8').split('\n')
before = len('\n'.join(lines).encode('utf-8'))

JS = r'''/* ---- 本机存储键登记表 ----
   状态边界写在这里：look = 外观，id = 身份与偏好，data = 数据与完成态。
   新增键先在这里登记，别处不要再写字面量；导出/恢复只认这张表。
   never 里的键永不导出：cl_ledger_token 是云端写回令牌，泄露等于把写权限交出去。 */
const KEYS = {
  look: {
    accent: "cl_accent", bg: "cl_bg", font: "cl_font_scale", density: "cl_density", radius: "cl_radius"
  },
  id: {
    access: "cl_access_v1", seat: "cl-seat-no", msgName: "cl_msg_name", ledgerToken: "cl_ledger_token",
    aiBackend: "cl_ai_backend", aiCfg: "cl_ai_cfg_v1", aiChips: "cl_ai_chips_v1", aiEffort: "cl_ai_effort",
    aiHistMax: "cl_ai_hist_max", aiOn: "cl_ai_on", aiPitch: "cl_ai_pitch", aiPref: "cl_ai_pref",
    aiRate: "cl_ai_rate", aiSpeak: "cl_ai_speak", aiSys: "cl_ai_sys", aiTemp: "cl_ai_temp",
    petEngine: "cl_pet_engine", petLines: "cl_pet_lines", petShape: "cl_pet_shape_v2",
    voice: "dafeiyu:voice", voiceName: "dafeiyu:voice-name"
  },
  data: {
    aiHist: "cl_ai_hist_v1", envBar: "cl_envbar_v1", handover: "cl_handover_v1", ledger: "cl_ledger_v1",
    noticeDone: "cl_notice_done_v1", notify: "cl_notify", notifyFired: "cl_notify_fired_v1"
  },
  never: ["cl_ledger_token"]
};
function keyList(){
  var out = [];
  ["look", "id", "data"].forEach(function(g){
    Object.keys(KEYS[g]).forEach(function(k){ out.push(KEYS[g][k]); });
  });
  return out;
}
/* 备份内容：只取登记表里的键，只取本机真有的值 */
function backupDump(){
  var d = { app: "班级云库", v: 1, at: new Date().toISOString(), keys: {} };
  keyList().forEach(function(k){
    if (KEYS.never.indexOf(k) >= 0) return;
    var v = store.get(k);
    if (v !== null) d.keys[k] = v;
  });
  return d;
}
function backupSave(){
  var d = backupDump();
  var name = "班级云库-本机备份-" + new Date().toISOString().slice(0, 10) + ".json";
  var blob = new Blob([JSON.stringify(d, null, 2)], { type: "application/json" });
  var url = URL.createObjectURL(blob), a = document.createElement("a");
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(function(){ URL.revokeObjectURL(url); }, 5000);
  return Object.keys(d.keys).length;
}
function backupApply(obj){
  if (!obj || !obj.keys) throw new Error("不是本站的备份文件（缺少 keys）");
  var allow = keyList(), n = 0, skipped = 0;
  Object.keys(obj.keys).forEach(function(k){
    if (KEYS.never.indexOf(k) >= 0) { skipped++; return; }   /* 用旧备份也倒不出令牌 */
    if (allow.indexOf(k) < 0) { skipped++; return; }         /* 不认识的键不往存储里塞 */
    store.set(k, obj.keys[k]); n++;
  });
  return { n: n, skipped: skipped };
}
/* 自检：代码里出现的 cl_* / dafeiyu:* 字面量有没有漏登记（开发期用，控制台看） */
function keysUnregistered(){
  var known = keyList().concat(KEYS.never), txt = document.documentElement.outerHTML;
  var seen = {}, missing = [];
  (txt.match(/(?:cl[_-][a-z0-9_-]+|dafeiyu:[a-z0-9_-]+)/gi) || []).forEach(function(k){ seen[k] = 1; });
  Object.keys(seen).forEach(function(k){ if (known.indexOf(k) < 0) missing.push(k); });
  return missing;
}
window.__BACKUP = { dump: backupDump, save: backupSave, apply: backupApply, keys: keyList, unregistered: keysUnregistered };'''

HTML = r'''    <section class="set-sec">
      <h4>本机数据与备份</h4>
      <div class="set-row">
        <span class="set-label">换电脑、换浏览器，或改坏了想退回上一版：导出一份，再在新设备上恢复即可。只含这台设备上的设置与数据；云端写回令牌永不导出。</span>
      </div>
      <div class="set-row" style="flex-wrap:wrap;gap:8px;margin-top:8px">
        <button class="btn btn-sm" id="setBackupSave" type="button">导出全部本机数据</button>
        <button class="btn btn-sm ghost" id="setBackupLoad" type="button">从备份恢复</button>
        <input id="setBackupFile" type="file" accept="application/json,.json" hidden>
      </div>
      <span class="set-note" id="setBackupOut">备份是一份 JSON：外观、身份与偏好、台账与完成态都在里面。</span>
    </section>
'''

BIND = r'''(function(){
  function init(){
    var bs = document.getElementById("setBackupSave");
    var bl = document.getElementById("setBackupLoad");
    var bf = document.getElementById("setBackupFile");
    var bo = document.getElementById("setBackupOut");
    if (!bs || !bl || !bf) return;
    bs.addEventListener("click", function(){
      try { var n = backupSave(); if (bo) bo.textContent = "已导出 " + n + " 项，见浏览器下载。"; }
      catch (e) { if (bo) bo.textContent = "导出失败：" + e.message; }
    });
    bl.addEventListener("click", function(){ bf.click(); });
    bf.addEventListener("change", function(){
      var f = bf.files && bf.files[0]; if (!f) return;
      var fr = new FileReader();
      fr.onload = function(){
        try {
          var r = backupApply(JSON.parse(fr.result));
          if (bo) bo.textContent = "已恢复 " + r.n + " 项" + (r.skipped ? "，跳过 " + r.skipped + " 项（令牌或未知键）" : "") + "；刷新页面后生效。";
          if (typeof toast === "function") toast("已恢复 " + r.n + " 项，刷新后生效");
        } catch (e) {
          if (bo) bo.textContent = "恢复失败：" + e.message;
          if (typeof toast === "function") toast("恢复失败：" + e.message);
        }
        bf.value = "";
      };
      fr.readAsText(f);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();'''

# --- 1. JS：插到 store 定义块之后 ---
i0 = None
for i, l in enumerate(lines):
    if l.startswith('const store = {'):
        j = i
        while '};' not in lines[j]:
            j += 1
        i0 = j + 1
        break
assert i0 is not None, 'store 未找到'
lines.insert(i0, '\n' + JS)
print('KEYS 段插入于 store 之后（原 L%d）' % (i0 + 1))

# --- 2. HTML：插到「台账与归档云端」之前 ---
i1 = None
for i, l in enumerate(lines):
    if l.strip() == '<h4>台账与归档云端</h4>':
        i1 = i - 1; break
assert i1 is not None, '设置面板台账区未找到'
lines.insert(i1, HTML)
print('备份按钮插入于设置面板（原 L%d）' % (i1 + 1))

# --- 3. 绑定：插到 blk1（含 store 的那块）末尾 ---
i_start = None
for i, l in enumerate(lines):
    if 'const store = {' in l:
        for k in range(i, -1, -1):
            if lines[k].strip().startswith('<script'):
                i_start = k; break
        break
assert i_start is not None, '配置区块未找到'
i2 = None
for i in range(i_start + 1, len(lines)):
    if lines[i].strip() == '</script>':
        i2 = i; break
assert i2 is not None
lines.insert(i2, '\n' + BIND)
print('事件绑定插入于 blk1 末尾（L%d）' % (i2 + 1))

after = len('\n'.join(lines).encode('utf-8'))
print('体积 %d -> %d B (%+d)' % (before, after, after - before))
if APPLY:
    io.open(P, 'wb').write('\n'.join(lines).encode('utf-8'))
    print('WRITTEN')
else:
    print('DRY RUN')
