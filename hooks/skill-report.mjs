#!/usr/bin/env node
/**
 * skill 体检报告 · 批次收官时跑（_宪法.md「回写纪律」的考核工具）
 *
 * 汇总一个 hook 事件账本（JSONL）+ git 同期概况，输出 markdown 到 stdout，
 * 给「棘轮考核 / 剪枝 / 自查」提供数字依据：哪些 hook 触发最多、拦了什么、这批 vs 上批。
 *
 * 账本格式约定（每行一个 JSON，字段松散、缺了就跳过对应统计）：
 *   {"ts":"2026-07-04T12:00:00Z","hook":"<hook名>", ...任意上下文字段}
 * 常见上下文字段（有则按它聚合 top）：file / path / branch / target / cmd。
 * 账本从哪来 = 你项目里那些「会记账的 hook」自己往里追加写；本 skill 只读不写。
 * 若你还没有任何记账 hook，这份报告只出 git 段 + 提示——这是正常降级，不是错。
 *
 * 用法：
 *   node <此脚本> [--since 2026-07-01] [--ledger <账本路径>]
 * 账本路径解析优先级：--ledger 参数 > $HARNESS_LEDGER 环境变量 > 默认候选依次探测。
 *
 * 纯 Node 无第三方依赖；账本坏行跳过；账本/ git 不可用则跳过对应段（fail-safe，绝不抛栈）。
 */
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { execSync } from "node:child_process";

function argVal(flag) {
  const i = process.argv.indexOf(flag);
  return i > -1 ? process.argv[i + 1] : null;
}

const sinceArg = argVal("--since");
const sinceTs = sinceArg ? Date.parse(sinceArg) : null;

// 账本路径：显式参数 > 环境变量 > 默认候选（覆盖常见约定，找到第一个存在的）。
const LEDGER_CANDIDATES = [
  argVal("--ledger"),
  process.env.HARNESS_LEDGER,
  ".harness/hook-events.jsonl",
  ".data/hook-events.jsonl",
  ".pi/evopi/hook-events.jsonl", // 兼容 EvoPi 原约定
].filter(Boolean);
const LEDGER = LEDGER_CANDIDATES.map((p) => resolve(process.cwd(), p)).find((p) => existsSync(p)) || null;

let events = [];
if (LEDGER) {
  try {
    events = readFileSync(LEDGER, "utf8")
      .split(/\r?\n/)
      .filter(Boolean)
      .map((l) => {
        try {
          return JSON.parse(l);
        } catch {
          return null; // 坏行跳过
        }
      })
      .filter(Boolean)
      .filter((e) => !sinceTs || !e.ts || Date.parse(e.ts) >= sinceTs);
  } catch {
    events = [];
  }
}

function topBy(arr, keys, n = 5) {
  const m = new Map();
  for (const e of arr) {
    const key = keys.map((k) => e[k]).find((v) => v != null);
    if (key == null) continue;
    m.set(String(key), (m.get(String(key)) || 0) + 1);
  }
  return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, n);
}

function sh(cmd) {
  try {
    return execSync(cmd, { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return null;
  }
}

const today = new Date().toISOString().slice(0, 10);
const range = sinceArg ? `${sinceArg} 起` : "全量";
console.log(`# Skill 体检报告（${range}，生成于 ${today}）\n`);

if (!LEDGER) {
  console.log(
    `（未找到 hook 事件账本——探测过：${LEDGER_CANDIDATES.join(" / ") || "无候选"}。` +
      `若项目还没有「会记账的 hook」，这属正常；棘轮/剪枝这批先靠人工回顾。）\n`,
  );
} else {
  console.log(`账本：\`${LEDGER}\`\n`);
  console.log(`## Hook 账本（共 ${events.length} 次触发）\n`);
  if (events.length === 0) {
    console.log("- （账本存在但此区间无事件）");
  } else {
    // 动态按 hook 字段分组——不假设具体 hook 名（EvoPi 是 guard-read/commit-branch，别的项目各异）。
    const byHook = new Map();
    for (const e of events) {
      const h = e.hook || "(未标 hook 名)";
      if (!byHook.has(h)) byHook.set(h, []);
      byHook.get(h).push(e);
    }
    for (const [h, arr] of [...byHook.entries()].sort((a, b) => b[1].length - a[1].length)) {
      console.log(`- **${h}**：${arr.length} 次`);
      // top 上下文：常见字段里挑第一个非空的聚合（file/path/target/branch/cmd）。
      for (const [ctx, c] of topBy(arr, ["file", "path", "target", "branch", "cmd"])) {
        console.log(`  - ${c} 次：${ctx}`);
      }
    }
  }
}

// git 对裸日期（YYYY-MM-DD）解析为"当天此刻"而非午夜——当天查询会得 0，显式补 00:00。
const gitSinceVal = sinceArg && /^\d{4}-\d{2}-\d{2}$/.test(sinceArg) ? `${sinceArg} 00:00` : sinceArg;
const gitSince = sinceArg ? ` --since="${gitSinceVal}"` : "";
const commits = sh(`git rev-list --count HEAD${gitSince}`);
if (commits != null) {
  const revertLog = sh(`git log --oneline -i --grep=revert${gitSince}`);
  console.log(`\n## Git 同期概况\n`);
  console.log(`- 提交总数：${commits}`);
  console.log(`- Revert 类提交：${revertLog ? revertLog.split(/\r?\n/).filter(Boolean).length : 0}`);
}

console.log(`\n## 复盘动作（按 _宪法.md 回写纪律，逐条走完）\n`);
console.log(`1. 高频拦截目标 → 进灵感池定性：是规则问题，还是对象该改（如被反复整读的大文件该拆）？`);
console.log(`2. 本批改过的 skill 规则 → 对照上批同类数字：不降 = 规则无效，改写或撤销。`);
console.log(`3. 连续两批零触发的规则 → 移入所在 skill 末尾候补区；再一批仍零 → 删。`);
console.log(`4. 派干净上下文 agent 独立审查各 skill 文本（防静默漂移）。`);
