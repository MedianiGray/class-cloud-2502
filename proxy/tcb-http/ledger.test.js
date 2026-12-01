#!/usr/bin/env node
/* 台账业务层单测（零依赖，内存 store）：node proxy/tcb-http/ledger.test.js */
"use strict";
const assert = require("node:assert");
const { createMemStore, createLedgerService } = require("./ledger");

let passed = 0;
async function test(name, fn) {
  await fn();
  passed++;
  console.log("  ✓ " + name);
}

(async () => {
  const store = createMemStore();
  const svc = createLedgerService(store);

  await test("新增：生成 id 并清洗字段（no 只留数字、状态枚举、截断）", async () => {
    const e = await svc.add({
      no: "a1b2c3", item: "  收齐作业  ", note: "备注",
      status: "weird", at: 123
    });
    assert.ok(e.id);
    assert.strictEqual(e.no, "123");
    assert.strictEqual(e.item, "收齐作业");
    assert.strictEqual(e.status, "todo"); // 非法状态回落
    assert.strictEqual(e.at, 123);
  });

  await test("空事项报错 400", async () => {
    await assert.rejects(() => svc.add({ item: "  " }), (e) => e.statusCode === 400);
  });

  await test("状态轮转：合法三态可改，非法/不存在分别报错", async () => {
    const e = await svc.add({ item: "第二条" });
    const doing = await svc.setStatus(e.id, "doing");
    assert.strictEqual(doing.status, "doing");
    const done = await svc.setStatus(e.id, "done");
    assert.strictEqual(done.status, "done");
    await assert.rejects(() => svc.setStatus(e.id, "x"), (x) => x.statusCode === 400);
    await assert.rejects(() => svc.setStatus("999999", "todo"), (x) => x.statusCode === 404);
  });

  await test("id 同毫秒冲突时自动递增，不覆盖旧条目", async () => {
    const a = await svc.add({ item: "三" });
    const b = await svc.add({ item: "四" });
    assert.notStrictEqual(a.id, b.id);
    const list = await svc.list();
    assert.ok(list.length >= 4);
  });

  await test("删除：存在可删，再删报 404", async () => {
    const e = await svc.add({ item: "待删" });
    const r = await svc.remove(e.id);
    assert.deepStrictEqual(r, { ok: true });
    await assert.rejects(() => svc.remove(e.id), (x) => x.statusCode === 404);
  });

  await test("归档：存取 map，false 项被过滤", async () => {
    const saved = await svc.saveHandover({ 1: true, 2: false, 3: true });
    assert.deepStrictEqual(saved, { 1: true, 3: true });
    const got = await svc.getHandover();
    assert.deepStrictEqual(got, { 1: true, 3: true });
    // 再次保存空 map：整体替换后旧勾选必须清空，不残留子键
    await svc.saveHandover({});
    assert.deepStrictEqual(await svc.getHandover(), {});
  });

  await test("初始归档为空对象", async () => {
    const fresh = createLedgerService(createMemStore());
    assert.deepStrictEqual(await fresh.getHandover(), {});
  });

  console.log(`\n业务层单测全部通过：${passed} 组。`);
})().catch((e) => { console.error("单测失败：", e.message); process.exit(1); });
